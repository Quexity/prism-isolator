"""Opt-in experiment for one dedicated transient systemd user scope."""
import hashlib
import os
import re
import subprocess as sp
import time
import uuid
from pathlib import Path

ROOT=Path("/sys/fs/cgroup")
MIB=1024**2
HIGH=(1536,2048,2560,3072,4096)
SWAP=(512,1024,2048)
PROPERTY=("MemoryHigh","MemorySwapMax")


def preferences(state):
    try:
        with (state/"session-memory").open() as source:
            high,swap=map(int,source.read(32).split())
        if high in HIGH and swap in SWAP:return high,swap
    except (OSError,ValueError):
        pass
    return None


def command(program,*args):
    result=sp.run([program,"--user",*args],stdin=sp.DEVNULL,capture_output=True,
                  text=True,timeout=6)
    if result.returncode:
        raise ValueError("The user service manager rejected the private memory scope operation.")
    return result.stdout.strip()


def prefix(directory):
    ident=hashlib.sha256(os.fsencode(directory.resolve())).hexdigest()[:16]
    return "prism-private-memory-"+ident+"-"


def group(directory,unit,pid):
    if not re.fullmatch(re.escape(prefix(directory))+r"[a-f0-9]{32}\.scope",unit) or pid<=1:
        raise ValueError("Invalid experiment scope identity.")
    relative=command("systemctl","show",unit,"-p","ControlGroup","--value")
    path=Path(relative)
    uid=os.getuid()
    parent=Path(f"/user.slice/user-{uid}.slice/user@{uid}.service")
    if path.name!=unit or not path.is_relative_to(parent) or ".." in path.parts:
        raise ValueError("A dedicated user memory scope was not confirmed.")
    proc=Path("/proc")/str(pid)
    members=(proc/"cgroup").read_text().splitlines()
    if proc.stat().st_uid!=uid or "0::"+relative not in members:
        raise ValueError("The session worker is not in the experiment scope.")
    result=ROOT/relative.lstrip("/")
    if str(result.resolve(strict=True))!=str(result):
        raise ValueError("Unexpected scope path.")
    return result


def set_limits(unit,values):
    command("systemctl","set-property","--runtime",unit,
            *(key+"="+str(value) for key,value in zip(PROPERTY,values)))


def read_limits(path):
    return tuple((path/file).read_text().strip() for file in ("memory.high","memory.swap.max"))


def apply(directory,high,swap):
    if high not in HIGH or swap not in SWAP:raise ValueError("Invalid private memory limits.")
    high,swap=high*MIB,swap*MIB
    if not (ROOT/"cgroup.controllers").is_file():
        raise ValueError("The private memory trial needs cgroup v2.")
    if swap and len(Path("/proc/swaps").read_text().splitlines())<2:
        raise ValueError("No existing active swap is available.")
    pid=os.getpid()
    unit=prefix(directory)+uuid.uuid4().hex+".scope"
    # Create an unlimited scope and ask systemd to move only this worker.
    command("busctl","--timeout=5","call","org.freedesktop.systemd1",
            "/org/freedesktop/systemd1","org.freedesktop.systemd1.Manager",
            "StartTransientUnit","ssa(sv)a(sa(sv))",unit,"fail","2",
            "PIDs","au","1",str(pid),"MemoryAccounting","b","true","0")
    end=time.monotonic()+3
    while True:
        try:
            path=group(directory,unit,pid)
            break
        except (ValueError,FileNotFoundError):
            if time.monotonic()>=end:
                raise ValueError("The worker could not join a dedicated user scope.") from None
            time.sleep(.08)
    if ((path/"cgroup.procs").read_text().split()!=[str(pid)]
        or any(child.is_dir() for child in path.iterdir())
        or (path/"memory.max").read_text().strip()!="max"
        or read_limits(path)!=("max","max")):
        raise ValueError("The trial scope is not empty and unlimited before launch.")
    record=directory/"private-memory-scope"
    try:
        set_limits(unit,(high,swap))
        if read_limits(path)!=(str(high),str(swap)):
            raise ValueError("Kernel did not apply the requested private scope limits.")
        from sessions import atomic
        atomic(record,f"{unit} {pid}")
    except Exception:
        try:
            group(directory,unit,pid)
            set_limits(unit,("infinity","infinity"))
            if read_limits(path)!=("max","max"):
                raise ValueError("Kernel retained the session limits.")
        except (OSError,ValueError,sp.TimeoutExpired) as exc:
            raise RuntimeError("Session memory rollback could not be confirmed. Session start aborted.") from exc
        record.unlink(missing_ok=True)
        raise
    # The dedicated scope vanishes when its last process exits.
    return f"Memory trial active · {high//MIB} MiB soft target, {swap//MIB} MiB swap cap"


def current(directory):
    try:
        with (directory/"private-memory-scope").open() as source:
            unit,pid=source.read(200).split()
        return unit,group(directory,unit,int(pid))
    except (OSError,ValueError):
        raise ValueError("No verified private memory trial is running for this session.") from None


def summary(directory):
    try:
        _,path=current(directory)
        values={}
        for filename in ("memory.current","memory.high","memory.swap.current","memory.swap.max"):
            value=(path/filename).read_text().strip()
            if value.isdecimal() or value=="max":values[filename]=value
        for line in (path/"memory.stat").read_text().splitlines():
            name,value=line.split()
            if name in ("anon","file","inactive_file","pgmajfault") and value.isdecimal():
                values[name]=value
        return "\n\nPrivate session cgroup (bytes except pgmajfault)\n"+"\n".join(
            f"{name} {value}" for name,value in values.items())
    except (OSError,ValueError,sp.TimeoutExpired):
        return ""
