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
    if not normal:return choice(prefs)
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

def available(registry,scope):
    rows=registry.rows()
    choices={}
    if scope and "sober" in rows:choices["sober"]="Sober"
    for k,v in rows.items():
        if approved(v):choices[k]="Cordial · experimental"
    return choices

def attach(win,side,registry,current,scope,restart,prepare=None,normal_mode=False):
    from gi.repository import Gtk
    import sessions as ss
    side.add(Gtk.Label(label="Session client",xalign=0))
    pick=Gtk.ComboBoxText()
    side.add(pick)
    pick.set_tooltip_text("Used for supported Revolution launch requests. Changes restart this private session.")
    if normal_mode:pick.set_tooltip_text("Normal uses Cordial. Import and approve it in Manager → App library, then restart.")
    setup=Gtk.Button(label="Prepare Roblox in Cordial")
    setup.set_no_show_all(True)
    setup.set_tooltip_text("Set up an empty Roblox store for this session. Existing builds stay in place.")
    side.add(setup)
    def confirm_setup(_):
        if prepare is None or current not in available(registry,scope):return
        dialog=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.QUESTION,
                                 buttons=Gtk.ButtonsType.NONE,text="Let Cordial download Roblox for this session?")
        dialog.format_secondary_text("Cordial downloads and verifies the build if its store is empty. Existing builds are kept.")
        dialog.add_button("Cancel",Gtk.ResponseType.CANCEL)
        dialog.add_button("Prepare Roblox",Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        try:
            if dialog.run()==Gtk.ResponseType.OK:prepare()
        finally:dialog.destroy()
    setup.connect("clicked",confirm_setup)
    play=Gtk.CheckButton(label="Auto-play public links")
    play.set_tooltip_text("Let Revolution launch public places fullscreen in Cordial for this session. Download Roblox in Cordial first.")
    play.set_no_show_all(True)
    play.set_active(autoplay(registry.prefs,current))
    private=Gtk.CheckButton(label="Auto-play private links")
    private.set_tooltip_text("Allow approved Revolution requests to pass a private server link to Cordial in this session. Local process arguments can contain the invite. Disable public fallback in Revolution for private-only play.")
    private.set_no_show_all(True)
    private.set_active(autoplay(registry.prefs,current,"cordial-private"))
    alias=Gtk.CheckButton(label="X11 macro recognition")
    alias.set_tooltip_text("Let Revolution match its Cordial game window by using the Sober window class on this private X11 or Xwayland display while an approved Revolution window is open.")
    alias.set_no_show_all(True)
    alias.set_active(autoplay(registry.prefs,current,"cordial-class"))
    def toggle(button):
        setting=settings[button]
        try:
            if button.get_active() and current not in available(registry,scope):raise ValueError()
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
    last=[None]
    def update():
        stamp=registry.stamp()
        if stamp==last[0]:return
        last[0]=stamp
        items=available(registry,scope)
        if normal_mode:items={k:v for k,v in items.items() if k==current}
        play.set_visible(bool(not normal_mode and registry.prefs and current!="sober" and current in items))
        setup.set_visible(prepare is not None and current!="sober" and current in items)
        private.set_visible(play.get_visible())
        alias.set_visible(play.get_visible())
        with pick.handler_block(handler):
            pick.remove_all()
            if current not in items:
                pick.append(current,"Cordial · setup required" if normal_mode else "Sober · unavailable" if current=="sober" else "Client unavailable")
            for k,v in items.items():pick.append(k,v)
            pick.set_active_id(current)
            pick.set_sensitive(any(k!=current for k in items))
    def change(_):
        key=pick.get_active_id()
        with pick.handler_block(handler):pick.set_active_id(current)
        if normal_mode or key==current or key not in available(registry,scope):return
        alt=key!="sober"
        d=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,text="Restart this session with "+("Cordial" if alt else "Sober")+"?")
        detail="All apps in this private session will close. Other sessions keep running."
        if alt:detail+=" Private server links require separate opt-in. Browser tickets and share links are rejected. Automatic reconnect is unverified."
        d.format_secondary_text(detail)
        d.add_button("Cancel",Gtk.ResponseType.CANCEL)
        d.add_button("Restart session",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        try:
            if d.run()!=Gtk.ResponseType.OK or key not in available(registry,scope):return
            if alt:
                from catalog import approved
                if not approved(registry.verify_client(key)):return
            ss.atomic(registry.prefs/"client",key)
            restart()
        except Exception:
            err=Gtk.MessageDialog(transient_for=win,modal=True,buttons=Gtk.ButtonsType.CLOSE,
                 text="Could not apply the client. Check its installation and restart the session.")
            err.run()
            err.destroy()
        finally:d.destroy()
    handler=pick.connect("changed",change)
    update()
    return update
