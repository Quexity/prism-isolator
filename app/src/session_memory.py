"""Read-only memory accounting for a verified Prism worker and its descendants."""
from pathlib import Path
from subprocess import TimeoutExpired
import os

PROC=Path("/proc")
RECORD="memory-worker"


def identity(pid):
    fields=(PROC/str(pid)/"stat").read_text().rsplit(")",1)[1].split()
    return int(fields[1]),int(fields[19])


def worker(directory):
    with (directory/RECORD).open() as f:
        pid,born,fd=map(int,f.read(96).split())
    if pid<=1 or fd<3:raise ValueError("Invalid worker")
    proc=PROC/str(pid)
    if (proc.stat().st_uid!=os.getuid() or identity(pid)[1]!=born or
            not os.path.samestat((proc/"fd"/str(fd)).stat(),(directory/"viewer.lock").stat())):
        raise ValueError("Session worker changed")
    return pid,born


def tree_pss(root,born):
    pending=[(root,None,born)]
    seen={}
    total=0
    while pending:
        pid,parent,expected=pending.pop()
        if pid in seen:continue
        current,start=identity(pid)
        if (parent is not None and current!=parent) or (expected is not None and start!=expected):
            raise ValueError("Session process moved")
        seen[pid]=(current,start)
        if len(seen)>512:raise ValueError("Process count exceeds sample limit")
        proc=PROC/str(pid)
        with (proc/"smaps_rollup").open() as f:
            value=next((int(line.split()[1]) for line in f if line.startswith("Pss:")),None)
        if value is None:raise ValueError("No PSS reading")
        total+=value*1024
        children=set()
        for thread in (proc/"task").iterdir():
            with (thread/"children").open() as f:
                raw=f.read(8193)
            if len(raw)>8192:raise ValueError("Process count exceeds sample limit")
            children.update(map(int,raw.split()))
        pending.extend((child,pid,None) for child in children if child not in seen)
    if any(identity(pid)!=info for pid,info in seen.items()):
        raise ValueError("Session process changed during sampling")
    return total


def measure(directory):
    """Return (estimate, kind, charged, swap) in bytes, or None."""
    try:
        pid,born=worker(directory)
        trial=directory/"private-memory-scope"
        if trial.exists():
            from memory_trial import current,read_limits
            with trial.open() as f:
                _,scope_pid=f.read(200).split()
            if int(scope_pid)!=pid:raise ValueError("Scope and worker disagree")
            _,path=current(directory)
            high,cap=read_limits(path)
            charged=int((path/"memory.current").read_text())
            stats=dict(line.split() for line in (path/"memory.stat").read_text().splitlines())
            inactive=int(stats["inactive_file"])
            swap=int((path/"memory.swap.current").read_text()) if high.isdecimal() and cap.isdecimal() else None
            data=(max(0,charged-inactive),"working set",charged,swap)
        else:
            data=(tree_pss(pid,born),"PSS",None,None)
        return data if worker(directory)==(pid,born) else None
    except (OSError,ValueError,KeyError,IndexError,TimeoutExpired):
        return None
