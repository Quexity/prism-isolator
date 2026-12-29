"""Only the private X server supplies window owners and bounded raw icons."""
import ctypes as c
import time
from PIL import Image
from pathlib import Path
from catalog import read_rows, REV, TRUSTED
from signin_requests import belongs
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
        self.next=0
        self.cache={}
        self.atoms={}
        self.bundled={}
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
    def owned(self):
        seen={}
        processes=self.tasks.running.copy()
        for w in self.prop(self.root,"_NET_CLIENT_LIST"):
            pid=self.pid(w)
            if not pid:continue
            for key,p in processes.items():
                try:
                    if p.poll() is None and belongs(pid,p):
                        seen.setdefault(key,[]).append(w)
                        break
                except (OSError,ValueError,AttributeError): continue
        return seen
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
    def app_icon(self,key):
        if key in self.bundled:return self.bundled[key]
        result=b""
        try:
            root=Path("/catalog")
            row=read_rows(root)[key]
            # The pinned bundle has a PNG icon even when its window has none.
            # Decode inside the guest, send only the same fixed-size raw pixels.
            if row.get("hash") in TRUSTED and row.get("ref")=="app/"+REV+"/x86_64/master":
                store=root/key/"store"
                icon=(store/row["ref"]/row["commit"]/"files/share/icons/hicolor/128x128/apps"/(REV+".png")).resolve(strict=True)
                if icon.is_relative_to(store) and icon.is_file() and icon.stat().st_size<=2**20:
                    with Image.open(icon,formats=["PNG"]) as img:
                        if img.size in ((128,128),(256,256)):
                            result=img.convert("RGBA").resize((24,24),Image.Resampling.LANCZOS).tobytes()
        except (OSError,ValueError,KeyError,RuntimeError):pass
        self.bundled[key]=result
        return result
    def snapshot(self,out):
        if time.monotonic()<self.next:return
        self.next=time.monotonic()+.6
        records=[]
        active=set()
        for k in self.tasks.running.copy():self.app_icon(k)
        with self.b.locked():
            groups=self.owned()
            for key,p in list(self.tasks.running.copy().items()):
                if p.poll() is not None:continue
                ids=groups.get(key,[])
                active.update(ids)
                if ids:self.tasks.ids[key]=set(ids)
                icon=self.icon(ids[0]) if ids else b""
                icon=icon or self.bundled.get(key,b"")
                can_close=any(self.atom("WM_DELETE_WINDOW") in self.prop(w,"WM_PROTOCOLS") for w in ids)
                flags=bool(ids) | (2 if can_close else 0) | (4 if icon else 0)
                records.append(key.encode().ljust(32,b"\0")+bytes([flags])+icon)
        self.cache={w:v for w,v in self.cache.items() if w in active}
        payload=b"".join(records[:256])
        if payload!=self.last:
            self.last=payload
            out.write((b"\xff\xff\xff\xfe"+len(payload).to_bytes(4,"big")).ljust(256,b"\0")+payload)
    def action(self,op,key):
        self.next=0
        with self.b.locked():
            ids=self.owned().get(key,[])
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


