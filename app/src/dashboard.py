"""Only the private X server supplies window owners and bounded raw icons."""
import ctypes as c
import time,re,os,stat
from PIL import Image
from pathlib import Path
#%special
from catalog import deployment, read_rows, REV, approved_revolution
#%generic from catalog import read_rows
#%end
from ownership import belongs
from private_clip import U,I,P,common

class Spec(c.Structure):
    _fields_=[("client",U),("mask",c.c_uint)]
class Value(c.Structure):
    _fields_=[("spec",Spec),("length",c.c_long),("value",P)]
class Message(c.Structure):
    _fields_=common+[("window",U),("message_type",U),("format",I),("data",c.c_long*5),("padding",c.c_long*12)]

class Dashboard:
    def __init__(self,bridge,tasks):
        self.b=bridge
        self.x,self.d,self.root=bridge.x,bridge.d,bridge.fn.root
        self.tasks=tasks
        self.last=None
        self.groups={}
        self.owners={}
        self.next=0
        self.cache={}
        self.atoms={}
        self.bundled={}
        #%special
        self.pending=None
        #%end
    def atom(self,name):
        if name not in self.atoms:self.atoms[name]=self.x.XInternAtom(self.d,name.encode(),False)
        return self.atoms[name]
    def prop(self,w,name,limit=256):
        k,count,more=U(),U(),U()
        fmt=I()
        p=c.POINTER(U)()
        result=self.x.XGetWindowProperty(self.d,w,self.atom(name),0,limit,0,0,c.byref(k),c.byref(fmt),c.byref(count),c.byref(more),c.byref(p))
        try:
            if result or not p or fmt.value!=32:return []
            return p[:min(count.value,limit)]
        finally:
            if p:self.x.XFree(p)
    def pid(self,w):
        if not self.b.enabled:return
        res=self.b.res
        values=c.POINTER(Value)()
        count=c.c_long()
        res.XResQueryClientIds(self.d,1,c.byref(Spec(w,2)),c.byref(count),c.byref(values))
        try:
            for i in range(count.value):
                pid=res.XResGetClientPid(c.byref(values[i]))
                if pid>1:return pid
        finally:
            if values:res.XResClientIdsDestroy(count,values)
    def classes(self,w,raw=False):
        # Bound the WM_CLASS property. Never forward titles or command lines.
        k,n,extra=U(),U(),U()
        fmt=I()
        p=P()
        result=self.x.XGetWindowProperty(self.d,w,self.atom("WM_CLASS"),0,128,0,31,
            c.byref(k),c.byref(fmt),c.byref(n),c.byref(extra),c.byref(p))
        try:
            if result or not p or fmt.value!=8 or extra.value:return []
            if raw:return c.string_at(p,n.value)
            return [t.decode("ascii","ignore") for t in c.string_at(p,n.value).split(b"\0")[:2] if t]
        finally:
            if p:self.x.XFree(p)
    def catalogue(self, rows=None):
        if rows is None:rows=read_rows(Path("/catalog"))
        #%special
        aliases={"sober":"sober","org.vinegarhq.sober":"sober"}
        #%generic aliases={}
        #%end
        for key,row in rows.items():
            if row.get("kind")!="flatpak":continue
            app=row["ref"].split("/")[1]
            aliases[app.lower()]=key
            #%special
            if app==REV:
                aliases.update(dict.fromkeys(("revolution-macro","revolutionmacro","revolution macro"),key))
            #%end
        return aliases
    def flatpak(self,pid,aliases):
        if not pid:return
        try:
            fd=os.open(f"/proc/{pid}/root/.flatpak-info",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,"rb") as f:
                if not stat.S_ISREG(os.fstat(fd).st_mode):return
                # Only the leading application name, never the command or environment.
                m=re.match(rb"\[Application\]\nname=([A-Za-z0-9._-]{1,255})\n",os.read(fd,276))
                if m:return aliases.get(m[1].decode("ascii").lower())
        except OSError:return
    def discover(self,aliases):
        groups={}
        owners={}
        processes=self.tasks.running.copy()
        for w in self.prop(self.root,"_NET_CLIENT_LIST"):
            pid=self.pid(w)
            classes=self.classes(w)
            # The relay helper can launch a different app in its own process tree.
            key=self.flatpak(pid,aliases) or next((aliases[t.lower()] for t in reversed(classes) if t.lower() in aliases),None)
            if pid and not key:
                for app,p in processes.items():
                    try:
                        if p.poll() is None and belongs(pid,p):
                            key=app
                            break
                    except (OSError,ValueError,AttributeError):continue
            if not key:
                label=re.sub("[^a-zA-Z0-9_.-]","",classes[-1] if classes else "")[:21]
                key=f"w:{w:08x}:"+label
            groups.setdefault(key,[]).append(w)
            owners[w]=(pid,self.b.client(w) if self.b.enabled else None)
        return groups,owners
    def icon(self,w):
        if w not in self.cache:
            raw=self.prop(w,"_NET_WM_ICON",100000)
            i=0
            images=[]
            while i+2<=len(raw) and len(images)<64:
                a,b=raw[i:i+2];i+=2
                if not 1<=a<=512 or not 1<=b<=512 or i+a*b>len(raw):break
                images.append((abs(a-32),i,a,b));i+=a*b
            pixels=b""
            if images:
                _,i,a,b=min(images)
                buf=b"".join((n&0xffffffff).to_bytes(4,"big") for n in raw[i:i+a*b])
                img=Image.frombytes("RGBA",(a,b),buf,"raw","ARGB")
                pixels=img.resize((24,24),Image.Resampling.LANCZOS).tobytes()
            self.cache[w]=pixels
        return self.cache[w]
    #%special
    def app_icon(self,key,row):
        if not row or not approved_revolution(row):return b""
        commit=row.get("commit")
        if not isinstance(commit,str) or not re.fullmatch("[a-f0-9]{64}",commit):return b""
        identity=(key,commit)
        if identity in self.bundled:return self.bundled[identity]
        result=b""
        try:
            root=Path("/catalog")
            # The pinned bundle has a PNG icon even when its window has none.
            # Decode inside the guest, send only the same fixed-size raw pixels.
            store=deployment(root,key,row)/"store"
            icon=(store/row["ref"]/commit/"files/share/icons/hicolor/128x128/apps"/(REV+".png")).resolve(strict=True)
            if icon.is_relative_to(store) and icon.is_file() and icon.stat().st_size<=2**20:
                with Image.open(icon,formats=["PNG"]) as img:
                    if img.size in ((128,128),(256,256)):
                        result=img.convert("RGBA").resize((24,24),Image.Resampling.LANCZOS).tobytes()
        except (OSError,ValueError,KeyError,RuntimeError):pass
        self.bundled[identity]=result
        return result
    #%end
    #%special
    def verified(self,key,groups,owners,app):
        ids=groups.get(key,[])
        if len(ids)!=1 or ids!=self.groups.get(key):return
        w=ids[0]
        pid,client=owners[w]
        if not pid or not client or owners[w]!=self.owners.get(w):return
        if self.flatpak(pid,{app.lower():key})!=key:return
        return w,pid,client

    def instances(self):
        # flatpak ps is scoped by this session's mount, PID and runtime namespaces.
        import subprocess as sp
        result=sp.run(["flatpak","ps","--columns=application:full"],capture_output=True,text=True,timeout=1)
        if result.returncode:raise RuntimeError("Cannot check private instances")
        return result.stdout.split()

    def fresh_start(self,key,expected):
        from catalog import SOBER
        rows=read_rows(Path("/catalog"))
        row=rows.get(key,{})
        process=self.tasks.running.get(key)
        if (self.pending or "sober" not in rows or not approved_revolution(row)
                or not process or process.poll() is not None):
            self.tasks.report("Open one trusted Revolution window and one Sober window first")
            return
        apps=self.instances()
        if apps.count(SOBER)!=1 or apps.count(REV)!=1:
            self.tasks.report("Need exactly one private instance of Sober and Revolution")
            return
        aliases=self.catalogue()
        with self.b.locked():
            groups,owners=self.discover(aliases)
            src=self.verified("sober",groups,owners,SOBER)
            dst=self.verified(key,groups,owners,REV)
            if (not src or not dst or not belongs(dst[1],process)
                    or self.b.fn.held or self.b.fn._target()!=expected or not expected):
                self.tasks.report("Cannot verify both private windows. No action taken.")
                return
            if not self.request_window("close","sober",groups,owners):return
            self.pending=(time.monotonic()+10,key,src,dst,process)
            self.next=0
            self.tasks.report("Waiting for Sober to close before F1…")

    def cancel(self):
        if self.pending:
            self.pending=None
            self.tasks.report("F1 cancelled")

    def advance(self):
        if not self.pending:return
        deadline,key,src,dst,process=self.pending
        if (time.monotonic()>=deadline or self.tasks.running.get(key) is not process
                or process.poll() is not None or not {key,"sober"}.issubset(read_rows(Path("/catalog")))):
            self.pending=None
            self.tasks.report("F1 cancelled · timeout or app changed")
            return
        # A destroyed window alone is insufficient. Wait for the process and
        # Flatpak registration to disappear from this private PID namespace.
        if Path("/proc",str(src[1])).exists():return
        from catalog import SOBER
        apps=self.instances()
        if apps.count(REV)!=1:
            self.cancel()
            return
        if SOBER in apps:return
        aliases=self.catalogue()
        fn=self.b.fn
        if time.monotonic()>=deadline:
            self.cancel()
            return
        with self.b.locked():
            groups,owners=self.discover(aliases)
            if ("sober" in groups or self.verified(key,groups,owners,REV)!=dst
                    or not belongs(dst[1],process) or fn.held):
                self.cancel()
                return
            if fn._target()!=dst[0]:
                self.request_window("focus",key,groups,owners)
                return
        self.pending=None
        if fn.handle(1,"tap",dst[0]):
            self.tasks.report("Sober closed · F1 sent to Revolution")
        else:self.tasks.report("Sober closed · focus changed, F1 cancelled")
    #%end
    def snapshot(self,out):
        if time.monotonic()<self.next:return
        self.next=time.monotonic()+.6
        #%special
        if self.pending:
            try:self.advance()
            except Exception:self.cancel()
        #%end
        records=[]
        active=set()
        rows=read_rows(Path("/catalog"))
        aliases=self.catalogue(rows)
        visible=[]
        with self.b.locked():
            self.groups,self.owners=self.discover(aliases)
            for key,ids in self.groups.items():
                active.update(ids)
                icon=self.icon(ids[0]) if ids else b""
                can_close=any(self.atom("WM_DELETE_WINDOW") in self.prop(w,"WM_PROTOCOLS") for w in ids)
                visible.append((key,bool(ids),can_close,icon))
        for key,mapped,can_close,icon in visible[:256]:
            #%special
            if not icon:icon=self.app_icon(key,rows.get(key))
            #%end
            flags=mapped | (2 if can_close else 0) | (4 if icon else 0)
            records.append(key.encode().ljust(32,b"\0")+bytes([flags])+icon)
        #%special
        active_keys={key for key,mapped,can_close,icon in visible[:256]}
        self.bundled={identity:icon for identity,icon in self.bundled.items() if identity[0] in active_keys}
        #%end
        self.cache={w:v for w,v in self.cache.items() if w in active}
        payload=b"".join(records[:256])
        if payload!=self.last:
            self.last=payload
            out.write((b"\xff\xff\xff\xfe"+len(payload).to_bytes(4,"big")).ljust(256,b"\0")+payload)
    def action(self,op,key):
        self.next=0
        aliases=self.catalogue()
        with self.b.locked():
            groups,owners=self.discover(aliases)
            self.request_window(op,key,groups,owners)

    def request_window(self,op,key,groups,owners):
        ids=groups.get(key,[])
        if set(ids)!=set(self.groups.get(key,())) or any(owners[w]!=self.owners.get(w) for w in ids):
            ids=[]
        if not ids:
            self.tasks.report("No verified private window for this app")
            return
        active=self.b.fn._target()
        w=active if active in ids else ids[-1]
        close=op=="close"
        if close:
            if len(ids)>1 and active not in ids:
                self.tasks.report("Focus the window to close first")
                return
            if self.atom("WM_DELETE_WINDOW") not in self.prop(w,"WM_PROTOCOLS"):
                self.tasks.report("Close this window from inside the app")
                return
        msg=Message()
        msg.type=33
        msg.display=self.d.value
        msg.window=w
        msg.message_type=self.atom("WM_PROTOCOLS" if close else "_NET_ACTIVE_WINDOW")
        msg.format=32
        msg.data[0]=self.atom("WM_DELETE_WINDOW") if close else 2
        sent=self.x.XSendEvent(self.d,w if close else self.root,False,0 if close else (1<<19)|(1<<20),c.byref(msg))
        self.tasks.report(("Close requested" if close else "Focus requested") if sent else "Window request declined")
        return sent
