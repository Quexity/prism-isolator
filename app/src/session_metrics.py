"""Bounded, shared snapshots of verified private session resources."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import stat
import subprocess
import time

import session_memory as ownership

INTERVAL=8
MAX_AGE=2*INTERVAL+4
ERRORS=(OSError,ValueError,KeyError,IndexError,subprocess.SubprocessError)
DRIVERS={"amdgpu","i915","xe"}
NVIDIA=Path("/dev/nvidiactl")


@dataclass(frozen=True)
class Reading:
    value: float | int | None = None
    basis: str = ""
    partial: bool = False


@dataclass(frozen=True)
class Sample:
    timestamp: float
    worker: tuple[int,int] | None = None
    cpu: Reading = Reading()
    gpu: Reading = Reading()
    vram: Reading = Reading()
    ram: Reading = Reading()
    swap: Reading = Reading()
    charged: int | None = None


def counters(path):
    return dict(line.split(None,1) for line in path.read_text().splitlines())


def rate(now,old,elapsed,factor):
    if not old or not now or elapsed<=0:
        return None,False
    shared=now.keys() & old.keys()
    if not shared or any(now[key]<old[key] for key in shared):
        return None,False
    return sum(now[key]-old[key] for key in shared)*factor/elapsed,now.keys()!=old.keys()


def process_ram(tree):
    readings=[]
    for pid in tree:
        try:
            readings.append(ownership.process_memory(pid))
        except ERRORS:
            readings.append((None,None))
    def total(index,basis):
        known=[row[index] for row in readings if row[index] is not None]
        return Reading(sum(known),basis,len(known)!=len(readings)) if known else Reading()
    return total(0,"PSS"),total(1,"SwapPss")


def fdinfo(tree):
    """Select only engine counters and discrete VRAM from recognised DRM drivers."""
    clients={}
    partial=False
    budget=4096
    for pid in tree:
        try:
            root=ownership.PROC/str(pid)
            for fd in (root/"fd").iterdir():
                budget-=1
                if budget<0:
                    return clients,True
                try:
                    info=fd.stat()
                    if not stat.S_ISCHR(info.st_mode) or os.major(info.st_rdev)!=226:
                        continue
                    with (root/"fdinfo"/fd.name).open() as stream:
                        raw=stream.read(8193)
                    if len(raw)>8192:
                        partial=True
                        continue
                    data={name:value.strip() for line in raw.splitlines()
                          for name,_,value in (line.partition(":"),)}
                    driver=data.get("drm-driver")
                    device,client=data.get("drm-pdev"),data.get("drm-client-id","")
                    if driver not in DRIVERS:
                        continue
                    if not device or not client.isdecimal():
                        partial=True
                        continue
                    engines,vram=clients.setdefault((driver,device,client),({},None))
                    for field,value in data.items():
                        match=re.fullmatch(r"(\d+) ns",value)
                        if field.startswith("drm-engine-") and match:
                            engines[field]=max(engines.get(field,0),int(match[1]))
                    # Intel system/shared memory is not VRAM. Only accept dedicated regions.
                    regions=("drm-resident-vram",)
                    if driver!="amdgpu" and "drm-resident-vram" not in data:
                        regions=tuple(field for field in data if re.fullmatch(r"drm-resident-local[0-9]+",field))
                    local=[int(match[1])*1024 for field in regions
                           if (match:=re.fullmatch(r"(\d+) KiB",data.get(field,"")))]
                    if local:
                        clients[(driver,device,client)]=(engines,max(vram or 0,sum(local)))
                except ERRORS:
                    partial=True
        except ERRORS:
            partial=True
    return clients,partial


def nvidia():
    """One bounded read from the driver for this manager batch."""
    if not NVIDIA.exists():
        return {}
    try:
        result=subprocess.run(["nvidia-smi","pmon","-c","1","-s","um"],timeout=3,
                              capture_output=True,text=True,errors="replace",check=True)
    except ERRORS:
        return {}
    rows={}
    fields=[]
    for line in result.stdout.splitlines()[:4096]:
        values=line.split()
        if values[:3]==["#","gpu","pid"]:
            fields=values[1:]
        if len(values)<len(fields) or not fields or not values[0].isdecimal() or not values[1].isdecimal():
            continue
        data=dict(zip(fields,values))
        sm,fb=data.get("sm",""),data.get("fb","")
        rows[(int(values[0]),int(values[1]))]=(
            int(sm) if sm.isdecimal() and int(sm)<=100 else None,
            int(fb)*1024**2 if fb.isdecimal() else None)
    return rows


def gpu_metrics(tree,clients,partial,nv,duplicates,old,elapsed):
    engines={}
    memory=[]
    for key,(counters,vram) in clients.items():
        if key in duplicates:
            partial=True
            continue
        engines.update({key+(name,):value for name,value in counters.items()})
        if vram is not None:
            memory.append(vram)
    busy,churn=rate(engines,old,elapsed,1e-7)
    nv_rows=[row for (_,pid),row in nv.items() if pid in tree]
    sm=[value for value,_ in nv_rows if value is not None]
    nv_memory=[value for _,value in nv_rows if value is not None]
    if busy is None and not sm:
        gpu=Reading()
    elif busy is None:
        gpu=Reading(sum(sm),"NVIDIA SM sum",partial or bool(clients) or len(sm)!=len(nv_rows))
    else:
        gpu=Reading(busy,"DRM engine busy sum",partial or churn or bool(nv_rows))
    values=memory+nv_memory
    missing=len(memory)<len(clients) or len(nv_memory)<len(nv_rows)
    vram=Reading(sum(values),"dedicated GPU memory",partial or missing) if values else Reading()
    return gpu,vram,engines


class Sampler:
    """One producer at a time; only the consumer publishes typed snapshots."""
    def __init__(self):
        self.cache={}
        self.history={}

    def get(self,key,generation,now=None):
        saved,data=self.cache.get(key,(None,None))
        now=time.monotonic() if now is None else now
        if saved==generation and data is not None and 0<=now-data.timestamp<=MAX_AGE:
            return data
        return None

    def collect(self,requests):
        # Requests map immutable session IDs to (directory, generation, detailed).
        batch={}
        now=time.monotonic()
        for key,(directory,generation,detailed) in requests.items():
            try:
                identity=ownership.worker(directory)
                trial=directory/"private-memory-scope"
                path=ownership.scope(directory,identity[0]) if trial.exists() else None
                tree=ownership.process_tree(*identity) if detailed or path is None else {}
                ram,swap,charged=Reading(),Reading(),None
                cpu={}
                if path is not None:
                    charged=int((path/"memory.current").read_text())
                    inactive=int(counters(path/"memory.stat")["inactive_file"])
                    ram=Reading(max(0,charged-inactive),"working set")
                    try:
                        swap=Reading(int((path/"memory.swap.current").read_text()),"cgroup")
                    except ERRORS:
                        pass
                    try:
                        cpu={path:int(counters(path/"cpu.stat")["usage_usec"])}
                    except ERRORS:
                        pass
                else:
                    ram,swap=process_ram(tree)
                clients,partial=fdinfo(tree) if detailed else ({},False)
                batch[key]=(identity,path,tree,ram,swap,charged,cpu,clients,partial)
            except ERRORS:
                continue
        shared_clients=set()
        seen_clients=set()
        seen_pids=set()
        shared_pids=set()
        for _,_,tree,_,_,_,_,clients,_ in batch.values():
            shared_clients.update(seen_clients & clients.keys())
            seen_clients.update(clients)
            shared_pids.update(seen_pids & tree.keys())
            seen_pids.update(tree)
        nv={}
        if any(detailed and key in batch for key,(_,_,detailed) in requests.items()):
            nv=nvidia()
        result={}
        history={}
        for key,(directory,generation,detailed) in requests.items():
            result[key]=(generation,Sample(now))
            if key not in batch:
                continue
            identity,path,tree,ram,swap,charged,cpu,clients,partial=batch[key]
            try:
                if ownership.worker(directory)!=identity or shared_pids & tree.keys():
                    continue
                ownership.verify_tree(tree)
                if path is not None and ownership.scope(directory,identity[0])!=path:
                    continue
            except ERRORS:
                continue
            previous,old_cpu,old_gpu=self.history.get((key,generation,identity),(now,{},{}))
            elapsed=now-previous
            if not 0<elapsed<=MAX_AGE:
                old_cpu,old_gpu={},{}
            cpu_pct,gpu,vram=Reading(),Reading(),Reading()
            if detailed:
                cpus=os.cpu_count() or 1
                if cpu:
                    basis,factor="machine · cgroup",1e-4/cpus
                else:
                    basis,factor="machine · session processes",100/os.sysconf("SC_CLK_TCK")/cpus
                    cpu={(pid,info[1]):info[2] for pid,info in tree.items()}
                value,churn=rate(cpu,old_cpu,elapsed,factor)
                if value is not None:
                    cpu_pct=Reading(value,basis,churn or path is None)
                gpu,vram,engines=gpu_metrics(tree,clients,partial,nv,shared_clients,old_gpu,elapsed)
                history[(key,generation,identity)]=(now,cpu,engines)
            result[key]=(generation,Sample(now,identity,cpu_pct,gpu,vram,ram,swap,charged))
        self.history=history
        return result
