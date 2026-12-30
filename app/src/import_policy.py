"""One short-lived AccountsService read path for a confirmed private bundle installation."""
import ctypes as c
import time,os,select,shutil,stat,subprocess as sp,sys,tempfile
from pathlib import Path

def validate_user(uid,ref):
    if uid<=0 or uid!=os.getuid() or uid!=os.geteuid():raise ValueError("UID mismatch")
    def fn(lib,name,result,*args):
        f=getattr(lib,name);f.argtypes=args;f.restype=result
        return f
    p=c.c_void_p
    gio=c.CDLL("libgio-2.0.so.0")
    mct=c.CDLL("libmalcontent-0.so.0")
    bus=fn(gio,"g_bus_get_sync",p,c.c_int,p,p)(1,None,None)
    if not bus:raise ValueError("System policy service unreachable")
    manager=fn(mct,"mct_manager_new",p,p)(bus)
    if not manager:raise ValueError("Account policy unavailable")
    policy=fn(mct,"mct_manager_get_app_filter",p,p,c.c_uint,c.c_uint,p,p)(manager,uid,0,None,None)
    if not policy:raise ValueError("Cannot read current user policy from AccountsService")
    if (not fn(mct,"mct_app_filter_is_user_installation_allowed",c.c_int,p)(policy)
            or not fn(mct,"mct_app_filter_is_flatpak_ref_allowed",c.c_int,p,c.c_char_p)(policy,ref.encode())):
        raise ValueError("User policy denied this installation")

def check_result(status,lines,ref):
    # Do not repeat arbitrary bundle text, paths, remote names or account details.
    phases=[]
    for needle,label in (("UID mismatch","UID mismatch"),("Account policy unavailable","policy unavailable"),
        ("System policy service unreachable","system bus unreachable"),("Cannot read current user policy","AccountsService filter unreadable"),
        ("User policy denied","user policy denied"),("Policy preflight passed","UID and user policy checked"),
        ("Getting parental controls details","Flatpak parental check"),("policy satisfied for "+ref,"content policy accepted"),
        ("Could not connect","D-Bus connection failed"),("not allowed","denied"),("Permission denied","access denied"),
        ("not authorized","authorization refused"),("No such file","file or socket missing"),("No space left","disk full"),
        ("malcontent library unavailable","malcontent library unavailable"),("error while loading","missing shared library")):
        if needle in lines:phases.append(label)
    markers=lines.splitlines()
    accepted="F: Parental controls policy satisfied for "+ref
    if status or "Policy preflight passed" not in markers or accepted not in markers or any(p in phases for p in ("user policy denied","authorization refused","denied","access denied")) or "UID and user policy checked" not in phases or "content policy accepted" not in phases or "Skipping parental controls" in lines:
        raise ValueError("Private Flatpak import stopped (exit "+str(status)+"). "+
            " → ".join(phases[-5:] or ["No verifiable policy result"])+". Check AccountsService, malcontent and xdg-dbus-proxy. No override requested.")

def run_policy(args,ref):
    # No log file. Discard arbitrary text after mapping to safe diagnostic stages.
    limit=262144
    buf=bytearray()
    until=time.monotonic()+120
    with sp.Popen(args,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT) as proc:
        try:
            while True:
                remaining=until-time.monotonic()
                if remaining<=0 or not select.select([proc.stdout],[],[],remaining)[0]:
                    raise sp.TimeoutExpired("import",120)
                part=os.read(proc.stdout.fileno(),8192)
                if not part:break
                if len(buf)+len(part)>limit:
                    raise ValueError("Private import stopped. Diagnostic size exceeded the safe limit.")
                buf.extend(part)
            status=proc.wait(timeout=max(0,until-time.monotonic()))
        except sp.TimeoutExpired:
            raise ValueError("Private Flatpak policy or installation timed out") from None
        finally:
            if proc.poll() is None:proc.kill()
    check_result(status,buf.decode(errors="replace"),ref)

def install(cmd,ref):
    uid=os.getuid()
    bus=Path("/run/dbus/system_bus_socket")
    tool=shutil.which("xdg-dbus-proxy",path="/usr/bin:/bin")
    if (not tool or uid<=0 or uid!=os.geteuid() or not bus.is_socket() or bus.is_symlink()
            or bus.stat().st_uid!=0):raise ValueError("A real system bus and xdg-dbus-proxy are required for Flatpak import.")
    with tempfile.TemporaryDirectory(prefix="prism-policy-",dir="/tmp") as temp:
        sock=temp+"/ro"
        root="/org/freedesktop/Accounts"
        user=root+"/User"+str(uid)
        prefix="--call=org.freedesktop.Accounts="
        # The proxy uses our real host UID. Never forward polkit requests with
        # a namespace PID or offer an override. Only the install client sees it.
        argv=[tool,"unix:path="+str(bus),sock,"--filter",
              prefix+"org.freedesktop.Accounts.FindUserById@"+root,
              prefix+"org.freedesktop.DBus.Properties.GetAll@"+user,
              prefix+"org.freedesktop.DBus.Properties.Get@"+user]
        r,w=os.pipe()
        try:
            proxy=sp.Popen([tool,"--fd="+str(w),*argv[1:]],pass_fds=(w,),stdin=sp.DEVNULL,stdout=sp.DEVNULL,
                           stderr=sp.DEVNULL,env={"PATH":"/usr/bin:/bin","LANG":"C"})
        except BaseException:
            os.close(r);raise
        finally:os.close(w)
        try:
            if not select.select([r],[],[],5)[0] or not os.read(r,1) or proxy.poll() is not None:
                raise ValueError("Private policy proxy failed to start")
            if (Path("/proc",str(proxy.pid)).stat().st_uid!=uid or not os.path.samefile("/proc/"+str(proxy.pid)+"/exe",tool)
                    or not stat.S_ISSOCK(os.lstat(sock).st_mode)):raise ValueError("Unexpected policy proxy identity")
            args=cmd+["--ro-bind",sock,"/run/policy","--setenv","DBUS_SYSTEM_BUS_ADDRESS","unix:path=/run/policy",
                      "--ro-bind",str(Path(__file__).resolve()),"/policy.py","python3","-IB","/policy.py",str(uid),ref]
            run_policy(args,ref)
            if proxy.poll() is not None:raise ValueError("Policy proxy disconnected")
        finally:
            os.close(r)
            try:proxy.wait(timeout=2)
            except sp.TimeoutExpired:proxy.terminate();proxy.wait(timeout=2)

if __name__=="__main__":
    try:validate_user(int(sys.argv[1]),sys.argv[2])
    except (OSError,AttributeError):sys.exit("malcontent library unavailable")
    except ValueError as e:sys.exit(str(e))
    print("Policy preflight passed",flush=True)
    os.execv("/usr/bin/flatpak",["flatpak","-v","install","--user","--bundle","--no-related","--no-deps","--noninteractive","/selected.flatpak"])
