"""Read-only deployment checks and an explicitly approved Fedora Atomic transaction."""
from pathlib import Path
import json,os,shlex,subprocess as sp,sys

OSTREE="/usr/bin/rpm-ostree"
RPM="/usr/bin/rpm"
# Fedora 43 uses separate X11 utility packages. rpm-ostree takes names, not paths.
PACKAGES={"kwin_wayland":"kwin-wayland","setxkbmap":"setxkbmap","xdpyinfo":"xdpyinfo","xprop":"xprop",
    "xset":"xset","xsetroot":"xsetroot","glxinfo":"glx-utils","glxgears":"glx-utils",
    "mouse-schema":"mate-settings-daemon","desktop-schemas":"mate-desktop","marco-schemas":"marco"}
def host():
    if Path("/run/ostree-booted").exists():return "rpm-ostree"
    if Path("/etc/NIXOS").exists() or Path("/usr/share/prism-fhs").is_file():return "nixos"

def deployment():
    try:
        data=json.loads(sp.check_output([OSTREE,"status","--json"],timeout=15,stderr=sp.DEVNULL))
        ds=data["deployments"]
        if not ds or sum(d.get("booted") is True for d in ds)!=1:raise ValueError
        if data.get("transaction"):raise RuntimeError("Another deployment transaction is active. Finish it and retry --check.")
        if not ds[0].get("booted") or any(d.get("staged") for d in ds):
            item=next((d for d in ds if d.get("staged")),ds[0])
            return set(item.get("requested-packages",[]))
    except (ValueError,KeyError,TypeError,AttributeError,OSError,sp.SubprocessError) as exc:
        raise RuntimeError("Cannot verify the booted deployment. Check rpm-ostree status. No packages requested.") from exc
    return None

def missing_packages(packages):
    needed=[]
    for package in sorted(set(packages)):
        p=sp.run([RPM,"-q","--quiet",package],timeout=10,capture_output=True)
        if p.returncode==1 and not p.stderr:needed.append(package)
        elif p.returncode or p.stderr:raise RuntimeError("Cannot verify RPM package status for "+package)
    return needed

def preview(packages):
    pending=deployment()
    required=missing_packages(packages)
    if pending is not None:
        print("Pending deployment. Requested prerequisites:",", ".join(sorted(pending.intersection(required))) or "none listed")
        print("Review rpm-ostree status. Boot your approved deployment manually, rerun --check and resume setup.")
        return []
    if not required:
        print("RPMs already installed. Check missing commands, libraries, schemas and services before retrying.")
        return []
    return [OSTREE,"install",*required]

def approve(cmd):
    from installer_ui import interactive
    if interactive():
        print("Layer into a new deployment:",shlex.join(cmd))
        print("Dependencies may also be added. You choose when to reboot. Then rerun --check and setup.")
        try:return input("Type LAYER to approve, or press Enter to cancel: ")=="LAYER"
        except (EOFError,KeyboardInterrupt):return False
    if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):return False
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:return False
        d=Gtk.MessageDialog(text="Layer required packages for Prism Isolator?",buttons=Gtk.ButtonsType.CANCEL,
                            message_type=Gtk.MessageType.QUESTION)
        d.format_secondary_text(shlex.join(cmd)+"\n\nAdds packages and dependencies to a new deployment. "
           "Review the result, reboot manually and repeat setup. The current deployment will keep running.")
        d.add_button("Layer packages",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        try:return d.run()==Gtk.ResponseType.OK
        finally:d.destroy()
    except (ValueError,ImportError,RuntimeError):return False

def layer(cmd,optional=False):
    if not cmd or cmd[:2]!=[OSTREE,"install"] or host()!="rpm-ostree":
        if optional and not cmd:return False
        raise SystemExit("Cannot stage these prerequisites. Review rpm-ostree status and --check.")
    if not approve(cmd):
        if optional:return False
        raise SystemExit("No layering approved. Run --install-system in a terminal to review the package list.")
    if preview(cmd[2:])!=cmd:raise SystemExit("Deployment or package set changed. Rerun --check first.")
    sp.run(cmd,check=True,stdin=sp.DEVNULL)
    raise SystemExit("Layering requested. Review rpm-ostree status. After manually booting the new deployment, rerun --check and setup.")

APP_FILTER="com.endlessm.ParentalControls.AppFilter"

def missing_app_filter():
    """Only infer a missing interface from a successful account inspection."""
    if Path("/usr/share/accountsservice/interfaces",APP_FILTER+".xml").is_file():
        return False
    import shutil
    gdbus=shutil.which("gdbus",path="/usr/bin:/bin")
    if not gdbus or not Path("/run/dbus/system_bus_socket").is_socket():
        return False
    try:
        result=sp.run([gdbus,"introspect","--system","--dest","org.freedesktop.Accounts",
                       "--object-path",f"/org/freedesktop/Accounts/User{os.getuid()}","--xml"],
                      capture_output=True,text=True,timeout=5)
        if result.returncode:return False
        from xml.etree import ElementTree
        try: node=ElementTree.fromstring(result.stdout)
        except ElementTree.ParseError:return False
    except (OSError,sp.TimeoutExpired):return False
    names={interface.get("name") for interface in node.findall("interface")}
    return "org.freedesktop.Accounts.User" in names and APP_FILTER not in names

def accounts_service_available():
    return any(Path(p,"dbus-1/system-services/org.freedesktop.Accounts.service").is_file()
               for p in ("/usr/share","/run/current-system/sw/share"))

def import_readiness(library):
    import shutil
    issues=[]
    if not Path("/run/dbus/system_bus_socket").is_socket():issues.append("system D-Bus")
    if not shutil.which("xdg-dbus-proxy",path="/usr/bin:/bin"):issues.append("xdg-dbus-proxy")
    if not library("libmalcontent-0.so.0"):issues.append("libmalcontent-0")
    if not accounts_service_available():
        issues.append("AccountsService activation file (check the system service)")
    if missing_app_filter():issues.append("malcontent (AccountsService AppFilter interface)")
    if issues:print("Optional Flatpak bundle import needs:",", ".join(issues))
    print("Each bundle import requires a real AccountsService policy and a positive Flatpak content check.")
