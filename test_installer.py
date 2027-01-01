"""Installer safety regression checks with a synthetic managed tree in a temporary home."""
import fcntl,hashlib,json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent/"app"))

def refuses(action):
    try:action()
    except SystemExit as e:
        assert e.code
        return
    raise AssertionError("Expected a safe refusal")

with tempfile.TemporaryDirectory(prefix="wi-installer-") as tmp,patch.dict(os.environ,{"HOME":tmp}):
    import upgrade as u
    import installer_ui as ui
    assert u.home==Path(tmp) and not u.present()
    with patch.dict(os.environ,{},clear=True):
        refuses(lambda:ui.graphical(None,False,None))
    with redirect_stdout(StringIO()):
        for answers in ([""],["1",""],["3","no"]):
            with patch("builtins.input",side_effect=answers):assert not ui.terminal(None,True)
    state=u.home/"state"
    state.mkdir()
    (state/"logs").mkdir()
    data=state/"keep"
    data.write_text("saved")
    u.base.mkdir(parents=True)
    (u.base/"logs").symlink_to(state/"logs")
    u.link.parent.mkdir(parents=True)
    u.link.symlink_to(u.base/"desktop")
    managed={}
    for p,s in [(u.entry,"menu"),(u.icon,"icon"),(u.base/"desktop","app"),
                (u.base/"state-path",str(state)),(u.base/"backend","kwin"),(u.base/"install.py","installer")]:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(s)
        managed[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    u.manifest.write_text(json.dumps(managed))
    assert u.present() and u.inspect()==(state,"kwin")
    for path in (u.base/"desktop.lock",state/"logs/viewer.lock"):
        with path.open("a") as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            refuses(u.remove)
    u.entry.write_text("custom")
    refuses(u.remove)
    assert u.entry.read_text()=="custom"
    u.entry.write_text("menu")
    extra=u.base/"foreign"
    extra.symlink_to(data)
    refuses(u.remove)
    extra.unlink()
    try:u.change([sys.executable,"-c","raise SystemExit(5)"],os.environ)
    except u.sp.CalledProcessError:pass
    else:raise AssertionError("Expected replacement to fail")
    assert u.present() and u.inspect()==(state,"kwin")
    u.remove()
    assert not u.base.exists() and not u.link.is_symlink() and data.read_text()=="saved"
print("PASS confirmation defaults, headless refusal, locks, modified files, symlinks, rollback and retained data")

from types import SimpleNamespace
import importlib.util
import discord_support as ds
import runtime as rt

project=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("prism_setup",project/"__main__.py")
setup=importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

class ProbeReached(Exception):
    pass

for action,exists in (("--fresh",False),("--upgrade",True)):
    args=[action,"--backend","weston","--skip-cordial"]
    if not exists:args.append("--yes")
    with (patch.object(sys,"argv",["setup",*args]),
          patch.object(u,"present",return_value=exists),
          patch.object(u,"inspect",return_value=(Path("/unused"),"weston")),
          patch.object(u,"vacant"),
          patch.object(ds,"offer") as offer,
          patch.object(rt,"check",side_effect=ProbeReached)):
        try:setup.run(project)
        except ProbeReached:pass
        else:raise AssertionError("Installer did not reach runtime check")
        offer.assert_called_once_with(project/"app",False,u.base if exists else None)

assert rt.plan("apt-get",["discord-module","discord-keyring-tool"])[-2:]==["libsecret-tools","python3-discord"]
with patch.object(rt.platforms,"preview",side_effect=lambda packages:packages):
    assert rt.plan("rpm-ostree",["discord-keyring-tool"])==["libsecret"]
for manager,available,secret,check_only,expected in (
    ("apt-get",True,False,False,["discord-keyring-tool"]),
    ("apt-get",False,False,False,["discord-module","discord-keyring-tool"]),
    ("apt-get",False,True,True,[]),
    ("pacman",False,False,False,["discord-keyring-tool"]),
    ("dnf",False,True,False,[]),
    ("nixos",False,False,False,[]),
    ("apt-get",True,True,False,[]),
):
    with (patch.object(rt,"manager",return_value=manager),
          patch.object(ds,"manager_can_import",return_value=available),
          patch.object(ds.shutil,"which",return_value="/usr/bin/secret-tool" if secret else None),
          patch.object(ds,"apt_has_discord",return_value=True),
          patch.object(rt,"system",return_value=False) as system,
          patch.object(ds,"stage_private",return_value=False),
          redirect_stdout(StringIO())):
        ds.offer(project/"app",check_only)
        if expected:system.assert_called_once_with(expected,optional=True)
        else:system.assert_not_called()

trusted=SimpleNamespace(st_uid=0,st_mode=0o644)
for origin,major,accepted in (("/usr/lib/python3/dist-packages/discord/__init__.py",2,True),
                              ("/usr/lib/python3/dist-packages/discord/__init__.py",1,False),
                              ("/home/test/.local/discord/__init__.py",2,False)):
    with (patch.object(ds.site,"getsitepackages",return_value=["/usr/lib/python3/dist-packages"]),
          patch.object(ds.importlib.util,"find_spec",return_value=SimpleNamespace(origin=origin)),
          patch.object(Path,"resolve",lambda path:path),
          patch.object(Path,"stat",return_value=trusted),
          patch.object(ds.importlib,"import_module",return_value=SimpleNamespace(version_info=SimpleNamespace(major=major)))):
        try:ds.require_discord()
        except ImportError:assert not accepted
        else:assert accepted
print("PASS fresh/update Discord setup, package plans, unconfirmed and unsupported paths, and trusted 2.x import guard")

with tempfile.TemporaryDirectory() as tmp:
    top=Path(tmp)
    (top/"vendor").symlink_to(project/"vendor")
    app=top/"app"
    app.mkdir()
    with patch.object(ds,"consent",return_value=False):
        assert not ds.stage_private(app,None)
    assert not (app/ds.LOCAL).exists()
    with patch.object(ds,"manager_can_import",return_value=False), patch.object(ds,"consent",return_value=True):
        assert not ds.stage_private(app,None)
    assert not list(app.iterdir())
print("PASS private Discord consent refusal and failed import stage rollback")
