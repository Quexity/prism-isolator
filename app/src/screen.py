"""Private session end of the local viewer. Private pipes and explicit text selections only."""
import ctypes as c
import os, sys, time, threading, subprocess as sp
from PIL import ImageGrab, ImageDraw

mode=sys.argv[1]
if (os.getenv("LAB_PRIVATE")!="1" or os.getenv("DISPLAY")!=":83" or
    os.readlink("/proc/self/ns/net")==os.getenv("OUTER_NETWORK") or
    any(os.path.exists(p) for p in ("/dev/input","/dev/uinput","/tmp/.X11-unix/X0"))):
    sys.exit("Missing private display")
x=c.CDLL("libX11.so.6")
t=c.CDLL("libXtst.so.6")
x.XOpenDisplay.restype=c.c_void_p
d=c.c_void_p(x.XOpenDisplay(b":83"))
if not d: sys.exit("No private X connection")
root=x.XDefaultRootWindow(d)
from resolution import PRESETS
W,H=PRESETS[os.environ["RI_GEOMETRY"]]
keys=set()
buttons=set()
def send(kind,num,down):
    held=keys if kind=="key" else buttons
    f=t.XTestFakeKeyEvent if kind=="key" else t.XTestFakeButtonEvent
    if not down and num not in held: return
    (held.add if down else held.discard)(num)
    f(d,num,int(down),0)
from function_keys import FunctionKeys
fn=FunctionKeys(x,d,root,keys,send)
from private_clip import Bridge,MAX
import base64
bridge=Bridge(fn)
from keyboard import Keyboard
keyboard=Keyboard(fn)
def transfer(args):
    if len(args) not in (3,4): return
    op,expected,ident=args[:3]
    if len(ident)!=16 or not all(i in "0123456789abcdef" for i in ident): return
    ok=False
    reply=b""
    try:
        if op=="shortcut" and len(args)==3:
            ok,reply=bridge.copy_shortcut(int(expected))
        elif op=="copy" and len(args)==3:
            ok,reply=bridge.run(op,int(expected),b"")
        elif op=="paste" and len(args)==4 and len(args[3])<=4*((MAX+2)//3):
            ok,reply=bridge.run(op,int(expected),base64.b64decode(args[3],validate=True))
    except Exception:
        ok,reply=False,b""
    header=b"\xff"*4+ident.encode("ascii")+bytes([int(ok)])+len(reply).to_bytes(2,"big")
    sys.stdout.buffer.write(header.ljust(256,b"\0")+reply)
    sys.stdout.buffer.flush()
def reset():
    keyboard.clear()
    fn.physical.clear()
    for k in keys.copy(): send("key",k,False)
    for b in buttons.copy(): send("button",b,False)
    x.XFlush(d)
def frame(selected=""):
    pic=ImageGrab.grab(xdisplay=":83")
    if pic.mode!="RGB":
        pic=pic.convert("RGB")
    if pic.size!=(W,H): raise RuntimeError("Unexpected desktop dimensions")
    a,b=c.c_ulong(),c.c_ulong()
    u,v,i,j,m=(c.c_int() for _ in range(5))
    x.XQueryPointer(d,root,*(c.byref(k) for k in (a,b,u,v,i,j,m)))
    px,py=u.value,v.value
    ImageDraw.Draw(pic).polygon([(px,py),(px+3,py+16),(px+7,py+10),(px+15,py+9)],fill="white",outline="black")
    if mode in ("start","demo"):
        if mode=="start": dashboard.snapshot(sys.stdout.buffer)
        note=tasks.message.encode("utf8") if mode=="start" else b""
        #%special
        if mode=="start": note=(b"\x03"+tasks.setup.encode("utf8")) if tasks.setup else (login and login.poll()) or presets.poll() or (b"\x04" if tasks.quick_login else note)
        #%end
        target=fn.target()
        focused=tracked=""
        if mode=="start":
            for key,ids in dashboard.groups.items():
                if key==selected:tracked=key
                if target in ids:focused=key
        data=target.to_bytes(4,"big")+focused.encode("ascii").ljust(32,b"\0")+tracked.encode("ascii").ljust(32,b"\0")
        sys.stdout.buffer.write(data+bytes([int(bridge.enabled)])+note[:187].ljust(187,b"\0"))
    sys.stdout.buffer.write(pic.tobytes())
    sys.stdout.buffer.flush()
from tasks import Tasks
if mode!="start":
    sp.Popen(["glxgears","-geometry","480x320+190+160"],stdin=sp.DEVNULL,stdout=sp.DEVNULL)
    time.sleep(.7)
    if mode=="demo" and os.path.exists("/lab/monitor.py") and os.getenv("LAB_UI_CHECK")=="1":
        sp.Popen(["python3","-u","/lab/monitor.py"],stdin=sp.DEVNULL,stdout=sys.stderr)
else:
    sp.run(["xsetroot","-solid","#172437"])
    sp.run(["xset","s","off"])
    tasks=Tasks()
    from dashboard import Dashboard
    dashboard=Dashboard(bridge,tasks)
    #%special
    import client_port
    client_port.serve(dashboard)
    from startup import Startup
    startup=Startup(tasks)
    import presets
    from signin_requests import Requests
    try: login=Requests(tasks)
    except OSError: login=None
    #%end
print("Viewer channel ready",file=sys.stderr)
try:
    for line in sys.stdin:
        for p in sys.argv[2:]: os.kill(int(p),0)
        cmd,*args=line.split()
        if cmd=="quit": break
        #%special
        if mode=="start" and cmd=="match":
            try:
                client_port.match_window(dashboard)
                if not startup.done:startup.tick(dashboard,fn)
            except (OSError,ValueError,KeyError,RuntimeError):
                pass
            continue
        if mode=="start" and cmd in ("fn","hotkey","target","fresh","kbd","button","close","open","focus"):
            startup.done=True
        if mode=="start" and dashboard.pending and (
            (cmd=="target" and args[1:2]==["1"]) or (cmd in ("fn","hotkey") and args[:1]==["1"])):
            continue
        if mode=="start" and cmd not in ("frame","clip","move","fresh"):
            dashboard.cancel()
        if cmd=="fresh" and mode=="start" and len(args)==2:
            try:dashboard.fresh_start(args[0],int(args[1]))
            except Exception:
                dashboard.cancel()
                tasks.report("Private app verification failed. F1 cancelled.")
            continue
        if cmd=="preset":
            try:
                if mode=="start" and len(args)==2:presets.deliver(*args)
            finally:del args,line
            continue
        if cmd=="login":
            try:
                if mode=="start" and login and len(args)==2: login.deliver(*args)
            finally: del args,line
            continue
        #%end
        if cmd=="frame": frame(args[0] if args else "")
        elif cmd=="release": reset()
        elif cmd=="clip" and mode in ("demo","start"):
            transfer(args)
            del args,line
        elif cmd=="target" and mode=="start" and len(args)==3:
            try: tasks.route_key(args[0],int(args[1]),int(args[2]),fn,dashboard)
            except Exception: tasks.report("Could not route shortcut to that app")
        elif cmd=="hotkey" and len(args)==2 and mode in ("start","demo"):
            fn.shortcut(int(args[0]),int(args[1]))
        elif cmd=="fn" and mode in ("start","demo") and len(args)==3:
            fn.handle(int(args[0]),args[1],int(args[2]))
        elif cmd=="relative" and len(args)==2:
            if 3 in buttons:
                dx,dy=map(int,args)
                if -W<=dx<=W and -H<=dy<=H and (dx or dy):
                    t.XTestFakeRelativeMotionEvent(d,dx,dy,0)
        elif cmd=="move" and 3 not in buttons:
            u,v=map(int,args)
            t.XTestFakeMotionEvent(d,0,max(0,min(W-1,u)),max(0,min(H-1,v)),0)
        elif cmd=="kbd" and len(args)==4: keyboard.handle(*map(int,args))
        elif cmd in ("key","button"):
            if mode=="demo" and os.getenv("LAB_UI_CHECK")=="1":
                print("test-event",cmd,file=sys.stderr)
            num,down=map(int,args)
            if (8<=num<=255 if cmd=="key" else 1<=num<=7): send(cmd,num,down)
        elif cmd in ("focus","close") and mode=="start" and len(args)==1: dashboard.action(cmd,args[0])
        elif cmd=="open" and mode=="start" and len(args)==1: tasks.request(cmd,args[0])
        #%special
        elif cmd=="settings-test" and mode=="check":
            sp.run(["bash","/lab/settings-test"],stdin=sp.DEVNULL,stdout=sys.stderr,check=True)
        #%end
        x.XFlush(d)
finally:
    reset()
