#!/usr/bin/python3
"""Read-only sample of KDE's Xwayland focus, pointer and the test key/button only."""
import ctypes as c, sys, subprocess, time
x=c.CDLL("libX11.so.6")
x.XOpenDisplay.restype=c.c_void_p
d=c.c_void_p(x.XOpenDisplay(None))
if not d: sys.exit("No host Xwayland probe available")
key=x.XKeysymToKeycode(d,ord("b"))
root=x.XDefaultRootWindow(d)
def state():
    a,b,f=c.c_ulong(),c.c_ulong(),c.c_ulong()
    rx,ry,wx,wy,m,t=(c.c_int() for _ in range(6))
    x.XGetInputFocus(d,c.byref(f),c.byref(t))
    if not x.XQueryPointer(d,root,*(c.byref(i) for i in (a,b,rx,ry,wx,wy,m))):
        raise RuntimeError("host pointer unavailable")
    bits=(c.c_ubyte*32)()
    x.XQueryKeymap(d,bits)
    return (f.value,rx.value,ry.value, bool(m.value&256),bool(bits[key//8] & (1<<(key%8))))
before=state()
p=subprocess.Popen(sys.argv[1:])
n=changes=testdown=0
try:
    while p.poll() is None:
        sample=state()
        changes+=sample!=before
        testdown+=sample[3] or sample[4]
        n+=1
        time.sleep(.025)
finally:
    if p.poll() is None: p.terminate()
    p.wait()
print("Host Xwayland samples",n,"changed from baseline",changes,"test button/key down",testdown,flush=True)
if changes: print("Host activity detected. Repeat while idle to compare.",flush=True)
sys.exit(p.returncode or (3 if changes or not n else 0))
