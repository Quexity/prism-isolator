"""Short-lived X11 selections, only on the authenticated private connection."""
import ctypes as c
import time,os
from contextlib import contextmanager

MAX=16384
U,I,P=c.c_ulong,c.c_int,c.c_void_p
class Client(c.Structure):
    _fields_=[("base",U),("mask",U)]
common=[("type",I),("serial",U),("synthetic",I),("display",P)]
selection=[(k,U) for k in ("requestor","selection","target","property","time")]
class Request(c.Structure):
    _fields_=common+[("owner",U)]+selection
class Notify(c.Structure):
    _fields_=common+selection
class Event(c.Union):
    _fields_=[("type",I),("request",Request),("notify",Notify),("pad",c.c_long*24)]

def valid(raw):
    if not raw or len(raw)>MAX: return False
    try: raw.decode("utf8")
    except UnicodeError: return False
    return not any((b<32 and b not in (9,10,13)) or b==127 for b in raw)

class Bridge:
    def __init__(self,fn):
        self.fn=fn
        self.x,self.d=fn.x,fn.d
        self.enabled=False
        if os.getenv("LAB_PRIVATE")!="1" or os.getenv("DISPLAY")!=":83": return
        try:
            self.res=c.CDLL("libXRes.so.1")
            if not self.res.XResQueryExtension(self.d,c.byref(I()),c.byref(I())): return
        except (OSError,AttributeError): return
        atom=lambda s:self.x.XInternAtom(self.d,s.encode("ascii"),False)
        self.clip=atom("CLIPBOARD")
        self.utf=atom("UTF8_STRING")
        self.targets=atom("TARGETS")
        self.slot=atom("_RI_TRANSFER")
        self.types=(self.utf,atom("text/plain;charset=utf-8"),atom("text/plain"),atom("TEXT"))
        # The screen process uses XTEST only on this display.
        self.enabled=True

    @contextmanager
    def locked(self):
        self.x.XGrabServer(self.d)
        try: yield
        finally:
            self.x.XUngrabServer(self.d)
            self.x.XFlush(self.d)

    def client(self,win):
        count=I()
        clients=c.POINTER(Client)()
        if not self.res.XResQueryClients(self.d,c.byref(count),c.byref(clients)): return None
        try:
            for i in range(count.value):
                base,mask=clients[i].base,clients[i].mask
                if base and mask and (win & ~mask)==base: return base,mask
        finally:
            if clients: self.x.XFree(clients)
        return None

    def paste_chord(self,key='v'):
        x,d=self.x,self.d
        left,right,v=[x.XKeysymToKeycode(d,s) for s in (0xffe3,0xffe4,ord(key))]
        if not all(8<=key<=255 for key in (left,right,v)): return False
        keys=(c.c_ubyte*32)()
        x.XQueryKeymap(d,keys)
        held=lambda k:bool(keys[k//8] & (1<<(k%8)))
        if held(v) or any(held(x.XKeysymToKeycode(d,k)) for k in
                      (0xffe1,0xffe2,0xffe9,0xffea,0xffeb,0xffec)): return False
        own=not (held(left) or held(right))
        send=self.fn.send
        # Some rootful Xwayland seats report Ctrl down but leave its XKB
        # modifier clear. Keep this modifier local to the grabbed transaction.
        state=(c.c_ubyte*64)()
        core=0x0100
        if x.XkbGetState(d,core,c.byref(state))!=0: return False
        locked=bool(state[9]&4)
        if own: send("key",left,True)
        try:
            if x.XkbGetState(d,core,c.byref(state))!=0: return False
            if not state[6]&4:
                if not x.XkbLockModifiers(d,core,4,4): return False
                if x.XkbGetState(d,core,c.byref(state))!=0 or not state[6]&4: return False
            send("key",v,True)
            send("key",v,False)
        finally:
            if own: send("key",left,False)
            if not locked: x.XkbLockModifiers(d,core,4,0)
        return True

    def read_property(self,win):
        kind,n,extra=U(),U(),U()
        fmt=I()
        p=P()
        if self.x.XGetWindowProperty(self.d,win,self.slot,0,MAX//4,1,self.utf,c.byref(kind),
              c.byref(fmt),c.byref(n),c.byref(extra),c.byref(p))!=0: return b""
        try:
            if not p or kind.value!=self.utf or fmt.value!=8 or extra.value or not 0<n.value<=MAX: return b""
            raw=c.string_at(p,n.value)
            return raw if valid(raw) else b""
        finally:
            if p: self.x.XFree(p)

    def answer(self,r,raw,match):
        x,d=self.x,self.d
        ev=Event()
        reply=ev.notify
        reply.type=31
        reply.display=d.value
        reply.requestor=r.requestor
        reply.target=r.target
        reply.selection=r.selection
        reply.time=r.time
        prop=r.property or r.target
        supplied=False
        if match and r.target==self.targets:
            atoms=(U*(len(self.types)+1))(self.targets,*self.types)
            x.XChangeProperty(d,r.requestor,prop,4,32,0,atoms,len(atoms))
            reply.property=prop
        elif match and r.target in self.types:
            x.XChangeProperty(d,r.requestor,prop,self.utf if r.target==self.types[-1] else r.target,
                              8,0,c.c_char_p(raw),len(raw))
            reply.property=prop
            supplied=True
        x.XSendEvent(d,r.requestor,False,0,c.byref(ev))
        return supplied

    def run(self,op,target,raw):
        if not self.enabled or not target or op not in ("paste","copy"): return False,b""
        if op=="paste" and not valid(raw): return False,b""
        x,d=self.x,self.d
        owner=lambda:x.XGetSelectionOwner(d,self.clip)
        win=x.XCreateSimpleWindow(d,self.fn.root,0,0,1,1,0,0,0)
        try:
            with self.locked():
                if self.fn._target()!=target: return False,b""
                client=self.client(target)
                if not client: return False,b""
                base,mask=client
                same=lambda w:w and (w & ~mask)==base
                if op=="paste":
                    x.XSetSelectionOwner(d,self.clip,win,0)
                    if owner()!=win or not self.paste_chord(): return False,b""
                else:
                    src=owner()
                    if not same(src): return False,b""
                    x.XConvertSelection(d,self.clip,self.utf,self.slot,win,0)
            supplied=False
            deadline=time.monotonic()+1.1
            ev=Event()
            while time.monotonic()<deadline:
                if not x.XPending(d):
                    time.sleep(.004)
                    continue
                x.XNextEvent(d,c.byref(ev))
                if op=="paste" and ev.type==30:
                    r=ev.request
                    if r.synthetic or r.selection!=self.clip or r.owner!=win: continue
                    with self.locked():
                        if self.fn._target()!=target or owner()!=win: return False,b""
                        # The requestor may have closed while the event was queued.
                        # Ignore stale X errors only on this temporary transaction.
                        failed=[]
                        @c.CFUNCTYPE(I,P,P)
                        def ignore(*args):
                            failed.append(True)
                            return 0
                        x.XSetErrorHandler.restype=P
                        previous=x.XSetErrorHandler(ignore)
                        try:
                            delivered=self.answer(r,raw,same(r.requestor))
                            x.XSync(d,False)
                        finally:
                            x.XSetErrorHandler(P(previous))
                        if failed: return False,b""
                        # GTK/WebKit may fetch text before requesting TARGETS.
                        # Dropping ownership between those requests can crash
                        # Revolution. Allow one bounded follow-up window, still
                        # restricted to the same focused X client, with no new key.
                        if delivered and not supplied:
                            supplied=True
                            deadline=min(deadline,time.monotonic()+.20)
                if op=="copy" and ev.type==31:
                    n=ev.notify
                    if n.selection!=self.clip or n.target!=self.utf or n.requestor!=win: continue
                    with self.locked():
                        if self.fn._target()!=target or owner()!=src or n.property!=self.slot: return False,b""
                        data=self.read_property(win)
                        return bool(data),data
            return supplied,b""
        finally:
            # Destroying the temporary owner releases only our own selection.
            x.XDestroyWindow(d,win)
            x.XFlush(d)

    def copy_shortcut(self,target):
        """Require a fresh CLIPBOARD ownership event from the focused client."""
        if not self.enabled or not target: return False,b""
        x,d=self.x,self.d
        try: fixes=c.CDLL("libXfixes.so.3")
        except OSError: return False,b""
        base=I()
        if not fixes.XFixesQueryExtension(d,c.byref(base),c.byref(I())): return False,b""
        ev=Event()
        monitor=x.XCreateSimpleWindow(d,self.fn.root,0,0,1,1,0,0,0)
        try:
            with self.locked():
                if self.fn._target()!=target: return False,b""
                client=self.client(target)
                if not client: return False,b""
                fixes.XFixesSelectSelectionInput(d,monitor,self.clip,1)
                if not self.paste_chord("c"): return False,b""
            deadline=time.monotonic()+.55
            while time.monotonic()<deadline:
                if not x.XCheckTypedEvent(d,base.value,c.byref(ev)):
                    time.sleep(.005)
                    continue
                # XFixesSelectionNotify starts with the standard X event fields.
                if ev.request.synthetic or ev.request.owner!=monitor: continue
                with self.locked():
                    owner=x.XGetSelectionOwner(d,self.clip)
                    if self.fn._target()!=target or self.client(owner)!=client: return False,b""
                return self.run("copy",target,b"")
            return False,b""
        finally:
            x.XDestroyWindow(d,monitor)
            x.XFlush(d)

