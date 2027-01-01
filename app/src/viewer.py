#!/usr/bin/python3
"""Local, fixed-frame viewer. Only input events over this window can go inward."""
import fcntl, os, sys, subprocess as sp, time, signal, threading, queue, hashlib
from pathlib import Path
import resolution
mode=sys.argv[1]
os.umask(0o077)
managed="RI_SESSION_ID" in os.environ
if not managed and mode in ("start","demo") and Path("state-path").exists():
    os.execv("./desktop",["desktop",mode])
directory=Path("logs")
if managed:
    import sessions as ss
    sid=ss.validate(os.environ["RI_SESSION_ID"])
    gate=ss.inherited_slot()
    ss.stable_idle()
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
        for fd in gate:os.set_inheritable(fd,True)
        os.set_inheritable(lock.fileno(),True)
        os.environ["RI_VIEW"]="show" if (directory/"visible").exists() else "hidden"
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
normal_mode=managed and mode=="start" and ss.normal_mode()
if mode=="start":
    from catalog import Registry
    registry=Registry(Path(Path("state-path").read_text())/"catalog",
                      ss.options(sid) if managed else None, managed and sid!=ss.DEFAULT)
    #%special
    from client_menu import effective_client
    client=effective_client(ss.options(sid),registry.rows(),normal_mode) if managed else "sober"
    if normal_mode and client=="none":
        print("Normal requires approved Cordial. Use Manager → App library, then restart.",flush=True)
    has_sober=not normal_mode and "sober" in registry.rows() and sp.run([sys.executable,"-B","dependencies.py","sober"],
                       stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0
    os.environ["RI_CLIENT"]="none" if client=="sober" and not has_sober else client
    if client=="sober" and has_sober and "org.vinegarhq.Sober" in sp.check_output(["flatpak","ps","--columns=application"],text=True).splitlines():
        sys.exit("Close your normal Sober session before using start. It was left untouched.")
    #%end
display_file=((ss.root(sid) if managed else registry.root.parent)/"session-display" if mode=="start" else directory/"demo-display")
display,geometry=resolution.load(display_file)
if normal_mode:
    import xvfb
    xvfb.require()
    (display,geometry),reason=resolution.normal_display(ss.BASE/"backend")
    print("Normal backend selection: "+reason,flush=True)
if managed and mode=="demo":
    geometry=resolution.load(ss.root(sid)/"session-display")[1]
W,H=resolution.PRESETS[geometry]
def save_display(backend,size):
    name=resolution.encode(backend,size)
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w",dir=display_file.parent,delete=False) as f: f.write(name)
    os.replace(f.name,display_file)
from diagnostics import Recorder
log=Recorder(directory,display,geometry) if mode=="start" else open(directory/(mode+"-session.log"),"w")
#%special
if mode=="start":
    from catalog import approved
    if approved(registry.rows().get(client,{})):log.track_fps(client)
#%end
def keyboard_layout():
    if mode not in ("start","demo"): return "us"
    try:
        import gi
        gi.require_version("Gdk","3.0")
        from gi.repository import Gdk
        display=Gdk.Display.get_default()
        if display is not None:
            keymap=Gdk.Keymap.get_for_display(display)
            result=keymap.translate_keyboard_state(12,Gdk.ModifierType.SHIFT_MASK,0)
            if result[0] and result[1]==Gdk.KEY_sterling: return "gb"
    except (ImportError,ValueError,AttributeError,TypeError): pass
    return "us"
# Keep the startup reservation in the trusted launcher until bwrap takes over.
proc=sp.Popen(["bash","src/sandbox",mode],pass_fds=(lock.fileno(),),env=dict(os.environ,RI_PRIVATE_DISPLAY=display,RI_GEOMETRY=geometry,RI_KEYBOARD=keyboard_layout(),RI_NORMAL="1" if normal_mode else "0",RI_NORMAL_AUTOMATION="1" if normal_mode else "0",RI_DEV_THEME=resolution.theme(ss.options(sid)) if managed and ss.MULTI_SESSION else ""),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE if mode=='start' else log,start_new_session=True)
if mode=='start':log.start(proc)
def send(msg):
    proc.stdin.write((msg+"\n").encode("ascii"))
    proc.stdin.flush()
def receive():
    header=proc.stdout.read(256) if mode in ("start","demo") else b""
    if header[:4]==b"\xff\xff\xff\xfe":
        size=int.from_bytes(header[4:8],"big")
        if size>256*(33+24*24*4):raise ValueError("Invalid dashboard size")
        data=proc.stdout.read(size)
        if len(data)!=size:raise ValueError("Truncated dashboard")
        return ("apps",data)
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
    #%special
    send("settings-test")
    send("frame")
    receive()
    print("PASS private settings launch. See "+log.name,flush=True)
    #%end

def gui():
    import gi
    gi.require_version("Gtk","3.0")
    gi.require_version("Gdk","3.0")
    from gi.repository import Gtk,Gdk,GdkPixbuf,GLib
    GLib.set_prgname("io.local.RevolutionIsolated")
    GLib.set_application_name("Prism Isolator")
    try: Gtk.Window.set_default_icon_from_file(str(Path(__file__).resolve().parent.parent/"icon.png"))
    except GLib.Error: Gtk.Window.set_default_icon_name("io.local.RevolutionIsolated")
    win=Gtk.Window(title="Prism Isolator  ·  "+mode)
    if managed:
        from appearance import Appearance
        appearance=Appearance(win,ss.STATE)
        win.connect("map",lambda *_:appearance.reload())
    show=directory/"show-request"
    hide=directory/"hide-request"
    if managed:
        preview=ss.Preview(sid,GLib)
    #%special
    full_preview=ss.FullPreview(sid,GLib) if managed else None
    #%end
    if managed:
        def visibility(*_):
            marker=directory/"visible"
            if win.get_visible(): marker.touch()
            else: marker.unlink(missing_ok=True)
        win.connect("notify::visible",visibility)
    win.set_title("Prism Isolator" + ("  ·  "+name if managed else "") + ("  ·  Demo" if mode=="demo" else ""))
    monitor=Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
    work=monitor.get_workarea()
    initial=(min(1510,max(780,work.width-62)),min(800,max(460,work.height-92)))
    win.set_default_size(*initial)
    layout=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    win.add(layout)
    from sidebar import Apps,heading
    keybar=Gtk.Box(spacing=7,margin=10)
    layout.pack_start(keybar,False,False,0)
    layout.pack_start(Gtk.Separator(),False,False,0)
    body=Gtk.Box()
    layout.pack_start(body,True,True,0)
    side=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=11,margin=15)
    side.set_size_request(256,-1)
    body.pack_start(side,False,False,0)
    body.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,0)
    title=heading(name if managed else "Private session")
    title.set_ellipsize(3)
    title.set_max_width_chars(24)
    side.add(title)
    control=Gtk.ToggleButton(label="Enable control")
    control.set_can_focus(False)
    style=Gtk.CssProvider()
    style.load_from_data(b"button:checked {background-image:none;background-color:#176949;color:white;border-color:#105239;font-weight:bold; text-shadow:none;}")
    control.get_style_context().add_provider(style,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    control.set_size_request(-1,48)
    control.set_always_show_image(True)
    control.set_image(Gtk.Image.new_from_icon_name("input-keyboard-symbolic",Gtk.IconSize.BUTTON))
    control.set_tooltip_text("Use your keyboard and pointer in the private display. Control turns off when you leave this viewer.")
    side.add(control)
    side.add(Gtk.Separator())
    status=Gtk.Label(label="Starting…",xalign=0,ellipsize=3)
    footer=Gtk.Box(spacing=8,margin_start=14,margin_end=12,margin_top=7,margin_bottom=7)
    layout.pack_end(footer,False,False,0)
    footer.pack_start(status,True,True,0)
    focused=tracked=""
    active=False
    stopped=False
    collapsed=False
    target=0
    last_frame=0.
    physical={}
    has_clip=False
    notice=["",0.]
    def notify(msg):
        notice[:]=[msg,time.monotonic()+3.]
    #%special
    from signin_browser import Login
    login=Login(win,send,notify)
    cancel_login=Gtk.Button(label="Cancel sign-in")
    cancel_login.connect("clicked",lambda *_:login.abort())
    cancel_login.set_no_show_all(True)
    footer.add(cancel_login)
    #%end
    close_viewer=Gtk.Button(label="Close viewer")
    close_viewer.connect("clicked",lambda *_:win.close())
    close_viewer.set_tooltip_text("Leave the session running in the background")
    footer.add(close_viewer)
    #%special
    login_hint_shown=False
    if mode=="start" and managed:
        from quick_login import show as quick_login_notice,mark_pending,is_pending
    #%end
    if mode=="start":
        #%special
        from client_menu import attach
        update_client=attach(win,side,registry,client,has_sober,
            lambda:ss.atomic(directory/"restart-request",resolution.encode(display,geometry)),normal_mode)
        fps_label=Gtk.Label(label=log.fps_text(),xalign=0)
        fps_label.set_tooltip_text("Cordial game runtime presents averaged over about 30 seconds, including idle time. Viewer refresh and monitor refresh are separate.")
        side.add(fps_label)
        #%end
        feedback=Apps(side,registry,send,notify,normal_mode)
    side.add(Gtk.Separator())
    clipbox=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
    if not normal_mode:side.pack_end(clipbox,False,False,0)
    def available():
        return bool(active and target and proc.poll() is None and win.get_mapped()
                    and win.is_active() and not (win.get_window().get_state() & Gdk.WindowState.ICONIFIED)
                    and time.monotonic()-last_frame<.8)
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
    #%special
    from catalog import REV,approved_revolution
    fresh=Gtk.CheckButton(label="Close Sober before next F1")
    fresh.set_no_show_all(True)
    fresh.set_can_focus(False)
    fresh.set_tooltip_text("Use at the menu. Ask this session’s Sober to quit, wait for exit, then send F1 to Revolution once. Keep the viewer active.")
    side.add(fresh)
    def restart_key():
        if mode!="start" or "sober" not in feedback.rows or "sober" not in feedback.records:return
        for key,row in feedback.rows.items():
            if (key in feedback.records and route.get_active_id() in ("session",key)
                    and approved_revolution(row)):
                return key
    route.connect("changed",lambda *_:fresh.set_active(False))
    #%end
    def focused_keys():
        choice=route.get_active_id()
        #%special
        # A passive root grab hides the release from the focused recorder.
        # Use the normal down/up path only when that verified client has focus.
        if choice=="session" and mode=="start" and focused:
            row=feedback.rows.get(focused,{})
            return approved_revolution(row)
        #%end
        return choice=="focus"
    #%special
    repeat_marker=directory.parent/"toolbar-single-tap"
    repeat=Gtk.CheckButton(label="Double-tap Revolution F-keys")
    repeat.set_active(not repeat_marker.exists())
    repeat.set_tooltip_text("Toolbar only, when Revolution is selected or already focused in Session hotkeys. "
                            "If Revolution recognises both taps, a toggle may run twice.")
    retry=0

    def cancel_repeat(*_):
        nonlocal retry
        if retry:
            GLib.source_remove(retry)
            retry=0

    def repeat_changed(button):
        cancel_repeat()
        try:
            if button.get_active():repeat_marker.unlink(missing_ok=True)
            else:ss.atomic(repeat_marker,"1")
        except OSError:notify("Could not save toolbar tap preference")

    if mode=="start":
        if not normal_mode:side.add(repeat)
        repeat.connect("toggled",repeat_changed)
        route.connect("changed",cancel_repeat)
        win.connect("destroy",cancel_repeat)
        win.connect("notify::is-active",cancel_repeat)
        win.connect("unmap",cancel_repeat)

    def revolution_route():
        selected=route.get_active_id()
        key=focused if selected=="session" else selected
        if (mode=="start" and key in feedback.records and
                approved_revolution(feedback.rows.get(key,{}))):
            return key

    def toolbar_tap(button,number):
        nonlocal retry
        cancel_repeat()
        key=revolution_route()
        initial=(route.get_active_id(),target)
        single_start=number==1 and fresh.get_active()
        tap(button,number)
        if not (available() and repeat.get_active() and key and not single_start):return

        def second():
            nonlocal retry
            retry=0
            if (available() and repeat.get_active() and initial==(route.get_active_id(),target)
                    and revolution_route()==key and not (number==1 and fresh.get_active())):
                tap(button,number)
            return False

        retry=GLib.timeout_add(400,second)
    #%end
    def tap(b,number):
        if available():
            #%special
            if number==1 and fresh.get_active():
                fresh.set_active(False)
                key=restart_key()
                if key:send(f"fresh {key} {target}")
                else:notify("F1 cancelled · app changed")
                return
            #%end
            if focused_keys(): send(f"fn {number} tap {target}")
            elif route.get_active_id()=="session": send(f"hotkey {number} {target}")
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
            #%special
            b.connect("clicked",toolbar_tap if mode=="start" else tap,number)
            #%generic b.connect("clicked",tap,number)
            #%end
            group.pack_start(b,True,True,0)
    from clipboard_actions import ClipboardActions
    clipboard=ClipboardActions(clipbox,send,lambda:target if available() and has_clip else 0,notify,
                               control.get_active,directory.parent/"clipboard-off" if managed and not normal_mode else None)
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
    body.pack_start(canvas,True,True,0)
    #%special
    setup_mask=Gtk.EventBox()
    setup_mask.get_style_context().add_class("prism-setup")
    provider=Gtk.CssProvider()
    provider.load_from_data(b".prism-setup { background-color: #454545; color: #ffffff; }")
    setup_mask.get_style_context().add_provider(provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    setup_content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
    setup_content.set_halign(Gtk.Align.CENTER)
    setup_content.set_valign(Gtk.Align.CENTER)
    setup_title=Gtk.Label(label="Running setup")
    setup_phase=Gtk.Label()
    setup_bar=Gtk.ProgressBar()
    setup_bar.set_size_request(260,-1)
    for widget in (setup_title,setup_phase,setup_bar):setup_content.add(widget)
    setup_mask.add(setup_content)
    canvas.add_overlay(setup_mask)
    setup_mask.show_all()
    setup_mask.hide()
    setup_mask.set_no_show_all(True)
    #%end
    def fit():
        w,h=area.get_allocated_width(),area.get_allocated_height()
        width=max(1,min(w,h*W//H))
        height=max(1,min(h,w*H//W))
        return width,height,(w-width)//2,(h-height)//2
    # The private app may grab and warp its own pointer after button 3 goes
    # down. Anchor motion in the viewer, never against the guest's cursor.
    drag=None
    def drag_motion(e,rect):
        nonlocal drag
        old,ax,ay,px,py=drag
        if old!=rect:
            # A resize moved or rescaled the image under the user's hand.
            drag=(rect,e.x,e.y,0,0)
            return
        w,h=rect[:2]
        u,v=round((e.x-ax)*W/w),round((e.y-ay)*H/h)
        if (u,v)!=(px,py):
            send(f"relative {u-px} {v-py}")
            drag=(rect,ax,ay,u,v)
    def release(*_):
        nonlocal target,drag
        drag=None
        target=0
        #%special
        fresh.set_active(False)
        #%end
        clipboard.cancel()
        keybar.set_sensitive(False)
        physical.clear()
        if not stopped and proc.poll() is None: send("release")
        control.set_active(False)
        return False
    def changed(b):
        nonlocal drag
        if b.get_active(): area.grab_focus()
        else:
            drag=None
            physical.clear()
            clipboard.cancel()
            if not stopped and proc.poll() is None: send("release")
        update()
    def update():
        enabled=available()
        running=active and not stopped
        status_text="Stopped" if stopped else "Starting…" if not running else (
            "Running  ·  Preview hidden" if collapsed else
            "Running  ·  Keyboard and pointer enabled" if control.get_active() else "Running  ·  Keyboard and pointer locked")
        #%special
        if mode=="start":
            update_client()
            rate=log.fps_text()
            if fps_label.get_text()!=rate:fps_label.set_text(rate)
        can_restart=bool(restart_key())
        fresh.set_visible(can_restart)
        fresh.set_sensitive(enabled)
        if not enabled or not can_restart:fresh.set_active(False)
        cancel_login.set_visible(login.current is not None)
        if login.current:
            remaining=max(0,int(login.current.deadline-time.monotonic()))
            status_text=f"Waiting for browser · {remaining}s"
        #%end
        if time.monotonic()<notice[1]: status_text=notice[0]
        text="Control on  ·  Release" if control.get_active() else "Control off  ·  Enable"
        if control.get_label()!=text: control.set_label(text)
        css=control.get_style_context()
        if css.has_class("suggested-action")==control.get_active():
            (css.remove_class if control.get_active() else css.add_class)("suggested-action")
        clipboard.update()
        if status.get_text()!=status_text:
            status.set_text(status_text)
            status.set_tooltip_text(status_text)
        name=feedback.names.get(focused) if mode=="start" else None
        hint=("Send once to "+(name or "the focused private app")) if enabled else "No active private window"
        if mode=="start" and route_names!=feedback.names: routes()
        if enabled and route.get_active_id()=="session": hint="Private shortcuts"
        elif enabled and route.get_active_id()!="focus": hint="Focused  ·  "+(name or "Private window")
        if running and not has_clip: hint="Clipboard unavailable"
        if keyhint.get_text()!=hint: keyhint.set_text(hint)
        for button,can in ((control,running),(keybar,enabled)):
            if button.get_sensitive()!=can: button.set_sensitive(can)
        if mode=="start": feedback.state(running,focused)
    control.connect("toggled",changed)
    win.connect("focus-out-event",release)
    def lost_pointer(*_):
        if drag is not None:release()
        return False
    area.connect("grab-broken-event",lost_pointer)
    area.connect("unmap",lost_pointer)
    def hide_viewer(*_):
        release()
        #%special
        # An approved sign-in must survive the user switching to the browser.
        # Never leave an unanswered consent dialog active behind a hidden viewer.
        if login.dialog: login.abort()
        #%end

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
    hint_css=Gtk.CssProvider()
    hint_css.load_from_data(b".control-hint { box-shadow: inset 0 0 0 3px #ffad33; }")
    control.get_style_context().add_provider(hint_css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    highlight_until=0.
    def clear_control_hint():
        if time.monotonic()<highlight_until:return True
        control.get_style_context().remove_class("control-hint")
        return False
    def event(widget,e):
        #%special
        if setup_mask.get_visible():return True
        #%end
        nonlocal drag,highlight_until
        if not control.get_active() and e.type==Gdk.EventType.BUTTON_PRESS and widget is area:
            settings=control.get_settings()
            if settings and settings.get_property("gtk-enable-animations"):
                if time.monotonic()>=highlight_until:
                    GLib.timeout_add(100,clear_control_hint)
                highlight_until=time.monotonic()+.65
                control.get_style_context().add_class("control-hint")
            return True
        if not (control.get_active() and win.is_active()):
            lost_pointer()
            return False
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
                    direct=focused_keys()
                    #%special
                    if number==1 and fresh.get_active():direct=False
                    #%end
                    if not direct:
                        physical[code]=0
                        tap(None,number)
                    else:
                        physical[code]=number
                        send(f"fn {number} down {target}")
            else:
                send("kbd %d %d %d %d"%(code,e.type==E.KEY_PRESS,e.keyval,int(e.state)&143))
        else:
            # Map to the pixels already on screen, including during a resize.
            shown=pic.get_pixbuf()
            if shown is None:
                lost_pointer()
                return False
            width,height=shown.get_width(),shown.get_height()
            left,top=pic.translate_coordinates(area,0,0) or fit()[2:]
            inside=left<=e.x<left+width and top<=e.y<top+height
            rect=(width,height,left,top)
            if e.type not in (E.MOTION_NOTIFY,E.BUTTON_PRESS,E.BUTTON_RELEASE,E.SCROLL):
                return True  # ignore duplicate double/triple click notifications
            if drag is not None:
                # GTK's normal implicit drag continues across the letterbox.
                if e.type==E.MOTION_NOTIFY:
                    if not (e.state & Gdk.ModifierType.BUTTON3_MASK):
                        lost_pointer()
                    else:drag_motion(e,rect)
                    return True
                if e.type==E.BUTTON_RELEASE and e.button==3:
                    drag_motion(e,rect)
                    drag=None
                elif e.type==E.BUTTON_PRESS and e.button==3:return True
            else:
                if e.type==E.BUTTON_RELEASE and e.button==3:return True
                if not inside and e.type!=E.BUTTON_RELEASE: return True
                if inside: send("move %d %d"%((e.x-left)*W/width,(e.y-top)*H/height))
                if e.type==E.BUTTON_PRESS and e.button==3:
                    drag=(rect,e.x,e.y,0,0)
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
    #%special
    # Keep window matching independent of frame capture when the viewer is hidden.
    from startup import read as startup_setting
    if mode=="start" and (client not in ("sober","none") or managed and startup_setting(ss.options(sid)) is not None):
        def match_tick():
            if proc.poll() is not None:return False
            try:send("match")
            except OSError:return False
            return True
        GLib.timeout_add(600,match_tick)
    #%end
    def viewer_visible():
        return win.get_mapped() and not win.get_window().get_state() & Gdk.WindowState.ICONIFIED

    def refresh():
        nonlocal active,pending,target,last_frame,focused,tracked,has_clip
        #%special
        nonlocal login_hint_shown
        #%end
        if stop.exists(): Gtk.main_quit(); return False
        restart=directory/"restart-request"
        if managed and mode=="start" and restart.exists():
            try:
                new=resolution.decode(restart.read_bytes().decode("ascii"))
            except ValueError:
                restart.unlink(missing_ok=True)
            else:
                release()
                #%special
                login.cancel()
                #%end
                (directory/"ready").unlink(missing_ok=True)
                shutdown()
                log.close()
                if not normal_mode:save_display(*new)
                restart.unlink(missing_ok=True)
                relaunch()
        if hide.exists():
            hide.unlink(missing_ok=True)
            hide_viewer()
        if show.exists():
            show.unlink(missing_ok=True)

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
            if buf[0]=="apps":
                if mode=="start": feedback.snapshot(buf[1])
                return True
            if buf[0]=="clip":
                clipboard.reply(*buf[1:])
                return True
            target,focused,tracked,has_clip,note,buf=buf
            last_frame=time.monotonic()
            #%special
            phase=note[1:] if mode=="start" and note.startswith("\x03") else ""
            if phase and not setup_mask.get_visible():release()
            setup_mask.set_visible(bool(phase))
            side.set_sensitive(not phase)
            keybar.set_sensitive(not phase)
            if phase:
                failed_setup=phase.startswith("Failed")
                setup_title.set_text("Setup failed" if failed_setup else "Running setup")
                setup_phase.set_text(phase)
                setup_bar.set_visible(not failed_setup)
                if not failed_setup:setup_bar.pulse()
            elif mode=="start" and managed and note=="\x04":
                if not login_hint_shown:mark_pending(directory)
            elif mode=="start" and note.startswith("\x01"):
                if win.get_mapped() and win.is_active() and not collapsed and control.get_active():
                    release()

                    login.show(note[1:])
                else:
                    send("login "+note[1:]+" -")
                    notify("Enable Control session and click Sign In again")
            elif mode=="start" and note.startswith("\x02"):
                import presets
                if presets.valid(note[1:]):
                    if win.get_mapped() and win.is_active() and not collapsed and control.get_active():
                        release()
                        presets.choose(win,note[1:],send,notify,name if managed else "Default")
                    else:
                        send("preset "+note[1:]+" -")
                        notify("Enable control and choose Import Preset again")
            elif mode=="start": feedback(note)
            #%generic if mode=="start": feedback(note)
            #%end
            render=not collapsed and viewer_visible()
            if managed and not active: (directory/"ready").touch()
            #%special
            if full_preview:full_preview.deliver(buf,W,H)
            #%end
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
        visible=viewer_visible()
        if visible:update()
        #%special
        if (visible and win.is_active() and mode=="start" and managed and not login_hint_shown
                and is_pending(directory)):
            release()
            login_hint_shown=quick_login_notice(win,directory)
        #%end
        if not pending:
            capture_pending=managed and (not active or preview.waiting)
            #%special
            capture_pending=capture_pending or bool(full_preview and full_preview.waiting)
            #%end
            if capture_pending or (visible and (not collapsed or time.monotonic()-last_frame>.20)):
                #%special
                if full_preview:full_preview.begin_frame()
                #%end
                send("frame")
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
    clipboard.cancel()
    #%special
    login.cancel()
    #%end
    if failed:
        if display=="x11" and not active:
            save_display("wayland",geometry)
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
