"""Local extras unpacked from configured APT sources. No system installation."""
import os,shutil,subprocess as sp,tempfile
from pathlib import Path
from src.schemas import missing
DATA=Path.home()/".local/share"
SCHEMA=DATA/"revolution-isolated-schemas"
XVFB=DATA/"revolution-isolated-x11"
def fetch(names,root):
    if not shutil.which("apt-get"): raise SystemExit("Local extraction requires APT. See --check for native package suggestions.")
    print("Downloading with APT for local extraction only",*names)
    sp.run(["apt-get","download",*names],cwd=root,check=True)
    pending=set(names)
    for package in root.glob("*.deb"):
        name=sp.check_output(["dpkg-deb","-f",package,"Package"],text=True).strip()
        if name not in pending: raise SystemExit("Unexpected APT package")
        pending.remove(name)
        sp.run(["dpkg-deb","-x",package,root/"unpacked"],check=True)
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
            shutil.copyfile(tmp/"unpacked/usr/bin/Xvfb",target)
            target.chmod(0o700)
            libs=sp.check_output(["ldd",target],text=True,env=dict(os.environ,LC_ALL="C"))
            if "not found" in libs: raise SystemExit("Missing Xvfb dependencies. Review the native package instead.\n"+libs)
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

