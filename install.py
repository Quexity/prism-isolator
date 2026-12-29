#!/usr/bin/python3
from pathlib import Path
import fcntl, json, os, shutil, sys, subprocess as sp, hashlib
os.umask(0o077)
if os.getuid()==0: sys.exit("Run as your ordinary desktop user without sudo.")
home=Path.home()
src=Path(__file__).resolve().parent
name="io.local.RevolutionIsolated"
data=home/".local/share"
base=data/"revolution-isolated"
entry=data/"applications"/(name+".desktop")
icon=data/"icons/hicolor/scalable/apps"/(name+".svg")
command=home/".local/bin/revolution-isolated"
manifest=base/"installed.json"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def busy(p):
    if not p.exists(): return False
    with p.open("rb") as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return True
    return False
if sys.argv[1:]==["remove"]:
    if not manifest.is_file() or base.is_symlink(): sys.exit("No managed installation found.")
    if busy(base/"desktop.lock"): sys.exit("Close the manager and stop all private sessions first.")
    saved=json.loads(manifest.read_text())
    if command.is_symlink() and command.readlink()==base/"desktop": command.unlink()
    for p in (icon,entry):
        if p.is_file() and digest(p)==saved[p.name]: p.unlink()
        elif p.exists(): print("Keeping modified file",p)
    # Never follow the symlink to logs or delete profile data.
    for p in sorted(base.rglob("*"),key=lambda v:len(v.parts),reverse=True):
        rel=str(p.relative_to(base))
        if p.is_symlink() and rel=="logs": p.unlink()
        elif p.is_dir() and not p.is_symlink():
            if not any(p.iterdir()): p.rmdir()
        elif rel in ("installed.json","desktop.lock","hide-request","show-request") or (
                p.is_file() and not p.is_symlink() and saved.get(rel)==digest(p)): p.unlink()
        else: print("Keeping modified file",p)
    if not any(base.iterdir()): base.rmdir()
    print("Desktop application removed. Profiles, logs and original project retained.")
    sys.exit()
if "RI_BACKEND" not in os.environ:
    os.execv(sys.executable,[sys.executable,"-B",str(src/"__main__.py")]+sys.argv[1:])
for p in (base,entry,icon,command):
    if p.exists() or p.is_symlink(): sys.exit("Will not overwrite "+str(p))
if any(c in str(home) for c in '"$%\\`\n'): sys.exit("Unsupported character in home path")
project=home/"Projects/revolution-isolated"
state=project if (project/"isolate").is_file() else home/".local/state/revolution-isolated"
helper=project/"deps/local/usr/bin/pasta"
if not os.access(helper,os.X_OK): helper=data/"revolution-isolated-runtime/usr/bin/pasta"
if not os.access(helper,os.X_OK): helper=Path(shutil.which("pasta") or "/usr/bin/pasta")
if not os.access(helper,os.X_OK):
    sys.exit("Missing dependency: pasta from Debian passt or the existing isolated project. Nothing installed.")
for p in (base,entry,icon,command): p.parent.mkdir(parents=True,exist_ok=True)
state.mkdir(parents=True,exist_ok=True)
(state/"logs").mkdir(exist_ok=True)
created=[]
try:
    base.mkdir()
    created.append(base)
    shutil.copytree(src/"app",base,dirs_exist_ok=True)
    for n in ["install.py","README.md"]: shutil.copy2(src/n,base/n)
    (base/"state-path").write_text(str(state))
    (base/"backend").write_text(os.environ["RI_BACKEND"])
    (base/"pasta-path").write_text(str(helper))
    (base/"logs").symlink_to(state/"logs")
    for n in ("desktop","isolate","src/xdg-open"): (base/n).chmod(0o700)
    sp.run([str(base/"desktop"),"doctor"],check=True)
    for p,content in ((icon,(src/"icon.svg").read_text()),(entry,(src/"menu.desktop.in").read_text().replace("@COMMAND@",str(command)))):
        with p.open("x") as f:
            created.append(p)
            f.write(content)
    command.symlink_to(base/"desktop")
    created.append(command)
    if shutil.which("desktop-file-validate"): sp.run(["desktop-file-validate",str(entry)],check=True)
    records={str(p.relative_to(base)):digest(p) for p in base.rglob("*") if p.is_file() and not p.is_symlink()}
    records.update({p.name:digest(p) for p in (entry,icon)})
    manifest.write_text(json.dumps(records,indent=2))
except BaseException:
    for p in reversed(created):
        if p==base: shutil.rmtree(base)
        else: p.unlink(missing_ok=True)
    raise
print("Installed Revolution Isolated for this user.")
print("Desktop entry",entry)
print("Profile directory",state/"profile")
print("Remove with",command,"uninstall")
