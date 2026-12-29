"""Local extras unpacked from configured APT sources. No system installation."""
import os,sys,shutil,subprocess as sp,tempfile
from pathlib import Path
from src.schemas import missing
from src import xvfb
DATA=Path.home()/".local/share"
SCHEMA=DATA/"revolution-isolated-schemas"
XVFB=xvfb.LOCAL
def fetch(names,root):
    if not all(shutil.which(cmd,path="/usr/bin:/bin") for cmd in ("apt-get","dpkg-deb")):
        raise RuntimeError("Local extraction requires apt-get and dpkg-deb.")
    env=dict(os.environ,PATH="/usr/bin:/bin",LC_ALL="C")
    print("Downloading with APT for local extraction only",*names)
    sp.run(["apt-get","-o","Acquire::Retries=0","-o","Acquire::http::Timeout=12","download",*names],cwd=root,check=True,env=env,timeout=60)
    pending=set(names)
    for package in root.glob("*.deb"):
        name=sp.check_output(["dpkg-deb","-f",package,"Package"],text=True,env=env).strip()
        if name not in pending: raise SystemExit("Unexpected APT package")
        if name=="xvfb" and sp.check_output(["dpkg-deb","-f",package,"Architecture"],text=True,env=env).strip()!="amd64":
            raise RuntimeError("APT supplied the wrong Xvfb architecture")
        pending.remove(name)
        sp.run(["dpkg-deb","-x",package,root/"unpacked"],check=True,env=env)
    if pending: raise SystemExit("APT did not supply all requested packages")
def provision(kind):
    is_x=kind=="x11"
    dest=XVFB if is_x else SCHEMA
    if dest.is_symlink() or dest.exists(): raise SystemExit("Leaving existing local runtime untouched: "+str(dest))
    DATA.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DATA) as d:
        tmp=Path(d)
        result=tmp/"result"
        if is_x:
            fetch(["xvfb"],tmp)
            target=result/"usr/bin/Xvfb"
            target.parent.mkdir(parents=True)
            source=tmp/"unpacked/usr/bin/Xvfb"
            if source.is_symlink() or not source.is_file(): raise RuntimeError("APT package has no regular Xvfb file")
            shutil.copyfile(source,target)
            target.chmod(0o700)
            digest=xvfb.inspect_binary(target)
            libs=sp.check_output(["ldd",target],text=True,env={"PATH":"/usr/bin:/bin","LC_ALL":"C"},timeout=10)
            absent=[line.split()[0] for line in libs.splitlines() if "not found" in line]
            if absent: raise RuntimeError("Missing Xvfb libraries: "+", ".join(absent)+". Install the native xvfb package with its dependencies.")
            (result/"Xvfb.sha256").write_text(digest+"\n")
            xvfb.local_binary(result)
        else:
            if not shutil.which("glib-compile-schemas"): raise SystemExit("Missing glib-compile-schemas from libglib2.0-bin")
            result.mkdir()
            names={"org.mate.peripherals-mouse":"mate-settings-daemon-common","org.mate.marco":"marco-common",
                   "org.mate.interface":"mate-desktop-common","org.mate.applications-terminal":"mate-desktop-common"}
            directory=Path("usr/share/glib-2.0/schemas")
            need=set()
            for n,package in names.items():
                path=Path("/")/directory/(n+".gschema.xml")
                if path.is_file(): shutil.copyfile(path,result/path.name)
                else: need.add(package)
            if need: fetch(sorted(need),tmp)
            for n in names:
                path=result/(n+".gschema.xml")
                if not path.exists(): shutil.copyfile(tmp/"unpacked"/directory/path.name,path)
            sp.run(["glib-compile-schemas","--strict",result],check=True)
            if missing(result,system=None): raise SystemExit("Incomplete private Marco schema set")
        result.rename(dest)
    print("Private runtime ready",dest)


def report():
    path,issue=xvfb.find()
    if path:
        print("Standalone X11 available:",path)
    else:
        print("Standalone X11 unavailable.",issue,xvfb.guidance())
        if xvfb.debian() and not os.path.lexists(XVFB):
            print("Install and upgrade attempt per-user Xvfb extraction unless --no-x11 is supplied.")

def setup_x11(*,explicit=False):
    try:
        path,issue=xvfb.find()
        if path:
            print("Reusing Xvfb:",path)
            return
        if os.path.lexists(XVFB): raise RuntimeError(issue)
        if not xvfb.debian(): raise RuntimeError("No automatic Xvfb extraction on this distribution.")
        print("Setting up standalone X11 for this user only. Wayland remains the default.",flush=True)
        provision("x11")
    except (OSError,RuntimeError,ValueError,sp.SubprocessError,SystemExit) as exc:
        detail=f"Standalone X11 unavailable. {exc} {xvfb.guidance()}"
        if explicit: raise SystemExit(detail)
        print("Wayland installation retained.",detail,file=sys.stderr)
