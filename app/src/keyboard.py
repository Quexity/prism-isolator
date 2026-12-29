"""Mirror held modifiers on the private core keyboard without applying Shift twice."""
import ctypes as c

# Host keysyms for Shift, Control, Alt and ISO_Level3_Shift (AltGr).
MOD={0xffe1:1,0xffe2:1,0xffe3:4,0xffe4:4,0xffe9:8,0xffea:8,0xfe03:128}
BITS=1|2|4|8|128
CORE=0x100

class Keyboard:
    def __init__(self,fn):
        self.fn=fn
        self.x,self.d=fn.x,fn.d
        self.mods={}
        self.pressed={}
        self.fallback=0
    def state(self):
        state=(c.c_ubyte*64)()
        if self.x.XkbGetState(self.d,CORE,c.byref(state))==0:return state
    def reconcile(self,expected):
        state=self.state()
        if state is None:return
        # Xwayland with a virtual seat can deliver modifier key events
        # without marking the base modifier depressed. Supply just the gap.
        want=expected & BITS & ~state[7]
        diff=(state[9]^want)&BITS
        if diff:
            self.x.XkbLockModifiers(self.d,CORE,diff,want&diff)
            self.fallback|=diff
    def clear(self):
        if self.fallback:self.x.XkbLockModifiers(self.d,CORE,self.fallback,0)
        self.fallback=0
        self.mods.clear()
        self.pressed.clear()
    def handle(self,code,down,sym,mask):
        if not 8<=code<=255 or down not in (0,1):return
        mask &= BITS
        x,d=self.x,self.d
        x.XGrabServer(d)
        try:
            if not down:
                mapped=self.pressed.pop(code,None)
                if mapped is None:return
                self.fn.send("key",mapped,False)
                bit=self.mods.pop(code,None)
                if bit:
                    mask &= ~bit
                    for other in self.mods.values():mask|=other
                    self.reconcile(mask)
                return
            if code in self.pressed:return
            self.reconcile(mask)
            mapped=code
            if sym in MOD:
                alt=x.XKeysymToKeycode(d,sym)
                if 8<=alt<=255:mapped=alt
                self.mods[code]=MOD[sym]
            elif 32<=sym<=255 and not (mask&128):
                # Retain a physical key if it already yields the host character.
                # For another layout use only a matching symbol at this level.
                level=int(bool(mask&1))
                if chr(sym).isalpha() and mask&2:level^=1
                if x.XkbKeycodeToKeysym(d,code,0,level)!=sym:
                    alt=x.XKeysymToKeycode(d,sym)
                    if 8<=alt<=255 and x.XkbKeycodeToKeysym(d,alt,0,level)==sym:mapped=alt
            self.pressed[code]=mapped
            self.fn.send("key",mapped,True)
            if sym in MOD:self.reconcile(mask|MOD[sym])
        finally:
            x.XUngrabServer(d)
            x.XFlush(d)



