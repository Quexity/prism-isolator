"""Display settings are read once per launch, never from guest frames."""
PRESETS={"1280x720":(1280,720), "1366x768":(1366,768), "1920x1080":(1920,1080)}
DEFAULT="1280x720"
BACKENDS=("wayland","x11")

def encode(backend,size):
    if backend not in BACKENDS or size not in PRESETS:
        raise ValueError("Unsupported private display setting")
    # Retain the original backend-only form at the default resolution.
    return backend if size==DEFAULT else backend+" "+size

def decode(text):
    backend,_,size=text.strip().partition(" ")
    if backend not in BACKENDS or (size and size not in PRESETS):
        raise ValueError("Invalid private display setting")
    return backend,size or DEFAULT

def load(path):
    try:
        with path.open("rb") as src:
            data=src.read(64)
        if len(data)<64: return decode(data.decode("ascii"))
    except (OSError,ValueError): pass
    return "wayland",DEFAULT

NORMAL=("x11","1366x768")

def normal_display(config,drm=None):
    """Prefer only the native configuration verified with the RTX 3070."""
    from pathlib import Path
    import os
    try:
        if config.read_text().strip()!="kwin":
            return NORMAL,"X11 fallback: native KWin is not configured"
        if not all(os.access("/usr/bin/"+name,os.X_OK) for name in ("kwin_wayland","Xwayland","glxgears")):
            return NORMAL,"X11 fallback: KWin or Xwayland tools unavailable"
        devices=list((drm or Path("/sys/class/drm")).glob("renderD*"))
        if len(devices)==1 and os.access("/dev/dri/"+devices[0].name,os.R_OK|os.W_OK):
            gpu=devices[0]/"device"
            if ((gpu/"vendor").read_text().strip()=="0x10de" and
                (gpu/"driver").resolve(strict=True).name=="nvidia"):
                return ("wayland",NORMAL[1]),"trying private GPU KWin on the detected NVIDIA render node"
    except OSError:pass
    return NORMAL,"X11 fallback: GPU configuration has not been validated"

def normal(prefs,default=False):
    try:
        with (prefs/"session-mode").open("rb") as marker:
            return marker.read(16)==b"normal"
    except FileNotFoundError:return default
    except OSError:return False

def effective(path,prefs):
    return NORMAL if normal(prefs) else load(path)

def themes():
    import re
    from pathlib import Path
    try:
        return sorted(p.name for p in Path("/usr/share/themes").iterdir()
                      if re.fullmatch(r"[A-Za-z0-9_-]{1,64}",p.name) and (p/"gtk-3.0/gtk.css").is_file())
    except OSError:return []

def theme(prefs):
    try:
        with (prefs/"gtk-theme").open("rb") as marker:
            value=marker.read(65).decode("ascii")
    except (OSError,UnicodeError):return ""
    return value if value in themes() else ""

def title(size):
    return size.replace("x"," × ")

if __name__=="__main__":
    import sys
    size=sys.argv[1] if len(sys.argv)==2 else DEFAULT
    if size not in PRESETS: raise SystemExit("Invalid private resolution")
    print(size)
