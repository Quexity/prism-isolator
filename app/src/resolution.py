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

def normal_display(has,local_weston=False,drm=None):
    """Select a candidate, then verify actual acceleration inside the sandbox."""
    from pathlib import Path
    import os
    if not (has("kwin_wayland") or has("weston") or local_weston):
        return NORMAL,"X11 fallback: no private Wayland compositor is available"
    if not has("Xwayland") or not has("glxgears"):
        return NORMAL,"X11 fallback: Xwayland or the frame check is unavailable"
    devices=(drm or Path("/dev/dri")).glob("renderD*")
    if not any(os.access(device,os.R_OK|os.W_OK) for device in devices):
        return NORMAL,"X11 fallback: no readable GPU render node"
    return ("wayland",NORMAL[1]),"trying private accelerated Wayland before standalone X11"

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
