"""Explicit clipboard actions and exclusive, opt-in live desktop text."""
import base64,os,time
from gi.repository import Gtk,Gdk,GLib
from private_clip import valid,MAX

class ClipboardActions:
    def __init__(self,row,send,current,notify):
        self.send=send
        self.current=current
        self.notify=notify
        self.pending=None
        self.buttons=[]
        self.blocked=set()
        self.ctrl=set()
        for title,op,tip in (
            ("Paste clipboard","paste","Send clipboard text once to the visible focused private app (Ctrl+V with Control session on)"),
            ("Copy from session","copy","Replace your desktop clipboard with text copied by the focused app. Use Ctrl+C inside it first.")):
            b=Gtk.Button(label=title)
            b.set_can_focus(False)
            b.set_focus_on_click(False)
            b.set_tooltip_text(tip)
            b.connect("clicked",lambda _,action=op:self.begin(action))
            row.pack_start(b,False,False,0)
            self.buttons.append(b)
        self.clip=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.sync=Gtk.CheckButton(label="Sync desktop text")
        self.sync.set_tooltip_text("While this viewer is active, share your current and newly copied desktop text with the focused private app. Only one viewer at a time. Closing the viewer turns this off.")
        self.sync.set_can_focus(False)
        self.owner=self.lock=None
        self.generation=self.synced=0
        self.shared=False
        self.sync.connect("toggled",self.enable_sync)
        row.pack_start(self.sync,False,False,0)
        self.update()
    def update(self):
        if not self.pending and self.sync.get_active() and self.current()!=self.synced: self.sync_text()
        can=bool(not self.pending and self.current())
        for b in self.buttons:
            if b.get_sensitive()!=can: b.set_sensitive(can)
    def cancel(self):
        self.forget()
        self.pending=None
        self.blocked.clear()
        self.ctrl.clear()
        self.update()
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
        self.forget()
        ident=os.urandom(8).hex()
        self.pending=(ident,target,op,time.monotonic()+3.)
        self.update()
        def timeout():
            if self.pending and self.pending[0]==ident: self.finish("Transfer timed out")
            return False
        GLib.timeout_add(3000,timeout)
        if op=="copy":
            self.send(f"clip copy {target} {ident}")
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
        elif self.pending[2]=="copy":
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
        if (e.type==Gdk.EventType.KEY_PRESS and e.keyval in (Gdk.KEY_v,Gdk.KEY_V)
            and ((e.state & Gtk.accelerator_get_default_mod_mask()) | (Gdk.ModifierType.CONTROL_MASK if self.ctrl else 0))==Gdk.ModifierType.CONTROL_MASK):
            self.blocked.add(code)
            if self.shared and self.synced and self.synced==self.current():
                self.send(f"syncpaste {self.synced}")
            else: self.begin("paste")
            return True
        return False

    def enable_sync(self,b):
        import fcntl
        from pathlib import Path
        if b.get_active():
            path=Path(os.environ["XDG_RUNTIME_DIR"])/"revolution-clipboard.lock"
            try:
                lock=path.open("a")
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:
                b.set_active(False)
                self.notify("Clipboard sync unavailable or active in another viewer")
                return
            self.lock=lock
            self.owner=self.clip.connect("owner-change",lambda *_:self.sync_text())
            self.sync_text()
            self.notify("Live desktop text available to the focused private app")
        else:
            if self.owner is not None:
                self.clip.disconnect(self.owner)
                self.owner=None
            self.forget()
            if self.lock: self.lock.close()
            self.lock=None
    def forget(self):
        self.generation+=1
        if self.synced:
            try: self.send("unsync")
            except (OSError,ValueError): pass
        self.synced=0
        self.shared=False
    def sync_text(self):
        self.forget()
        target=self.current()
        if not target or not self.sync.get_active(): return
        generation=self.generation
        self.synced=target
        def receive(_cb,text,*_):
            if self.generation!=generation or target!=self.current() or not self.sync.get_active(): return
            try:
                raw=text.encode("utf8") if text and len(text)<=MAX else b""
                if not valid(raw): return
                self.send(f"sync {target} "+base64.b64encode(raw).decode("ascii"))
                self.shared=True
            except Exception: self.notify("Clipboard sync unavailable")
        self.clip.request_text(receive,None)

