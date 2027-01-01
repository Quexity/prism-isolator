"""Read-only process ownership and memory accounting for Prism sessions."""
from pathlib import Path
import os

PROC=Path("/proc")
RECORD="memory-worker"


def identity(pid):
    parent,born,_=process_counters(pid)
    return parent,born


def process_counters(pid):
    fields=(PROC/str(pid)/"stat").read_text().rsplit(")",1)[1].split()
    return int(fields[1]),int(fields[19]),int(fields[11])+int(fields[12])


def worker(directory):
    with (directory/RECORD).open() as f:
        pid,born,fd=map(int,f.read(96).split())
    if pid<=1 or fd<3:raise ValueError("Invalid worker")
    proc=PROC/str(pid)
    if (proc.stat().st_uid!=os.getuid() or identity(pid)[1]!=born or
            not os.path.samestat((proc/"fd"/str(fd)).stat(),(directory/"viewer.lock").stat())):
        raise ValueError("Session worker changed")
    return pid,born


def process_tree(root,born):
    pending=[(root,None,born)]
    found={}
    while pending:
        pid,parent,expected=pending.pop()
        if pid in found:
            continue
        current,start,ticks=process_counters(pid)
        if (parent is not None and current!=parent) or (expected is not None and start!=expected):
            raise ValueError("Session process moved")
        found[pid]=(current,start,ticks)
        if len(found)>512:
            raise ValueError("Process count exceeds sample limit")
        children=set()
        for index,thread in enumerate((PROC/str(pid)/"task").iterdir()):
            if index>=1024:
                raise ValueError("Thread count exceeds sample limit")
            with (thread/"children").open() as f:
                raw=f.read(8193)
            if len(raw)>8192:
                raise ValueError("Process count exceeds sample limit")
            children.update(map(int,raw.split()))
        pending.extend((child,pid,None) for child in children if child not in found)
    return found


def verify_tree(tree):
    if any(identity(pid)!=info[:2] for pid,info in tree.items()):
        raise ValueError("Session process changed during sampling")


def process_memory(pid):
    with (PROC/str(pid)/"smaps_rollup").open() as f:
        data={}
        for line in f:
            field,_,value=line.partition(":")
            if field in ("Pss","SwapPss"):
                number,unit=value.split()
                if unit!="kB" or not number.isdecimal():
                    raise ValueError("Invalid process memory counter")
                data[field]=int(number)*1024
    return data.get("Pss"),data.get("SwapPss")


def scope(directory,pid):
    from memory_trial import current
    with (directory/"private-memory-scope").open() as f:
        _,scope_pid=f.read(200).split()
    if int(scope_pid)!=pid:
        raise ValueError("Scope and worker disagree")
    return current(directory)[1]
