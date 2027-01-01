"""Optional owner-only Discord controls for the running GTK manager."""
import asyncio
import io
import json
import subprocess as sp
import logging
import re
import threading
import time

import sessions as ss
from startup import CONFIG, read


def snowflake(value):
    if not re.fullmatch(r"[1-9][0-9]{14,19}",value) or int(value)>=2**64:
        raise ValueError("Enter a valid Discord user or server ID.")
    return int(value)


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
                      input=json.dumps(settings) if action=="store" else "",
                      stdout=sp.PIPE,stderr=sp.DEVNULL,timeout=12,check=True)
    except (OSError,sp.SubprocessError):
        raise ValueError("Desktop keyring unavailable. Use a memory-only connection or unlock the keyring.") from None
    if action=="store":
        ss.atomic(marker,"remember")
    elif action=="lookup":
        try:
            owner,guild,captures,token=json.loads(answer.stdout)
            if type(captures) is not bool or not isinstance(token,str) or not 1<=len(token)<=200:
                raise ValueError()
            if any(ch.isspace() for ch in token):raise ValueError()
            return snowflake(str(owner)),snowflake(str(guild)),captures,token
        except (TypeError,ValueError):
            raise ValueError("Saved bot setup is invalid. Enter the settings again.") from None


class Control:
    def __init__(self,manager,idle,owner,guild,screenshots):
        self.manager=manager
        self.idle=idle
        self.owner=owner
        self.guild=guild
        self.screenshots=screenshots
        self.stopped=threading.Event()
        self.status="Connecting…"
        self.loop=None
        self.task=None
        self.thread=None
        self.last={}
        self.inflight=set()

    def allows(self,interaction):
        return (not self.stopped.is_set() and self.owner and self.guild and
                interaction.user.id==self.owner and interaction.guild_id==self.guild)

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
        import discord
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
        except Exception:self.status="Disconnected. Check the bot token, server ID and invite."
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

    def client(self,discord):
        control=self
        guild=discord.Object(id=self.guild)
        app=discord.app_commands
        class Bot(discord.Client):
            async def setup_hook(self):
                await tree.sync(guild=guild)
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

        async def reply(interaction,text):
            if self.allows(interaction):await interaction.followup.send(text,ephemeral=True)

        def config_view(row):
            key=row.key
            prefs=ss.options(key)
            selected=read(prefs)
            view=discord.ui.View(timeout=90)
            def embed():
                value="Off" if selected is None else "Open only" if selected==0 else f"Open and send F{selected}"
                return discord.Embed(title="Startup configuration",
                                     description=f"Next session start: **{value}**")
            async def change(interaction,value):
                nonlocal selected
                if not self.allows(interaction):
                    await interaction.response.send_message("Not authorized.",ephemeral=True)
                    return
                def save():
                    if self.session(key) is not row or read(prefs)!=selected:
                        raise ValueError("Configuration changed. Open /config again.")
                    ss.atomic(prefs/CONFIG,"" if value is None else "open" if value==0 else f"F{value}")
                    return value
                await interaction.response.defer(ephemeral=True)
                try:
                    if time.monotonic()-self.last.get((key,"config-edit"),-10)<1:
                        raise ValueError("Wait a moment before changing configuration.")
                    self.last[(key,"config-edit")]=time.monotonic()
                    selected=await self.local(interaction,save)
                    if self.allows(interaction):await interaction.edit_original_response(embed=embed(),view=view)
                except (ValueError,TimeoutError):await reply(interaction,"Configuration is unavailable or changed. Open /config again.")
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

        def register(name,description):
            async def command(interaction:discord.Interaction,session:str):
                if not self.allows(interaction):
                    await interaction.response.send_message("Not authorized.",ephemeral=True)
                    return
                await interaction.response.defer(ephemeral=True,thinking=True)
                try:key=await self.local(interaction,lambda:self.resolve(session))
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
                        embed,view=config_view(row)
                        if self.allows(interaction):
                            await interaction.followup.send(embed=embed,view=view,ephemeral=True)
                    elif name=="screenshot":
                        identity=await self.local(interaction,lambda:self.screenshot_request(key))
                        png=await asyncio.to_thread(self.screenshot,key,identity)
                        if self.allows(interaction):
                            await interaction.followup.send("Fresh private session screenshot.",
                                file=discord.File(png,filename="prism-session.png"),ephemeral=True)
                    else:
                        text=await self.local(interaction,lambda:self.session(key).remote_action(name))
                        await reply(interaction,text)
                except ValueError as exc:await reply(interaction,str(exc))
                except Exception:await reply(interaction,"Prism could not complete the request.")
                finally:self.inflight.discard(key)
            spec=app.Command(name=name,description=description,callback=command)
            spec.autocomplete("session")(autocomplete)
            tree.add_command(spec,guild=guild)
        for name,description in (
            ("start","Start a configured Prism session"),("stop","Stop a Prism session"),
            ("restart","Restart a running Prism session"),("config","Configure session startup"),
            ("screenshot","Get a private preview of the requested session"),
        ):register(name,description)
        return bot
