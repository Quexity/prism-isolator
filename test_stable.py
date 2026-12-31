"""Offline policy, channel and platform regressions. Never contacts a service."""
import os, sys, tempfile, json, subprocess as sp, fcntl, shutil
from pathlib import Path
from unittest.mock import patch, Mock
from contextlib import redirect_stdout
from io import StringIO
sys.dont_write_bytecode=True
base=Path(__file__).resolve().parent/"app"
sys.path[:0]=[str(base),str(base/"src")]
import platform_setup as p, runtime as rt, import_policy as policy

def rejects(action,kind,contains=""):
    try:action()
    except kind as e:
        assert contains in str(e)
        assert "PrivateCanary" not in str(e)
        return
    raise AssertionError("unexpected success")

ref="app/org.example.Offline/x86_64/master"
prefix="Policy preflight passed\nF: Getting parental controls details for "+ref+" from PrivateCanary\n"
good=prefix+"F: Parental controls policy satisfied for "+ref+"\n"
policy.check_result(0,good,ref)
for status,msg in [(1,"User policy denied this installation PrivateCanary"),
                   (1,prefix+"Could not connect: No such file or directory"),
                   (0,prefix+"Skipping parental controls"),(1,good),(0,good+"not authorized"),
                   (0,good.replace(ref,ref+"X")),(0,good+"Skipping parental controls")]:
    rejects(lambda:policy.check_result(status,msg,ref),ValueError,"import stopped")
rejects(lambda:policy.validate_user(0,ref),ValueError,"UID mismatch")
rejects(lambda:policy.run_policy([sys.executable,"-I","-c","print('x'*300000)"],ref),ValueError,"size")
print("PASS denied / missing / ambiguous / wrong ref / wrong UID / bounded output")

with tempfile.TemporaryDirectory() as path:
    root=Path(path)
    (root/"src").mkdir()
    (root/"state-path").write_text(str(root))
    (root/"logs").mkdir()
    shutil.copyfile(base/"src/sessions.py",root/"src/sessions.py")
    sys.path.insert(0,str(root/"src"))
    import sessions as ss
    assert ss.MULTI_SESSION
    ss.MULTI_SESSION=False  # exercise the inherited stable guards in the temporary module
    with patch.dict(os.environ,{"XDG_RUNTIME_DIR":path}),ss.slot() as gate:
        with patch.dict(os.environ,{"PRISM_RESERVED":str(gate[0])}):assert ss.inherited_slot()==gate
        rejects(lambda:ss.slot().__enter__(),ValueError,"Another stable")
    with patch.dict(os.environ,{"XDG_RUNTIME_DIR":path}),ss.slot():pass
    with patch.object(ss,"MULTI_SESSION",True):
        extra=ss.create("Another")
        archived=ss.create("Archived")
        ss.archive(archived)
    assert list(ss.listing())==["default"] and not ss.archives()
    for op in (lambda:ss.create("Added"),lambda:ss.restore(archived),lambda:ss.start(extra),lambda:ss.root(extra)):
        rejects(op,ValueError)
    with (ss.POOL/extra/"logs/viewer.lock").open("w") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        rejects(ss.stable_idle,ValueError,"additional sessions")
    ss.stable_idle()
    with patch.object(ss,"MULTI_SESSION",True):
        ss.restore(archived)
        assert set(ss.listing())=={extra,archived,"default"}
print("PASS legacy profile and lock preservation")

boot={"booted":True}
pending={"booted":False,"staged":True,"requested-packages":["xsetroot"]}
def status(*ds):return json.dumps({"deployments":ds}).encode()
with patch.dict(os.environ,{},clear=True),patch("installer_ui.interactive",return_value=False):
    assert not p.approve([p.OSTREE,"install","marco"])
with patch.object(p,"host",return_value="rpm-ostree"),patch.object(sp,"check_output",return_value=status(boot)) as read,patch.object(sp,"run") as execute:
    assert rt.manager()=="rpm-ostree"
    def command(cmd,**kw):
        assert cmd[0] in (p.RPM,p.OSTREE)
        return sp.CompletedProcess(cmd,int(cmd[-1]!="marco"),b"",b"")
    execute.side_effect=command
    missing=["marco","xsetroot","glxinfo","glxgears","mouse-schema"]
    expected=[p.OSTREE,"install","glx-utils","mate-settings-daemon","xsetroot"]
    assert rt.plan("rpm-ostree",missing)==expected
    with patch.object(p,"approve",return_value=False):rejects(lambda:rt.system(missing),SystemExit,"No layering")
    read.return_value=status(pending,boot)
    with redirect_stdout(StringIO()) as report:
        assert rt.plan("rpm-ostree",missing)==[]
        rejects(lambda:rt.system(missing),SystemExit)
    assert "xsetroot" in report.getvalue() and "pending" in report.getvalue().lower()
    assert all(c.args[0][0]==p.RPM for c in execute.call_args_list)
    read.return_value=b'{}'
    rejects(p.deployment,RuntimeError)
    read.return_value=status(boot)
    with patch.object(p,"approve",return_value=True):rejects(lambda:rt.system(missing),SystemExit,"manually")
    assert [c.args[0] for c in execute.call_args_list if c.args[0][0]!=p.RPM]==[expected]
with patch.object(p,"host",return_value="nixos"),patch.object(sp,"run",side_effect=AssertionError):
    assert rt.manager()=="nixos"
    rejects(lambda:rt.system(["marco"]),SystemExit,"No automatic")
with patch("pathlib.Path.is_socket",return_value=False),patch("shutil.which",return_value=None),redirect_stdout(StringIO()) as out:
    p.import_readiness(lambda _:False)
assert all(item in out.getvalue() for item in ("system D-Bus","xdg-dbus-proxy","libmalcontent"))
for m in ("apt-get","dnf","pacman","zypper"):assert rt.plan(m,["weston"])[0]==m
print("PASS mocked layering consent, pending, invalid deployment, missing policy services and package routes")

import runtime
from types import SimpleNamespace
def app_filter_check(xml, code=0, installed=False):
    fake_path=Mock()
    fake_path.is_file.return_value=installed
    fake_path.is_socket.return_value=True
    with patch.object(p,"Path",return_value=fake_path), patch("shutil.which",return_value="/usr/bin/gdbus"), \
         patch.object(p.sp,"run",return_value=SimpleNamespace(returncode=code,stdout=xml)) as probe:
        result=p.missing_app_filter()
        if installed:probe.assert_not_called()
        return result
account='<interface name="org.freedesktop.Accounts.User"/>'
app_filter=f'<interface name="{p.APP_FILTER}"/>'
assert app_filter_check(f"<node>{account}</node>")
assert not app_filter_check(f"<node>{account}{app_filter}</node>")
assert not app_filter_check(f"<node>{account}</node>",installed=True)
assert not app_filter_check("",code=1)
assert not app_filter_check("<node/>")
for manager in runtime.MANAGERS:
    assert runtime.plan(manager,["malcontent"])[-1]=="malcontent"
with patch.object(p,"deployment",return_value={"malcontent"}), patch.object(p,"missing_packages",return_value=["malcontent"]):
    assert runtime.plan("rpm-ostree",["malcontent"])==[]
with patch.object(p,"deployment",return_value=None), patch.object(p,"missing_packages",return_value=["malcontent"]):
    assert runtime.plan("rpm-ostree",["malcontent"])==[p.OSTREE,"install","malcontent"]
print("PASS AppFilter detection, denied probe, package mapping and pending deployment")
