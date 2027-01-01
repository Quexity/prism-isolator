"""Validate a managed installation before moving any files. Roll back failed replacements."""
from pathlib import Path
from contextlib import contextmanager,ExitStack
import os,re,json,hashlib,fcntl,stat,shutil,tempfile,subprocess as sp

home=Path.home()
data=home/".local/share"
base=data/"revolution-isolated"
entry=data/"applications/io.local.RevolutionIsolated.desktop"
icon=data/"icons/hicolor/scalable/apps/io.local.RevolutionIsolated.svg"
link=home/".local/bin/revolution-isolated"
manifest=base/"installed.json"

def present():
    return (not base.is_symlink() and manifest.is_file() and not manifest.is_symlink()
            and link.is_symlink() and link.readlink()==base/"desktop")

def vacant():
    for p in (base,entry,icon,link):
        if os.path.lexists(p):raise SystemExit("Will not overwrite "+str(p)+". Check the installation or choose Update.")

def refuse(p):
    raise SystemExit("Modified or unmanaged installation. Left intact. Check "+str(p))

@contextmanager
def idle(state):
    """Check session locks too, including a standalone viewer sharing the legacy state."""
    paths=[state/"logs/viewer.lock"]
    pool=state/"sessions-v1"
    if pool.is_symlink():refuse(pool)
    if pool.is_dir():
        paths.append(pool/"manager.lock")
        for d in pool.iterdir():
            if re.fullmatch("[a-f0-9]{32}",d.name) and d.is_dir() and not d.is_symlink():
                paths.append(d/"logs/viewer.lock")
    with ExitStack() as locks:
        for p in paths:
            if not os.path.lexists(p):continue
            if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(state.resolve()):refuse(p)
            f=locks.enter_context(p.open("r+b"))
            try:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                if p.name=="viewer.lock":fcntl.lockf(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise SystemExit("Close the manager and stop all sessions of this edition first. Nothing was stopped.")
        yield

@contextmanager
def checked():
    if not present():raise SystemExit("No matching managed installation. Use Install fresh if this edition is absent.")
    lock=base/"desktop.lock"
    fd=os.open(lock,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,"r+b") as handle:
        if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_size:refuse(lock)
        try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("Close the manager and stop all sessions of this edition first. Nothing was stopped.")
        if not present() or not os.path.samestat(lock.stat(),os.fstat(fd)):refuse(lock)
        try:files=json.loads(manifest.read_text())
        except (ValueError,UnicodeError):refuse(manifest)
        external={entry.name:entry,icon.name:icon}
        if not isinstance(files,dict) or not {"desktop","state-path","backend","install.py",*external}.issubset(files):
            refuse(manifest)
        for key,value in files.items():
            if not key or ".." in Path(key).parts or Path(key).is_absolute():refuse(manifest)
            p=external.get(key,base/key)
            if (p.is_symlink() or not p.is_file() or p.resolve()!=p.parent.resolve()/p.name
                    or (key not in external and not p.resolve().is_relative_to(base.resolve()))
                    or hashlib.sha256(p.read_bytes()).hexdigest()!=value):refuse(p)
        state=Path((base/"state-path").read_text())
        if not state.is_absolute() or state.resolve().is_relative_to(base.resolve()):refuse(base/"state-path")
        #%special
        deps_dirs={str(parent) for name in files if name.startswith("discord-local/")
                   for parent in Path(name).parents}
        #%end
        for p in base.rglob("*"):
            rel=str(p.relative_to(base))
            if rel in files or rel in ("installed.json","desktop.lock"):continue
            if rel=="logs" and p.is_symlink() and p.readlink()==state/"logs":continue
            if rel=="src" and not p.is_symlink() and p.is_dir():continue
            #%special
            if rel in deps_dirs and not p.is_symlink() and p.is_dir():continue
            #%end
            if rel in ("hide-request","show-request") and not p.is_symlink() and p.is_file() and not p.stat().st_size:continue
            refuse(p)
        backend=(base/"backend").read_text().strip()
        if backend not in ("kwin","weston","local-weston"):refuse(base/"backend")
        with idle(state):yield state,backend

def inspect():
    with checked() as info:return info

def change(cmd=None,env=None,program_only=False):
    with checked() as (state,backend):
        old=Path(tempfile.mkdtemp(prefix=".revolution-previous-",dir=data))
        moved=[]
        try:
            for p in (entry,icon,link,base):
                target=old/("command" if p==link else p.name)
                p.rename(target)
                moved.append((p,target))
            if cmd:
                child=dict(env,RI_RETAIN_STATE=str(state))
                #%special
                child.pop("RI_RETAIN_PRIVATE_PYTHON",None)
                saved=old/base.name/"discord-local"
                if program_only and saved.is_dir():
                    child["RI_RETAIN_PRIVATE_PYTHON"]=str(saved)
                #%end
                sp.run(cmd,env=child,check=True)
        except BaseException:
            for p,target in reversed(moved):
                if not os.path.lexists(p):target.rename(p)
            if any(old.iterdir()):print("Recovery files",old)
            else:old.rmdir()
            raise
        shutil.rmtree(old)

def remove():
    change()
    print("Desktop application removed. Profiles, app library, logs and dependencies retained.")

def replace(src,cmd,env,program_only=False):
    change(cmd,env,program_only)
    print("Managed program replaced. Original data retained.")
