"""Explicit clipboard actions and exclusive bidirectional keyboard transfers."""
import base64,os,time
from gi.repository import Gtk,Gdk,GLib
from private_clip import valid,MAX

class ClipboardActions:
    def __init__(self,row,send,current,notify,controlled,setting):
        self.controlled=controlled
        self.setting=setting
        self.send=send
        self.current=current
        self.notify=notify
        self.pending=None
        self.buttons=[]
        self.blocked=set()
        self.ctrl=set()
        self.lock=None
        self.sync=Gtk.CheckButton(label="Sync desktop text")
        self.sync.set_can_focus(False)
        self.sync.set_tooltip_text("Ctrl+C copies to the desktop and Ctrl+V pastes into the focused app while Control is on. Desktop clipboard history may retain copied text.")
        self.sync.set_active(not (setting and setting.exists()))
        self.sync.connect("toggled",self.toggle)
        row.add(self.sync)
        self.indicator=Gtk.Label(xalign=0,ellipsize=3)
        self.indicator.get_style_context().add_class("dim-label")
        row.add(self.indicator)
        actions=Gtk.Box(spacing=6,homogeneous=True)
        row.add(actions)
        for title,op,tip in (
            ("Paste in","paste","Send clipboard text once to the visible focused private app (Ctrl+V with Control session on)"),
            ("Copy out","copy","Replace your desktop clipboard with text copied by the focused app. Use Ctrl+C inside it first.")):
            b=Gtk.Button(label=title)
            b.set_can_focus(False)
            b.set_focus_on_click(False)
            b.set_tooltip_text(tip)
            b.connect("clicked",lambda _,action=op:self.begin(action))
            actions.add(b)
            self.buttons.append(b)
        self.clip=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    def toggle(self,b):
        if self.setting:
            if b.get_active(): self.setting.unlink(missing_ok=True)
            else: self.setting.touch(mode=0o600)
        self.cancel()
    def unlock(self):
        if self.lock: self.lock.close()
        self.lock=None
    def claim(self):
        if self.lock: return True
        import fcntl
        from pathlib import Path
        try:
            fd=os.open(Path(os.environ["XDG_RUNTIME_DIR"])/"wayland-isolator-clipboard.lock",
                       os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
            f=os.fdopen(fd,"wb")
            try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:
                f.close()
                return False
            self.lock=f
            return True
        except OSError: return False
    def linked(self):
        return self.sync.get_active() and self.controlled() and self.current() and self.claim()
    def update(self):
        live=self.linked()
        if not live and not self.pending: self.unlock()
        msg=("Ctrl+C  ↔  Ctrl+V  ·  Active" if live else "Manual only" if not self.sync.get_active()
             else "Paused  ·  Enable control" if not self.controlled() else "Waiting for private focus")
        if self.indicator.get_text()!=msg: self.indicator.set_text(msg)
        can=bool(not self.pending and self.current())
        for b in self.buttons:
            if b.get_sensitive()!=can: b.set_sensitive(can)
    def cancel(self):
        self.unlock()
        self.pending=None
        self.blocked.clear()
        self.ctrl.clear()
    def finish(self,msg):
        self.pending=None
        self.notify(msg)
        self.update()
    def active(self,ident):
        if not self.pending or self.pending[0]!=ident: return False
        if self.pending[1]!=self.current() or time.monotonic()>self.pending[3]:
            self.finish("Transfer cancelled")
            return False
        return True
    def begin(self,op):
        target=self.current()
        if not target or self.pending: return
        if not self.claim():
            self.notify('Clipboard in use by another viewer')
            return
        ident=os.urandom(8).hex()
        self.pending=(ident,target,op,time.monotonic()+3.)
        self.update()
        def timeout():
            if self.pending and self.pending[0]==ident: self.finish("Transfer timed out")
            return False
        GLib.timeout_add(3000,timeout)
        if op in ("copy","shortcut"):
            self.send(f"clip {op} {target} {ident}")
            return
        def got_text(_clipboard,text,*_):
            if not self.active(ident): return
            try:
                raw=text.encode("utf8") if text and len(text)<=MAX else b""
                if not valid(raw):
                    self.finish("Use plain text up to 16 KiB")
                    return
                self.send(f"clip paste {target} {ident} "+base64.b64encode(raw).decode("ascii"))
            except Exception:
                self.finish("Paste unavailable")
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).request_text(got_text,None)
    def reply(self,ident,ok,data):
        if not self.active(ident): return
        if not ok:
            self.finish("No compatible private clipboard response")
        elif self.pending[2] in ("copy","shortcut"):
            if self.pending[2]=="shortcut" and not self.linked():
                self.finish("Copy cancelled")
                return
            if not valid(data):
                self.finish("No compatible private text")
                return
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(data.decode("utf8"),-1)
            self.finish("Copied to desktop")
        else:
            self.finish("Paste delivered")
    def key(self,e):
        code=e.hardware_keycode
        if e.keyval in (Gdk.KEY_Control_L,Gdk.KEY_Control_R):
            if e.type==Gdk.EventType.KEY_PRESS: self.ctrl.add(code)
            else: self.ctrl.discard(code)
        if code in self.blocked:
            if e.type==Gdk.EventType.KEY_RELEASE: self.blocked.discard(code)
            return True
        if not self.sync.get_active(): return False
        if (e.type==Gdk.EventType.KEY_PRESS and e.keyval in (Gdk.KEY_v,Gdk.KEY_V,Gdk.KEY_c,Gdk.KEY_C)
            and ((e.state & Gtk.accelerator_get_default_mod_mask()) | (Gdk.ModifierType.CONTROL_MASK if self.ctrl else 0))==Gdk.ModifierType.CONTROL_MASK):
            self.blocked.add(code)
            if self.linked():
                self.begin("shortcut" if e.keyval in (Gdk.KEY_c,Gdk.KEY_C) else "paste")
            else: self.notify("Clipboard unavailable")
            return True
        return False
