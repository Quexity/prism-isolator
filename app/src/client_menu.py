"""Viewer-only persistent client selection. Applies at a private restart."""
import os,re,stat
from catalog import approved

def choice(prefs):
    path=prefs/"client"
    try:value=path.read_text("ascii")
    except FileNotFoundError:return "sober"
    except (OSError,UnicodeError):return "none"
    return value if re.fullmatch("sober|[a-f0-9]{32}",value) else "none"

def effective_client(prefs,rows,normal=False):
    saved=choice(prefs)
    if not normal and approved(rows.get(saved,{})):return saved
    return next((key for key,row in sorted(rows.items()) if approved(row)),"none")

def autoplay(prefs,key,setting="cordial-play"):
    """Bind consent to the selected registration in this session only."""
    if not prefs or not re.fullmatch("[a-f0-9]{32}",key):return False
    if os.getenv("RI_NORMAL_AUTOMATION")=="1" and os.getenv("RI_CLIENT")==key:return True
    try:
        fd=os.open(prefs/setting,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            s=os.fstat(f.fileno())
            return (stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1
                    and (s.st_mode & 0o022)==0 and f.read(33)==key.encode("ascii"))
    except OSError:return False

def available(registry):
    return {key:"Cordial" for key,row in registry.rows().items() if approved(row)}

def attach(win,side,registry,current,normal_mode=False):
    if normal_mode:return lambda:None
    from gi.repository import Gtk
    import sessions as ss
    play=Gtk.CheckButton(label="Auto-play public links")
    play.set_tooltip_text("Let Revolution launch public places fullscreen in Cordial for this session. Download Roblox in Cordial first.")
    play.set_no_show_all(True)
    play.set_active(autoplay(registry.prefs,current))
    private=Gtk.CheckButton(label="Auto-play private links")
    private.set_tooltip_text("Allow approved Revolution requests to pass a private server link to Cordial in this session. Local process arguments can contain the invite. Disable public fallback in Revolution for private-only play.")
    private.set_no_show_all(True)
    private.set_active(autoplay(registry.prefs,current,"cordial-private"))
    alias=Gtk.CheckButton(label="X11 macro recognition")
    alias.set_tooltip_text("Let Revolution match its Cordial game window on this private X11 or Xwayland display while an approved Revolution window is open.")
    alias.set_no_show_all(True)
    alias.set_active(autoplay(registry.prefs,current,"cordial-class"))
    def toggle(button):
        setting=settings[button]
        try:
            if button.get_active() and current not in available(registry):raise ValueError()
            ss.atomic(registry.prefs/setting,current if button.get_active() else "")
        except (ValueError,OSError):
            with button.handler_block(handlers[button]):button.set_active(autoplay(registry.prefs,current,setting))
            err=Gtk.MessageDialog(transient_for=win,modal=True,buttons=Gtk.ButtonsType.CLOSE,
                text="Could not save the client preference for this session.")
            err.run()
            err.destroy()
    settings={play:"cordial-play",private:"cordial-private",alias:"cordial-class"}
    handlers={b:b.connect("toggled",toggle) for b in settings}
    for b in settings:side.add(b)
    last=[object()]
    def update():
        stamp=registry.stamp()
        if stamp==last[0]:return
        last[0]=stamp
        allowed=bool(registry.prefs and approved(registry.rows().get(current,{})))
        for widget in settings:
            if widget.get_visible()!=allowed:widget.set_visible(allowed)
    update()
    return update
