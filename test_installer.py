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
