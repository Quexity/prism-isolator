"""Optional allowlisted Discord controls for the running GTK manager."""
import asyncio
import io
import json
import subprocess as sp
import logging
import re
import threading
import time
from dataclasses import asdict,dataclass,field

from discord_support import require_discord
import sessions as ss
from startup import CONFIG, read


def snowflake(value):
    if not re.fullmatch(r"[1-9][0-9]{14,19}",value) or int(value)>=2**64:
        raise ValueError("Enter valid Discord user IDs.")
    return int(value)


def user_ids(text):
    if len(text)>4096:raise ValueError("The authorized bot users list is too long.")
    parts=re.split(r"[\s,]+",text.strip()) if text.strip() else []
    ids=tuple(dict.fromkeys(snowflake(value) for value in parts))
    if not 1<=len(ids)<=50:raise ValueError("Enter between 1 and 50 authorized Discord user IDs.")
    return ids


def validate_token(token):
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",token):
        raise ValueError("Enter a valid Discord bot token, or clear the field to disconnect.")


@dataclass(frozen=True)
class Settings:
    users:tuple
    screenshots:bool
    public:bool
    mode:str
    token:str=field(repr=False)


def decode_settings(value):
    if isinstance(value,list) and len(value) in (4,5):
        owner,_,captures,*tail=value
        public,token=tail if len(tail)==2 else (False,tail[0])
        users=(snowflake(str(owner)),)
        mode="legacy"
    else:
        users=user_ids(" ".join(map(str,value["users"])))
        captures,public,mode,token=(value[k] for k in ("screenshots","public","mode","token"))
        if mode not in ("normal","dev") or (mode=="normal" and not (captures and public)):
            raise ValueError()
    if (type(captures) is not bool or type(public) is not bool or not isinstance(token,str)
            or not 1<=len(token)<=200 or any(ch.isspace() for ch in token)):
        raise ValueError()
    return Settings(users,captures,public,mode,token)


def keyring(action,settings=None):
    """Credential stays in Secret Service; argv contains only fixed attributes."""
    import hashlib
    marker=ss.STATE/"discord-keyring"
    account=hashlib.sha256(str(ss.STATE.resolve()).encode()).hexdigest()
    attrs=["application","prism-isolator-discord","account",account]
    if action=="lookup" and not marker.is_file():return None
    if action=="clear":
        if not marker.exists():return None
        marker.unlink()
    option=["--label=Prism Isolator bot"] if action=="store" else []
    try:
        answer=sp.run(["secret-tool",action,*option,*attrs],text=True,
                      input=json.dumps(asdict(settings)) if action=="store" else "",
                      stdout=sp.PIPE,stderr=sp.DEVNULL,timeout=12,check=True)
    except (OSError,sp.SubprocessError):
        raise ValueError("Desktop keyring unavailable. Use a memory-only connection or unlock the keyring.") from None
    if action=="store":
        ss.atomic(marker,"remember")
    elif action=="lookup":
        try:return decode_settings(json.loads(answer.stdout))
        except (TypeError,ValueError,KeyError):
            raise ValueError("Saved bot setup is invalid. Enter the settings again.") from None


def format_status(state,sample):
    lines=[state]
    for field,title in (("cpu","CPU"),("gpu","GPU"),("vram","VRAM"),("ram","RAM"),("swap","Swap")):
        reading=getattr(sample,field) if sample is not None else None
        if reading is None or reading.value is None:
            value="N/A"
        else:
            value=(f"{reading.value:,.1f}%" if field in ("cpu","gpu") else f"{reading.value/1024**2:,.1f} MiB")
            if reading.basis:
                value+=f" · {reading.basis}"
            if reading.partial:
                value+=" · partial"
        lines.append(f"**{title}**  {value}")
    return "\n".join(lines)


class Control:
    def __init__(self,manager,idle,users,screenshots,public=False):
        self.manager=manager
        self.idle=idle
        self.users=frozenset(users)
        self.screenshots=screenshots
        self.public=public
        self.stopped=threading.Event()
        self.status="Connecting…"
        self.loop=None
        self.task=None
        self.thread=None
        self.last={}
        self.inflight=set()

    def allows(self,interaction):
        return (not self.stopped.is_set() and interaction.guild_id is not None and
                interaction.user.id in self.users)

    async def local(self,interaction,action):
        if not self.allows(interaction):raise ValueError("Discord controls are unavailable.")
        loop=asyncio.get_running_loop()
        result=loop.create_future()
        def deliver(ok,value):
            if not result.done():
                if ok:result.set_result(value)
                else:result.set_exception(ValueError(value))
        def run():
            if result.cancelled() or not self.allows(interaction):return False
            try:value=action()
            except ValueError as exc:reply=(False,str(exc))
            except Exception:reply=(False,"Prism could not complete the request.")
            else:reply=(True,value)
            loop.call_soon_threadsafe(deliver,*reply)
            return False
        self.idle(run)
        return await asyncio.wait_for(result,2)

    def launch(self,token):
        discord=require_discord()
        log=logging.getLogger("discord")
        if not any(isinstance(handler,logging.NullHandler) for handler in log.handlers):
            log.addHandler(logging.NullHandler())
        log.propagate=False
        self.thread=threading.Thread(target=self._worker,args=(discord,token),daemon=True)
        self.thread.start()

    def close(self):
        self.stopped.set()
        self.status="Disconnected"
        if self.loop and self.task:
            try:self.loop.call_soon_threadsafe(self.task.cancel)
            except RuntimeError:pass

    def _worker(self,discord,token):
        async def serve():
            self.loop=asyncio.get_running_loop()
            self.task=asyncio.current_task()
            if self.stopped.is_set():return
            client=self.client(discord)
            async with client:await client.start(token,reconnect=True)
        try:asyncio.run(serve())
        except asyncio.CancelledError:pass
        except Exception:self.status="Disconnected. Check the bot token and invite."
        finally:self.stopped.set()

    def session(self,key):
        if key not in ss.listing() or key not in self.manager.rows:
            raise ValueError("That session is unavailable.")
        return self.manager.rows[key]

    def resolve(self,value):
        names=ss.listing()
        if value in names:return value
        matches=[key for key,name in names.items() if name.casefold()==value.casefold()]
        if len(matches)==1:return matches[0]
        raise ValueError("Choose a session from autocomplete.")

    def screenshot_request(self,key):
        row=self.session(key)
        if not self.screenshots or not row.ready or not ss.busy(key):
            raise ValueError("Screenshots are disabled or the session is unavailable.")
        from session_memory import worker
        return worker(row.path)

    def screenshot(self,key,identity):
        from session_memory import worker
        path=ss.logs(key)
        if worker(path)!=identity:raise ValueError("The session changed.")
        try:size,data=ss.screenshot(key,identity)
        except OSError:raise ValueError("The private viewer could not deliver a fresh screenshot.") from None
        from PIL import Image
        dest=io.BytesIO()
        Image.frombytes("RGB",size,data).save(dest,format="PNG")
        if dest.tell()>8*1024**2:raise ValueError("The screenshot exceeds the upload limit.")
        dest.seek(0)
        return dest

    def request_status_metrics(self):
        active=[key for key in ss.listing() if ss.busy(key) and (ss.logs(key)/"ready").exists()]
        return self.manager.refresh_metrics(active)

    def status_rows(self):
        from session_memory import worker
        rows=[]
        for key,name in ss.listing().items():
            row=self.manager.rows.get(key)
            running=ss.busy(key)
            ready=running and (ss.logs(key)/"ready").exists()
            state="Active" if ready else "Starting" if running else "Stopped"
            sample=identity=None
            if ready and row:
                try:
                    generation=row.memory_token()
                    identity=worker(row.path)
                    current=self.manager.metrics.get(key,generation)
                    if current and current.worker==identity and generation==row.memory_token():
                        sample=current
                except (OSError,ValueError,IndexError):
                    pass
            rows.append((key,name,state,sample,identity if self.screenshots else None))
        return rows

    def status_preview(self,key,identity):
        if not identity or not self.screenshots or self.stopped.is_set():return None
        from session_memory import worker
        from PIL import Image
        directory=ss.logs(key)
        try:
            pixels=ss.thumbnail(key,worker_identity=identity)
            if not pixels or not ss.busy(key) or worker(directory)!=identity:return None
            image=io.BytesIO()
            Image.frombytes("RGB",ss.SIZE,pixels).save(image,format="PNG")
            image.seek(0)
            return image
        except (OSError,ValueError):return None

    def client(self,discord):
        control=self
        app=discord.app_commands
        class Bot(discord.Client):
            async def setup_hook(self):
                await tree.sync()
            async def on_ready(self):
                if not control.stopped.is_set():control.status="Connected"
            async def on_disconnect(self):
                if not control.stopped.is_set():control.status="Reconnecting…"

        bot=Bot(intents=discord.Intents.none(),allowed_mentions=discord.AllowedMentions.none())
        tree=bot.tree=app.CommandTree(bot)

        async def autocomplete(interaction,current):
            if not self.allows(interaction):return []
            try:names=await self.local(interaction,ss.listing)
            except (ValueError,TimeoutError):return []
            return [app.Choice(name=name,value=key) for key,name in names.items()
                    if current.casefold() in name.casefold()][:25]

        def safe_name(name):
            return discord.utils.escape_mentions(discord.utils.escape_markdown(name))

        async def success(interaction,*,first=True,**message):
            if not self.allows(interaction):return
            if self.public and first:
                attachments=message.pop("files",[])
                if "file" in message:attachments.append(message.pop("file"))
                await interaction.edit_original_response(**message,attachments=attachments,
                    allowed_mentions=discord.AllowedMentions.none())
            else:
                await interaction.followup.send(**message,ephemeral=not self.public,
                    allowed_mentions=discord.AllowedMentions.none())

        def card(title,description,kind="info"):
            colours={"info":0x3979ce,"success":0x26945e,"pending":0xd59b24,"error":0xd44343}
            embed=discord.Embed(title=title,description=description,colour=colours[kind],
                                timestamp=discord.utils.utcnow())
            embed.set_footer(text="Prism Isolator")
            return embed

        async def deny(interaction):
            await interaction.response.send_message(
                embed=card("Access denied","These controls are restricted to the configured requester.","error"),
                ephemeral=True)

        async def reply(interaction,text,kind="pending"):
            title="Request could not be completed" if kind=="error" else "Session controls"
            await success(interaction,embed=card(title,text,kind))

        def config_view(row,requester,source_guild,session_name):
            key=row.key
            prefs=ss.options(key)
            selected=read(prefs)
            view=discord.ui.View(timeout=90)
            def embed(error=None):
                value="Off" if selected is None else "Open only" if selected==0 else f"Open and send F{selected}"
                description=f"Next session start: **{value}**"
                if error:description+="\n\n"+error
                return card("Startup configuration · "+safe_name(session_name),description,"error" if error else "info")
            async def change(interaction,value):
                nonlocal selected
                if not self.allows(interaction) or interaction.user.id!=requester or interaction.guild_id!=source_guild:
                    await deny(interaction)
                    return
                def save():
                    if self.session(key) is not row or read(prefs)!=selected:
                        raise ValueError("Configuration changed. Open /config again.")
                    ss.atomic(prefs/CONFIG,"" if value is None else "open" if value==0 else f"F{value}")
                    return value
                await interaction.response.defer()
                try:
                    if time.monotonic()-self.last.get((key,"config-edit"),-10)<1:
                        raise ValueError("Wait a moment before changing configuration.")
                    self.last[(key,"config-edit")]=time.monotonic()
                    selected=await self.local(interaction,save)
                    if self.allows(interaction):await interaction.edit_original_response(embed=embed(),view=view)
                except (ValueError,TimeoutError):
                    if self.allows(interaction):
                        await interaction.edit_original_response(embed=embed("Could not save. Open /config again."),view=view)
            for title,value in (("Disable",None),("Open only",0)):
                item=discord.ui.Button(label=title)
                async def click(interaction,value=value):await change(interaction,value)
                item.callback=click
                view.add_item(item)
            keys=discord.ui.Select(placeholder="Open and send start key",
                options=[discord.SelectOption(label=f"F{n}",value=str(n)) for n in range(1,13)])
            async def select(interaction):await change(interaction,int(keys.values[0]))
            keys.callback=select
            view.add_item(keys)
            return embed(),view

        async def status(interaction:discord.Interaction):
            if not self.allows(interaction):
                await deny(interaction)
                return
            await interaction.response.defer(ephemeral=not self.public,thinking=True)
            now=time.monotonic()
            if "status" in self.inflight or now-self.last.get("status",-100)<10:
                await reply(interaction,"The status report is rate limited. Try again in a moment.")
                return
            self.inflight.add("status")
            self.last["status"]=now
            first=True
            try:
                pending=await self.local(interaction,self.request_status_metrics)
                if pending is not None:
                    await asyncio.to_thread(pending.wait,4)
                rows=await self.local(interaction,self.status_rows)
                if not rows:
                    await reply(interaction,"No sessions are configured.")
                    return
                for start in range(0,len(rows),4):
                    if not self.allows(interaction):return
                    batch=rows[start:start+4]
                    previews=await asyncio.gather(*(
                        asyncio.to_thread(self.status_preview,key,identity)
                        for key,_,_,_,identity in batch))
                    if not self.allows(interaction):return
                    latest={item[0]:item for item in await self.local(interaction,self.status_rows)}
                    embeds,files=[],[]
                    for i,((key,_,_,_,identity),png) in enumerate(zip(batch,previews)):
                        if key not in latest:continue
                        _,name,state,details,current=latest[key]
                        description=format_status(state,details)
                        embed=card(safe_name(name),description,"success" if state=="Active" else "pending" if state=="Starting" else "info")
                        if png and current==identity and state=="Active":
                            filename=f"session-{i+1}.png"
                            files.append(discord.File(png,filename=filename))
                            embed.set_thumbnail(url="attachment://"+filename)
                        embeds.append(embed)
                    if embeds and self.allows(interaction):
                        await success(interaction,first=first,embeds=embeds,files=files)
                        first=False
                if first:await reply(interaction,"No sessions are available.")
            except (ValueError,OSError,TimeoutError,discord.HTTPException):
                await success(interaction,first=first,embed=card("Status unavailable","Session status could not be refreshed.","error"))
            finally:
                self.inflight.discard("status")

        tree.add_command(app.guild_only()(app.Command(name="status",
            description="List Prism sessions and current resource estimates.",callback=status)))

        def register(name,description):
            async def command(interaction:discord.Interaction,session:str):
                if not self.allows(interaction):
                    await deny(interaction)
                    return
                await interaction.response.defer(ephemeral=not self.public,thinking=True)
                def lookup():
                    key=self.resolve(session)
                    return key,ss.listing()[key]
                try:key,display_name=await self.local(interaction,lookup)
                except (ValueError,TimeoutError):
                    await reply(interaction,"Choose an available session from autocomplete.")
                    return
                if key in self.inflight or time.monotonic()-self.last.get((key,name),-100)<(10 if name=="screenshot" else 2):
                    await reply(interaction,"A request is already pending or rate limited.")
                    return
                self.inflight.add(key)
                self.last[(key,name)]=time.monotonic()
                try:
                    if name=="config":
                        row=await self.local(interaction,lambda:self.session(key))
                        embed,view=config_view(row,interaction.user.id,interaction.guild_id,display_name)
                        if self.allows(interaction):
                            await success(interaction,embed=embed,view=view)
                    elif name=="screenshot":
                        identity=await self.local(interaction,lambda:self.screenshot_request(key))
                        png=await asyncio.to_thread(self.screenshot,key,identity)
                        if self.allows(interaction):
                            image=card("Screenshot · "+safe_name(display_name),"Fresh capture from the private session.","success")
                            image.set_image(url="attachment://prism-session.png")
                            await success(interaction,embed=image,file=discord.File(png,filename="prism-session.png"))
                    else:
                        text=await self.local(interaction,lambda:self.session(key).remote_action(name))
                        await success(interaction,embed=card(f"{text.rstrip('.')} · {safe_name(display_name)}",
                            "The request was accepted. Use /status to check the session’s current state.","pending"))
                except ValueError as exc:await reply(interaction,"Prism could not complete the request." if self.public else str(exc),"error")
                except Exception:await reply(interaction,"Prism could not complete the request.","error")
                finally:self.inflight.discard(key)
            spec=app.Command(name=name,description=description,callback=command)
            spec.autocomplete("session")(autocomplete)
            tree.add_command(app.guild_only()(spec))
        for name,description in (
            ("start","Start a configured Prism session"),("stop","Stop a Prism session"),
            ("restart","Restart a running Prism session"),("config","Configure session startup"),
            ("screenshot","Get a private preview of the requested session"),
        ):register(name,description)
        return bot
