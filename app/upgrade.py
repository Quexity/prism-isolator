"""Upgrade only a known, unmodified per-user install. Restore on error."""
import os, json, shutil, hashlib, fcntl, tempfile, subprocess as sp
from pathlib import Path
def replace(src,cmd,env):
    home=Path.home()
    data=home/".local/share"
    base=data/"revolution-isolated"
    entry=data/"applications/io.local.RevolutionIsolated.desktop"
    icon=data/"icons/hicolor/scalable/apps/io.local.RevolutionIsolated.svg"
    link=home/".local/bin/revolution-isolated"
    if not (base/"installed.json").is_file() or base.is_symlink() or not link.is_symlink() or link.readlink()!=base/"desktop":
        raise SystemExit("No matching managed installation. Run without --upgrade for a new installation.")
    with (base/"desktop.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit("Close the manager and stop all sessions before upgrading.")
        files=json.loads((base/"installed.json").read_text())
        for k,v in files.items():
            p={entry.name:entry,icon.name:icon}.get(k,base/k)
            if ".." in Path(k).parts or Path(k).is_absolute() or p.is_symlink() or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=v:
                raise SystemExit("Modified installation, leaving it intact: "+k)
        for p in base.rglob("*"):
            if str(p.relative_to(base)) not in files and p.name not in ("logs","installed.json","desktop.lock","hide-request","show-request","src"):
                raise SystemExit("Unmanaged file, leaving installation intact: "+str(p))
        old=Path(tempfile.mkdtemp(prefix=".revolution-previous-",dir=data))
        moved=[]
        try:
            for p in (entry,icon,link,base):
                target=old/("command" if p==link else p.name)
                p.rename(target)
                moved.append((p,target))
            sp.run(cmd,env=env,check=True)
        except BaseException:
            for p,target in reversed(moved):
                if not os.path.lexists(p): target.rename(p)
            if any(old.iterdir()): print("Recovery files:",old)
            else: old.rmdir()
            raise
        shutil.rmtree(old)
        print("Upgrade complete. Original data retained.")
