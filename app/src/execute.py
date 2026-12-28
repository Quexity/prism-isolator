"""Runs only inside the second offline namespace on an explicit Open or opted-in start."""
from pathlib import Path
import os, sys, subprocess as sp, runpy, json, re
def go():
    if not Path("/.private-runner").is_file() or os.environ.get("DISPLAY")!=":83" or Path("/dev/input").exists():
        raise RuntimeError("No private display")
    kind,entry,offset,*args=sys.argv[1:]
    if kind=="py":
        os.execv("/usr/bin/python3",["python3","-I","-B","/payload",*args])
    if kind=="folder":
        os.chdir("/project")
        path=(Path.cwd()/entry).resolve(strict=True)
        if not path.is_relative_to(Path.cwd()) or path.suffix!=".py": raise RuntimeError("Invalid entry")
        sys.path[:0]=[str(path.parent),"/project"]
        sys.argv=[str(path),*args]
        runpy.run_path(str(path),run_name="__main__")
        return
    root=Path("/tmp/package")
    if kind=="deb":
        sp.run(["dpkg-deb","-x","/payload",str(root)],check=True,timeout=60)
        os.environ["PATH"]=str(root/"usr/bin")+":/usr/bin:/bin"
        os.environ["XDG_DATA_DIRS"]=str(root/"usr/share")+":/usr/share"
        os.environ["LD_LIBRARY_PATH"]=":".join(str(root/x) for x in ("usr/lib","usr/lib/x86_64-linux-gnu","lib"))
    elif kind=="appimage":
        sp.run(["unsquashfs","-no-xattrs","-no-progress","-processors","2","-o",offset,"-d",str(root),"/payload"],check=True,timeout=90)
        os.environ.update(APPDIR=str(root),APPIMAGE="/payload")
    else: raise RuntimeError("Invalid format")
    exe=root/entry
    if not exe.resolve(strict=True).is_relative_to(root) or not os.access(exe,os.X_OK):
        raise RuntimeError("Package entry unavailable or points outside extraction")
    os.chdir(root)
    os.execv(str(exe),[str(exe),*args])
if __name__=="__main__": go()
