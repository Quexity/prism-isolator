"""YAML-only FileChooser on the isolated session bus. Never use a host bus or host URI."""
import configparser, os, re, time, secrets, sys
from pathlib import Path
from gi.repository import Gio,GLib
from catalog import REV,approved_revolution,read_rows
from presets import request,answer,inbox

runtime=Path(os.environ["XDG_RUNTIME_DIR"])
if (os.getenv("LAB_PRIVATE")!="1" or os.getenv("DISPLAY")!=":83"
    or os.readlink("/proc/self/ns/net")==os.getenv("OUTER_NETWORK")
    or os.environ.get("DBUS_SESSION_BUS_ADDRESS")!="unix:path="+str(runtime/"bus")
    or not Path("/lab/session").is_file() or Path("/dev/input").exists()):
    sys.exit(1)
while not (runtime/"wi-chooser-ready").exists():time.sleep(.25)
conn=Gio.bus_get_sync(Gio.BusType.SESSION)
def dbus(op,args):
 return conn.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus",op,args,None,Gio.DBusCallFlags.NONE,1000,None).unpack()[0]
portal="org.freedesktop.portal.Desktop"
interface="org.freedesktop.portal.FileChooser"
xml="""<node><interface name="org.freedesktop.portal.FileChooser">
<property name="version" type="u" access="read"/>
<method name="OpenFile"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
<method name="SaveFile"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
</interface></node>"""

def trusted(sender):
    # DBus sees the Flatpak proxy. Check its immutable metadata against the pinned catalogue.
    try:
        pid=dbus('GetConnectionUnixProcessID',GLib.Variant('(s)',(sender,)))
        proc=Path('/proc',str(pid))
        if (proc/'comm').read_text().strip()!='xdg-dbus-proxy':return False
        info=configparser.ConfigParser(interpolation=None)
        info.read(proc/'root/.flatpak-info')
        if info['Application']['name']!=REV:return False
        instance=info['Instance']
        for key,row in read_rows(Path('/catalog')).items():
            if (approved_revolution(row) and instance['app-commit']==row['commit']
                and instance['app-path'].startswith('/catalog/'+key+'/store/app/'+REV+'/')):
                return True
    except (GLib.Error,OSError,KeyError,ValueError,configparser.Error):pass
    return False

pending=None
def finish(uri=None):
    global pending
    if not pending:return
    nonce,sender,req,deadline,handle=pending
    pending=None
    conn.unregister_object(handle)
    request.unlink(missing_ok=True)
    answer.unlink(missing_ok=True)
    # GTK's native dialog expects an array of URIs even on cancellation.
    items=[uri] if uri and trusted(sender) else []
    result=GLib.Variant('(ua{sv})',(0 if items else 1,{'uris':GLib.Variant('as',items)}))
    conn.emit_signal(sender,req,'org.freedesktop.portal.Request','Response',result)

def poll(nonce):
    if not pending or pending[0]!=nonce:return False
    try:
        if time.monotonic()>=pending[3]:finish()
        elif answer.exists():
            path=inbox/(nonce+'.yaml')
            if answer.read_text()==nonce and path.is_file() and not path.is_symlink():
                finish(path.as_uri())
                def expire():
                    path.unlink(missing_ok=True)
                    return False
                GLib.timeout_add_seconds(90,expire)
            else:finish()
    except OSError:finish()
    return bool(pending)

def close(c,s,path,iface,method,args,inv):
    if pending and pending[1]==s and pending[2]==path:finish()
    inv.return_value(None)

def call(c,s,path,iface,method,args,inv):
    global pending
    parent,title,opts=args.unpack()
    token=opts.get("handle_token")
    allowed=opts.get("filters")==[("YAML files (*.yaml;*.yml)",[(0,"*.yaml"),(0,"*.yml")])]
    if (pending or not trusted(s) or not isinstance(token,str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,96}",token)
        or not allowed or opts.get("multiple") or opts.get("directory")):
        inv.return_dbus_error("org.freedesktop.portal.Error.NotAllowed","Unsupported private file request")
        return
    req='/org/freedesktop/portal/desktop/request/'+s[1:].replace('.','_')+'/'+token
    nonce=secrets.token_hex(16)
    handle=conn.register_object(req,close_node.interfaces[0],close,None,None)
    pending=(nonce,s,req,time.monotonic()+120,handle)
    inv.return_value(GLib.Variant('(o)',(req,)))
    if method=="SaveFile":
        # Only a new, randomly named path in the client's own private data. No guest path on the host.
        folder=Path.home()/".local/share/RevolutionMacro"
        name=time.strftime("Preset-%Y%m%d-%H%M%S-")+nonce[:10]+".yaml"
        def save():
            if pending and pending[0]==nonce:finish((folder/name).as_uri())
            return False
        GLib.timeout_add(120,save)
    else:
        request.write_text(nonce)
        GLib.timeout_add(150,poll,nonce)

close_node=Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.freedesktop.portal.Request"><method name="Close"/></interface></node>')
node=Gio.DBusNodeInfo.new_for_xml(xml)
conn.register_object('/org/freedesktop/portal/desktop',node.interfaces[0],call,lambda *_:GLib.Variant('u',3),None)
if dbus('RequestName',GLib.Variant('(su)',(portal,4)))!=1:
    sys.exit("Private preset service unavailable")
GLib.MainLoop().run()
