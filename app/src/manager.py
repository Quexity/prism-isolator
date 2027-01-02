"""GTK manager. No desktop capture or keyboard injection. Diagnostics copy only on request."""
import os, fcntl, threading, time
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, GLib, GdkPixbuf, Gdk
import sessions as ss
import resolution
from session_metrics import INTERVAL, Sampler

def label(text,dim=False):
    w=Gtk.Label(label=text,xalign=0,ellipsize=3)
    if dim: w.get_style_context().add_class("dim-label")
    return w

def button(title,fn,style=None):
    b=Gtk.Button(label=title)
    b.connect("clicked",lambda *_:fn())
    if style: b.get_style_context().add_class(style)
    return b

class Row:
    def __init__(self,manager,key,name):
        self.manager,self.key,self.name=manager,key,name
        self.next_frame=0
        self.pending=False
        self.memory_generation=None
        self.ready=False
        self.path=ss.logs(key)
        self.box=Gtk.Box(spacing=16,margin=8)
        self.box.get_style_context().add_class("session-card")
        self.image=Gtk.Image()
        self.image.set_size_request(*ss.SIZE)
        self.image.set_from_icon_name("video-display-symbolic",Gtk.IconSize.DIALOG)
        thumb=Gtk.Button()
        thumb.add(self.image)
        thumb.set_tooltip_text("Open live viewer")
        thumb.connect("clicked",lambda *_:self.action("show"))
        self.thumb=thumb
        self.box.pack_start(thumb,False,False,0)
        body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,valign=Gtk.Align.CENTER)
        self.box.pack_start(body,True,True,0)
        header=Gtk.Box(spacing=8)
        self.title=label("")
        self.set_name(name)
        header.pack_start(self.title,True,True,0)
        header.pack_end(button("Edit session…",self.edit),False,False,0)
        self.copy=button("Copy diagnostics",self.diagnostics)
        self.copy.set_tooltip_text("Copy recent filtered errors for this session. Review for private details before sharing.")
        header.pack_end(self.copy,False,False,0)
        body.add(header)
        status_line=Gtk.Box(spacing=8)
        self.badge=Gtk.Label()
        self.badge.get_style_context().add_class("status-badge")
        status_line.pack_start(self.badge,False,False,0)
        self.status=label("",True)
        status_line.pack_start(self.status,True,True,0)
        body.add(status_line)
        self.memory=label("",True)
        self.memory.set_no_show_all(True)
        body.add(self.memory)
        self.session_data=Gtk.Expander(label="Session data")
        details=Gtk.Grid(column_spacing=16,row_spacing=3,margin_top=4,margin_start=12)
        self.values={}
        for index,(metric,title,tip) in enumerate((
            ("cpu","CPU usage","Share of all logical CPUs. Process-only accounting can miss short-lived processes."),
            ("gpu","GPU usage","Attributed activity summed across engines or NVIDIA SM readings. This is not whole-device utilization."),
            ("vram","VRAM","Reported dedicated GPU memory for session processes. Shared system memory is excluded."),
            ("ram","RAM","Working set excludes inactive file cache. PSS divides shared resident pages among processes."),
            ("swap","Swap","Current cgroup swap or proportional swap of the private process tree."),
        )):
            heading=label(title)
            value=label("N/A",True)
            heading.set_tooltip_text(tip)
            value.set_tooltip_text(tip)
            details.attach(heading,0,index,1,1)
            details.attach(value,1,index,1,1)
            self.values[metric]=value
        self.session_data.add(details)
        body.add(self.session_data)
        self.session_data.connect("notify::expanded",lambda *_:manager.refresh_metrics())
        actions=Gtk.Box(spacing=8)
        body.add(actions)
        #%special
        actions.add(button("Startup configuration…",self.startup_settings))
        from quick_login import show as quick_login_notice
        self.login_help=button("Quick Log In help…",lambda:quick_login_notice(manager.win,self.path))
        self.login_help.set_no_show_all(True)
        actions.add(self.login_help)
        #%end
        self.power=button("Start",lambda:self.action("stop" if ss.busy(key) else "start"))
        self.open=button("Open viewer",lambda:self.action("show"))
        self.hide=button("Close viewer",lambda:self.action("hide"))
        for b in (self.power,self.open,self.hide): actions.add(b)
        display=Gtk.Box(spacing=8)
        self.display_controls=display
        self.backend=Gtk.ComboBoxText()
        self.backend.append("wayland","Wayland")
        self.backend.append("x11","X11 · Xvfb")
        self.backend.set_tooltip_text("Private session only. X11 uses software rendering.")
        self.restart=button("Restart…",self.switch)
        display.add(self.backend)
        display.add(label("Resolution",True))
        self.resolution=Gtk.ComboBoxText()
        for size in resolution.PRESETS:
            #%special
            suffix=" · Revolution" if size=="1366x768" else ""
            #%generic suffix=""
            #%end
            self.resolution.append(size,resolution.title(size)+suffix)
        #%special
        self.resolution.set_tooltip_text("Private display size. 1366 × 768 is the minimum recommended for Revolution AI Gather.")
        #%generic self.resolution.set_tooltip_text("Actual size of this private display")
        #%end
        display.add(self.resolution)
        display.add(self.restart)
        self.hint=label("",True)
        display.pack_start(self.hint,True,True,0)
        if ss.MULTI_SESSION:
            self.theme=Gtk.ComboBoxText()
            self.theme.append("","Default GTK theme")
            for name in resolution.themes():self.theme.append(name,name)
            self.theme.set_active_id(resolution.theme(ss.options(key)))
            self.theme.connect("changed",self.save_theme)
            display.add(self.theme)
        #%special
        if ss.MULTI_SESSION:
            from tasks import cordial_fps
            self.fps=Gtk.SpinButton.new_with_range(9,240,1)
            self.fps.set_value(cordial_fps(ss.options(key)) or 9)
            self.fps.connect("output",self.fps_text)
            self.fps.connect("value-changed",self.save_fps)
            self.fps.set_tooltip_text("Cordial FPS at next start. The lowest value is Automatic.")
            display.add(label("Cordial FPS",True))
            display.add(self.fps)
        #%end
        display.show_all()
        display.set_no_show_all(True)
        body.add(display)
        self.backend.connect("changed",self.choice)
        self.resolution.connect("changed",self.choice)
        self.last=None
    #%special
    def fps_text(self,widget):
        value=widget.get_value_as_int()
        widget.set_text("Automatic" if value==9 else str(value))
        return True
    def save_fps(self,widget):
        try:
            with ss.transaction():
                if ss.busy(self.key) or ss.normal_mode():return
                value=widget.get_value_as_int()
                ss.atomic(ss.options(self.key)/"cordial-fps",str(value) if 10<=value<=240 else "")
        except Exception as e:self.manager.error(e)
    #%end
    def save_theme(self,widget):
        value=widget.get_active_id()
        try:
            with ss.transaction():
                if ss.busy(self.key) or ss.normal_mode():return
                if value=="" or value in resolution.themes():
                    ss.atomic(ss.options(self.key)/"gtk-theme",value)
        except Exception as e:self.manager.error(e)
    #%special
    def startup_settings(self):
        from startup import ABORT,CONFIG,read
        prefs=ss.options(self.key)
        selected=read(prefs)
        dialog=Gtk.Dialog(title="Startup configuration",transient_for=self.manager.win,modal=True)
        dialog.add_button("Cancel",Gtk.ResponseType.CANCEL)
        dialog.add_button("Cancel this startup",10)
        dialog.set_response_sensitive(10,ss.busy(self.key))
        dialog.add_button("Save",Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        body=dialog.get_content_area()
        body.set_border_width(18)
        body.set_spacing(10)
        launch=Gtk.CheckButton(label="Open Revolution")
        start=Gtk.CheckButton(label="Start Revolution with a key")
        launch.set_active(selected is not None)
        start.set_active(bool(selected))
        keys=Gtk.ComboBoxText()
        for n in range(1,13):keys.append(str(n),f"F{n}")
        keys.set_active_id(str(selected or 1))
        def update(btn):
            if btn is start and start.get_active():launch.set_active(True)
            if btn is launch and not launch.get_active():start.set_active(False)
            keys.set_sensitive(start.get_active())
        for item in (launch,start):item.connect("toggled",update)
        update(launch)
        for item in (launch,start,keys):body.add(item)
        body.add(Gtk.Label(label="Applies on the next session start. Prism sends at most one key "
                                 "to a newly opened, verified Revolution window. Use the key you bound to Start.",
                           wrap=True,max_width_chars=55,xalign=0))
        dialog.show_all()
        try:
            result=dialog.run()
            if result==10:ss.atomic(prefs/ABORT,"1")
            elif result==Gtk.ResponseType.OK:
                value="F"+keys.get_active_id() if start.get_active() else "open" if launch.get_active() else ""
                ss.atomic(prefs/CONFIG,value)
        except OSError as exc:self.manager.error(exc)
        finally:dialog.destroy()
    #%end

    def set_name(self,name):
        self.name=name
        self.title.set_markup("<b>"+GLib.markup_escape_text(name)+"</b>")
        self.title.set_tooltip_text(name)

    def edit(self):
        dialog=Gtk.Dialog(title="Edit session",transient_for=self.manager.win,modal=True)
        dialog.add_button("Cancel",Gtk.ResponseType.CANCEL)
        stopped=not ss.busy(self.key)
        reset=dialog.add_button("Reset session data…",1)
        reset.get_style_context().add_class("destructive-action")
        reset.set_sensitive(stopped)
        if self.key!=ss.DEFAULT:
            dialog.add_button("Remove from manager…",2).set_sensitive(stopped)
        dialog.add_button("Save name",Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        field=Gtk.Entry(text=self.name,max_length=48,activates_default=True)
        field.get_accessible().set_name("Session name")
        body=dialog.get_content_area()
        body.set_border_width(18)
        body.add(field)
        if not stopped:
            body.add(Gtk.Label(label="Stop this session to reset or remove it.",xalign=0))
        dialog.show_all()
        field.grab_focus()
        try:
            while True:
                response=dialog.run()
                if response!=Gtk.ResponseType.OK:
                    break
                try:ss.rename(self.key,field.get_text())
                except (OSError,ValueError) as exc:self.manager.error(exc)
                else:
                    self.manager.refresh()
                    break
        finally:dialog.destroy()
        if response==1:self.reset_data()
        elif response==2:self.action("remove")

    def reset_data(self):
        if not self.manager.confirm("Permanently reset “"+self.name+"”?",
            "This permanently deletes this session’s private app files, sign-ins, settings, "
            "downloads, caches and logs. The session name, manager settings and shared apps stay in place. "
            "Other sessions keep their data.","Reset session data"):
            return
        manager=self.manager
        manager.resetting_session=True
        manager.win.set_sensitive(False)
        manager.summary.set_text("Resetting session data…")

        def done(error):
            manager.resetting_session=False
            manager.win.set_sensitive(True)
            manager.refresh()
            if error is not None:
                manager.error(error)
            return False

        def work():
            error=None
            try:ss.reset_data(self.key)
            except (OSError,ValueError,RuntimeError) as exc:error=exc
            GLib.idle_add(done,error)

        threading.Thread(target=work,daemon=True).start()

    def diagnostics(self):
        from diagnostics import report
        self.copy.set_sensitive(False)
        self.copy.set_label("Collecting…")
        def done(text):
            if self.manager.rows.get(self.key) is not self:return False
            # Do not replace the clipboard if the user switched away while collecting.
            if self.manager.win.is_active():
                Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text,-1)
                self.copy.set_label("Copied · review before sharing")
            else:self.copy.set_label("Try again in manager")
            def reset():
                self.copy.set_label("Copy diagnostics")
                self.copy.set_sensitive(True)
                return False
            GLib.timeout_add(2400,reset)
            return False
        def collect():
            from memory_trial import summary
            GLib.idle_add(done,report(self.path,*current,running)+(summary(self.path) if running else ""))
        current=self.current
        running=ss.busy(self.key)
        threading.Thread(target=collect,daemon=True).start()
    def choice(self,*_):
        busy=ss.busy(self.key)
        pending=(self.backend.get_active_id(),self.resolution.get_active_id())!=self.current
        self.hint.set_text("Restart to apply" if busy and pending else "Unsaved" if pending else "")
        self.restart.set_label("Restart…" if busy else "Apply")
        self.restart.set_sensitive((busy and self.ready or not busy and pending) and not self.changing)
    def restart_session(self,setting):
        with ss.transaction():
            if not ss.busy(self.key) or not (self.path/"ready").exists():
                raise ValueError("The session is not ready.")
            if any((self.path/name).exists() for name in ("restart-request","stop-request","demo")):
                raise ValueError("The session already has an operation pending.")
            ss.atomic(self.path/"restart-request",setting)

    #%special
    def remote_action(self,cmd):
        if self.manager.resetting_session:
            raise ValueError("Wait for the session reset to finish.")
        if self.manager.install_overlay.get_visible():
            raise ValueError("Wait for the official app installation to finish.")
        busy=ss.busy(self.key)
        if cmd=="start":
            if busy:raise ValueError("The session is already running or starting.")
            ss.start(self.key)
        elif cmd=="stop":
            with ss.transaction():
                if not ss.busy(self.key) or (self.path/"stop-request").exists():
                    raise ValueError("The session is stopped or stopping.")
                ss.request(self.key,"stop")
        elif cmd=="restart":
            if ss.normal_mode():
                setting=resolution.encode(*resolution.NORMAL)
            else:
                setting=resolution.encode(*resolution.load(ss.root(self.key)/"session-display"))
            self.restart_session(setting)
        else:raise ValueError("Unknown session action.")
        self.manager.refresh()
        return {"start":"Start requested.","stop":"Stop requested.","restart":"Restart requested."}[cmd]
    #%end

    def switch(self):
        if ss.MULTI_SESSION and ss.normal_mode():return
        value=self.backend.get_active_id()
        size=self.resolution.get_active_id()
        try:
            setting=resolution.encode(value,size)
            if value=="x11":
                import xvfb
                xvfb.require()
            display=ss.root(self.key)/"session-display"
            if not ss.busy(self.key):
                with ss.transaction():
                    if ss.busy(self.key): return
                    ss.atomic(display,setting)
            else:
                label="Wayland" if value=="wayland" else "X11 (software rendering)"
                if not self.manager.confirm("Restart “"+self.name+"” with "+label+" at "+resolution.title(size)+"?",
                    "All apps in this session will close. Save your work first. Only apps marked for startup will reopen. Other sessions and the desktop login stay unchanged.","Restart session"):
                    self.backend.set_active_id(self.current[0])
                    self.resolution.set_active_id(self.current[1])
                    return
                self.restart_session(setting)
            self.manager.refresh()
        except Exception as e:self.manager.error(e)
    def action(self,cmd):
        try:
            if cmd=="remove":
                if self.manager.confirm("Remove “"+self.name+"” from the manager?",
                    "The profile and logs stay on disk. Shared applications stay installed.\n"+str(ss.root(self.key)),"Remove session"):
                    ss.archive(self.key)
            elif cmd=="start":
                ss.start(self.key)
            elif cmd=="stop":
                if self.manager.confirm("Stop “"+self.name+"”?",
                     "All apps in this session will close. Save any changes first. Other sessions keep running.","Stop session"):
                    ss.request(self.key,"stop")
            else: ss.request(self.key,cmd)
            self.manager.refresh()
        except Exception as e: self.manager.error(e)
    def capture(self):
        try: buf=ss.thumbnail(self.key)
        except OSError: buf=None
        GLib.idle_add(self.image_ready,buf)
    def image_ready(self,buf):
        self.pending=False
        if buf and self.ready and self.manager.rows.get(self.key) is self:
            pix=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(buf),GdkPixbuf.Colorspace.RGB,False,8,*ss.SIZE,ss.SIZE[0]*3)
            self.image.set_from_pixbuf(pix)
        return False
    def render_metrics(self,sample):
        def amount(value):
            return f"{value/1024**2:,.1f} MiB"

        if not self.session_data.get_expanded():
            return
        for metric,widget in self.values.items():
            reading=getattr(sample,metric) if sample else None
            if reading is None or reading.value is None:
                text="N/A"
            else:
                text=(f"{reading.value:,.1f}%" if metric in ("cpu","gpu") else amount(reading.value))
                if reading.basis:
                    text+=f" · {reading.basis}"
                if reading.partial:
                    text+=" · partial"
            if widget.get_text()!=text:
                widget.set_text(text)

    def memory_token(self):
        try:
            info=(self.path/"memory-worker").stat()
            return info.st_ino,info.st_mtime_ns
        except OSError:return None

    def update(self):
        running=ss.busy(self.key)
        try: memory=(self.path/"memory-status").read_text() if running else ""
        except OSError: memory=""
        self.memory.set_text(memory)
        self.memory.set_visible(bool(memory))
        visible=running and (self.path/"visible").exists()
        self.ready=running and (self.path/"ready").exists()
        self.memory_generation=self.memory_token() if self.ready else None
        stopped=running and (self.path/"stop-request").exists()
        failed=not running and (self.path/"failed").exists()
        display=ss.root(self.key)/"session-display"
        normal=ss.MULTI_SESSION and ss.normal_mode()
        selected=resolution.NORMAL if normal else resolution.load(display)
        self.display_controls.set_visible(not normal)
        if ss.MULTI_SESSION:self.theme.set_sensitive(not running)
        #%special
        if ss.MULTI_SESSION:self.fps.set_sensitive(not running)
        from quick_login import is_pending
        self.login_help.set_visible(is_pending(self.path))
        #%end
        backend="Normal · Wayland (see diagnostics)" if normal else ("X11 · software" if selected[0]=="x11" else "Wayland")
        self.changing=running and ((self.path/"restart-request").exists() or (self.path/"demo").exists() or stopped)
        state=(running,visible,self.ready,stopped,failed,selected,self.changing)
        if self.last!=state:
            self.last=state
            if getattr(self,"current",None)!=selected:
                self.current=selected
                self.backend.set_active_id(selected[0])
                self.resolution.set_active_id(selected[1])
            self.resolution.set_sensitive(not self.changing)
            self.backend.set_sensitive(not self.changing)
            self.choice()
            msg=("Restarting…" if running and (self.path/"restart-request").exists() else "Stopping…" if stopped else "Running" if self.ready else "Starting…" if running else
                 "Start failed · check logs" if failed else "Stopped")
            self.badge.set_text(msg)
            badge_style=self.badge.get_style_context()
            for name in ("running","pending","failed"):badge_style.remove_class(name)
            if failed:badge_style.add_class("failed")
            elif running:badge_style.add_class("running" if self.ready and not self.changing else "pending")
            self.status.set_text(backend+"   ·   "+resolution.title(selected[1])+("   ·   Viewer open" if visible else "   ·   In background" if self.ready else ""))
            self.status.set_tooltip_text(str(self.path))
            self.power.set_label("Stop…" if running else "Start")
            self.power.set_sensitive(not stopped and not (running and (self.path/"restart-request").exists()))
            self.open.set_label("Show viewer" if visible else "Open viewer")
            self.open.set_sensitive(running and not stopped)
            self.thumb.set_sensitive(running and not stopped)
            self.hide.set_sensitive(visible and not stopped)
            for b,on in [(self.power,not running),(self.open,running)]:
                css=b.get_style_context()
                (css.add_class if on else css.remove_class)("suggested-action")
            if not self.ready:
                self.image.set_from_icon_name("video-display-symbolic",Gtk.IconSize.DIALOG)
                self.next_frame=0
        if self.ready and not stopped and not self.pending and time.monotonic()>=self.next_frame:
            self.next_frame=time.monotonic()+20
            self.pending=True
            threading.Thread(target=self.capture,daemon=True).start()
        return int(running)

class Manager:
    def __init__(self):
        self.rows={}
        self.names={}
        self.prism_installing=False
        self.resetting_session=False
        self.metrics=Sampler()
        self.metric_pending=None
        self.next_metrics=0.
        #%special
        self.discord_control=None
        self.discord_saved=None
        self.discord_generation=0
        self.discord_keyring_lock=threading.Lock()
        self.discord_note="Disconnected"
        self.discord_busy=False
        self.closing=False
        self.bot_active=False
        self.bot_editor=None
        #%end
        win=self.win=Gtk.Window(title="Prism Isolator")
        from appearance import Appearance
        self.appearance=Appearance(win,ss.STATE)
        win.set_default_size(900,605 if ss.MULTI_SESSION else 405)
        win.connect("destroy",lambda *_:Gtk.main_quit())
        head=Gtk.Box(spacing=10)
        try:
            logo=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ss.BASE/"icon.png"),32,32,True)
            head.pack_start(Gtk.Image.new_from_pixbuf(logo),False,False,0)
        except GLib.Error:pass
        heading=label("")
        heading.set_markup("<big><b>Prism Isolator</b></big>")
        head.pack_start(heading,True,True,0)
        if ss.MULTI_SESSION:head.pack_end(button("New session",self.create,"suggested-action"),False,False,0)
        self.restore_button=button("Restore…",self.restore)
        if ss.MULTI_SESSION:head.pack_end(self.restore_button,False,False,0)
        tabs=self.tabs=Gtk.Notebook()
        content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,margin=18)
        tabs.append_page(content,Gtk.Label(label="Sessions"))
        #%special
        self.bot_page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add_tab(self.bot_page,"Bot")
        #%end
        settings=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,margin=18)
        self.add_tab(settings,"Settings")
        settings.add(self.appearance_panel())
        self.timezone_panel(settings)
        self.prism_update_panel(settings)
        if ss.MULTI_SESSION:
            sessions_settings=self.settings_group(settings,"Sessions")
            mode=Gtk.Box(spacing=10)
            title=Gtk.Label(label="Dev mode",xalign=0)
            self.mode_item=Gtk.Switch(active=not ss.normal_mode())
            self.mode_item.get_accessible().set_name("Dev mode")
            self.mode_handler=self.mode_item.connect("state-set",self.switch_mode)
            mode.pack_start(title,True,True,0)
            mode.pack_end(self.mode_item,False,False,0)
            sessions_settings.add(mode)
            warning=Gtk.Label(label="Do not use Dev mode unless instructed to or you know what you are doing.",
                              wrap=True,xalign=0)
            sessions_settings.add(warning)
            memory=button("Session memory trial…",self.memory_settings)
            memory.set_halign(Gtk.Align.START)
            sessions_settings.add(memory)
        #%special
        updates=self.settings_group(settings,"Official app updates")
        self.official_status=Gtk.Label(label="Checking official Revolution release…",xalign=0,wrap=True)
        updates.add(self.official_status)
        self.official_button=button("Official Revolution update policy…",self.switch_official_updates)
        self.official_button.set_halign(Gtk.Align.START)
        updates.add(self.official_button)
        #%end
        from collection import library
        panel,self.refresh_library,self.library_busy=library(win)
        self.library_page=self.add_tab(panel,"App library")
        tabs.connect("switch-page",self.switch_tab)
        win.connect("delete-event",self.close_window)
        #%special
        overlay=Gtk.Overlay()
        overlay.add(tabs)
        win.add(overlay)
        self.content=tabs
        self.install_overlay=Gtk.EventBox()
        self.install_overlay.set_no_show_all(True)
        provider=Gtk.CssProvider()
        provider.load_from_data(b"eventbox { background-color: #55585e; color: white; }")
        self.install_overlay.get_style_context().add_provider(provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,
                      halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
        panel.add(Gtk.Label(label="Installing Revo"))
        self.install_phase=Gtk.Label()
        panel.add(self.install_phase)
        self.install_spinner=Gtk.Spinner()
        panel.add(self.install_spinner)
        self.install_overlay.add(panel)
        panel.show_all()
        overlay.add_overlay(self.install_overlay)
        #%generic win.add(tabs)
        #%end
        content.pack_start(head,False,False,0)
        self.summary=label("")
        content.pack_start(self.summary,False,False,0)
        scroller=Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        content.pack_start(scroller,True,True,0)
        self.list=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.list.get_style_context().add_class("view")
        scroller.add(self.list)
        hint=label("Closing a viewer or this manager leaves apps running. Use Stop to end a session.",True)
        hint.set_ellipsize(0)
        hint.set_line_wrap(True)
        content.pack_start(hint,False,False,0)
        self.refresh()
        win.show_all()
        #%special
        self.check_official_updates()
        self.discord_setup("lookup")
        #%end
        GLib.timeout_add(650,self.refresh)
    def timezone_panel(self,settings):
        from session_timezone import CONFIG, choices, effective, preference, valid

        group=self.settings_group(settings,"Session timezone")
        status=Gtk.Label(xalign=0,wrap=True)
        group.add(status)
        def update():
            selected=preference(ss.STATE)
            zone,available=effective(selected)
            text=f"Auto · {zone}" if selected=="Auto" else zone
            if not available:
                text+=" (fallback · timezone unavailable)"
            status.set_text(text+" · Applies when a session next starts.")

        def change():
            dialog=Gtk.Dialog(title="Session timezone",transient_for=self.win,modal=True)
            dialog.add_button("Cancel",Gtk.ResponseType.CANCEL)
            dialog.add_button("Save",Gtk.ResponseType.OK)
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            box=dialog.get_content_area()
            box.set_border_width(16)
            box.set_spacing(8)
            box.add(Gtk.Label(label="Choose Auto to use your system timezone, or enter an IANA name.",
                              xalign=0,wrap=True))
            picker=Gtk.ComboBoxText.new_with_entry()
            entry=picker.get_child()
            entry.set_max_length(100)
            entry.get_accessible().set_name("IANA timezone")
            for value in ("Auto",*choices()):
                picker.append_text(value)
            entry.set_text(preference(ss.STATE))
            box.add(picker)
            notice=Gtk.Label(xalign=0,wrap=True)
            box.add(notice)
            dialog.show_all()
            try:
                while dialog.run()==Gtk.ResponseType.OK:
                    selected=entry.get_text().strip()
                    if selected!="Auto" and not valid(selected):
                        notice.set_text("This IANA timezone is unavailable in the system timezone database.")
                        continue
                    try:
                        ss.atomic(ss.STATE/CONFIG,selected)
                    except OSError as exc:
                        notice.set_text(str(exc))
                        continue
                    update()
                    break
            finally:
                dialog.destroy()
        group.add(button("Choose timezone…",change))
        update()

    def prism_update_panel(self,settings):
        from diagnostics import VERSION
        from prism_update import check

        group=self.settings_group(settings,"Prism updates")
        text=Gtk.Label(label="Installed version "+VERSION,xalign=0,wrap=True)
        group.add(text)
        if (ss.BASE/"native-usr").is_dir():
            text.set_text("Installed version "+VERSION+" · Update through your Nix flake or profile. See the Nix guide.")
            return
        import upgrade
        if ss.BASE!=upgrade.base or not upgrade.present() or not hasattr(os,"pidfd_open"):
            text.set_text("Installed version "+VERSION+" · Use the installer from the project’s GitHub releases.")
            return
        channel=Gtk.ComboBoxText()
        channel.get_accessible().set_name("Release channel")
        channel.append("stable","Stable")
        channel.append("experimental","Experimental")
        channel.set_active_id("experimental" if VERSION.endswith("-experimental") else "stable")
        row=Gtk.Box(spacing=10)
        row.pack_start(channel,False,False,0)
        group.add(row)
        status=Gtk.Label(xalign=0,wrap=True)
        group.add(status)

        def finished(release,message):
            channel.set_sensitive(True)
            trigger.set_sensitive(True)
            status.set_text(message)
            if release is not None:
                if hasattr(install,"handler"):
                    install.disconnect(install.handler)
                install.handler=install.connect("clicked",lambda *_:self.install_prism_update(release,status,row))
                install.set_sensitive(True)
            return False

        def run_check():
            install.set_sensitive(False)
            channel.set_sensitive(False)
            trigger.set_sensitive(False)
            selected=channel.get_active_id()
            status.set_text("Checking official Prism releases…")
            def work():
                release=None
                try:
                    #%special
                    release=check(VERSION,selected,True)
                    #%generic release=check(VERSION,selected,False)
                    #%end
                    message=("Available: "+release.version if release else "No newer release in this channel.")
                except ValueError:
                    message="GitHub’s release metadata did not provide a verified installer for this edition and channel."
                except (OSError,TimeoutError):
                    message="GitHub could not be reached. Try again later."
                GLib.idle_add(finished,release,message)
            threading.Thread(target=work,daemon=True).start()

        trigger=button("Check for updates",run_check)
        install=Gtk.Button(label="Install update…",sensitive=False)
        channel.connect("changed",lambda *_:(install.set_sensitive(False),status.set_text("")))
        row.pack_start(trigger,False,False,0)
        row.pack_start(install,False,False,0)

    def install_prism_update(self,release,status,controls):
        from prism_update import download,handoff
        from shutil import rmtree

        if self.prism_installing or getattr(self,"official_check_running",False) or self.close_window():
            return
        try:
            if any(ss.busy(key) for key in ss.listing()):
                raise ValueError("Stop all sessions before updating Prism.")
        except (OSError,ValueError) as exc:
            status.set_text(str(exc))
            return
        if not self.confirm("Install Prism "+release.version+"?",
                            "Download the verified GitHub installer, close the manager and replace the program files. "
                            "Prism will reopen after a successful update. System packages and profiles stay in place.",
                            "Download and install"):
            return
        self.prism_installing=True
        controls.set_sensitive(False)
        status.set_text("Downloading and verifying the update…")

        def failed(text):
            self.prism_installing=False
            controls.set_sensitive(True)
            status.set_text(text)
            return False

        def ready(asset):
            self.prism_installing=False
            try:
                if (any(ss.busy(key) for key in ss.listing()) or self.close_window()
                        or getattr(self,"official_check_running",False)):
                    raise ValueError("Stop all sessions and finish any manager operations before updating.")
                handoff(asset,release)
            except (OSError,ValueError) as exc:
                rmtree(asset.parent)
                return failed(str(exc))
            self.win.destroy()
            return False

        def work():
            try:
                asset=download(release)
            except (OSError,ValueError):
                GLib.idle_add(failed,"The download failed or did not match the published SHA-256. Retry the check.")
            else:
                GLib.idle_add(ready,asset)
        threading.Thread(target=work,daemon=True).start()

    def settings_group(self,parent,title):
        group=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        group.get_style_context().add_class("settings-group")
        heading=label("")
        heading.set_markup("<b>"+GLib.markup_escape_text(title)+"</b>")
        group.add(heading)
        parent.add(group)
        return group

    def appearance_panel(self):
        from appearance import THEMES,ACCENTS,load,save
        outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        group=self.settings_group(outer,"Appearance")
        form=Gtk.Grid(column_spacing=14,row_spacing=10)
        group.add(form)
        theme=Gtk.ComboBoxText()
        accent=Gtk.ComboBoxText()
        current=load(ss.STATE)
        for index,(title,widget,choices,value) in enumerate((
            ("Theme",theme,THEMES,current[0]),
            ("Accent colour",accent,{key:pair[0] for key,pair in ACCENTS.items()},current[1]),
        )):
            for key,text in choices.items():widget.append(key,text)
            widget.set_active_id(value)
            widget.get_accessible().set_name(title)
            form.attach(label(title),0,index,1,1)
            form.attach(widget,1,index,1,1)
        hint=Gtk.Label(label="The manager updates immediately. Viewers use the new appearance when reopened.",
                       xalign=0,wrap=True)
        hint.get_style_context().add_class("dim-label")
        group.add(hint)
        def changed(_):
            values=(theme.get_active_id(),accent.get_active_id())
            try:save(ss.STATE,*values,ss.atomic)
            except (OSError,ValueError) as exc:
                previous=load(ss.STATE)
                with theme.handler_block(theme_handler),accent.handler_block(accent_handler):
                    theme.set_active_id(previous[0])
                    accent.set_active_id(previous[1])
                self.error(exc)
            else:self.appearance.apply(*values)
        theme_handler=theme.connect("changed",changed)
        accent_handler=accent.connect("changed",changed)
        return outer

    def add_tab(self,body,title):
        scroller=Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroller.add(body)
        self.tabs.append_page(scroller,Gtk.Label(label=title))
        return self.tabs.page_num(scroller)

    def switch_tab(self,notebook,page,index):
        #%special
        if index==1:
            if not self.bot_active:
                self.bot_active=True
                self.build_bot_tab()
        elif self.bot_active:
            if not self.apply_bot():
                def restore():
                    self.tabs.set_current_page(1)
                    return False
                GLib.idle_add(restore)
            else:
                self.bot_active=False
                self.clear_bot_tab()
        #%end
        if index==self.library_page:self.refresh_library()

    def close_window(self,*_):
        if self.resetting_session or self.prism_installing or self.library_busy():return True
        #%special
        if self.bot_active and not self.apply_bot():return True
        if self.discord_busy:
            self.closing=True
            return True
        #%end
        return False

    #%special
    def clear_bot_tab(self):
        if self.bot_editor:self.bot_editor[2].set_text("")
        self.bot_editor=None
        for child in self.bot_page.get_children():child.destroy()

    def build_bot_tab(self):
        self.clear_bot_tab()
        normal=ss.normal_mode()
        saved=self.discord_saved
        body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,margin=18)
        self.bot_page.add(body)
        if self.discord_busy:
            body.add(label(self.discord_note))
            body.show_all()
            return
        previous=self.discord_control
        self.bot_status=label(previous.status if previous else self.discord_note)
        body.add(self.bot_status)
        token_group=self.settings_group(body,"Bot token")
        token=Gtk.Entry(placeholder_text="Bot token",visibility=False,max_length=200)
        if saved:token.set_text(saved.token)
        for signal in ("copy-clipboard","cut-clipboard"):
            token.connect(signal,lambda entry,name=signal:entry.stop_emission_by_name(name))
        token.get_accessible().set_name("Bot token")
        token_group.add(token)

        group=self.settings_group(body,"Authorised users")
        group.add(label("Add an authorised user"))
        form=Gtk.Box(spacing=6)
        group.add(form)
        entry=Gtk.Entry(placeholder_text="User ID")
        entry.get_accessible().set_name("Authorised user ID")
        form.pack_start(entry,True,True,0)
        self.bot_error=Gtk.Label(xalign=0,wrap=True)
        self.bot_error.get_style_context().add_class("error")
        users=list(saved.users) if saved else []
        scroll=Gtk.ScrolledWindow(min_content_height=112,max_content_height=180,
                                  propagate_natural_height=True)
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        users_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        scroll.add(users_box)

        def icon_button(symbol,title,callback):
            item=button(symbol,callback)
            item.set_size_request(34,34)
            item.set_tooltip_text(title)
            item.get_accessible().set_name(title)
            return item

        def add_user():
            from discord_control import snowflake
            try:user=snowflake(entry.get_text().strip())
            except ValueError as exc:
                self.bot_error.set_text(str(exc))
                return
            if user in users:
                self.bot_error.set_text("That user ID is already in the list.")
                return
            if len(users)>=50:
                self.bot_error.set_text("Keep at most 50 authorised users.")
                return
            users.append(user)
            entry.set_text("")
            self.bot_error.set_text("")
            render_users()
            entry.grab_focus()

        def remove_user(user):
            users.remove(user)
            render_users()
            self.bot_error.set_text("" if users else
                "Add at least one user or clear the token before leaving. Current access is unchanged until then.")
            entry.grab_focus()

        def render_users():
            for child in users_box.get_children():child.destroy()
            if not users:users_box.add(label("No authorised users",True))
            for user in users:
                row=Gtk.Box(spacing=8)
                row.pack_start(label(str(user)),True,True,0)
                row.pack_end(icon_button("×",f"Remove user {user}",lambda user=user:remove_user(user)),False,False,0)
                users_box.add(row)
            users_box.show_all()

        form.add(icon_button("✓","Add authorised user",add_user))
        entry.connect("activate",lambda *_:add_user())
        group.add(scroll)
        group.add(self.bot_error)
        render_users()
        capture=Gtk.CheckButton(label="Allow private session screenshots")
        capture.set_active(bool(saved and saved.screenshots))
        public=Gtk.CheckButton(label="Post results in the channel")
        public.set_active(bool(saved and saved.public))
        remember=Gtk.CheckButton(label="Save in desktop keyring and reconnect when manager opens")
        remember.set_active((ss.STATE/"discord-keyring").is_file())
        if not normal:
            for option in (capture,public,remember):body.add(option)
        notice=("Leaving this tab or closing the manager applies these settings and allows the listed users to control sessions from any server this bot joins. "
                "Clear the token to disconnect and forget it. Direct messages are disabled. Only the person who requested a panel can use its controls.")
        if normal:
            notice+=(" Normal posts results and screenshots in the channel for everyone with access to see. "
                     "The bot token is saved in the local desktop keyring and Prism reconnects when the manager opens.")
        else:
            notice+=(" Public results and enabled screenshots can contain private session details. "
                     "Leave keyring saving off for a memory-only connection.")
        body.add(Gtk.Label(label=notice,wrap=True,max_width_chars=55,xalign=0))
        self.bot_editor=(users,entry,token,capture,public,remember)
        body.show_all()

    def apply_bot(self):
        from discord_control import Settings,validate_token
        if self.bot_editor is None:return True
        users,entry,token,capture,public,remember=self.bot_editor
        secret=token.get_text().strip()
        saved=self.discord_saved
        previous=self.discord_control
        if not secret:
            if saved or previous:self.discord_setup("clear")
            return True
        try:
            validate_token(secret)
            if entry.get_text().strip():
                raise ValueError("Add the pending user ID with ✓ or clear the field before leaving.")
            if not users:raise ValueError("Add at least one authorised user or clear the bot token to disconnect.")
        except ValueError as exc:
            self.bot_error.set_text(str(exc))
            (entry if entry.get_text().strip() or not users else token).grab_focus()
            return False
        self.bot_error.set_text("")
        normal=ss.normal_mode()
        settings=Settings(tuple(users),normal or capture.get_active(),normal or public.get_active(),
                          "normal" if normal else "dev",secret)
        persist=normal or remember.get_active()
        if not (previous and not previous.stopped.is_set() and settings==saved and
                persist==(ss.STATE/"discord-keyring").is_file()):
            self.discord_setup("store" if persist else "memory",settings)
        return True

    def discord_setup(self,action,settings=None):
        from discord_control import Control,keyring
        self.close_discord()
        self.discord_control=None
        generation=self.discord_generation
        if action=="clear":self.discord_saved=None
        if action=="lookup" and not (ss.STATE/"discord-keyring").is_file():return
        self.discord_busy=True
        self.discord_note="Preparing Discord connection…" if action!="clear" else "Disconnecting…"
        def ready(values,error):
            if generation!=self.discord_generation:return False
            self.discord_busy=False
            self.discord_note=error or "Disconnected"
            if self.closing:
                self.closing=False
                if not error:
                    self.win.destroy()
                    return False
                self.error(error)
            if values:
                self.discord_saved=values
                mode="normal" if ss.normal_mode() else "dev"
                if values.mode!=mode:
                    self.discord_note="Review server access and visibility, then leave the tab with the token still present."
                    if self.bot_active:self.build_bot_tab()
                    return False
                control=Control(self,GLib.idle_add,values.users,values.screenshots,values.public)
                try:control.launch(values.token)
                except ImportError:
                    self.discord_note="Discord controls need discord.py 2.x for the manager’s Python. See the README."
                else:self.discord_control=control
            if self.bot_active:self.build_bot_tab()
            return False
        def work():
            values=None
            error=None
            try:
                with self.discord_keyring_lock:
                    if generation!=self.discord_generation:return
                    if action=="lookup":values=keyring("lookup")
                    elif action=="clear":keyring("clear")
                    else:
                        from discord_support import require_discord
                        require_discord()
                        if action=="store":keyring("store",settings)
                        else:
                            try:keyring("clear")
                            except ValueError as exc:error=str(exc)
                        values=settings
            except ImportError:error="Discord controls need discord.py 2.x for the manager’s Python. See the README."
            except ValueError as exc:error=str(exc)
            except OSError:error="Could not update the saved Discord settings."
            GLib.idle_add(ready,values,error)
        threading.Thread(target=work,daemon=True).start()

    def close_discord(self):
        self.discord_generation+=1
        if self.discord_control:
            self.discord_control.close()

    def switch_official_updates(self):
        from catalog import Registry
        from dependencies import official_updates,set_official_updates
        registry=Registry(ss.STATE/"catalog")
        allow=not official_updates(registry)
        detail=("Allow Prism to install or update the official nosyliam/revolution-macro Flatpak "
                "after verifying its published SHA-256, private Flatpak deployment and account policy. "
                "Approved releases get the existing private-session network, GPU and Revolution integration "
                "access, including the scoped browser sign-in and launch routes. No broader host access. "
                "Updates wait until all sessions are stopped.") if allow else (
                "Stop future automatic installs and updates. To revoke existing integration access, use App library.")
        if not self.confirm("Allow official Revolution updates?" if allow else "Disable official Revolution updates?",
                            detail,"Allow verified releases" if allow else "Disable updates"):return
        try:set_official_updates(registry,allow)
        except (OSError,ValueError) as e:self.error(e);return
        if allow:self.check_official_updates()
        else:self.official_status.set_text("Automatic Revolution updates are off")

    def show_official_install(self,phase):
        if phase:
            self.install_phase.set_text(phase)
            self.content.set_sensitive(False)
            self.install_spinner.start()
            self.install_overlay.show()
        else:
            self.install_overlay.hide()
            self.install_spinner.stop()
            self.content.set_sensitive(True)
        return False

    def check_official_updates(self):
        if not ss.MULTI_SESSION or getattr(self,"official_check_running",False):return
        self.official_check_running=True
        self.official_status.set_text("Checking official Revolution release…")
        def done(status):
            self.show_official_install(None)
            self.official_check_running=False
            self.official_status.set_text(status)
            return False
        def work():
            from dependencies import official_release_status
            from catalog import Registry
            status="Official Revolution setup unavailable"
            try:
                status=official_release_status(Registry(ss.STATE/"catalog"),ss,
                                               lambda phase:GLib.idle_add(self.show_official_install,phase))
            except (OSError,ValueError,RuntimeError):
                pass
            finally:
                GLib.idle_add(done,status)
        threading.Thread(target=work,daemon=True).start()

    #%end
    def memory_settings(self):
        from memory_trial import HIGH,SWAP,preferences
        dialog=Gtk.Dialog(title="Session memory trial",transient_for=self.win,modal=True)
        dialog.add_button("Cancel",Gtk.ResponseType.CANCEL)
        dialog.add_button("Save",Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        body=dialog.get_content_area()
        body.set_border_width(18)
        body.set_spacing(10)
        selected=preferences(ss.STATE)
        enabled=Gtk.CheckButton(label="Enable for new session starts")
        enabled.set_active(selected is not None)
        body.add(enabled)
        controls=Gtk.Grid(column_spacing=12,row_spacing=8)
        for index,(title,values,current) in enumerate(zip(
                ("Soft memory target","Maximum swap"),(HIGH,SWAP),selected or (2048,512))):
            combo=Gtk.ComboBoxText()
            for value in values:combo.append(str(value),f"{value/1024:g} GiB")
            combo.set_active_id(str(current))
            controls.attach(label(title),0,index,1,1)
            controls.attach(combo,1,index,1,1)
        controls.set_sensitive(enabled.get_active())
        enabled.connect("toggled",lambda item:controls.set_sensitive(item.get_active()))
        body.add(controls)
        note=Gtk.Label(label="Start with 2 GiB and watch responsiveness. This is a soft target, not a RAM cap. "
                       "It uses existing swap under pressure and can cause disk activity, page faults and stutter. "
                       "System-wide memory pressure can still cause OOM. GPU memory is unaffected. "
                       "Stop and start a session to apply changes.",wrap=True,max_width_chars=52,xalign=0)
        body.add(note)
        dialog.show_all()
        try:
            if dialog.run()==Gtk.ResponseType.OK:
                values=[controls.get_child_at(1,i).get_active_id() for i in range(2)]
                with ss.transaction():
                    ss.atomic(ss.STATE/"session-memory"," ".join(values) if enabled.get_active() else "")
        except OSError as exc:self.error(exc)
        finally:dialog.destroy()

    def sync_mode_switch(self):
        enabled=not ss.normal_mode()
        with self.mode_item.handler_block(self.mode_handler):
            self.mode_item.set_active(enabled)
            self.mode_item.set_state(enabled)

    def switch_mode(self,widget,enabled):
        try:
            if enabled == (not ss.normal_mode()):
                return True
            if any(ss.busy(key) for key in ss.listing()):
                raise ValueError("Stop all sessions before changing the application mode.")
            if enabled and not self.confirm(
                "Enable Dev mode?",
                "Do not use Dev mode unless instructed to or you know what you are doing. "
                "Dev restores saved display settings and independent app controls for all sessions.",
                "Enable Dev mode",
            ):
                return True
            ss.set_mode("dev" if enabled else "normal")
            #%special
            if self.discord_saved or self.discord_control:
                self.close_discord()
                self.discord_control=None
                self.discord_busy=False
                self.discord_note="Mode changed. Review the Bot tab before reconnecting."
            #%end
            self.refresh()
        except Exception as e:
            self.error(e)
        finally:
            self.sync_mode_switch()
        return True

    def error(self,e):
        d=Gtk.MessageDialog(transient_for=self.win,modal=True,message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,text="Could not complete this action")
        d.format_secondary_text(str(e)[:350])
        d.run()
        d.destroy()
    def confirm(self,title,detail,ok):
        d=Gtk.MessageDialog(transient_for=self.win,modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.CANCEL,text=title)
        d.format_secondary_text(detail)
        d.add_button(ok,Gtk.ResponseType.OK).get_style_context().add_class("destructive-action")
        d.set_default_response(Gtk.ResponseType.CANCEL)
        yes=d.run()==Gtk.ResponseType.OK
        d.destroy()
        return yes
    def restore(self):
        d=Gtk.Dialog(title="Restore a removed session",transient_for=self.win,modal=True)
        d.add_button("Cancel",Gtk.ResponseType.CANCEL)
        d.add_button("Restore",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        box=d.get_content_area()
        box.set_border_width(18)
        box.set_spacing(10)
        box.add(label("Restore the saved profile and settings. Apps stay stopped."))
        picker=Gtk.ComboBoxText()
        for key,name in ss.archives().items(): picker.append(key,name+"  ·  "+key[:8])
        picker.set_active(0)
        box.add(picker)
        d.show_all()
        try:
            if d.run()==Gtk.ResponseType.OK and picker.get_active_id():
                ss.restore(picker.get_active_id())
                self.refresh()
        except Exception as e: self.error(e)
        finally: d.destroy()

    def create(self):
        d=Gtk.Dialog(title="New session",transient_for=self.win,modal=True)
        d.add_button("Cancel",Gtk.ResponseType.CANCEL)
        d.add_button("Create",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        box=d.get_content_area()
        box.set_border_width(20)
        box.set_spacing(12)
        box.add(label("Session name"))
        field=Gtk.Entry(max_length=48,activates_default=True)
        box.add(field)
        box.add(label("Shared installations · separate sign-ins, settings and presets",True))
        d.show_all()
        try:
            while d.run()==Gtk.ResponseType.OK:
                try:
                    ss.create(field.get_text())
                    self.refresh()
                    break
                except Exception as e: self.error(e)
        finally: d.destroy()
    def metrics_result(self,results):
        completed=self.metric_pending
        self.metric_pending=None
        for key,(generation,sample) in results.items():
            row=self.rows.get(key)
            if row is not None and row.ready and row.memory_token()==generation:
                self.metrics.cache[key]=(generation,sample)
        completed.set()
        return False

    def refresh_metrics(self,remote=()):
        requests={}
        visible=(self.tabs.get_current_page()==0 and self.win.get_mapped())
        if visible and self.win.get_window():
            visible=not bool(self.win.get_window().get_state() & Gdk.WindowState.ICONIFIED)
        for key in self.metrics.cache.keys()-self.rows.keys():
            del self.metrics.cache[key]
        for key,row in self.rows.items():
            generation=row.memory_generation
            sample=self.metrics.get(key,generation) if generation else None
            if sample is None:
                self.metrics.cache.pop(key,None)
            row.render_metrics(sample)
            detailed=visible and row.session_data.get_expanded()
            if generation and (detailed or (key in remote and sample is None)):
                requests[key]=(row.path,generation,True)
        now=time.monotonic()
        if not requests:
            return None
        if self.metric_pending or now<self.next_metrics:
            return self.metric_pending
        completed=self.metric_pending=threading.Event()
        self.next_metrics=now+INTERVAL

        def collect():
            try:
                results=self.metrics.collect(requests)
            except Exception:
                results={}
            GLib.idle_add(self.metrics_result,results)

        threading.Thread(target=collect,daemon=True).start()
        return completed

    def refresh(self):
        if self.resetting_session:return True
        #%special
        if self.bot_active and self.bot_editor and not self.discord_busy and self.discord_control:
            self.bot_status.set_text(self.discord_control.status)
        #%end
        if ss.MULTI_SESSION:self.sync_mode_switch()
        marker=ss.POOL/"present"
        if marker.exists():
            marker.unlink(missing_ok=True)
            self.win.present()
        sessions=ss.listing()
        self.restore_button.set_sensitive(bool(ss.archives()))
        if sessions!=self.names:
            for w in self.list.get_children(): self.list.remove(w)
            self.rows={k:self.rows.get(k) or Row(self,k,v) for k,v in sessions.items()}
            for row in self.rows.values():
                row.set_name(sessions[row.key])
                self.list.pack_start(row.box,False,False,0)
            if not ss.MULTI_SESSION:
                self.list.pack_start(Gtk.Separator(),False,False,0)
                note=Gtk.Label(label=ss.NOTICE,margin=20,wrap=True)
                note.get_style_context().add_class("dim-label")
                self.list.pack_start(note,False,False,0)
            self.list.show_all()
            self.names=sessions
        count=sum(r.update() for r in self.rows.values())
        self.refresh_metrics()
        self.summary.set_text(f"{count} running   ·   {len(sessions)} total      ·      Previews refresh every 20 seconds")
        return True

def run():
    GLib.set_prgname("io.local.RevolutionIsolated")
    GLib.set_application_name("Prism Isolator")
    try: Gtk.Window.set_default_icon_from_file(str(ss.BASE/"icon.png"))
    except GLib.Error: Gtk.Window.set_default_icon_name("io.local.RevolutionIsolated")
    with (ss.private(ss.POOL)/"manager.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            (ss.POOL/"present").touch()
            return
        #%special
        if (ss.BASE/"native-usr").is_dir() and Gtk.init_check([])[0]:
            from dependencies import native_cordial_setup
            try:
                status=native_cordial_setup(ss.STATE)
            except RuntimeError as exc:
                status="Cordial setup incomplete. "+str(exc)
            except Exception:
                status="Cordial setup failed. Check the GNOME Platform runtime and account policy, then retry or import manually."
            if status.startswith(("Cordial 0.37.8 verified","Cordial setup failed","Cordial setup incomplete")):
                dialog=Gtk.MessageDialog(buttons=Gtk.ButtonsType.OK,text=status)
                try:dialog.run()
                finally:dialog.destroy()
        #%end
        manager=Manager()
        try:Gtk.main()
        finally:
            #%special
            manager.close_discord()
            if manager.discord_control and manager.discord_control.thread:
                manager.discord_control.thread.join(timeout=2)
            #%generic pass
            #%end
