"""Viewer-only persistent client selection. Applies at a private restart."""
import re
from catalog import approved

def choice(prefs):
    path=prefs/"client"
    try:value=path.read_text("ascii")
    except FileNotFoundError:return "sober"
    except (OSError,UnicodeError):return "none"
    return value if re.fullmatch("sober|[a-f0-9]{32}",value) else "none"

def available(registry,scope):
    rows=registry.rows()
    choices={}
    if scope and "sober" in rows:choices["sober"]="Sober"
    for k,v in rows.items():
        if approved(v):choices[k]="Cordial · experimental"
    return choices

def attach(win,side,registry,current,scope,restart):
    from gi.repository import Gtk
    import sessions as ss
    side.add(Gtk.Label(label="Session client",xalign=0))
    pick=Gtk.ComboBoxText()
    side.add(pick)
    pick.set_tooltip_text("Used for supported Revolution launch requests. Changes restart this private session.")
    last=[None]
    def update():
        stamp=registry.stamp()
        if stamp==last[0]:return
        last[0]=stamp
        items=available(registry,scope)
        with pick.handler_block(handler):
            pick.remove_all()
            if current not in items:
                pick.append(current,"Sober · unavailable" if current=="sober" else "Client unavailable")
            for k,v in items.items():pick.append(k,v)
            pick.set_active_id(current)
            pick.set_sensitive(any(k!=current for k in items))
    def change(_):
        key=pick.get_active_id()
        with pick.handler_block(handler):pick.set_active_id(current)
        if key==current or key not in available(registry,scope):return
        alt=key!="sober"
        d=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,text="Restart this session with "+("Cordial" if alt else "Sober")+"?")
        detail="All apps in this private session will close. Other sessions keep running."
        if alt:detail+=" Only supported Revolution requests and public place links can be routed. Browser tickets and private links are rejected. Automatic reconnect is unverified."
        d.format_secondary_text(detail)
        d.add_button("Cancel",Gtk.ResponseType.CANCEL)
        d.add_button("Restart session",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        try:
            if d.run()!=Gtk.ResponseType.OK or key not in available(registry,scope):return
            if alt:
                from catalog import approved
                if not approved(registry.verify_client(key)):return
            ss.atomic(registry.prefs/"client",key)
            restart()
        except Exception:
            err=Gtk.MessageDialog(transient_for=win,modal=True,buttons=Gtk.ButtonsType.CLOSE,
                 text="Could not apply the client. Check its installation and restart the session.")
            err.run()
            err.destroy()
        finally:d.destroy()
    handler=pick.connect("changed",change)
    update()
    return update
