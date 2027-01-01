"""Host-only local file dialogs. No imported code is evaluated by this module."""
import threading, shlex, re
from gi.repository import Gtk,GLib
from catalog import SPEC,describe
from app_icons import picker,append_icon

def library(win):
    import sessions as ss
    from catalog import Registry
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    importing=False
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
    body.add(selector)
    bar=Gtk.Box(spacing=6)
    body.add(bar)
    registry=Registry(ss.STATE/"catalog",ss.options(ss.DEFAULT))
    def visible_rows(rows):
        #%special
        if ss.normal_mode():
            from catalog import sober_entry
            return {k:r for k,r in rows.items() if not sober_entry(k,r)}
        #%end
        return rows
    #%special
    normal_notice=Gtk.Label(label="Normal uses approved Cordial. Import or approve it here, then restart the session.",xalign=0,wrap=True)
    normal_notice.set_no_show_all(True)
    body.add(normal_notice)
    #%end
    def select(widget):
        key=widget.get_active_id()
        registry.prefs=ss.options(key)
        registry.fresh=key!=ss.DEFAULT
        reload(choose.get_active_id())
    selector_handler=selector.connect("changed",select)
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
    choose=picker(20)
    choose.set_tooltip_text("App to edit or remove")
    bar.pack_start(choose,True,True,0)
    names={}
    def reload(key=None):
        names.clear()
        choose.get_model().clear()
        for k,row in visible_rows(registry.rows()).items():
            names[k]=row["name"]
            append_icon(choose,registry,k,row,"  •" if row["auto"] else "")
        if not key or not choose.set_active_id(key): choose.set_active(0)
        restore_button.set_sensitive(bool(visible_rows(registry.archived())))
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
        if ask("Remove from library", "Remove "+registry.rows()[key]["name"]+" from all sessions’ app lists and startup? Running windows stay open. Files, installations and settings are kept. You can restore the entry later.","Remove"):
            registry.remove(key);reload()
    remove_button=button(bar,"Remove from library",remove)
    def restore():
        removed=visible_rows(registry.archived())
        if not removed:return
        d,b=dialog("Restore app","Restore")
        text(b,"Restore this app to all sessions with its saved settings, including startup preferences. Nothing opens now.")
        items=picker(32)
        for key,row in removed.items():
            append_icon(items,registry,key,row," · "+row["version"])
        items.set_active(0)
        b.add(items)
        d.show_all()
        try:
            if d.run()==Gtk.ResponseType.OK:reload(registry.restore(items.get_active_id()))
        finally:d.destroy()
    restore_button=button(bar,"Restore…",restore)
    #%special
    toggle=Gtk.CheckButton(label="Enable Sober for all sessions")
    toggle.set_active(not (registry.root/"sober-disabled").exists())
    toggle.set_tooltip_text("Keeps installed files, startup preferences and running windows. Restart the private session to apply all changes.")
    def switch_sober(button):
        from catalog import set_sober
        enabled=button.get_active()
        try:
            if enabled:
                from dependencies import sober_scope
                sober_scope()
            set_sober(registry.root,enabled)
            reload()
            report.set_text("Restart the private session to apply. Removed entries still require Restore.")
        except Exception as e:
            with button.handler_block(handler):button.set_active(not enabled)
            error(e)
    handler=toggle.connect("toggled",switch_sober)
    toggle.set_no_show_all(True)
    body.add(toggle)
    def permissions():
        from catalog import CORDIAL_REF
        key=choose.get_active_id()
        row=registry.rows().get(key,{})
        if row.get("ref")!=CORDIAL_REF:return
        grant=row.get("private_network") is not True
        action="Approve" if grant else "Revoke"
        question=("Allow the verified Cordial 0.37.8 bundle to use private session networking and GPU rendering? "
                  "This permits outbound downloads and keeps the same profile." if grant else
                  "Return this client to offline mode? Close any running client to end its existing network access.")
        if ask(action+" Cordial access",question+" Applies to all sessions on next launch.",action):
            registry.approve_client(key,grant)
            reload(key)
            report.set_text("Restart this private session to apply client routing.")
    permission=button(body,"Cordial access",permissions)
    permission.set_no_show_all(True)
    def permission_label(*_):
        from catalog import CORDIAL_REF
        row=registry.rows().get(choose.get_active_id(),{})
        permission.set_visible(row.get("ref")==CORDIAL_REF)
        permission.set_label(("Revoke" if row.get("private_network") else "Approve")+" Cordial network and GPU access…")
    def revolution_permissions():
        from catalog import approved_revolution,revolution_identity
        key=choose.get_active_id()
        row=registry.rows()[key]
        grant=not approved_revolution(row)
        action="Approve" if grant else "Revoke"
        detail=("Trust this exact imported bundle? Its official provenance has not been verified. "
                "It can use private networking, GPU and private Sober data, and request scoped browser sign-in and client launch. "
                "Ref: "+row["ref"]+"\nSHA-256: "+row["hash"]+"\nCommit: "+row["commit"]
                if grant else "End every running session using this bundle to remove active permissions.")
        if ask(action+" Revolution integration",detail,action):
            try:
                registry.approve_revolution(key,revolution_identity(row),grant)
                reload(key)
                report.set_text("Restart affected private sessions to apply.")
            except Exception as e:error(e)
    rev_permission=button(body,"Revolution integration…",revolution_permissions)
    rev_permission.set_no_show_all(True)
    def revolution_label(*_):
        from catalog import REV_REF,TRUSTED,approved_revolution
        row=registry.rows().get(choose.get_active_id(),{})
        rev_permission.set_visible(row.get("ref")==REV_REF and (row.get("hash") not in TRUSTED or row.get("official_generation")))
        rev_permission.set_label(("Revoke" if approved_revolution(row) else "Approve")+" Revolution integration…")
    choose.connect("changed",revolution_label)
    revolution_label()
    choose.connect("changed",permission_label)
    permission_label()
    #%end
    reload()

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
        nonlocal importing
        if importing:return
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
        importing=True
        selector.set_sensitive(False)
        uploads.set_sensitive(False)
        bar.set_sensitive(False)
        report.set_text("Reviewing local files…")
        def finish(result):
            nonlocal importing
            importing=False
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
        remove_button.set_sensitive(bool(choose.get_active_id()))
    choose.connect("changed",sensitivity)
    sensitivity()
    def refresh():
        if importing:return
        chosen=selector.get_active_id()
        with selector.handler_block(selector_handler):
            selector.remove_all()
            for key,name in ss.listing().items():selector.append(key,name)
            if not chosen or not selector.set_active_id(chosen):selector.set_active_id(ss.DEFAULT)
        #%special
        normal_notice.set_visible(ss.normal_mode())
        toggle.set_visible(not ss.normal_mode())
        with toggle.handler_block(handler):
            toggle.set_active(not (registry.root/"sober-disabled").exists())
        #%end
        select(selector)
    return body,refresh,lambda:importing
