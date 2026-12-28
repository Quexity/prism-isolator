"""Registry owned by the viewer. The private session gets a read-only mount."""
import os, sys, stat, subprocess as sp, hashlib, tempfile, json, shutil, re, uuid, shlex
from pathlib import Path
SOBER="org.vinegarhq.Sober"
REV="com.revolutionmacro.RevolutionMacro"
# Only these locally verified release assets may use the optional private helper.
TRUSTED={
    "ed2785143d1b6852978c7802f862cfe947a185ac0a265982fd3dac57bd0d4807":"v0.9d-hotfix5",
    "2e9b582f0a97f6d177038cc177019999d9b7dc3fa998151cf5d5691a35da358b":"v0.9d-hotfix6",
}
SPEC={"flatpak":".flatpak","deb":".deb","appimage":".AppImage","py":".py"}
def require(ok,why):
    if not ok: raise ValueError(why)
def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024**2),b""): h.update(block)
    return h.hexdigest()
def clean(s):
    return "".join(ch for ch in s if ch.isprintable())[:110]
def box():
    a=["/usr/bin/bwrap","--unshare-all","--die-with-parent","--new-session","--clearenv",
       "--ro-bind","/usr","/usr","--ro-bind","/etc","/etc","--symlink","usr/bin","/bin",
       "--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home","--tmpfs","/run",
       "--dir","/var/tmp","--dir","/home/private","--dir","/run/private","--setenv","HOME","/home/private",
       "--setenv","XDG_RUNTIME_DIR","/run/private","--setenv","LANG","C.UTF-8",
       "--setenv","PATH","/usr/bin:/bin","--chdir","/tmp"]
    for p in (Path("/lib"),Path("/lib64")):
        if p.is_symlink(): a.extend(["--symlink",os.readlink(p),str(p)])
        elif p.exists(): a.extend(["--ro-bind",str(p),str(p)])
    return a
def isolated(args,timeout=55):
    result=sp.run(args,stdin=sp.DEVNULL,capture_output=True,timeout=timeout)
    if result.returncode:
        err=result.stderr.decode(errors="replace").strip().splitlines()
        raise ValueError(clean(err[-1] if err else "Package validation failed"))
    return result.stdout
def describe(row):
    return (row["name"]+"  ·  "+row["version"]+"  ·  "+row["arch"]+"\n"+
            row["scope"]+"\nLaunch  "+shlex.join(row["command"]+row.get("args",[]))+
            ("\nRuntime  "+row["runtime"] if "runtime" in row else "")+
            ("\nSHA-256  "+row["hash"] if "hash" in row else ""))
def read_rows(root):
    rows=json.loads((root/"apps.json").read_text())
    require(isinstance(rows,dict) and "sober" in rows and all(re.fullmatch("sober|[0-9a-f]{32}",k) for k in rows),"Invalid registry")
    return rows
def copy_project(src,dst):
    # All source opens are relative to pinned directory descriptors.
    src=Path(src)
    entries=[]; total=0; count=0
    def walk(fd,folder,rel):
        nonlocal count,total
        require(len(rel.parts)<=48,"Too many directory levels")
        folder.mkdir(mode=0o700)
        for name in sorted(os.listdir(fd)):
            count+=1
            require(count<=20000,"Project exceeds 20,000 entries")
            require(name.isprintable() and name not in (".","..") and "/" not in name,"Invalid filename")
            st=os.stat(name,dir_fd=fd,follow_symlinks=False)
            file=rel/name
            mode=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
            if stat.S_ISDIR(st.st_mode):
                directory=os.open(name,mode|os.O_DIRECTORY,dir_fd=fd)
                try: walk(directory,folder/name,file)
                finally: os.close(directory)
            else:
                require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Links or special files are unsupported: "+str(file))
                with os.fdopen(os.open(name,mode,dir_fd=fd),"rb") as f:
                    actual=os.fstat(f.fileno())
                    require(stat.S_ISREG(actual.st_mode) and actual.st_nlink==1,"Unsafe file")
                    total+=actual.st_size
                    require(total<=512*1024**2,"Folder exceeds 512 MiB")
                    with (folder/name).open("xb") as out:
                        while block:=f.read(1024**2):
                            require(out.tell()+len(block)<=actual.st_size,"Source changed during import")
                            out.write(block)
                if name.endswith(".py"): entries.append(str(file))
    flags=os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW
    absolute=src.absolute()
    require(".." not in absolute.parts and absolute!=Path("/"),"Choose a project directory")
    require(not dst.absolute().is_relative_to(absolute),"Choose the project alone, outside the app registry")
    fd=os.open("/",flags)
    try:
        for component in absolute.parts[1:]:
            other=os.open(component,flags,dir_fd=fd)
            os.close(fd); fd=other
        walk(fd,dst,Path("."))
    finally: os.close(fd)
    require(entries,"The selected folder contains no .py entry script")
    return entries

def tree_hash(root):
    h=hashlib.sha256()
    for file in sorted(root.rglob("*")):
        require(not file.is_symlink(),"Stored link refused")
        if file.is_dir(): continue
        require(file.is_file(),"Unexpected file")
        h.update(os.fsencode(file.relative_to(root))+b"\0"+digest(file).encode())
    return h.hexdigest()

def inspect_script(p):
    script=Path(__file__).resolve().with_name("inspect_file.py")
    return json.loads(isolated(box()+["--ro-bind",str(p),"/payload","--ro-bind",str(script),"/inspect_file.py",
                               "python3","-I","-B","/inspect_file.py","py"]))

def arguments(s):
    args=shlex.split(s)
    require(len(s)<4096 and len(args)<=64 and all(a.isprintable() and "\x00" not in a for a in args),"Use at most 64 plain-text arguments")
    return args

class Registry:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        require(not self.root.is_symlink() and stat.S_IMODE(self.root.stat().st_mode)==0o700,"Registry must be a private directory")
        if not (self.root/"apps.json").exists():
            self.save(dict(sober=dict(kind="sober",name="Sober",arch="x86_64",version="stable",
                scope="Flathub · private session profile",command=["flatpak","run",SOBER],auto=True)))
    def rows(self): return read_rows(self.root)
    def save(self,rows):
        with tempfile.NamedTemporaryFile("w",dir=self.root,delete=False) as f:
            json.dump(rows,f,ensure_ascii=True)
        os.replace(f.name,self.root/"apps.json")
    def autostart(self,key,value):
        rows=self.rows();rows[key]["auto"]=bool(value);self.save(rows)
    def remove(self,key):
        require(key!="sober","Sober is the default dependency")
        rows=self.rows(); del rows[key]; self.save(rows)
        # Keep the stored files until the user explicitly cleans up offline.
    def unique(self,s):
        base=clean(s).strip()[:54]
        require(base,"Missing display name")
        names={r["name"] for r in self.rows().values()}
        n=1
        name=base
        while name in names:
            n+=1
            name=base+" ("+str(n)+")"
        return name
    def add(self,path,kind,confirm):
        src=Path(path)
        require(kind in SPEC and src.suffix.lower()==SPEC[kind].lower(),"Choose a "+SPEC.get(kind,"supported")+" file")
        require(src.is_file() and not src.is_symlink(),"Choose a regular file, not a link")
        if kind in ("deb","appimage"):
            tool={"deb":"dpkg-deb","appimage":"unsquashfs"}[kind]
            require(shutil.which(tool),"Install "+tool+" first (dpkg or squashfs-tools)")
        key=uuid.uuid4().hex
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            sub=Path(tmp)/"item"; sub.mkdir(mode=0o700)
            payload=sub/"payload"
            fd=os.open(src,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,"rb") as f,payload.open("xb") as out:
                st=os.fstat(f.fileno())
                require(stat.S_ISREG(st.st_mode) and 0<st.st_size<=2*1024**3,"Expected a regular file up to 2 GiB")
                while block:=f.read(1024**2):
                    require(out.tell()+len(block)<=st.st_size,"Source changed during copy")
                    out.write(block)
            script=Path(__file__).resolve().with_name("inspect_file.py")
            args=box()+["--ro-bind",str(payload),"/payload","--ro-bind",str(script),"/inspect_file.py"]
            info=json.loads(isolated(args+["python3","-I","-B","/inspect_file.py",kind]))
            info.update(kind=kind,name=self.unique(info.get("name",src.stem)),auto=False,hash=digest(payload))
            info["version"]=clean(info["version"])
            require(info["name"],"Missing application name")
            scope="Offline private X11 session · temporary home"
            if kind=="flatpak":
                ref=info["ref"]
                require(not any(x.get("ref")==ref for x in self.rows().values()),"This app is already registered. Remove its entry to replace it.")
                command=["flatpak","run","--user",ref]
                scope="Install into a separate per-user Flatpak store · no normal desktop entry"
                if ref.split("/")[1]==REV:
                    require(info["hash"] in TRUSTED,"Unsupported Revolution bundle. The private helper requires an official hotfix5 or hotfix6 bundle with a matching SHA-256.")
                    info["version"]=TRUSTED[info["hash"]]+" · "+info["commit"][:12]
                    scope+="\nRevolution integration uses the private session network, GPU and Sober data. Only accept an official trusted build."
            elif kind=="deb":
                command=["/tmp/package/"+info["entry"]]
                if len(info["entries"])>1: scope+="\nUse Edit app to choose another executable before opening."
            elif kind=="appimage": command=["/tmp/package/AppRun"]
            else: command=["python3","-I","-B","/payload"]
            info.update(command=command,scope=scope)
            if not confirm(info): return None
            if kind=="flatpak":
                runtime=info["runtime"]
                require(sp.run(["flatpak","info","--show-ref","runtime/"+runtime],capture_output=True).returncode==0,
                        "Install the matching Flatpak runtime first: "+runtime)
                store=sub/"store";store.mkdir(mode=0o700)
                cmd=box()+["--ro-bind",str(payload),"/selected.flatpak","--bind",str(store),"/store",
                       "--setenv","FLATPAK_USER_DIR","/store","--setenv","DBUS_SESSION_BUS_ADDRESS","unix:path=/run/absent",
                       "--setenv","DBUS_SYSTEM_BUS_ADDRESS","unix:path=/run/absent"]
                isolated(cmd+["flatpak","install","--user","--bundle","--no-related","--no-deps","--noninteractive","/selected.flatpak"],120)
                saved=isolated(cmd+["flatpak","info","--user","--show-commit",ref]).decode().strip()
                require(saved==info["commit"],"Flatpak commit verification failed")
                # Flatpak searches the selected installation and the default system installation.
                # Make an existing user runtime visible to the private store without copying it.
                if sp.run(["flatpak","info","--system","--show-ref","runtime/"+runtime],capture_output=True).returncode:
                    runtimes=store/"runtime"
                    if runtimes.is_dir() and not runtimes.is_symlink(): runtimes.rmdir()
                    runtimes.symlink_to("/run/ri-user-runtimes")
            rows=self.rows()
            sub.rename(self.root/key)
            rows[key]=info
            self.save(rows)
            return key
    def folder(self,source,select,confirm):
        src=Path(source)
        key=uuid.uuid4().hex
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            top=Path(tmp)/"item"; top.mkdir(mode=0o700)
            tree=top/"project"
            entries=copy_project(src,tree)
            entry=select(entries)
            if entry is None: return None
            require(entry in entries,"Select an entry from this project")
            info=inspect_script(tree/entry)
            info["version"]=clean(info["version"])
            info.update(kind="folder",name=self.unique(src.name),entry=entry,entries=entries,
                        hash=tree_hash(tree),command=["python3","-I","-B","/project/"+entry],
                        scope="Offline private X11 · project root /project · temporary home",auto=False)
            if not confirm(info): return None
            rows=self.rows();top.rename(self.root/key); rows[key]=info; self.save(rows)
            return key
    def edit(self,key,name,entry,auto,argline):
        rows=self.rows()
        row=rows[key]
        name=name.strip()
        require(0<len(name)<=64 and name.isprintable(),"Enter a display name of 1–64 characters")
        require(not any(k!=key and v["name"]==name for k,v in rows.items()),"Display name already in use")
        if row["kind"]=="folder":
            require(entry in row["entries"],"Entry script is outside the imported project")
            folder=self.root/key/"project"
            require(tree_hash(folder)==row["hash"],"Stored folder changed, please import again")
            row["version"]=clean(inspect_script(folder/entry)["version"])
            row["entry"]=entry
            row["command"]=["python3","-I","-B","/project/"+entry]
        elif row["kind"]=="deb":
            require(entry in row["entries"],"Choose an executable from this package")
            row.update(entry=entry,command=["/tmp/package/"+entry])
        elif entry!=row.get("entry"): raise ValueError("This format has a fixed launch target")
        if row["kind"] in ("py","deb","appimage","folder"): row["args"]=arguments(argline)
        elif argline: raise ValueError("Flatpak arguments are locked")
        row.update(name=name,auto=bool(auto));self.save(rows)
