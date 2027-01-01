"""Native GTK session controls. Only fixed-size RGBA icon data crosses the display pipe."""
import re
from app_icons import picker,append_icon,app_icon
from gi.repository import Gtk,GdkPixbuf,GLib

def icon_button(icon,tip,fn):
    b=Gtk.Button.new_from_icon_name(icon,Gtk.IconSize.BUTTON)
    b.set_can_focus(False)
    b.set_tooltip_text(tip)
    b.get_accessible().set_name(tip)
    b.connect("clicked",lambda *_:fn())
    return b

def heading(s):
    w=Gtk.Label(xalign=0)
    w.set_markup("<b>"+GLib.markup_escape_text(s)+"</b>")
    return w

def decode(data):
    out={}
    while data:
        key=data[:32].rstrip(b"\0").decode("ascii")
        if len(data)<33 or not re.fullmatch(r"sober|[0-9a-f]{32}|w:[0-9a-f]{8}:[a-zA-Z0-9_.-]{0,21}",key):raise ValueError("Invalid app status")
        flags=data[32]
        size=24*24*4 if flags&4 else 0
        if flags>7 or len(data)<33+size or key in out or len(out)>=256:raise ValueError("Invalid app record")
        out[key]=(flags,data[33:33+size])
        data=data[33+size:]
    return out

import os

class Apps:
    def __init__(self,box,registry,send,notify,normal_mode=False):
        self.normal_mode=normal_mode
        self.registry=registry
        self.send=send
        self.notify=notify
        self.names={}
        self.records={}
        self.rows={}
        self.buttons={}
        self.previous=""
        self.stamp=None
        self.checked=0
        self.running=False
        self.head=heading("Running apps")
        box.add(self.head)
        scroll=Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(90)
        self.list=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        scroll.add(self.list)
        box.pack_start(scroll,True,True,0)
        tools=Gtk.Box(spacing=6)
        self.pick=picker(12)
        self.pick.set_tooltip_text("Choose a registered app")
        tools.pack_start(self.pick,True,True,0)
        self.launch=Gtk.Button(label="Open")
        self.launch.set_can_focus(False)
        self.launch.set_tooltip_text("Launch in this session")
        self.launch.connect("clicked",lambda *_:send("open "+self.pick.get_active_id()))
        tools.add(self.launch)
        box.add(heading("Open app"))
        box.add(tools)
        self.pick.connect("changed",lambda *_:self.enabled())
        self.reload()
    def reload(self):
        self.stamp=self.registry.stamp()
        self.rows=self.registry.rows()
        #%special
        if self.normal_mode:
            from catalog import sober_entry
            self.rows={k:r for k,r in self.rows.items() if not sober_entry(k,r)}
        #%end
        self.names={k:r["name"] for k,r in self.rows.items()}
        self.rebuild()
    def enabled(self):
        self.launch.set_sensitive(bool(self.running and self.pick.get_active_id()))
    def rebuild(self):
        old=self.pick.get_active_id()
        self.pick.get_model().clear()
        for k,title in self.names.items():
            #%special
            if k=="sober" and os.environ.get("RI_CLIENT","sober")!="sober":continue
            #%end
            if k not in self.records:append_icon(self.pick,self.registry,k,self.rows[k])
        if not old or not self.pick.set_active_id(old):self.pick.set_active(0)
        self.enabled()
        for child in self.list.get_children():child.destroy()
        self.buttons={}
        self.head.set_text("Running apps   ·   "+str(len(self.records)))
        self.head.set_markup("<b>"+self.head.get_text()+"</b>")
        if not self.records:
            empty=Gtk.Label(label="No apps running",xalign=0)
            empty.get_style_context().add_class("dim-label")
            self.list.add(empty)
        for k,(flags,pixels) in self.records.items():
            name=self.names.get(k,(k[11:] or "Private window") if k.startswith("w:") else "Unregistered app")
            row=Gtk.Box(spacing=5)
            self.list.add(row)
            if pixels:
                pb=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(pixels),GdkPixbuf.Colorspace.RGB,True,8,24,24,96)
                icon=Gtk.Image.new_from_pixbuf(pb)
            else:icon=Gtk.Image.new_from_pixbuf(app_icon(self.registry,k,self.rows.get(k,{})))
            icon.set_size_request(26,26)
            row.add(icon)
            title=Gtk.Label(label=name,xalign=0,ellipsize=3)
            title.set_tooltip_text(name if flags&1 else name+" · Waiting for a verified window")
            row.pack_start(title,True,True,0)
            focus=icon_button("find-location-symbolic","Focus "+name,lambda key=k:self.send("focus "+key))
            focus.set_label("Focus")
            focus.set_always_show_image(True)
            close=icon_button("window-close-symbolic","Close "+name,lambda key=k:self.send("close "+key))
            focus.set_sensitive(bool(flags&1))
            close.set_sensitive(bool(flags&2))
            row.add(focus);row.add(close)
            self.buttons[k]=(focus,close,title)
        self.list.show_all()
    def snapshot(self,raw):
        self.records=decode(raw)
        self.rebuild()
    def state(self,running,focused):
        self.running=running
        self.enabled()
        if GLib.get_monotonic_time()>self.checked:
            self.checked=GLib.get_monotonic_time()+1000000
            if self.stamp!=self.registry.stamp():self.reload()
        for k,(focus,close,title) in self.buttons.items():
            css=focus.get_style_context()
            if (k==focused)!=css.has_class("suggested-action"):
                (css.add_class if k==focused else css.remove_class)("suggested-action")
    def __call__(self,note):
        if note and note!=self.previous:
            self.previous=note
            self.notify(re.sub(r" window [0-9]+ mapped on :83$"," is open",note).replace(" on :83",""))
