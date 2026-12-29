#!/usr/bin/python3
"""Local, fixed-frame viewer. Only input events over this window can go inward."""
import fcntl, os, sys, subprocess as sp, time, signal, threading, queue, hashlib
from pathlib import Path
W,H=1280,720
mode=sys.argv[1]
os.umask(0o077)
managed="RI_SESSION_ID" in os.environ
directory=Path("logs")
if managed:
    import sessions as ss
    sid=ss.validate(os.environ["RI_SESSION_ID"])
    name=ss.listing()[sid]
    directory=ss.logs(sid)
    lock=os.fdopen(int(os.environ["RI_RESERVED"]),"a+")
    os.set_inheritable(lock.fileno(),False)
    if not os.path.samestat(os.fstat(lock.fileno()),(directory/"viewer.lock").stat()):
        sys.exit("Incorrect session lock")
else: lock=open("logs/viewer.lock","a+")
stop=directory/"stop-request"
def relaunch():
    if managed:
        (directory/"ready").unlink(missing_ok=True)
        os.set_inheritable(lock.fileno(),True)
        os.environ["RI_VIEW"]="show"
    os.execv(sys.executable,[sys.executable,"-B",str(Path(__file__).resolve()),mode])
try:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:
    if mode=="stop":
        stop.touch()
        print("Stop requested for this project's viewer")
        sys.exit(0)
    if mode=="status":
        print("Private viewer running")
        sys.exit(0)
    sys.exit("An isolated viewer is already running")
if mode in ("status","stop"):
    print("Private viewer stopped")
    sys.exit(0)
if not managed: stop.unlink(missing_ok=True)
if mode=="start":
    running=sp.check_output(["flatpak","ps","--columns=application"],text=True).splitlines()
    from catalog import Registry
    registry=Registry(Path(Path("state-path").read_text())/"catalog",
                      ss.options(sid) if managed else None, managed and sid!=ss.DEFAULT)
    if "org.vinegarhq.Sober" in running:
        sys.exit("Close your normal Sober session before using start. It was left untouched.")
display_file=((ss.root(sid) if managed else registry.root.parent)/"session-display" if mode=="start" else directory/"demo-display")
display="x11" if display_file.is_file() and display_file.read_text().strip()=="x11" else "wayland"
def save_display(name):
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w",dir=display_file.parent,delete=False) as f: f.write(name)
    os.replace(f.name,display_file)
log=open(directory/(mode+"-session.log"),"w")
proc=sp.Popen(["bash","src/sandbox",mode],env=dict(os.environ,RI_PRIVATE_DISPLAY=display),stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,start_new_session=True)
def send(msg):
    proc.stdin.write((msg+"\n").encode("ascii"))
    proc.stdin.flush()
def receive():
    header=proc.stdout.read(256) if mode in ("start","demo") else b""
    if header[:4]==b"\xff"*4:
        if len(header)!=256: raise RuntimeError("Incomplete reply")
        size=int.from_bytes(header[21:23],"big")
        if size>16384: raise RuntimeError("Invalid reply")
        data=proc.stdout.read(size)
        if len(data)!=size: raise RuntimeError("Incomplete reply")
        return ("clip",header[4:20].decode("ascii"),header[20]==1,data)
    buf=proc.stdout.read(W*H*3)
    if len(buf)!=W*H*3: raise RuntimeError("Private display ended. See "+log.name)
    if mode=="check": return buf
    if len(header)!=256: raise RuntimeError("Private focus status unavailable")
    def field(i,j): return header[i:j].rstrip(b"\0").decode(errors="replace")
    return int.from_bytes(header[:4],"big"),field(4,36),field(36,68),header[68]==1,field(69,256),buf
def quit_now(*_):
    raise SystemExit(0)
signal.signal(signal.SIGTERM,quit_now)

def check():
    import gi
    gi.require_version("GdkPixbuf","2.0")
    from gi.repository import GdkPixbuf,GLib
    hashes=set()
    for i in range(6):
        if i==2: time.sleep(1)
        send("frame")
        buf=receive()
        pb=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(buf),GdkPixbuf.Colorspace.RGB,False,8,W,H,W*3)
        hashes.add(hashlib.sha256(pb.get_pixels()).digest())
        time.sleep(.1)
    if len(hashes)<5: raise RuntimeError("No live frames")
    print("PASS",len(hashes),"distinct GPU frames over viewer pipe including a 1 second pause",flush=True)
    send("settings-test")
    send("frame")
    receive()
    print("PASS private settings launch. See "+log.name,flush=True)

def gui():
    import gi
    gi.require_version("Gtk","3.0")
    gi.require_version("Gdk","3.0")
    from gi.repository import Gtk,Gdk,GdkPixbuf,GLib
    GLib.set_prgname("io.local.RevolutionIsolated")
    GLib.set_application_name("Revolution Isolated")
    Gtk.Window.set_default_icon_name("io.local.RevolutionIsolated")
    win=Gtk.Window(title="Revolution Isolated  ·  "+mode)
    show=directory/"show-request"
    hide=directory/"hide-request"
    if managed:
        preview=ss.Preview(sid,GLib)
        def visibility(*_):
            marker=directory/"visible"
            if win.get_visible(): marker.touch()
            else: marker.unlink(missing_ok=True)
        win.connect("notify::visible",visibility)
    win.set_title("Revolution Isolated" + ("  ·  "+name if managed else "") + ("  ·  Demo" if mode=="demo" else ""))
    monitor=Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
    work=monitor.get_workarea()
    initial=(min(1280,max(780,work.width-48)),min(922,max(420,work.height-92)))
    win.set_default_size(*initial)
    layout=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    win.add(layout)
    def section(name):
        row=Gtk.Box(spacing=8,margin_start=14,margin_end=14,margin_top=6,margin_bottom=6)
        heading=Gtk.Label(xalign=0)
        heading.set_markup("<b>"+name+"</b>")
        heading.set_size_request(92,-1)
        row.pack_start(heading,False,False,0)
        layout.pack_start(row,False,False,0)
        layout.pack_start(Gtk.Separator(),False,False,0)
        return row
    bar=section("Session")
    status=Gtk.Label(label="Starting…",xalign=0,ellipsize=3)
    bar.pack_start(status,True,True,0)
    def btn(title,callback,tip):
        b=Gtk.Button(label=title)
        b.set_can_focus(False)
        b.set_tooltip_text(tip)
        b.connect("clicked",lambda *_:callback())
        bar.pack_start(b,False,False,0)
        return b
    focused=tracked=""
    active=False
    stopped=False
    collapsed=False
    saved_size=initial
    target=0
    last_frame=0.
    physical={}
    has_clip=False
    notice=["",0.]
    def notify(msg):
        notice[:]=[msg,time.monotonic()+3.]
    from signin_browser import Login
    login=Login(win,send,notify)
    cancel_login=btn("Cancel sign-in",login.abort,"Cancel the pending Revolution browser return")
    cancel_login.set_no_show_all(True)
    def switch_backend(*_):
        choice=chooser.get_active_id()
        if not choice or choice==display: return
        release()
        label="X11 (Xvfb)" if choice=="x11" else "Wayland"
        missing=choice=="x11" and not any(os.access(p,os.X_OK) for p in
                         ("/usr/bin/Xvfb",Path.home()/".local/share/revolution-isolated-x11/usr/bin/Xvfb"))
        dialog=Gtk.MessageDialog(transient_for=win,modal=True,
            message_type=Gtk.MessageType.INFO if missing else Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK if missing else Gtk.ButtonsType.CANCEL,
            text="Xvfb is required" if missing else "Restart the private session with "+label+"?")
        if missing:
            dialog.format_secondary_text("No changes made. On Debian, run the installer with --local-x11. Native package options include xvfb, xorg-x11-server-Xvfb and xorg-server-xvfb.")
        else:
            dialog.format_secondary_text("All private apps will close. Save your work first. Apps marked for startup will reopen. Your desktop login stays unchanged."+
               (" Xvfb uses software rendering. Sober may be slow or unable to start." if choice=="x11" else ""))
            dialog.add_button("Restart private session",Gtk.ResponseType.OK)
        ok=dialog.run()==Gtk.ResponseType.OK
        dialog.destroy()
        if missing or not ok: return
        save_display(choice)
        shutdown()
        relaunch()
    chooser=Gtk.ComboBoxText()
    chooser.append("wayland","Wayland")
    chooser.append("x11","X11 (Xvfb)")
    chooser.set_active_id(display)
    chooser.set_tooltip_text("Private display only. Wayland uses a private compositor with Xwayland. X11 uses standalone Xvfb.")
    bar.pack_start(chooser,False,False,0)
    switch=btn("Restart…",switch_backend,"Switch the private display and restart all private apps")
    chooser.connect("changed",lambda c:switch.set_sensitive(c.get_active_id()!=display))
    switch.set_sensitive(False)
    control=Gtk.ToggleButton(label="Control session")
    control.set_can_focus(False)
    control.set_tooltip_text("Forward keyboard and pointer input over the preview until focus leaves this window")
    bar.pack_start(control,False,False,0)
    bar.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,4)
    def set_preview(visible):
        nonlocal collapsed,saved_size
        if stopped or visible!=collapsed: return
        release()
        collapsed=not visible
        if visible:
            canvas.show()
            win.resize(*saved_size)
        else:
            saved_size=win.get_size()
            clipboard.sync.set_active(False)
            canvas.hide()
            win.resize(saved_size[0],1)
        update()
    def restart():
        if stopped:
            relaunch()
    def stop_now():
        nonlocal stopped,active
        if stopped: return
        release()
        if mode=="start":
            dialog=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.CANCEL,text="Stop the private session?")
            dialog.format_secondary_text("This closes all private apps. Save any work first.")
            dialog.add_button("Stop session",Gtk.ResponseType.OK)
            ok=dialog.run()==Gtk.ResponseType.OK
            dialog.destroy()
            if not ok: return
        if managed:
            Gtk.main_quit()
            return
        clipboard.sync.set_active(False)
        stopped=True
        active=False
        canvas.hide()
        win.resize(win.get_size()[0],1)
        pic.clear()
        shutdown()
        if mode=="start": feedback("Start a session to open apps")
        update()
    start_button=btn("Start",restart,"Start a new private session")
    show_button=btn("Show",lambda:set_preview(True),"Show the private display")
    hide_button=btn("Hide",lambda:set_preview(False),"Collapse the preview and keep apps running")
    stop_button=btn("Stop",stop_now,"Close all private apps")
    stop_button.get_style_context().add_class("destructive-action")
    if mode=="start":
        from collection import install_ui
        apps=section("Apps")
        imports=section("Import")
        feedback=install_ui(win,apps,imports,registry,send,lambda:release())
    # Buttons intentionally send just one tap even with physical input locked.
    keybar=section("Function keys")
    def available():
        return bool(active and target and proc.poll() is None and win.get_mapped()
                    and win.is_active() and time.monotonic()-last_frame<.8)
    route=Gtk.ComboBoxText()
    saved_route=directory.parent/"function-target" if managed and mode=="start" else None
    route_names={}
    def routes():
        if mode!="start" and route.get_active_id(): return
        old=route.get_active_id()
        if not old and saved_route and saved_route.exists(): old=saved_route.read_text()
        route.remove_all()
        route.append("session","Session hotkeys")
        route.append("focus","Focused app")
        if mode=="start":
            route_names.clear()
            route_names.update(feedback.names)
            for key,title in route_names.items(): route.append(key,"To "+title)
        if not route.set_active_id(old or "session"):
            route.append(old,"Missing app")
            route.set_active_id(old)
    routes()
    def save_route(w):
        value=w.get_active_id()
        if saved_route and value: ss.atomic(saved_route,value)
    route.connect("changed",save_route)
    cell=route.get_cells()[0]
    cell.set_property("ellipsize",3)
    cell.set_property("width-chars",19)
    route.set_tooltip_text("Select an app to briefly focus its private window, send a key and return to the previous private window. Global listeners can also observe X11 events.")
    keybar.pack_start(route,False,False,0)
    def tap(b,number):
        if available():
            if route.get_active_id()=="session": send(f"hotkey {number} {target}")
            elif route.get_active_id()=="focus": send(f"fn {number} tap {target}")
            elif route.get_active_id() in route_names: send(f"target {route.get_active_id()} {number} {target}")
    for first in (1,5,9):
        group=Gtk.Box(homogeneous=True)
        group.get_style_context().add_class("linked")
        group.set_size_request(168,-1)
        keybar.pack_start(group,False,False,0)
        for number in range(first,first+4):
            b=Gtk.Button(label=f"F{number}")
            b.set_can_focus(False)
            b.set_focus_on_click(False)
            b.set_tooltip_text(f"Send F{number} using the selected private destination")
            b.connect("clicked",tap,number)
            group.pack_start(b,True,True,0)
    from clipboard_actions import ClipboardActions
    clipboard=ClipboardActions(section("Clipboard"),send,lambda:target if available() and has_clip and not collapsed else 0,notify)
    keyhint=Gtk.Label(label="Waiting for private focus",xalign=0,ellipsize=3)
    keyhint.get_style_context().add_class("dim-label")
    keybar.pack_start(keyhint,True,True,6)
    canvas=Gtk.Overlay()
    area=Gtk.EventBox()
    area.set_size_request(320,180)
    area.set_can_focus(True)
    area.get_style_context().add_class("view")
    pic=Gtk.Image()
    pic.set_halign(Gtk.Align.CENTER)
    pic.set_valign(Gtk.Align.CENTER)
    canvas.add(area)
    canvas.add_overlay(pic)
    canvas.set_overlay_pass_through(pic,True)
    layout.pack_start(canvas,True,True,0)
    def fit():
        w,h=area.get_allocated_width(),area.get_allocated_height()
        scale=min(w/W,h/H)
        width,height=max(1,int(W*scale)),max(1,int(H*scale))
        return width,height,(w-width)//2,(h-height)//2
    def release(*_):
        nonlocal target
        target=0
        clipboard.cancel()
        keybar.set_sensitive(False)
        physical.clear()
        if not stopped and proc.poll() is None: send("release")
        control.set_active(False)
        return False
    def changed(b):
        if b.get_active(): area.grab_focus()
        else:
            physical.clear()
            clipboard.ctrl.clear()
            if not stopped and proc.poll() is None: send("release")
        update()
    def update():
        enabled=available()
        running=active and not stopped
        status_text="Stopped" if stopped else "Starting…" if not running else (
            "Running  ·  Preview hidden" if collapsed else
            "Running  ·  Keyboard and pointer enabled" if control.get_active() else "Running  ·  Keyboard and pointer locked")
        cancel_login.set_visible(login.current is not None)
        if login.current:
            remaining=max(0,int(login.current.deadline-time.monotonic()))
            status_text=f"Waiting for browser · {remaining}s"
        if time.monotonic()<notice[1]: status_text=notice[0]
        if chooser.get_active_id()!=display: status_text="Restart to apply display change"
        clipboard.update()
        if status.get_text()!=status_text: status.set_text(status_text)
        name=feedback.names.get(focused) if mode=="start" else None
        hint=("Send once to "+(name or "the focused private app")) if enabled else "No active private window"
        if mode=="start" and route_names!=feedback.names: routes()
        if enabled and route.get_active_id()=="session": hint="Private shortcuts"
        elif enabled and route.get_active_id()!="focus": hint="To "+route_names.get(route.get_active_id(),"unavailable app")
        if running and not has_clip: hint="Clipboard unavailable"
        if keyhint.get_text()!=hint: keyhint.set_text(hint)
        for button,can in ((start_button,stopped),(show_button,running and collapsed),
                (hide_button,running and not collapsed),(stop_button,not stopped),
                (control,running and not collapsed),(keybar,enabled)):
            if button.get_sensitive()!=can: button.set_sensitive(can)
        if mode=="start": feedback.state(running,tracked)
    control.connect("toggled",changed)
    win.connect("focus-out-event",release)
    def hide_viewer(*_):
        release()
        # An approved sign-in must survive the user switching to the browser.
        # Never leave an unanswered consent dialog active behind a hidden viewer.
        if login.dialog: login.abort()
        clipboard.sync.set_active(False)
        win.hide()
        print("Viewer hidden",flush=True)
    update()

    if managed:
        def close_view(*_):
            hide_viewer()
            return True
        win.connect("delete-event",close_view)
    win.connect("destroy",lambda *_: Gtk.main_quit())
    area.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK |
                    Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.SCROLL_MASK)
    def event(widget,e):
        if not (control.get_active() and win.is_active()): return False
        E=Gdk.EventType
        if e.type in (E.KEY_PRESS,E.KEY_RELEASE):
            if clipboard.key(e): return True
            code=e.hardware_keycode
            if e.type==E.KEY_RELEASE and code in physical:
                number=physical.pop(code)
                if number: send(f"fn {number} up 0")
            elif Gdk.KEY_F1<=e.keyval<=Gdk.KEY_F12:
                if e.type==E.KEY_PRESS and code not in physical and available():
                    number=e.keyval-Gdk.KEY_F1+1
                    if route.get_active_id()!="focus":
                        physical[code]=0
                        tap(None,number)
                    else:
                        physical[code]=number
                        send(f"fn {number} down {target}")
            else:
                send("key %d %d"%(code,e.type==E.KEY_PRESS))
        else:
            width,height,left,top=fit()
            inside=left<=e.x<left+width and top<=e.y<top+height
            if not inside and e.type!=E.BUTTON_RELEASE: return True
            if inside: send("move %d %d"%((e.x-left)*W/width,(e.y-top)*H/height))
            if e.type in (E.BUTTON_PRESS,E.BUTTON_RELEASE):
                send("button %d %d"%(e.button,e.type==E.BUTTON_PRESS))
            if e.type==E.SCROLL:
                n=4 if e.direction==Gdk.ScrollDirection.UP else 5
                send(f"button {n} 1"); send(f"button {n} 0")
        return True
    for sig in ("motion-notify-event","button-press-event","button-release-event","scroll-event"):
        area.connect(sig,event)
    for sig in ("key-press-event","key-release-event"): win.connect(sig,event)
    q=queue.Queue(maxsize=1)
    def reader():
        try:
            while True: q.put(receive())
        except Exception as e: q.put(e)
    threading.Thread(target=reader,daemon=True).start()
    pending=False
    failed=[]
    def refresh():
        nonlocal active,pending,target,last_frame,focused,tracked,has_clip
        if stop.exists(): Gtk.main_quit(); return False
        if hide.exists():
            hide.unlink(missing_ok=True)
            hide_viewer()
        if show.exists():
            show.unlink(missing_ok=True)
            if collapsed: set_preview(True)
            win.show()
            win.deiconify()
            win.present()
            print("Viewer presented",flush=True)
        if stopped: return True
        if proc.poll() is not None:
            failed.append("Session ended. See "+log.name)
            Gtk.main_quit(); return False
        if not q.empty():
            buf=q.get()
            if isinstance(buf,Exception):
                failed.append(str(buf)); Gtk.main_quit(); return False
            if buf[0]=="clip":
                clipboard.reply(*buf[1:])
                return True
            target,focused,tracked,has_clip,note,buf=buf
            last_frame=time.monotonic()
            if mode=="start" and note.startswith("\x01"):
                if win.get_mapped() and win.is_active() and not collapsed and control.get_active():
                    release()
                    clipboard.sync.set_active(False)
                    login.show(note[1:])
                else:
                    send("login "+note[1:]+" -")
                    notify("Enable Control session and click Sign In again")
            elif mode=="start": feedback(note)
            render=not collapsed and win.get_mapped()
            if managed and not active: (directory/"ready").touch()
            if render or (managed and preview.waiting):
                pix=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(buf),GdkPixbuf.Colorspace.RGB,False,8,W,H,W*3)
                if managed and preview.waiting: preview.deliver(pix,GdkPixbuf)
            if render:
                width,height,_,_=fit()
                if (width,height)!=(W,H):
                    pix=pix.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)
                pic.set_from_pixbuf(pix)
            pending=False
            active=True
        update()
        visible=win.get_mapped() and not win.get_window().get_state() & Gdk.WindowState.ICONIFIED
        if not pending:
            if (managed and (not active or preview.waiting)) or (visible and (not collapsed or time.monotonic()-last_frame>.20)):
                selected=feedback.selected() if mode=="start" else ""
                send("frame "+(selected or ""))
                pending=True
        return True
    GLib.timeout_add(90,refresh)
    if managed and os.getenv("RI_VIEW")=="hidden":
        layout.show_all()
    else: win.show_all()
    if mode=="demo" and os.getenv("LAB_UI_CHECK")=="1":
        def test_position():
            if not control.is_sensitive(): return True
            box=control.get_allocation()
            pos=control.translate_coordinates(win,box.width//2,box.height//2)
            Path("logs/control-position").write_text("%d %d"%pos)
            return False
        GLib.timeout_add(100,test_position)
    Gtk.main()
    login.cancel()
    if failed:
        if display=="x11" and not active:
            save_display("wayland")
            print("Xvfb failed to start. Next launch restored to Wayland.",file=sys.stderr)
        sys.exit(failed[0])

def shutdown():
    if proc.stdin.closed: return
    try:
        send("quit")
        proc.stdin.close()
    except (BrokenPipeError,OSError): pass
    # Closing the read end also releases an unfinished frame write.
    proc.stdout.close()
    try: proc.wait(timeout=5)
    except sp.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGTERM)
        try: proc.wait(timeout=3)
        except sp.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            proc.wait()

try:
    if mode=="check": check()
    else: gui()
finally:
    shutdown()
    stop.unlink(missing_ok=True)
    log.close()
    if managed:
        for f in ("visible","ready"): (directory/f).unlink(missing_ok=True)
        Path(ss.endpoint(sid)).unlink(missing_ok=True)
