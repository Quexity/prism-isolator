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
if sys.argv[1:] in (["remove"],["remove","--yes"]):
    if (src/"app/installer_ui.py").is_file() and not manifest.exists():sys.path.insert(0,str(src/"app"))
    from installer_ui import installed_remove
    try:installed_remove(src/"install.py","--yes" in sys.argv[2:])
    except (OSError,RuntimeError) as e:sys.exit(str(e))
    sys.exit()
if "RI_BACKEND" not in os.environ:
    os.execv(sys.executable,[sys.executable,"-B",str(src/"__main__.py")]+sys.argv[1:])
for p in (base,entry,icon,command):
    if p.exists() or p.is_symlink(): sys.exit("Will not overwrite "+str(p))
if any(c in str(home) for c in '"$%\\`\n'): sys.exit("Unsupported character in home path")
project=home/"Projects/revolution-isolated"
state=project if (project/"isolate").is_file() else home/".local/state/revolution-isolated"
if os.environ.get("RI_RETAIN_STATE"):state=Path(os.environ["RI_RETAIN_STATE"])
helper=project/"deps/local/usr/bin/pasta"
if not os.access(helper,os.X_OK): helper=data/"revolution-isolated-runtime/usr/bin/pasta"
if not os.access(helper,os.X_OK): helper=Path(shutil.which("pasta") or "/usr/bin/pasta")
if not os.access(helper,os.X_OK):
    sys.exit("Missing dependency: pasta from Debian passt or the existing isolated project. Nothing installed.")
for p in (base,entry,icon,command): p.parent.mkdir(parents=True,exist_ok=True)
#%special
from app.src.revolution_theme import create_state
create_state(state)
#%generic state.mkdir(parents=True,exist_ok=True)
#%end
(state/"logs").mkdir(exist_ok=True)
created=[]
try:
    base.mkdir()
    created.append(base)
    shutil.copytree(src/"app",base,dirs_exist_ok=True)
    #%special
    if os.environ.get("RI_RETAIN_PRIVATE_PYTHON"):
        shutil.copytree(os.environ["RI_RETAIN_PRIVATE_PYTHON"],base/"discord-local")
    #%end
    for n in ["install.py","README.md"]: shutil.copy2(src/n,base/n)
    if Path("/usr/share/prism-fhs").is_file():
        (base/"desktop").rename(base/"desktop.py")
        (base/"desktop").write_text("""#!/usr/bin/env bash
set -eu
launcher=$(dirname "$(realpath "$0")")/desktop.py
if [[ -f /usr/share/prism-fhs ]]; then exec python3 -B "$launcher" "$@"; fi
exec /run/current-system/sw/bin/prism-env python3 -B "$launcher" "$@"
""")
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
    #%special
    if os.environ.get("RI_SETUP_DISABLED")=="1":
        sys.path.insert(0,str(base/"src"))
        from catalog import set_sober
        set_sober(state/"catalog",False)
    #%end
except BaseException:
    for p in reversed(created):
        if p==base: shutil.rmtree(base)
        else: p.unlink(missing_ok=True)
    raise
print("Installed Prism Isolator for this user.")
print("Desktop entry",entry)
print("Profile directory",state/"profile")
print("Remove with",command,"uninstall")
