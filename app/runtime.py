"""Prerequisites for the Linux desktop package. Does not alter login sessions."""
from pathlib import Path
import argparse, ctypes, os, platform, re, shutil, subprocess as sp, sys, tempfile, shlex
import platform_setup as platforms
HOME=Path.home()
NATIVE=Path(__file__).resolve().parent/"native-usr"
PINNED=NATIVE.is_dir()
def native_state(home):
    """Use the same edition-specific data and manager locks as an existing Bash install."""
    normal=home/".local/state/revolution-isolated"
    existing=home/".local/share/revolution-isolated/state-path"
    candidates=[normal]
    #%special
    legacy=home/"Projects/revolution-isolated"
    candidates.append(legacy)
    #%end
    if existing.is_symlink():raise RuntimeError("Unsafe launcher state link")
    if existing.exists():
        saved=Path(existing.read_text())
        if saved not in candidates:raise RuntimeError("Check existing launcher state location before using Nix")
        result=saved
    else:
        result=normal
        #%special
        if (legacy/"isolate").is_file():result=legacy
        #%end
    if result.is_symlink() or (result.exists() and result.stat().st_uid!=os.getuid()):
        raise RuntimeError("Unsafe session state directory")
    return result
LOCAL=HOME/".local/share/revolution-isolated-runtime"
PROJECT=HOME/"Projects/revolution-isolated"
MANAGERS=("apt-get","dnf","pacman","zypper")
# Grouped by the command or library we need, not the host desktop.
PKGS={
"weston":"weston",
"malcontent":"malcontent",
"accountsservice":"accountsservice", "xdg-dbus-proxy":"xdg-dbus-proxy",
"libmalcontent-0.so.0":"libmalcontent-0-0|malcontent-libs|malcontent|libmalcontent-0-0",
"kwin_wayland":"kwin-wayland|kwin-wayland|kwin|kwin6",
"Xwayland":"xwayland|xorg-x11-server-Xwayland|xorg-xwayland|xwayland",
"flatpak":"flatpak","libflatpak.so.0":"libflatpak0|flatpak-libs|flatpak|libflatpak0",
"bwrap":"bubblewrap","pasta":"passt","marco":"marco","xdotool":"xdotool",
"wayland-info":"wayland-utils","mcookie":"util-linux",
"setxkbmap":"x11-xkb-utils|/usr/bin/setxkbmap|xorg-setxkbmap|setxkbmap",
"libXfixes.so.3":"libxfixes3|libXfixes|libxfixes|libXfixes3",
"xauth":"xauth|xorg-x11-xauth|xorg-xauth|xauth",
"xdpyinfo":"x11-utils|/usr/bin/xdpyinfo|xorg-xdpyinfo|xdpyinfo",
"xprop":"x11-utils|/usr/bin/xprop|xorg-xprop|xprop",
"xset":"x11-xserver-utils|/usr/bin/xset|xorg-xset|xset",
"xsetroot":"x11-xserver-utils|/usr/bin/xsetroot|xorg-xsetroot|xsetroot",
"glxinfo":"mesa-utils|/usr/bin/glxinfo|mesa-utils|Mesa-demo-x",
"glxgears":"mesa-utils|/usr/bin/glxgears|mesa-utils|Mesa-demo-x",
"dbus-daemon":"dbus-daemon|dbus-daemon|dbus|dbus-1",
"dbus-update-activation-environment":"dbus-bin|dbus-tools|dbus|dbus-1",
"libX11.so.6":"libx11-6|libX11|libx11|libX11-6",
"mouse-schema":"mate-settings-daemon-common|/usr/share/glib-2.0/schemas/org.mate.peripherals-mouse.gschema.xml|mate-settings-daemon|mate-settings-daemon",
"desktop-schemas":"mate-desktop-common|/usr/share/glib-2.0/schemas/org.mate.interface.gschema.xml|mate-desktop|mate-desktop",
"marco-schemas":"marco-common|/usr/share/glib-2.0/schemas/org.mate.marco.gschema.xml|marco|marco",
"libXRes.so.1":"libxres1|libXres|libxres|libXRes1",
"libXtst.so.6":"libxtst6|libXtst|libxtst|libXtst6",
"gtk":"python3-gi gir1.2-gtk-3.0|python3-gobject gtk3|python-gobject gtk3|python3-gobject typelib-1_0-Gtk-3_0",
"pillow":"python3-pil|python3-pillow|python-pillow|python3-Pillow",
"tk":"python3-tk|python3-tkinter|tk|python3-tk",
}
def manager():
    if platforms.host():return platforms.host()
    return next((m for m in MANAGERS if shutil.which(m,path="/usr/bin:/bin")),None)
def plan(m,missing):
    packages=PKGS.copy()
    #%special
    packages.update({"discord-module":"python3-discord",
                     "discord-keyring-tool":"libsecret-tools|libsecret|libsecret|libsecret-tools"})
    #%end
    if m=="rpm-ostree":
        names=[]
        for dep in missing:
            choices=packages[dep].split("|")
            names.extend(platforms.PACKAGES.get(dep,choices[min(1,len(choices)-1)]).split())
        return platforms.preview(names)
    if m not in MANAGERS: return []
    pkgs=[]
    for dep in missing:
        values=packages[dep].split("|")
        pkgs.extend(values[0 if len(values)==1 else MANAGERS.index(m)].split())
    cmd={"apt-get":["apt-get","install","--no-install-recommends"],
         "dnf":["dnf","install","--setopt=install_weak_deps=False"],
         "pacman":["pacman","-S","--needed"],
         "zypper":["zypper","install","--no-recommends"]}[m]
    return cmd+sorted(set(pkgs)) if pkgs else []
def installed(name):
    return bool(shutil.which(name,path=str(NATIVE/"bin") if PINNED else "/usr/bin:/bin"))
def backend(choice="auto",has=installed,local=None):
    if local is None: local=(LOCAL/"usr/bin/weston").is_file()
    if choice=="auto":
        if has("kwin_wayland"): return "kwin"
        if local: return "local-weston"
        return "weston"
    return choice
def helper():
    if PINNED:return NATIVE/"bin/pasta" if os.access(NATIVE/"bin/pasta",os.X_OK) else None
    for p in (PROJECT/"deps/local/usr/bin/pasta",LOCAL/"usr/bin/pasta",Path("/usr/bin/pasta")):
        if os.access(p,os.X_OK): return p
    return None
def library(name):
    try: ctypes.CDLL(str(NATIVE/"lib"/name) if PINNED else name); return True
    except OSError: return False
def check(choice):
    selected=backend(choice)
    required=[k for k in PKGS if k not in ("weston","kwin_wayland","pasta","gtk","pillow","tk","malcontent","accountsservice") and ".so." not in k and "-schema" not in k]
    missing=[k for k in required if not installed(k)]
    if selected=="kwin" and not installed("kwin_wayland"): missing.append("kwin_wayland")
    if selected=="weston" and not installed("weston"): missing.append("weston")
    if selected=="local-weston" and not (LOCAL/"usr/bin/weston").exists(): missing.append("weston")
    if not helper(): missing.append("pasta")
    for k in PKGS:
        if ".so." in k and not library(k): missing.append(k)
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from src.schemas import missing as absent,REQUIRED
        bad=absent(system=NATIVE/"share/glib-2.0/schemas") if PINNED else absent(HOME/".local/share/revolution-isolated-schemas")
        if bad:
            print("Missing Marco schemas:",", ".join(bad))
            print("Debian-family user-local repair: run the installer with --local-schemas.")
            missing.extend(sorted({REQUIRED[k] for k in bad}))
    except (ImportError,ValueError): missing.append("gtk")
    try:
        from PIL import Image
        if not getattr(Image.core,"HAVE_XCB",False): missing.append("pillow")
    except ImportError: missing.append("pillow")
    try: import tkinter
    except ImportError: missing.append("tk")
    print("Private compositor:",selected," / host DE:",os.getenv("XDG_CURRENT_DESKTOP","unspecified"))
    host=platforms.host()
    if not PINNED and host!="nixos":
        if not platforms.accounts_service_available():
            missing.extend(("accountsservice","malcontent"))
        elif platforms.missing_app_filter():
            missing.append("malcontent")
    if host=="rpm-ostree" and not missing and platforms.deployment() is not None:
        print("Pending deployment detected. Review rpm-ostree status before rebooting. Rerun --check after boot.")
    if PINNED:
        for tool in ("xdg-dbus-proxy",):
            if not installed(tool):missing.append(tool)
        if not Path("/run/dbus/system_bus_socket").is_socket():
            print("Optional Flatpak import needs the host system bus.")
        if not library("libmalcontent-0.so.0") and "libmalcontent-0.so.0" not in missing:
            missing.append("libmalcontent-0.so.0")
        if missing:print("Missing native dependencies:",", ".join(missing))
        return selected,missing
    if host=="nixos":
        if not Path("/usr/share/prism-fhs").is_file():
            raise RuntimeError("Start through prism-env. Review --nixos-module and activate the module manually.")
        print("NixOS prism-env. Use your pinned module to resolve missing dependencies. Rebuild manually.")
    if missing:
        print("Missing:",", ".join(missing))
        cmd=plan(manager(),missing)
        if cmd: print("Package preview:",shlex.join(cmd))
        elif host is None: print("No supported package manager found. Install the listed tools separately.")
    return selected,missing
def approve(command,optional=False):
    print("Review:",shlex.join(command),flush=True)
    if not sys.stdin.isatty():
        if optional:return False
        raise SystemExit("Missing system packages require consent in a terminal. Rerun the installer from a terminal to review the transaction.")
    try: approved=input("Type INSTALL to continue, or press Enter to cancel: ")=="INSTALL"
    except EOFError: approved=False
    if not approved and not optional:raise SystemExit("Cancelled without running that command.")
    return approved

def system(missing,optional=False):
    m=manager()
    cmd=plan(m,missing)
    if m=="rpm-ostree":return platforms.layer(cmd,optional=optional)
    if m=="nixos":raise SystemExit("Review --nixos-module and your NixOS configuration. No automatic rebuild.")
    if not cmd:
        if optional:return False
        raise SystemExit("Cannot plan packages on this system")
    if platforms.host(): raise SystemExit("Host type changed. Review the package preview again.")
    cmd=["/usr/bin/sudo","--","/usr/bin/"+cmd[0]]+cmd[1:]
    if approve(cmd,optional=optional) is False:return False
    sp.run(cmd,check=True)
    return True

def offer_kwin(check_only):
    if installed("kwin_wayland"):return
    print("Preferred private compositor: KWin Wayland. The package manager shows the download and dependencies before confirming.")
    m=manager()
    if m not in (*MANAGERS,"rpm-ostree"):
        print("KWin is unavailable. For NixOS review the pinned module; Weston remains available if installed.")
        return
    if check_only:
        cmd=plan(m,["kwin_wayland"])
        if cmd:print("Preferred compositor preview:",shlex.join(cmd))
        return
    try:
        if system(["kwin_wayland"],optional=True):return
    except (OSError,sp.CalledProcessError):
        print("KWin package setup failed.")
    print("KWin setup was not completed. Prism can try Weston. On non-Atomic systems, rerun in a terminal to review package changes.")

def provision_local():
    if LOCAL.exists(): raise SystemExit("A private runtime already exists. It was left unchanged.")
    if manager()!="apt-get": raise SystemExit("Local extraction currently requires Debian-family APT.")
    env=dict(os.environ,LC_ALL="C")
    deps=sp.check_output(["apt-cache","depends","weston"],text=True,env=env)
    lib=re.search(r"Depends: (libweston-[0-9]+-0)\b",deps)
    if not lib: raise SystemExit("Cannot identify matching libweston. Choose a native backend.")
    names=["weston",lib[1]]
    if not helper(): names.append("passt")
    print("User-local only. APT download and extraction:",*names,"to",LOCAL,flush=True)
    LOCAL.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL.parent) as tmp:
        root=Path(tmp)/"root"
        sp.run(["apt-get","download",*names],cwd=tmp,check=True,env=env)
        files=list(Path(tmp).glob("*.deb"))
        if len(files)!=len(names): raise SystemExit("Unexpected APT download set")
        for f in files:
            if sp.check_output(["dpkg-deb","-f",str(f),"Package"],text=True).strip() not in names:
                raise SystemExit("Unexpected package name")
            sp.run(["dpkg-deb","-x",str(f),str(root)],check=True)
        libdir=root/"usr/lib/x86_64-linux-gnu"
        env["LD_LIBRARY_PATH"]=str(libdir)+":"+str(libdir/"weston")
        mods=list(libdir.glob("libweston-*/headless-backend.so"))
        if len(mods)!=1: raise SystemExit("Missing Weston headless backend")
        for target in (mods[0],mods[0].parent/"gl-renderer.so",libdir/"weston/kiosk-shell.so",root/"usr/bin/weston"):
            raw=sp.check_output(["ldd",str(target)],text=True,env=env)
            if "not found" in raw: raise SystemExit("Missing shared libraries. Use native Weston instead.\n"+raw)
        sp.run([str(root/"usr/bin/weston"),"--version"],env=env,check=True)
        (root/".revolution-runtime").write_text("1.1\n")
        root.rename(LOCAL)
    print("Private runtime ready",LOCAL)
