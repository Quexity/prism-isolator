"""Host GTK pickers. Use local icons only. Never execute desktop commands."""
import functools,os,re,stat,subprocess
from pathlib import Path
from gi.repository import Gtk,GdkPixbuf,GLib
from catalog import box

def picker(width):
    c=Gtk.ComboBox.new_with_model(Gtk.ListStore(str,GdkPixbuf.Pixbuf,str))
    c.set_id_column(0)
    picture=Gtk.CellRendererPixbuf()
    c.pack_start(picture,False)
    c.add_attribute(picture,"pixbuf",1)
    text=Gtk.CellRendererText()
    text.set_property("ellipsize",3)
    text.set_property("width-chars",width)
    c.pack_start(text,True)
    c.add_attribute(text,"text",2)
    return c

def append_icon(widget,registry,key,row,suffix=""):
    widget.get_model().append([key,app_icon(registry,key,row),row["name"]+suffix])

def valid(name):
    return isinstance(name,str) and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{0,180}",name)

def small(root,relative,limit):
    try:
        p=(root/relative).resolve(strict=True)
        if not p.is_relative_to(root.resolve(strict=True)):return
        with os.fdopen(os.open(p,os.O_NOFOLLOW|os.O_RDONLY|os.O_NONBLOCK),"rb") as f:
            st=os.fstat(f.fileno())
            if stat.S_ISREG(st.st_mode) and 0<st.st_size<=limit:
                data=f.read(limit+1)
                if len(data)==st.st_size:return data
    except (OSError,RuntimeError,ValueError):pass

def desktop_icon(root,app):
    path=Path("applications")/(app+".desktop")
    data=small(root,path,65536)
    if not data and root.name=="share" and root.parent.name=="exports":
        # Installed Flatpak exports are usually symlinks into that app.
        data=small(root.parent.parent/"app"/app,Path("current/active/export/share")/path,65536)
    if not data:return
    group=False
    for line in data.decode("utf-8","replace").splitlines():
        if line.startswith("["):group=line.strip()=="[Desktop Entry]"
        if group and line.startswith("Icon="):
            name=line[5:].strip().removesuffix(".png").removesuffix(".svg")
            if valid(name):return name
            return

def png(data):
    # Decode even a bundle-provided PNG away from the GTK process. Only one
    # bounded RGBA raster leaves the offline child. No bundle files mounted.
    if not data or not data.startswith(b"\x89PNG\r\n\x1a\n"):return
    script="""from PIL import Image
import io,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
with Image.open(io.BytesIO(sys.stdin.buffer.read()),formats=["PNG"]) as im:
    if 0<im.width<=512 and 0<im.height<=512:
        sys.stdout.buffer.write(im.convert("RGBA").resize((24,24),Image.Resampling.LANCZOS).tobytes())
"""
    try:
        p=subprocess.run(box()+["python3","-IB","-c",script],input=data,stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL,timeout=2)
        if not p.returncode and len(p.stdout)==2304:
            return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(p.stdout),GdkPixbuf.Colorspace.RGB,True,8,24,24,96)
    except (OSError,subprocess.TimeoutExpired):pass

def theme(name):
    if valid(name):
        try:return Gtk.IconTheme.get_default().load_icon(name,24,Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:pass

@functools.lru_cache(maxsize=4)
def exported(root):
    icons=Gtk.IconTheme.new()
    icons.set_search_path([str(root/"icons")])
    icons.set_custom_theme("hicolor")
    return icons

def icon_files(root,app):
    name=desktop_icon(root,app)
    for candidate in dict.fromkeys((name,app)):
        if not valid(candidate):continue
        for n in (48,64,32,128,256,24,512):
            data=small(root,f"icons/hicolor/{n}x{n}/apps/{candidate}.png",2**20)
            if data:
                result=png(data)
                if result:return result

@functools.lru_cache(maxsize=256)
def lookup(base,key,kind,app,ref,commit):
    if valid(app):
        if (kind=="flatpak" and re.fullmatch("(?:\\.official-)?[0-9a-f]{32}",key) and
                re.fullmatch(r"app/[A-Za-z0-9._-]+/[A-Za-z0-9_]+/[A-Za-z0-9._-]+",ref)
                and re.fullmatch("[a-f0-9]{64}",commit)):
            store=base/key/"store"
            try:
                root=(store/ref/commit/"files/share").resolve(strict=True)
                if root.is_relative_to(store):
                    found=icon_files(root,app)
                    if found:return found
            except (RuntimeError,OSError):pass
        local=Path(GLib.get_user_data_dir())
        roots=[local,local/"flatpak/exports/share",Path("/var/lib/flatpak/exports/share"),
               *map(Path,GLib.get_system_data_dirs())]
        for root in dict.fromkeys(roots):
            if not root.is_absolute():continue
            name=desktop_icon(root,app)
            if name:
                found=theme(name)
                if found:return found
                if root.parent.name=="exports":
                    try:return exported(root).load_icon(name,24,Gtk.IconLookupFlags.FORCE_SIZE)
                    except GLib.Error:pass
            found=icon_files(root,app)
            if found:return found
        found=theme(app)
        if found:return found
    name={"py":"text-x-python","folder":"folder","deb":"package-x-generic"}.get(kind,"application-x-executable")
    return theme(name) or theme("application-x-executable") or theme("image-missing")

def app_icon(registry,key,row):
    kind=row.get("kind")
    ref=row.get("ref","")
    app=""
    #%special
    if kind=="sober":
        from catalog import SOBER
        app=SOBER
    #%end
    if kind=="flatpak" and ref.startswith("app/"):app=ref.split("/")[1]
    if kind=="deb":app=Path(row.get("entry","")).name
    if kind in ("py","folder","appimage"):app=row.get("desktop_id",row.get("name",""))
    from catalog import deployment
    item=deployment(registry.root,key,row)
    return lookup(registry.root,item.name,kind,app,ref,row.get("commit",""))
