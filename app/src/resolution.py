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

def title(size):
    return size.replace("x"," × ")

if __name__=="__main__":
    import sys
    size=sys.argv[1] if len(sys.argv)==2 else DEFAULT
    if size not in PRESETS: raise SystemExit("Invalid private resolution")
    print(size)
