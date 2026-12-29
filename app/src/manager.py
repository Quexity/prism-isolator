"""GTK manager. No desktop capture, key injection or clipboard handling here."""
import fcntl, threading, time
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, GLib, GdkPixbuf
import sessions as ss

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
        self.ready=False
        self.path=ss.logs(key)
        self.box=Gtk.Box(spacing=20,margin=16)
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
        title=label("")
        title.set_markup("<b>"+GLib.markup_escape_text(name)+"</b>")
        title.set_tooltip_text(name)
        header.pack_start(title,True,True,0)
        if key!=ss.DEFAULT:
            self.remove=button("Remove…",lambda:self.action("remove"))
            self.remove.set_relief(Gtk.ReliefStyle.NONE)
            header.pack_end(self.remove,False,False,0)
        body.add(header)
        self.status=label("",True)
        body.add(self.status)
        actions=Gtk.Box(spacing=8)
        body.add(actions)
        self.power=button("Start",lambda:self.action("stop" if ss.busy(key) else "start"))
        self.open=button("Open viewer",lambda:self.action("show"))
        self.hide=button("Close viewer",lambda:self.action("hide"))
        for b in (self.power,self.open,self.hide): actions.add(b)
        self.last=None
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
    def update(self):
        running=ss.busy(self.key)
        visible=running and (self.path/"visible").exists()
        self.ready=running and (self.path/"ready").exists()
        stopped=running and (self.path/"stop-request").exists()
        failed=not running and (self.path/"failed").exists()
        display=ss.root(self.key)/"session-display"
        backend="X11 · software" if display.exists() and display.read_text()=="x11" else "Wayland"
        state=(running,visible,self.ready,stopped,failed,backend)
        if self.last!=state:
            self.last=state
            msg=("Stopping…" if stopped else "Running" if self.ready else "Starting…" if running else
                 "Start failed · check logs" if failed else "Stopped")
            self.status.set_text(msg+"   ·   "+backend+("   ·   Viewer open" if visible else "   ·   In background" if self.ready else ""))
            self.status.set_tooltip_text(str(self.path))
            self.power.set_label("Stop…" if running else "Start")
            self.power.set_sensitive(not stopped)
            self.open.set_label("Show viewer" if visible else "Open viewer")
            self.open.set_sensitive(running and not stopped)
            self.thumb.set_sensitive(running and not stopped)
            self.hide.set_sensitive(visible and not stopped)
            for b,on in [(self.power,not running),(self.open,running)]:
                css=b.get_style_context()
                (css.add_class if on else css.remove_class)("suggested-action")
            if self.key!=ss.DEFAULT: self.remove.set_sensitive(not running)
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
        win=self.win=Gtk.Window(title="Revolution Isolated")
        win.set_default_size(795,530)
        win.connect("destroy",lambda *_:Gtk.main_quit())
        head=Gtk.Box(spacing=10)
        heading=label("")
        heading.set_markup("<big><b>Private sessions</b></big>")
        head.pack_start(heading,True,True,0)
        head.pack_end(button("New session",self.create,"suggested-action"),False,False,0)
        self.restore_button=button("Restore…",self.restore)
        head.pack_end(self.restore_button,False,False,0)
        content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,margin=18)
        win.add(content)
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
        GLib.timeout_add(650,self.refresh)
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
        auto=Gtk.CheckButton(label="Open Sober on startup")
        auto.set_active(True)
        box.add(auto)
        box.add(label("Shared installations · separate sign-ins, settings and presets",True))
        d.show_all()
        try:
            while d.run()==Gtk.ResponseType.OK:
                try:
                    ss.create(field.get_text(),auto.get_active())
                    self.refresh()
                    break
                except Exception as e: self.error(e)
        finally: d.destroy()
    def refresh(self):
        marker=ss.POOL/"present"
        if marker.exists():
            marker.unlink(missing_ok=True)
            self.win.present()
        sessions=ss.listing()
        self.restore_button.set_sensitive(bool(ss.archives()))
        if sessions!=self.names:
            for w in self.list.get_children(): self.list.remove(w)
            self.rows={k:self.rows.get(k) or Row(self,k,v) for k,v in sessions.items()}
            for i,row in enumerate(self.rows.values()):
                if i: self.list.pack_start(Gtk.Separator(),False,False,0)
                self.list.pack_start(row.box,False,False,0)
            self.list.show_all()
            self.names=sessions
        count=sum(r.update() for r in self.rows.values())
        self.summary.set_text(f"{count} running   ·   {len(sessions)} total      ·      Previews refresh every 20 seconds")
        return True

def run():
    GLib.set_prgname("io.local.RevolutionIsolated")
    GLib.set_application_name("Revolution Isolated")
    Gtk.Window.set_default_icon_name("io.local.RevolutionIsolated")
    with (ss.private(ss.POOL)/"manager.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            (ss.POOL/"present").touch()
            return
        manager=Manager()
        Gtk.main()


