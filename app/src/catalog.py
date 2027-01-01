"""Registry owned by the viewer. The private session gets a read-only mount."""
import os, sys, stat, subprocess as sp, hashlib, tempfile, json, shutil, re, uuid, shlex
from pathlib import Path
from host_paths import DIRECTORY_FLAGS, open_directory, system_path
#%special
SOBER="org.vinegarhq.Sober"
REV="com.revolutionmacro.RevolutionMacro"
CORDIAL_REF="app/io.github.luohoa97.Cordial/x86_64/stable"
CORDIAL_DIGEST="fab66be86350c1b9bb9d7d7ab921d546e131026eb26cc2fe2c010575cda0cdee"

CORDIAL_COMMIT="86c6e78c14768ac2138b11c4d1c60d7d3f473636b611787168a509d512d5c071"
def pinned_cordial(row):
    return (row.get("kind")=="flatpak" and row.get("ref")==CORDIAL_REF and row.get("hash")==CORDIAL_DIGEST
            and row.get("commit")==CORDIAL_COMMIT and not row.get("removed"))

def approved(row):
    return pinned_cordial(row) and row.get("private_network") is True

def sober_entry(key,row):
    return key=="sober" or row.get("ref","").split("/")[1:2]==[SOBER]

def set_sober(root,enabled):
    marker=root/"sober-disabled"
    if enabled:marker.unlink(missing_ok=True)
    else:
        root.mkdir(mode=0o700,exist_ok=True,parents=True)
        require(not root.is_symlink() and stat.S_IMODE(root.stat().st_mode)==0o700,"Unsafe app library path")
        with tempfile.NamedTemporaryFile(dir=root,delete=False) as flag:pass
        os.replace(flag.name,marker)
# Only these locally verified release assets may use the optional private helper.
TRUSTED={
    "ed2785143d1b6852978c7802f862cfe947a185ac0a265982fd3dac57bd0d4807":"v0.9d-hotfix5",
    "2e9b582f0a97f6d177038cc177019999d9b7dc3fa998151cf5d5691a35da358b":"v0.9d-hotfix6",
}
#%end
#%special
REV_REF=f"app/{REV}/x86_64/master"

def revolution_identity(row):
    return {field:row.get(field) for field in ("ref","hash","commit")}

def approved_revolution(row):
    if row.get("ref")!=REV_REF or row.get("removed") or row.get("official_paused"):return False
    if row.get("hash") in TRUSTED:return True
    return all(re.fullmatch("[0-9a-f]{64}",row.get(field) or "") for field in ("hash","commit")) and row.get("revolution_approval")==revolution_identity(row)
#%end
SPEC={"flatpak":".flatpak","deb":".deb","appimage":".AppImage","py":".py"}
def require(ok,why):
    if not ok: raise ValueError(why)
def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024**2),b""): h.update(block)
    return h.hexdigest()
def deployment(root,key,row):
    #%special
    generation=row.get("official_generation")
    if generation is not None:
        require(row.get("ref")==REV_REF and isinstance(generation,str)
                and re.fullmatch(r"[a-f0-9]{32}",generation),"Invalid official deployment")
        return root/(".official-"+generation)
    #%end
    return root/key

def clean(s):
    return "".join(ch for ch in s if ch.isprintable())[:110]
def box():
    a=["/usr/bin/bwrap","--unshare-all","--die-with-parent","--new-session","--clearenv",
       "--ro-bind","/usr","/usr","--ro-bind","/etc","/etc","--symlink","usr/bin","/bin",
       "--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home","--tmpfs","/run",
       "--dir","/var/tmp","--dir","/home/private","--dir","/run/private","--setenv","HOME","/home/private",
       "--setenv","XDG_RUNTIME_DIR","/run/private","--setenv","LANG","C.UTF-8",
       "--setenv","PATH","/usr/bin:/bin","--chdir","/tmp"]
    if Path("/usr/share/prism-fhs").is_file():
        a+=["--ro-bind","/nix/store","/nix/store","--setenv","GI_TYPELIB_PATH","/usr/lib/girepository-1.0"]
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
import fcntl
from contextlib import contextmanager

def read_rows(root,prefs=None,fresh=False,include_removed=False):
    if root==Path("/catalog"):
        prefs=Path("/ri-prefs")
        fresh=os.getenv("RI_NEW_SESSION")=="1"
    rows=json.loads((root/"apps.json").read_text())
    #%special
    require(isinstance(rows,dict) and "sober" in rows and all(re.fullmatch("sober|[0-9a-f]{32}",k) for k in rows),"Invalid registry")
    #%generic require(isinstance(rows,dict) and all(re.fullmatch("[0-9a-f]{32}",k) for k in rows),"Invalid registry")
    #%end
    #%special
    if not include_removed and (root/"sober-disabled").exists():rows.pop("sober",None)
    #%end
    if not include_removed:rows={k:r for k,r in rows.items() if not r.get("removed")}
    #%special
    if root==Path("/catalog"):
        rows={k:r for k,r in rows.items() if not sober_entry(k,r)}
    #%end
    if prefs:
        file=prefs/"apps.json"
        settings=json.loads(file.read_text()) if file.exists() else {}
        for key,row in rows.items():
            #%special
            if fresh: row["auto"]=key=="sober"
            #%generic if fresh: row["auto"]=False
            #%end
            row.update(settings.get(key,{}))
    return rows
def copy_project(src,dst):
    # Both trees are accessed relative to pinned directory descriptors.
    entries=[]; total=0; count=0
    def walk(fd,folder_fd,rel):
        nonlocal count,total
        require(len(rel.parts)<=48,"Too many directory levels")
        for name in sorted(os.listdir(fd)):
            count+=1
            require(count<=20000,"Project exceeds 20,000 entries")
            require(name.isprintable() and name not in (".","..") and "/" not in name,"Invalid filename")
            st=os.stat(name,dir_fd=fd,follow_symlinks=False)
            file=rel/name
            mode=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
            if stat.S_ISDIR(st.st_mode):
                directory=os.open(name,mode|os.O_DIRECTORY,dir_fd=fd)
                try:
                    os.mkdir(name,mode=0o700,dir_fd=folder_fd)
                    child=os.open(name,DIRECTORY_FLAGS,dir_fd=folder_fd)
                    try: walk(directory,child,file)
                    finally: os.close(child)
                finally: os.close(directory)
            else:
                require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Links or special files are unsupported: "+str(file))
                with os.fdopen(os.open(name,mode,dir_fd=fd),"rb") as f:
                    actual=os.fstat(f.fileno())
                    require(stat.S_ISREG(actual.st_mode) and actual.st_nlink==1,"Unsafe file")
                    total+=actual.st_size
                    require(total<=512*1024**2,"Folder exceeds 512 MiB")
                    output=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,
                                   0o600,dir_fd=folder_fd)
                    with os.fdopen(output,"wb") as out:
                        while block:=f.read(1024**2):
                            require(out.tell()+len(block)<=actual.st_size,"Source changed during import")
                            out.write(block)
                if name.endswith(".py"): entries.append(str(file))
    source=system_path(src)
    target=system_path(dst)
    require(source!=Path("/"),"Choose a project directory")
    require(not target.is_relative_to(source),"Choose the project alone, outside the app registry")
    with open_directory(source) as fd, open_directory(target.parent) as parent:
        os.mkdir(target.name,mode=0o700,dir_fd=parent)
        folder=os.open(target.name,DIRECTORY_FLAGS,dir_fd=parent)
        try: walk(fd,folder,Path("."))
        finally: os.close(folder)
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
    @contextmanager
    def locked(self):
        with (self.root/".registry.lock").open("a") as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            yield
    def __init__(self,root,prefs=None,fresh=False):
        self.prefs,self.fresh=prefs,fresh
        self.root=Path(root)
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        require(not self.root.is_symlink() and stat.S_IMODE(self.root.stat().st_mode)==0o700,"Registry must be a private directory")
        with self.locked():
            if (self.root/"apps.json").exists(): return
            #%special
            self.save(dict(sober=dict(kind="sober",name="Sober",arch="x86_64",version="stable",
                scope="Flathub · private session profile",command=["flatpak","run",SOBER],auto=True)))
            #%generic self.save({})
            #%end
    def rows(self): return read_rows(self.root,self.prefs,self.fresh)
    def archived(self):
        return {k:r for k,r in read_rows(self.root,self.prefs,self.fresh,True).items() if r.get("removed")}
    def stamp(self):
        files=[self.root/"apps.json"]
        #%special
        files.append(self.root/"sober-disabled")
        #%end
        if self.prefs: files.append(self.prefs/"apps.json")
        return tuple(f.stat().st_ino if f.exists() else None for f in files)
    def update_settings(self,key,row):
        with self.locked():
            rows=read_rows(self.root,include_removed=True)
            require(key in rows and not rows[key].get("removed"),"This app is no longer registered")
            if self.prefs is None:
                rows[key]=row
                self.save(rows)
                return
            file=self.prefs/"apps.json"
            settings=json.loads(file.read_text()) if file.exists() else {}
            settings[key]={k:row[k] for k in ("entry","args","command","name","auto","version") if k in row}
            with tempfile.NamedTemporaryFile("w",dir=self.prefs,delete=False) as f:
                json.dump(settings,f)
            os.replace(f.name,file)
    #%special
    def verify_client(self,key):
        row=self.rows().get(key,{})
        require(re.fullmatch("[a-f0-9]{32}",key) and row.get("ref")==CORDIAL_REF and
                row.get("commit")==CORDIAL_COMMIT and row.get("hash")==CORDIAL_DIGEST,"Unsupported client")
        item=self.root/key
        require(not any(p.is_symlink() for p in (item,item/"payload",item/"store")) and
                (item/"payload").is_file() and digest(item/"payload")==CORDIAL_DIGEST,"Changed application bundle")
        cmd=box()+["--ro-bind",str(item/"store"),"/store","--setenv","FLATPAK_USER_DIR","/store"]
        require(isolated(cmd+["flatpak","info","--user","--show-commit",CORDIAL_REF]).decode().strip()==CORDIAL_COMMIT,
                "Private deployment verification failed")
        return row
    def approve_revolution(self,key,expected,enabled):
        with self.locked():
            rows=read_rows(self.root,include_removed=True)
            row=rows.get(key,{})
            require(re.fullmatch("[a-f0-9]{32}",key) and row.get("ref")==REV_REF
                    and not row.get("removed") and revolution_identity(row)==expected,"Registration changed or unavailable")
            if enabled:
                item=deployment(self.root,key,row)
                payload=item/"payload"
                store=item/"store"
                require(not any(p.is_symlink() for p in (item,payload,store)) and
                        payload.is_file() and digest(payload)==row["hash"],"Changed application bundle")
                cmd=box()+["--ro-bind",str(store),"/store","--setenv","FLATPAK_USER_DIR","/store"]
                require(isolated(cmd+["flatpak","info","--user","--show-commit",REV_REF]).decode().strip()==row["commit"],
                        "Private deployment verification failed")
                row["revolution_approval"]=expected
                row.pop("official_paused",None)
            else:
                row.pop("revolution_approval",None)
                if row.get("official_generation"):row["official_paused"]=True
            self.save(rows)
    def approve_client(self,key,enabled):
        with self.locked():
            rows=read_rows(self.root,include_removed=True)
            require(key in rows and rows[key].get("ref")==CORDIAL_REF and not rows[key].get("removed"),"Client unavailable")
            if enabled:self.verify_client(key)
            rows[key]["private_network"]=bool(enabled)
            rows[key]["scope"]=("Cordial experimental · private network and GPU" if enabled else "Offline · no network or GPU approval")
            self.save(rows)
    #%end
    def register(self,key,src,info):
        with self.locked():
            rows=read_rows(self.root,include_removed=True)
            active=[r for r in rows.values() if not r.get("removed")]
            require(not any(x["name"]==info["name"] or (info.get("ref") and x.get("ref")==info["ref"]) for x in active),"App already registered · check all sessions")
            src.rename(self.root/key)
            rows[key]=info
            self.save(rows)
            return key
    def save(self,rows):
        with tempfile.NamedTemporaryFile("w",dir=self.root,delete=False) as f:
            json.dump(rows,f,ensure_ascii=True)
        os.replace(f.name,self.root/"apps.json")
    def autostart(self,key,value):
        row=self.rows()[key];row["auto"]=bool(value);self.update_settings(key,row)
    def remove(self,key):
        with self.locked():
            rows=read_rows(self.root,include_removed=True)
            require(key in rows and not rows[key].get("removed"),"App no longer registered")
            rows[key]["removed"]=True
            self.save(rows)
    def restore(self,key):
        with self.locked():
            rows=read_rows(self.root,include_removed=True)
            row=rows.get(key,{})
            require(row.get("removed"),"This entry is no longer removed")
            if row.get("ref"):
                require(not any(not r.get("removed") and r.get("ref")==row["ref"] for r in rows.values()),
                        "A version of this app is already registered. Remove that entry before restoring this one.")
            if any(not r.get("removed") and r["name"]==row["name"] for r in rows.values()):
                row["name"]=self.unique(row["name"])
            del row["removed"]
            self.save(rows)
            return key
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
        with self.stage(path,kind,confirm) as staged:
            if staged is None:return None
            return self.register(uuid.uuid4().hex,*staged)
    @contextmanager
    def stage(self,path,kind,confirm,replace=False):
        src=Path(path)
        require(kind in SPEC and src.suffix.lower()==SPEC[kind].lower(),"Choose a "+SPEC.get(kind,"supported")+" file")
        require(src.is_file() and not src.is_symlink(),"Choose a regular file, not a link")
        if kind in ("deb","appimage"):
            tool={"deb":"dpkg-deb","appimage":"unsquashfs"}[kind]
            require(shutil.which(tool),"Install "+tool+" first (dpkg or squashfs-tools)")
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
            if kind in ("py","appimage"):info["desktop_id"]=clean(src.stem)
            info.update(kind=kind,name=self.unique(info.get("name",src.stem)),auto=False,hash=digest(payload))
            info["version"]=clean(info["version"])
            require(info["name"],"Missing application name")
            scope="Offline private X11 session · persistent private home"
            if kind=="flatpak":
                ref=info["ref"]
                require(replace or not any(x.get("ref")==ref for x in self.rows().values()),"This app is already registered. Remove its entry to replace it.")
                command=["flatpak","run","--user",ref]
                scope="Private user Flatpak store · checks your account’s installation policy · no normal desktop entry"
                #%special
                if ref==CORDIAL_REF and info["hash"]==CORDIAL_DIGEST:
                    require(info.get("commit")==CORDIAL_COMMIT,"Unexpected Cordial deployment")
                    info["version"]="0.37.8 · experimental"
                    info["private_network"]=True
                    scope="Cordial experimental · allow network via the private session and GPU rendering. Each session keeps its own files. Without a keyring, Cordial may save sign-ins in plain text. No host sign-in link forwarding."
                if ref.split("/")[1]==REV:
                    if ref==f"app/{REV}/x86_64/master" and info["hash"] in TRUSTED:
                        info["version"]=TRUSTED[info["hash"]]+" · "+info["commit"][:12]
                        scope+="\nRevolution integration uses the private session network, GPU and private session data."
                    else:
                        scope+="\nUnverified Revolution version. Opens as an ordinary offline private Flatpak. Revolution integrations are unavailable."
                #%end
            elif kind=="deb":
                command=["/tmp/package/"+info["entry"]]
                if len(info["entries"])>1: scope+="\nUse Edit app to choose another executable before opening."
            elif kind=="appimage": command=["/tmp/package/AppRun"]
            else: command=["python3","-I","-B","/payload"]
            info.update(command=command,scope=scope)
            if not confirm(info):
                yield None
                return
            if kind=="flatpak":
                runtime=info["runtime"]
                require(sp.run(["flatpak","info","--show-ref","runtime/"+runtime],capture_output=True).returncode==0,
                        "Install the matching Flatpak runtime first: "+runtime)
                store=sub/"store";store.mkdir(mode=0o700)
                cmd=box()+["--ro-bind",str(payload),"/selected.flatpak","--bind",str(store),"/store",
                       "--setenv","FLATPAK_USER_DIR","/store","--setenv","DBUS_SESSION_BUS_ADDRESS","unix:path=/run/absent",
                       "--setenv","DBUS_SYSTEM_BUS_ADDRESS","unix:path=/run/absent"]
                from import_policy import install
                require(digest(payload)==info["hash"],"Bundle changed during confirmation")
                install(cmd,ref)
                saved=isolated(cmd+["flatpak","info","--user","--show-commit",ref]).decode().strip()
                require(saved==info["commit"],"Flatpak commit verification failed")
                # Flatpak searches the selected installation and the default system installation.
                # Make an existing user runtime visible to the private store without copying it.
                if sp.run(["flatpak","info","--system","--show-ref","runtime/"+runtime],capture_output=True).returncode:
                    runtimes=store/"runtime"
                    if runtimes.is_dir() and not runtimes.is_symlink(): runtimes.rmdir()
                    runtimes.symlink_to("/run/ri-user-runtimes")
            yield sub,info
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
            info.update(kind="folder",desktop_id=clean(src.name),name=self.unique(src.name),entry=entry,entries=entries,
                        hash=tree_hash(tree),command=["python3","-I","-B","/project/"+entry],
                        scope="Offline private X11 · project root /project · persistent private home",auto=False)
            if not confirm(info): return None
            return self.register(key,top,info)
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
        row.update(name=name,auto=bool(auto));self.update_settings(key,row)
