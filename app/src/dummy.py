#!/usr/bin/python3
import os, subprocess as sp, time, tkinter as tk
from PIL import ImageGrab
from hashlib import sha256
def check(value, what):
    if not value: raise RuntimeError(what)
def run(*a):
    return sp.check_output(a,text=True).strip()
check(os.environ.get("DISPLAY")==":83" and os.getenv("LAB_PRIVATE")=="1"
      and not os.path.exists("/tmp/.X11-unix/X0")
      and not os.path.exists("/dev/input") and not os.path.exists("/dev/uinput"),"not private")
root=tk.Tk(className="LabTarget")
root.title("Private input test")
root.geometry("360x220+120+140")
events=[]
for token in ["KeyPress","KeyRelease","ButtonPress","ButtonRelease"]:
    root.bind("<"+token+">",lambda e,t=token: events.append((t,e.keysym if t.startswith("Key") else e.num)))
def tick(s):
    until=time.monotonic()+s
    while time.monotonic()<until:
        root.update()
        time.sleep(.01)
tick(.4)
win=run("xdotool","search","--onlyvisible","--name","^Private input test$").splitlines()[0]
def xd(*a):
    return run("xdotool",*a)
xd("windowactivate","--sync",win)
tick(.15)
x,y=root.winfo_rootx(),root.winfo_rooty()
def focus():
    check(xd("getactivewindow")==win and xd("getwindowfocus")==win,"lost focus")
def grab(box):
    return ImageGrab.grab(bbox=box,xdisplay=":83").convert("RGB")
focus()
for color in ["#2468ac","#abc123","#a00f41"]:
    root.configure(bg=color)
    tick(.12)
    check(grab((x+100,y+100,x+130,y+130)).getpixel((4,4))==tuple(bytes.fromhex(color[1:])),"pixel mismatch")
print("PASS three known target colors captured from :83",flush=True)
xd("mousemove",str(x+42),str(y+57))
tick(.1)
print("Private cursor",xd("getmouselocation"),flush=True)
xd("mousedown","1")
tick(.2)
xd("mouseup","1")
xd("keydown","b")
tick(.3)
xd("keyup","b")
tick(.12)
focus()
print("Target events",events,flush=True)
check(events==[("ButtonPress",1),("ButtonRelease",1),("KeyPress","b"),("KeyRelease","b")],"incorrect XTEST delivery")
root.destroy()
p=sp.Popen(["glxgears","-geometry","320x320+190+160"],stdout=sp.DEVNULL)
try:
    time.sleep(.6)
    g=xd("search","--onlyvisible","--name","^glxgears$").splitlines()[0]
    xd("windowactivate","--sync",g)
    win=g
    box=dict(v.split("=") for v in xd("getwindowgeometry","--shell",g).splitlines())
    x,y=[int(box[k]) for k in ("X","Y")]
    frames=set()
    for i in range(20):
        time.sleep(.12)
        focus()
        frames.add(sha256(grab((x,y,x+300,y+300)).tobytes()).digest())
    print("Focused GPU dummy, distinct captures",len(frames),"of 20 with no viewer",flush=True)
    check(len(frames)>=15,"stalled rendering")
finally:
    p.terminate()
    p.wait()
print("PASS headless dummy test",flush=True)
