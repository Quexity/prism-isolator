"""F1–F12 on the already authenticated private X connection only."""
import ctypes as c
import time

class FunctionKeys:
    def __init__(self,x,d,root,held,send):
        self.x=x
        self.d=d
        self.root=root
        self.held=held
        self.send=send
        self.physical={}
        self.active=x.XInternAtom(d,b"_NET_ACTIVE_WINDOW",True)

    def _target(self):
        # The caller holds a short server grab so windows cannot disappear
        # between GetInputFocus and walking the focus window's parents.
        x,d=self.x,self.d
        focus=c.c_ulong()
        revert=c.c_int()
        x.XGetInputFocus(d,c.byref(focus),c.byref(revert))
        if focus.value in (0,1,self.root) or not self.active: return 0
        kind,n,extra=c.c_ulong(),c.c_ulong(),c.c_ulong()
        fmt=c.c_int()
        data=c.POINTER(c.c_ulong)()
        if x.XGetWindowProperty(d,self.root,self.active,0,1,0,33,c.byref(kind),
                c.byref(fmt),c.byref(n),c.byref(extra),c.byref(data))!=0: return 0
        try:
            if not data or kind.value!=33 or fmt.value!=32 or n.value!=1: return 0
            active=data[0]
        finally:
            if data: x.XFree(data)
        if active in (0,1,self.root): return 0
        window=focus.value
        for _ in range(64):
            if window==active: return active
            if window in (0,1,self.root): break
            root,parent=c.c_ulong(),c.c_ulong()
            count=c.c_uint()
            children=c.c_void_p()
            if not x.XQueryTree(d,window,c.byref(root),c.byref(parent),
                               c.byref(children),c.byref(count)): break
            if children: x.XFree(children)
            window=parent.value
        return 0

    def target(self):
        self.x.XGrabServer(self.d)
        try: return self._target()
        finally:
            self.x.XUngrabServer(self.d)
            self.x.XFlush(self.d)

    def handle(self,number,action,expected):
        if not 1<=number<=12: return
        if action=="up":
            code=self.physical.pop(number,None)
            if code is not None: self.send("key",code,False)
            return
        if action not in ("tap","down") or not expected: return
        x,d=self.x,self.d
        code=x.XKeysymToKeycode(d,0xffbe+number-1)
        if not 8<=code<=255 or code in self.held: return
        x.XGrabServer(d)
        try:
            if self._target()!=expected: return
            bits=(c.c_ubyte*32)()
            x.XQueryKeymap(d,bits)
            if bits[code//8] & (1<<(code%8)): return
            self.send("key",code,True)
        finally:
            x.XUngrabServer(d)
            x.XFlush(d)
        if action=="down":
            self.physical[number]=code
        else:
            # Keep a tap down long enough for a polling client to see it.
            try: time.sleep(.065)
            finally: self.send("key",code,False)
            return True

    def shortcut(self,number,expected):
        """A passive private root grab protects the focused window from core key events.
        A pre-existing root binding takes precedence. XI2 raw listeners remain active.
        """
        if not 1<=number<=12 or not expected: return False
        x,d=self.x,self.d
        code=x.XKeysymToKeycode(d,0xffbe+number-1)
        if code in self.held or not 8<=code<=255: return False
        errors=[]
        @c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_void_p)
        def trap(display,error):
            errors.append(c.c_ubyte.from_address(error+32).value)
            return 0
        x.XSetErrorHandler.restype=c.c_void_p
        x.XGrabServer(d)
        try:
            if self._target()!=expected: return False
            a,b=c.c_ulong(),c.c_ulong()
            u,v,i,j,m=(c.c_int() for _ in range(5))
            if not x.XQueryPointer(d,self.root,*(c.byref(k) for k in (a,b,u,v,i,j,m))): return False
            mods=m.value & 255
            # Refuse chords involving desktop switching or other modified actions.
            if mods & ~18: return False
            bits=(c.c_ubyte*32)()
            x.XQueryKeymap(d,bits)
            if bits[code//8] & (1<<(code%8)): return False
            x.XSync(d,0)
            old=x.XSetErrorHandler(trap)
            try:
                x.XGrabKey(d,code,mods,self.root,0,1,1)
                x.XSync(d,0)
            finally:
                x.XSetErrorHandler(c.c_void_p(old))
            if errors and errors!=[10]: return False
            try:
                self.send("key",code,True)
                self.send("key",code,False)
                x.XSync(d,0)
            finally:
                if not errors: x.XUngrabKey(d,code,mods,self.root)
            return True
        finally:
            x.XUngrabServer(d)
            x.XFlush(d)
