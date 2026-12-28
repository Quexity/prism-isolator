"""The private process reads IDs only. It never accepts a shell command from the viewer."""
import os, re, sys, time, threading, subprocess as sp, queue
from pathlib import Path
from catalog import read_rows, digest, tree_hash, require, clean, box, REV
ROOT=Path("/catalog")
def private_command(key,row):
    item=ROOT/key
    raw=item/"payload"
    kind=row["kind"]
    if key=="sober": return ["bash","/lab/launch","game"],os.environ.copy()
    if kind=="folder": require(tree_hash(item/"project")==row["hash"],"Folder changed since import")
    else: require(digest(raw)==row["hash"],"File changed since import")
    if kind=="flatpak":
        ref=row["ref"]
        env=dict(os.environ,FLATPAK_USER_DIR=str(item/"store"))
        out=sp.run(["flatpak","info","--user","--show-commit",ref],env=env,text=True,capture_output=True,timeout=10)
        require(out.returncode==0 and out.stdout.strip()==row["commit"],"Private Flatpak store or runtime unavailable")
        if ref.split("/")[1]==REV:
            from catalog import TRUSTED
            require(row["hash"] in TRUSTED,"Revolution bundle integrity check failed")
            return ["bash","/lab/launch","macro"],env
        return ["flatpak","run","--user","--sandbox","--no-documents-portal","--no-a11y-bus","--no-session-bus",
                "--socket=x11","--share=ipc","--unshare=network","--nosocket=wayland","--nodevice=all",
                "--env=GDK_BACKEND=x11","--env=QT_QPA_PLATFORM=xcb","--env=XDG_SESSION_TYPE=x11","--unset-env=WAYLAND_DISPLAY",ref],env
    require(kind in ("appimage","deb","py","folder"),"Unknown type")
    sock="/tmp/.X11-unix/X83"
    cmd=box()+["--ro-bind",sock,sock,"--ro-bind",os.environ["XAUTHORITY"],"/private-auth",
        "--setenv","XAUTHORITY","/private-auth","--setenv","DISPLAY",":83","--setenv","GDK_BACKEND","x11",
        "--setenv","QT_QPA_PLATFORM","xcb","--setenv","XDG_SESSION_TYPE","x11",
        "--setenv","DBUS_SESSION_BUS_ADDRESS","unix:path=/run/no-bus",
        "--setenv","DBUS_SYSTEM_BUS_ADDRESS","unix:path=/run/no-system",
        "--ro-bind","/lab/execute.py","/.private-runner"]
    if kind=="folder": cmd+=["--ro-bind",str(item/"project"),"/project"]
    else: cmd+=["--ro-bind",str(raw),"/payload"]
    return cmd+["python3","-I","-B","/.private-runner",kind,row["entry"],str(row.get("offset",0)),*row.get("args",[])],os.environ.copy()

def windows():
    s=sp.check_output(["xprop","-root","_NET_CLIENT_LIST"],text=True,timeout=3)
    return {int(w,16) for w in re.findall("0x[0-9a-fA-F]+",s) if int(w,16)}
class Tasks:
    def __init__(self):
        self.commands=queue.Queue(maxsize=32)
        self.running={};self.ids={};self.classes={};self.message="Private display ready"
        for key,row in read_rows(ROOT).items():
            if row["auto"]: self.request("open",key)
        threading.Thread(target=self.loop,daemon=True).start()
    def report(self,text):
        self.message=clean(text)[:100]
        print(self.message,file=sys.stderr,flush=True)
    def request(self,action,key):
        try: self.commands.put_nowait((action,key))
        except queue.Full: self.report("Pending requests full")
    def loop(self):
        while True:
            action,key=self.commands.get()
            try:
                rows=read_rows(ROOT)
                if key not in rows: continue
                row=rows[key]
                if action=="focus": self.focus(key)
                elif action=="open": self.open(key,row)
            except Exception as e:
                self.report("Cannot complete app request. "+str(e))
    def focus(self,key):
        current=self.ids.get(key,set()) & windows()
        if key in self.classes:
            out=sp.run(["xdotool","search","--class",self.classes[key]],capture_output=True,text=True,timeout=2)
            candidates={int(v) for v in out.stdout.split() if v.isdecimal()} & windows()
            if candidates: current=candidates
        if not current:
            self.report("No window tracked. Enable Control session and click the private window.")
            return
        wid=max(current)
        sp.run(["xdotool","windowactivate",str(wid)],timeout=3,check=True,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        for _ in range(20):
            if sp.check_output(["xdotool","getactivewindow"],text=True,timeout=2).strip()==str(wid): break
            time.sleep(.05)
        else: raise RuntimeError("Private window did not gain focus")
        self.report("Focused private window "+str(wid))
    def watch(self,key,p,name):
        reason=""
        for line in iter(lambda:p.stderr.readline(8192),b""):
            line=line.decode(errors="replace")
            m=re.search(r"ModuleNotFoundError: No module named '([a-zA-Z0-9_.-]+)'",line)
            lib=re.search(r"loading shared libraries: ([a-zA-Z0-9_.+-]+)",line)
            if m: reason="Missing Python module "+m[1]
            elif lib: reason="Missing library "+lib[1]
            elif "No such file or directory" in line and not reason: reason="Missing file, interpreter or runtime"
            elif "Backend check failed" in line: reason="Private input or capture diagnostic failed"
            elif "Gtk:ERROR" in line: reason="GTK needs unavailable services or resources"
            elif "error:" in line and not reason: reason="Check runtime and package dependencies"
        if p.wait()!=0 and self.running.get(key)==p:
            self.report(name+" exited. "+(reason or "Check dependencies or package layout."))
    def open(self,key,row):
        if self.running.get(key) and self.running[key].poll() is None:
            self.focus(key);return
        if key=="sober": self.classes[key]="[Ss]ober"
        elif row.get("ref","").startswith("app/"+REV+"/"): self.classes[key]="[Rr]evolution"
        before=windows()
        self.report("Starting "+row["name"]+" on :83")
        cmd,env=private_command(key,row)
        child=sp.Popen(cmd,env=env,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.PIPE)
        self.running[key]=child
        threading.Thread(target=self.watch,args=(key,child,row["name"]),daemon=True).start()
        until=time.monotonic()+(40 if key in self.classes else 15)
        while time.monotonic()<until:
            new=windows()-before
            if new:
                time.sleep(.35)
                new=windows()-before
                if new:
                    self.ids[key]=new
                    self.report(row["name"]+" window "+str(max(new))+" mapped on :83")
                    return
            if child.poll() is not None:
                if not child.returncode: self.report(row["name"]+" exited without a tracked window")
                return
            time.sleep(.15)
        self.report("No visible window yet for "+row["name"])
