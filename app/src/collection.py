"""Host-only local file dialogs. No imported code is evaluated by this module."""
import threading, shlex, re
from gi.repository import Gtk,GLib
from catalog import SPEC,describe

def manage(parent):
    import sessions as ss
    from catalog import Registry
    win=Gtk.Dialog(title="App library",transient_for=parent,modal=True)
    win.set_default_size(650,-1)
    done=win.add_button("Done",Gtk.ResponseType.CLOSE)
    body=win.get_content_area()
    body.set_border_width(18)
    body.set_spacing(12)
    from sidebar import heading
    body.add(heading("Add an app for all sessions"))
    uploads=Gtk.Box(spacing=6)
    body.add(uploads)
    body.add(Gtk.Separator())
    body.add(heading("Session preferences"))
    body.add(Gtk.Label(label="Edit names, launch options and startup for one session. Remove unregisters an app everywhere.",xalign=0,wrap=True,max_width_chars=73))
    selector=Gtk.ComboBoxText()
    for k,name in ss.listing().items():selector.append(k,name)
    selector.set_active_id(ss.DEFAULT)
    body.add(selector)
    bar=Gtk.Box(spacing=6)
    body.add(bar)
    registry=Registry(ss.STATE/"catalog",ss.options(ss.DEFAULT))
    def select(widget):
        key=widget.get_active_id()
        registry.prefs=ss.options(key)
        registry.fresh=key!=ss.DEFAULT
        reload(choose.get_active_id())
    selector.connect("changed",select)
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
                callback()
            except Exception as e: error(e)
        b.connect("clicked",invoke);box.pack_start(b,False,False,0)
        return b
    def combo():
        c=Gtk.ComboBoxText()
        cell=c.get_cells()[0];cell.set_property("ellipsize",3);cell.set_property("width-chars",22)
        return c
    choose=combo()
    choose.set_tooltip_text("App to edit or remove")
    bar.pack_start(choose,True,True,0)
    names={}
    #%special
    def reload(key="sober"):
    #%generic def reload(key=None):
    #%end
        names.clear()
        choose.remove_all()
        for k,row in registry.rows().items():
            names[k]=row["name"]
            choose.append(k,row["name"]+("  •" if row["auto"] else ""))
        #%special
        if not choose.set_active_id(key): choose.set_active_id("sober")
        #%generic if not key or not choose.set_active_id(key): choose.set_active(0)
        #%end
    reload()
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
    edit_button=button(bar,"Edit app",edit)
    def remove():
        key=choose.get_active_id()
        #%special
        if key=="sober": raise ValueError("Sober is required. Turn off its autostart under Edit app if needed.")
        #%end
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
        done.set_sensitive(False)
        selector.set_sensitive(False)
        uploads.set_sensitive(False)
        bar.set_sensitive(False)
        report.set_text("Reviewing local files…")
        def finish(result):
            done.set_sensitive(True)
            selector.set_sensitive(True)
            uploads.set_sensitive(True)
            bar.set_sensitive(True)
            if isinstance(result,Exception): report.set_text("Import failed");error(result)
            elif result: reload(result);report.set_text("Registered · open from a viewer")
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
    for k,title in (("flatpak","Flatpak"),("appimage","AppImage"),("deb",".deb"),("py",".py"),("folder","Folder")):
        button(uploads,title,lambda k=k:upload(k))
    body.add(report)
    report.get_style_context().add_class("dim-label")
    def sensitivity(*_):
        edit_button.set_sensitive(bool(choose.get_active_id()))
        #%special
        remove_button.set_sensitive(bool(choose.get_active_id() and choose.get_active_id()!="sober"))
        #%generic remove_button.set_sensitive(bool(choose.get_active_id()))
        #%end
    choose.connect("changed",sensitivity)
    sensitivity()
    win.connect("delete-event",lambda *_:not done.get_sensitive())
    win.show_all()
    try:
        while True:
            win.run()
            if done.get_sensitive():break
    finally:win.destroy()
