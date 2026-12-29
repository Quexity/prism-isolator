"""Host-only local file dialogs. No imported code is evaluated by this module."""
import threading, shlex, re
from gi.repository import Gtk,GLib
from catalog import SPEC,describe

def install_ui(win,bar,uploads,registry,send,locked):
    def dialog(title,ok):
        d=Gtk.Dialog(title=title,transient_for=win,modal=True)
        d.add_button("Cancel",Gtk.ResponseType.CANCEL)
        d.add_button(ok,Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        b=d.get_content_area(); b.set_spacing(10);b.set_border_width(15)
        return d,b
    def text(box,s):
        label=Gtk.Label(label=s,xalign=0,selectable=True,wrap=True,max_width_chars=72)
        box.pack_start(label,False,False,0)
        return label
    def ask(title,s,ok):
        d,b=dialog(title,ok)
        text(b,s)
        d.show_all()
        try: return d.run()==Gtk.ResponseType.OK
        finally: d.destroy()
    def error(e):
        d=Gtk.MessageDialog(transient_for=win,modal=True,buttons=Gtk.ButtonsType.CLOSE,
                            message_type=Gtk.MessageType.ERROR,text="Could not complete this action")
        d.format_secondary_text(str(e)[:450]);d.run();d.destroy()
    def button(box,title,callback):
        b=Gtk.Button(label=title)
        b.set_can_focus(False)
        def invoke(*a):
            try:
                locked()
                callback()
            except Exception as e: error(e)
        b.connect("clicked",invoke);box.pack_start(b,False,False,0)
        return b
    def combo():
        c=Gtk.ComboBoxText()
        cell=c.get_cells()[0];cell.set_property("ellipsize",3);cell.set_property("width-chars",22)
        return c
    choose=combo()
    choose.set_tooltip_text("Selected app for Open, Focus, Edit and Remove")
    bar.pack_start(choose,False,False,0)
    names={}
    def reload(key="sober"):
        names.clear()
        choose.remove_all()
        for k,row in registry.rows().items():
            names[k]=row["name"]
            choose.append(k,row["name"]+("  •" if row["auto"] else ""))
        if not choose.set_active_id(key): choose.set_active_id("sober")
    reload()
    last=[registry.stamp()]
    def monitor():
        stamp=registry.stamp()
        if stamp!=last[0]:
            last[0]=stamp
            reload(choose.get_active_id() or "sober")
        return True
    GLib.timeout_add_seconds(2,monitor)
    def action(cmd):
        key=choose.get_active_id()
        if key: send(cmd+" "+key)
    launch=button(bar,"Open app",lambda:action("open"))
    launch.get_style_context().add_class("suggested-action")
    focus=button(bar,"Focus app",lambda:action("focus"))
    def edit():
        key=choose.get_active_id()
        row=registry.rows()[key]
        d,b=dialog("Edit app","Save")
        text(b,"Display name")
        name=Gtk.Entry(text=row["name"],max_length=64)
        b.add(name)
        target=row.get("entry")
        if row["kind"] in ("folder","deb"):
            text(b,"Entry script relative to the project root" if row["kind"]=="folder" else "Packaged executable")
            scripts=combo()
            for entry in row["entries"]: scripts.append(entry,entry)
            scripts.set_active_id(target); b.add(scripts)
        text(b,"Current registration\n"+describe(row))
        editable=row["kind"] in ("py","folder","appimage","deb")
        if editable:
            text(b,"Arguments · quote spaces, no shell expansion")
            args=Gtk.Entry(text=shlex.join(row.get("args",[])));b.add(args)
        auto=Gtk.CheckButton(label="Open automatically in this session")
        auto.set_active(row["auto"]);b.add(auto)
        d.show_all()
        try:
            if d.run()==Gtk.ResponseType.OK:
                if row["kind"] in ("folder","deb"): target=scripts.get_active_id()
                registry.edit(key,name.get_text(),target,auto.get_active(),args.get_text() if editable else "")
                reload(key)
        finally: d.destroy()
    button(bar,"Edit app",edit)
    def remove():
        key=choose.get_active_id()
        if key=="sober": raise ValueError("Sober is required. Turn off its autostart under Edit app if needed.")
        if ask("Remove from all sessions", "Unregister "+registry.rows()[key]["name"]+" from all sessions? Running windows stay open. Original files and stored data are kept.","Unregister"):
            registry.remove(key);reload()
    remove_button=button(bar,"Remove",remove)

    report=Gtk.Label(label="•  Opens at startup",ellipsize=3,xalign=0,max_width_chars=48)
    def script(entries):
        d,b=dialog("Choose a Python entry script","Select script")
        text(b,"Working directory is the selected project root.")
        scripts=combo()
        for entry in entries:scripts.append(entry,entry)
        scripts.set_active(0);b.add(scripts)
        scripts.connect("changed",lambda w:w.set_tooltip_text(w.get_active_id()))
        d.set_default_size(540,-1)
        d.show_all()
        try: return scripts.get_active_id() if d.run()==Gtk.ResponseType.OK else None
        finally: d.destroy()
    def confirm(info):
        flat=info["kind"]=="flatpak"
        return ask("Review import for all sessions",describe(info)+"\n\nOnly use software you trust. Apps on the private display can see or control each other. Nothing launches during registration.\n"+
                   ("Install a local copy in this launcher's separate Flatpak store?" if flat else "Copy into the local app collection?"),
                   "Install privately" if flat else "Register")
    def main_call(f,*args):
        reply=[];event=threading.Event()
        def on_main():
            try: reply.append(f(*args))
            except Exception as e: reply.append(e)
            finally: event.set()
            return False
        GLib.idle_add(on_main);event.wait()
        if isinstance(reply[0],Exception): raise reply[0]
        return reply[0]
    def upload(kind):
        folder=kind=="folder"
        picker=Gtk.FileChooserDialog(title="Select a Python project" if folder else "Select local file",
            transient_for=win,action=Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN)
        picker.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Select",Gtk.ResponseType.OK)
        picker.set_local_only(True)
        if not folder:
            flt=Gtk.FileFilter();flt.set_name(SPEC[kind])
            for ext in {SPEC[kind],SPEC[kind].lower(),SPEC[kind].upper()}: flt.add_pattern("*"+ext)
            picker.add_filter(flt)
        try:
            if picker.run()!=Gtk.ResponseType.OK: return
            path=picker.get_filename()
        finally: picker.destroy()
        if not path: return
        uploads.set_sensitive(False)
        bar.set_sensitive(False)
        report.set_text("Reviewing local files…")
        def finish(result):
            uploads.set_sensitive(True)
            bar.set_sensitive(True)
            if isinstance(result,Exception): report.set_text("Import failed");error(result)
            elif result: reload(result);report.set_text("Registered · use Open app")
            else: report.set_text("Cancelled")
            return False
        def work():
            try:
                approve=lambda info:main_call(confirm,info)
                if folder: outcome=registry.folder(path,lambda entries:main_call(script,entries),approve)
                else: outcome=registry.add(path,kind,approve)
            except Exception as e: outcome=e
            GLib.idle_add(finish,outcome)
        threading.Thread(target=work,daemon=True).start()
    for k,title in (("flatpak","Upload Flatpak"),("appimage","Upload AppImage"),("deb","Upload .deb"),("py","Upload .py"),("folder","Upload folder")):
        button(uploads,title,lambda k=k:upload(k))
    bar.pack_start(report,True,True,6)
    report.get_style_context().add_class("dim-label")
    report.set_single_line_mode(True)
    caption=Gtk.Label(label="Shared across sessions  ·  Local files",ellipsize=3,xalign=0)
    caption.get_style_context().add_class("dim-label")
    uploads.pack_start(caption,True,True,6)
    def state(ready,tracked):
        key=choose.get_active_id()
        launch.set_sensitive(bool(ready and key))
        focus.set_sensitive(bool(ready and key and key==tracked))
        remove_button.set_sensitive(bool(key and key!="sober"))
    choose.connect("changed",lambda w:remove_button.set_sensitive(bool(w.get_active_id() and w.get_active_id()!="sober")))
    state(False,False)
    def feedback(value):
        if value and value!=feedback.previous:
            pretty=re.sub(r" window [0-9]+ mapped on :83$"," is open",value)
            pretty=re.sub(r"^Focused private window [0-9]+$","Window focused",pretty)
            pretty=re.sub(r" on :83$","",pretty)
            report.set_text(pretty)
            report.set_tooltip_text(value)
            feedback.previous=value
    feedback.selected=choose.get_active_id
    feedback.names=names
    feedback.state=state
    feedback.previous=""
    return feedback
