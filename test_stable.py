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
        old=ss.options(ss.DEFAULT)/"session-mode"
        old.write_text("normal")
        alternate=ss.options(extra)/"session-mode"
        alternate.write_text("dev")
        for key in ss.listing():
            (ss.root(key)/"session-display").write_text("wayland 1920x1080")
        assert ss.normal_mode() and not ss.normal_automation()
        with patch("xvfb.require") as require:
            with (ss.POOL/extra/"logs/viewer.lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                rejects(lambda:ss.set_mode("normal"),ValueError,"Stop all sessions")
                assert not (root/"session-mode").exists()
                rejects(lambda:ss.set_normal_automation(True),ValueError,"Stop all sessions")
                require.assert_not_called()
            ss.set_mode("normal")
            require.assert_called_once()
            assert ss.normal_mode() and (root/"session-mode").read_text()=="normal"
            import resolution
            for key in ss.listing():
                assert resolution.effective(ss.root(key)/"session-display",root)==("x11","1366x768")
            assert not ss.normal_automation()
            ss.set_normal_automation(True)
            assert ss.normal_automation()
            ss.set_mode("dev")
            assert not ss.normal_automation()
            assert not ss.normal_mode()
            assert old.read_text()=="normal" and alternate.read_text()=="dev"
            for key in ss.listing():
                assert resolution.effective(ss.root(key)/"session-display",root)==("wayland","1920x1080")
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

# Capture sandbox argv with synthetic filesystem probes. No host tree is
# mounted by this test and no user directories or package state are changed.
def check_atomic_layout():
    source=(base/"src/sandbox").read_text()
    probe="""realpath() {
        case "${*: -1}" in
          /home) printf '%s\\n' /var/home;;
          /home/*) printf '/var%s\\n' "${*: -1}";;
          /var/home/*) printf '%s\\n' "${*: -1}";;
          /usr/local) printf '%s\\n' /var/usrlocal;;
          *) command realpath "$@";;
        esac
    }
    capture() { printf '%s\\0' "$@"; }
"""
    source=source.replace("prefix=()",probe+"\\nprefix=()".replace("\\n","\n"))
    source=source.replace("-L /home",'-n "${ATOMIC_FIXTURE:-}"').replace("-L /usr/local",'-n "${ATOMIC_FIXTURE:-}"')
    source=source.replace('-d $private_home','-n "$private_home"')
    source=source.replace('/usr/bin/bwrap "${args[@]}"','capture "${args[@]}"')
    with tempfile.TemporaryDirectory() as td:
        app=Path(td)
        (app/"src").symlink_to(base/"src")
        shell=app/"src-fixture"/"sandbox"
        shell.parent.mkdir()
        shell.write_text(source)
        (app/"backend").write_text("fixture")
        for atomic,home,canonical,shim in [
                (False,"/home/Test User","/home/Test User","/usr/local/bin"),
                (True,"/home/Test User","/var/home/Test User","/var/usrlocal/bin"),
                (True,"/var/home/Test User","/var/home/Test User","/var/usrlocal/bin")]:
            env=dict(os.environ,HOME=home,ATOMIC_FIXTURE="1" if atomic else "",RI_CLIENT="none",
                     RI_PRIVATE_DISPLAY="wayland",RI_GEOMETRY="1280x720")
            args=sp.check_output(["bash",str(shell),"diagnose"],env=env).decode().split("\0")
            def option(*opts):
                return any(args[i:i+len(opts)]==list(opts) for i in range(len(args)))
            assert option("--setenv","HOME",canonical) and option("--dir",canonical)
            assert option("--tmpfs",shim) and option("--ro-bind",str(app/"src/xdg-open"),shim+"/xdg-open")
            assert option("--tmpfs",canonical+"/.local/share/flatpak")
            assert not option("--ro-bind","/var/usrlocal")
            if atomic:
                assert option("--dir","/var/home","--symlink","/var/home","/home")
                assert option("--dir",shim,"--tmpfs",shim)
                assert not option("--tmpfs","/home")
            else:assert option("--tmpfs","/home")
check_atomic_layout()
print("PASS sandbox args for ordinary and Atomic homes, spaces and private shim mounts")

import resolution
with tempfile.TemporaryDirectory() as tmp:
    prefs=Path(tmp)
    display=prefs/"session-display"
    display.write_text("wayland 1920x1080")
    assert resolution.effective(display,prefs)==("wayland","1920x1080")
    (prefs/"session-mode").write_text("normal")
    assert resolution.effective(display,prefs)==("x11","1366x768")
    assert display.read_text()=="wayland 1920x1080"
    (prefs/"session-mode").write_text("dev")
    assert resolution.effective(display,prefs)==("wayland","1920x1080")
    (prefs/"gtk-theme").write_text("../../host")
    assert resolution.theme(prefs)==""
print("PASS Normal display enforcement and restoration of saved Dev display")

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    config=root/"backend"
    config.write_text("kwin")
    gpu=root/"renderD128/device"
    gpu.mkdir(parents=True)
    (root/"nvidia").mkdir()
    (gpu/"driver").symlink_to(root/"nvidia")
    (gpu/"vendor").write_text("0x10de")
    (gpu/"device").write_text("0x2484")
    with patch("os.access",return_value=True):
        assert resolution.normal_display(config,root)[0]==("wayland","1366x768")
        (root/"renderD129").mkdir()
        assert resolution.normal_display(config,root)[0]==resolution.NORMAL
        (root/"renderD129").rmdir()
        (gpu/"device").write_text("0x2684")
        assert resolution.normal_display(config,root)[0]==("wayland","1366x768")
        (gpu/"vendor").write_text("0x1002")
        assert resolution.normal_display(config,root)[0]==resolution.NORMAL
        config.write_text("weston")
        assert resolution.normal_display(config,root)[0]==resolution.NORMAL
    with patch("os.access",return_value=False):
        config.write_text("kwin")
        assert resolution.normal_display(config,root)[0]==resolution.NORMAL
# Execute the exact startup dispatch with fake display startup results.
source=(base/"src/session").read_text()
dispatch=source[source.index("normal_fallback()"):source.index('if [[ ${XKB_DEFAULT_LAYOUT',source.index("normal_fallback()"))]
for normal,backend,fail,expected in (("1","kwin","1","xvfb"),("0","xvfb","0","xvfb"),("1","xvfb","0","xvfb")):
    stub='start_display() { [[ "$PRIVATE_BACKEND" != kwin || "$FIX_FAIL" == 0 ]]; }\n'
    env=dict(os.environ,RI_NORMAL=normal,PRIVATE_BACKEND=backend,FIX_FAIL=fail)
    result=sp.check_output(["bash","-ec",stub+dispatch+'echo "$PRIVATE_BACKEND"'],env=env,text=True)
    assert result.splitlines()[-1]==expected
    if backend=="kwin":assert "Normal backend fallback" in result
print("PASS conservative Normal GPU selection and standalone X11 retry")

for distro in ("apt-get","dnf","pacman","zypper"):
    assert {"malcontent","accountsservice","xdg-dbus-proxy"} <= set(
        rt.plan(distro,["malcontent","accountsservice","xdg-dbus-proxy"]))
print("PASS native prerequisite package plans")
