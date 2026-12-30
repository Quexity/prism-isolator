"""One explicit YAML selection. Guest supplies no host filename or picker parameters."""
import os, re, base64
from pathlib import Path
MAX=1024*1024
r=Path(os.environ["XDG_RUNTIME_DIR"])
request=r/"wi-preset-request"
answer=r/"wi-preset-answer"
inbox=r/"revo-open"
last=None

def valid(key):
    return bool(re.fullmatch('[0-9a-f]{32}',key))

def poll():
    global last
    try:
        key=request.read_text()
        if key!=last and valid(key):
            last=key
            return b'\x02'+key.encode()
    except (OSError,UnicodeError):pass
    return b""

def deliver(key,value):
    try:
        if not valid(key) or last!=key or request.read_text()!=key:return
        accepted=False
        if value!="-" and len(value)<=4*((MAX+2)//3):
            raw=base64.b64decode(value,validate=True)
            if 0<len(raw)<=MAX and b"\0" not in raw:
                with (inbox/(key+".yaml")).open("xb") as out:out.write(raw)
                accepted=True
        answer.write_text(key if accepted else "-")
    except (OSError,ValueError):pass

def read_yaml(path):
    from diagnostics import directory,regular
    path=Path(path)
    if path.suffix.lower() not in (".yaml",".yml") or not path.is_absolute():raise ValueError()
    # No links, devices, pipes, changing files or unbounded reads.
    with directory(path.parent,private=False) as fd:
        st=os.stat(path.name,dir_fd=fd,follow_symlinks=False)
        if not regular(st) or not 0<st.st_size<=MAX:raise ValueError()
        with os.fdopen(os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),"rb") as f:
            if not os.path.samestat(st,os.fstat(f.fileno())):raise ValueError()
            raw=f.read(MAX+1)
            if len(raw)!=st.st_size or os.fstat(f.fileno()).st_mtime_ns!=st.st_mtime_ns:raise ValueError()
    if "\0" in raw.decode("utf-8"):raise ValueError()
    return base64.b64encode(raw).decode("ascii")

def choose(win,key,send,notify,name):
    from gi.repository import Gtk,GLib
    if not valid(key):return
    d=Gtk.FileChooserDialog(title="Import preset into Revolution · "+name,transient_for=win,
        action=Gtk.FileChooserAction.OPEN,modal=True,destroy_with_parent=True)
    d.set_local_only(True)
    d.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Send this preset",Gtk.ResponseType.OK)
    f=Gtk.FileFilter()
    f.set_name("YAML preset · 1 MiB maximum")
    for pattern in ("*.yaml","*.yml"):f.add_pattern(pattern)
    d.add_filter(f)
    d.set_extra_widget(Gtk.Label(label="Only send a trusted preset. Its contents will be available to this session’s Revolution app."))
    def response(dialog,code):
        value="-"
        if code==Gtk.ResponseType.OK:
            try:value=read_yaml(dialog.get_filename())
            except (OSError,ValueError,TypeError):notify("Choose a regular UTF-8 YAML file up to 1 MiB, without links.")
        dialog.destroy()
        try:send("preset "+key+" "+value)
        except (OSError,ValueError):notify("Session unavailable")
    def expire():
        if d.get_visible():d.response(Gtk.ResponseType.CANCEL)
        return False
    d.connect("response",response)
    GLib.timeout_add_seconds(100,expire)
    d.show_all()
