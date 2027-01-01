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
        assert ss.normal_mode()
        new=ss.create("New profile")
        another=ss.create("Another new profile")
        for key in (new,another): (ss.root(key)/"session-display").write_text("wayland 1920x1080")
        theme_path=Path("profile/.config/RevolutionMacro/settings.yaml")
        assert (ss.root(new)/theme_path).read_text()=="theme: dark\n"
        assert (ss.root(another)/theme_path).read_text()=="theme: dark\n"
        (ss.root(new)/theme_path).write_text("theme: light\n")
        assert (ss.root(another)/theme_path).read_text()=="theme: dark\n"
        assert not (ss.root(ss.DEFAULT)/theme_path).exists()
        with patch("xvfb.require") as require:
            with (ss.POOL/extra/"logs/viewer.lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                rejects(lambda:ss.set_mode("normal"),ValueError,"Stop all sessions")
                assert not (root/"session-mode").exists()
                require.assert_not_called()
            ss.set_mode("normal")
            require.assert_not_called()
            assert ss.normal_mode() and (root/"session-mode").read_text()=="normal"
            import resolution
            for key in ss.listing():
                assert resolution.effective(ss.root(key)/"session-display",root)==("x11","1366x768")
            ss.set_mode("dev")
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
    drm=Path(tmp)
    (drm/"renderD128").touch()
    (drm/"renderD129").touch()
    with patch("os.access",return_value=True):
        for backend in ("kwin_wayland","weston"):
            assert resolution.normal_display(lambda tool:tool in (backend,"Xwayland","glxgears"),drm=drm)[0]==("wayland","1366x768")
        assert resolution.normal_display(lambda tool:tool in ("Xwayland","glxgears"),True,drm)[0]==("wayland","1366x768")
        assert resolution.normal_display(lambda _:False,drm=drm)[0]==resolution.NORMAL
    with patch("os.access",return_value=False):
        assert resolution.normal_display(lambda _:True,drm=drm)[0]==resolution.NORMAL

source=(base/"src/session").read_text()
a=source.index("normal_start()")
dispatch=source[a:source.index('if [[ ${XKB_DEFAULT_LAYOUT',a)]
with tempfile.TemporaryDirectory() as tmp:
    executable=Path(tmp)/"xvfb"
    executable.touch(mode=0o700)
    dispatch=dispatch.replace("/private-Xvfb",str(executable))
    stub="""start_display() { echo "TRY $PRIVATE_BACKEND"; [[ $PRIVATE_BACKEND != "$BOOT_FAIL" ]]; }
frame_probe() { [[ $PRIVATE_BACKEND != "$FRAME_FAIL" ]]; }
stop_display() { echo CLEAN; }
"""
    for normal,backend,fallback,boot_fail,frame_fail,attempts in (
        ("1","kwin","weston","","",["kwin"]),
        ("1","kwin","weston","kwin","",["kwin","weston"]),
        ("1","kwin","local-weston","","kwin",["kwin","local-weston"]),
        ("1","kwin","weston","kwin","weston",["kwin","weston","xvfb"]),
        ("1","weston","","weston","",["weston","xvfb"]),
        ("1","xvfb","","","",["xvfb"]),
        ("0","weston","","","",["weston"]),
        ("0","xvfb","","","",["xvfb"]),
    ):
        env=dict(os.environ,RI_NORMAL=normal,PRIVATE_BACKEND=backend,RI_FALLBACK=fallback,
                 BOOT_FAIL=boot_fail,FRAME_FAIL=frame_fail)
        lines=sp.check_output(["bash","-ec",stub+dispatch],text=True,env=env).splitlines()
        assert [line[4:] for line in lines if line.startswith("TRY ")]==attempts,lines
    executable.unlink()
    env=dict(os.environ,RI_NORMAL="1",PRIVATE_BACKEND="kwin",RI_FALLBACK="",BOOT_FAIL="kwin",FRAME_FAIL="")
    result=sp.run(["bash","-ec",stub+dispatch],text=True,env=env,capture_output=True)
    assert result.returncode and "standalone X11 is unavailable" in result.stdout
print("PASS Normal GPU candidates, frame failure and cleanup, Weston/Xvfb fallback and explicit Dev")

for distro,package in (("apt-get","kwin-wayland"),("dnf","kwin-wayland"),("pacman","kwin"),("zypper","kwin6")):
    assert rt.plan(distro,["kwin_wayland"])[-1]==package
with patch.object(p,"preview",side_effect=lambda names:names):
    assert rt.plan("rpm-ostree",["kwin_wayland"])==["kwin-wayland"]
with (patch.object(rt,"installed",return_value=False),patch.object(rt,"manager",return_value="apt-get"),
      patch.object(rt,"system",return_value=False) as system):
    rt.offer_kwin(True)
    system.assert_not_called()
    rt.offer_kwin(False)
    system.assert_called_once_with(["kwin_wayland"],optional=True)
with patch.object(rt,"installed",return_value=True),patch.object(rt,"system") as system:
    rt.offer_kwin(False)
    system.assert_not_called()
print("PASS KWin plans, read-only checks, explicit transaction and existing installation reuse")

for distro in ("apt-get","dnf","pacman","zypper"):
    assert {"malcontent","accountsservice","xdg-dbus-proxy"} <= set(
        rt.plan(distro,["malcontent","accountsservice","xdg-dbus-proxy"]))
print("PASS native prerequisite package plans")

# Changes and deletions must survive all later opens and installs.
from revolution_theme import create_state, create_profile
with tempfile.TemporaryDirectory() as tmp:
    top=Path(tmp)
    default=top/"fresh"
    path=default/"profile/.config/RevolutionMacro/settings.yaml"
    create_state(default)
    assert path.read_bytes()==b"theme: dark\n" and path.stat().st_mode&0o777==0o600
    path.write_text("theme: light\nother: keep\n")
    create_state(default)
    rejects(lambda:create_profile(default/"profile"),FileExistsError)
    assert path.read_text()=="theme: light\nother: keep\n"
    path.unlink()
    create_state(default)
    assert not path.exists()
    old=top/"existing"
    old.mkdir()
    create_state(old)
    assert not (old/"profile").exists()
    with patch("revolution_theme.os.link",side_effect=OSError("simulated failed write")):
        rejects(lambda:create_state(top/"failed"),OSError,"simulated")
    assert not (top/"failed").exists()
print("PASS named sessions, new Default, no overwrite or recreation, and rollback")
