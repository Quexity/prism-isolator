"""Static format checks, performed in an offline, disposable mount namespace."""
import ast, configparser, ctypes as c, json, mmap, os, re, struct, subprocess as sp, sys, tarfile
from pathlib import Path, PurePosixPath
PAY=Path("/payload")
def check(ok,why):
    if not ok: raise ValueError(why)
def read(*args):
    return sp.check_output(args,stderr=sp.DEVNULL,timeout=40,text=True).strip()
def elf(buf):
    return len(buf)>20 and buf[:6]==b'\x7fELF\x02\x01' and buf[18:20]==b'\x3e\0' and buf[16] in (2,3)
def flatpak():
    gio=c.CDLL("libgio-2.0.so.0")
    fp=c.CDLL("libflatpak.so.0")
    P,S=c.c_void_p,c.c_char_p
    def call(f,t,out,*args):
        f.argtypes=t; f.restype=out
        return f(*args)
    obj=call(fp.flatpak_bundle_ref_new,[P,P],P,call(gio.g_file_new_for_path,[S],P,b"/payload"),None)
    check(obj,"Invalid single-file Flatpak bundle")
    ref=call(fp.flatpak_ref_format_ref_cached,[P],S,obj).decode()
    check(re.fullmatch(r"app/[A-Za-z_][\w-]*(?:\.[\w-]+){2,}/x86_64/[A-Za-z0-9_][\w.-]*",ref,re.ASCII),"An x86_64 application bundle is required")
    _,app,arch,branch=ref.split("/")
    #%special
    check(app!="org.vinegarhq.Sober","This legacy client is not supported for import")
    #%end
    commit=call(fp.flatpak_ref_get_commit,[P],S,obj).decode()
    check(re.fullmatch("[a-f0-9]{64}",commit),"No valid bundle commit")
    meta=call(fp.flatpak_bundle_ref_get_metadata,[P],P,obj)
    check(meta,"No application metadata")
    n=c.c_size_t()
    buf=call(gio.g_bytes_get_data,[P,P],P,meta,c.byref(n))
    check(0<n.value<1024**2,"Invalid metadata size")
    cfg=configparser.ConfigParser(interpolation=None,strict=False)
    cfg.read_string(c.string_at(buf,n.value).decode().rstrip("\0"))
    info=cfg["Application"]
    check(info["name"]==app and re.fullmatch(r"[A-Za-z0-9._/-]+",info["command"]),"Invalid app ID or command")
    runtime=info["runtime"]
    check(re.fullmatch(r"[\w.-]+/x86_64/[\w.-]+",runtime),"Incompatible runtime")
    #%special
    if app=="com.revolutionmacro.RevolutionMacro":
        check(branch=="master" and info["command"]=="revolution-macro","Unsupported Revolution build")
    #%end
    return dict(name=app.rsplit(".",1)[-1],version=branch+" · "+commit[:12],ref=ref,commit=commit,
                runtime=runtime,entry=info["command"],arch=arch)
def deb():
    name,ver,arch=(read("dpkg-deb","-f","/payload",k) for k in ("Package","Version","Architecture"))
    check(arch in ("amd64","all") and re.fullmatch("[a-z0-9][a-z0-9.+-]+",name) and ver and ver.isprintable(),"Need an amd64 or all package")
    pro=sp.Popen(["dpkg-deb","--fsys-tarfile","/payload"],stdout=sp.PIPE,stderr=sp.DEVNULL)
    candidates=[]; total=0
    try:
        with tarfile.open(fileobj=pro.stdout,mode="r|") as tf:
            for i,m in enumerate(tf):
                path=PurePosixPath(m.name)
                total+=m.size
                check(i<40000 and total<1024**3,"Package too large")
                check(not path.is_absolute() and ".." not in path.parts and (m.isdir() or m.isfile()),"Only ordinary files and directories are supported in .deb packages")
                if m.isfile() and path.parent==PurePosixPath("usr/bin") and m.mode & 0o111:
                    head=tf.extractfile(m).read(120)
                    check(elf(head) or head.startswith((b"#!/bin/",b"#!/usr/bin/")),"Unsupported binary or interpreter in usr/bin")
                    check(str(path).isprintable() and str(path) not in candidates,"Invalid or duplicate target")
                    candidates.append(str(path))
        pro.stdout.read()
        check(pro.wait()==0,"Invalid Debian data archive")
    finally:
        if pro.poll() is None: pro.kill(); pro.wait()
    primary="usr/bin/"+name
    check(candidates,"No supported executable in usr/bin")
    return dict(name=name,version=ver,arch=arch,entries=candidates,entry=primary if primary in candidates else candidates[0])
def appimage():
    with PAY.open("rb") as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as a:
        check(elf(a[:32]) and a[8:11]==b"AI\x02","Expected a type 2 x86_64 AppImage")
        off=0
        for _ in range(1024):
            off=a.find(b"hsqs",off+1)
            if off<0: break
            if off+96<=len(a) and a[off+28:off+30]==b"\x04\0" and 96<=struct.unpack_from("<Q",a,off+40)[0]<=len(a)-off: break
        else: off=-1
        check(off>0,"SquashFS image not found")
    listing=read("unsquashfs","-o",str(off),"-ls","/payload","AppRun")
    check("squashfs-root/AppRun" in listing.splitlines(),"Missing AppRun")
    return dict(version="undeclared",arch="x86_64",offset=off,entry="AppRun")
def pythonfile():
    check(PAY.stat().st_size<=4*1024**2,"Python source exceeds 4 MiB")
    source=PAY.read_bytes()
    tree=ast.parse(source)
    compile(tree,"selected.py","exec")
    check(tree.body,"Empty Python program")
    ver="undeclared"
    for n in tree.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="__version__" for t in n.targets) and isinstance(n.value,ast.Constant):
            ver=str(n.value.value)[:60]
    return dict(version=ver,arch="Python 3",entry="python3")
if __name__=="__main__":
    try: print(json.dumps({"flatpak":flatpak,"deb":deb,"appimage":appimage,"py":pythonfile}[sys.argv[1]]()))
    except Exception as e:
        sys.exit("Cannot register this file. "+str(e)[:250])
