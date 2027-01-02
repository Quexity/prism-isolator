"""Local session identities. Never derive a path, executable or command from a user label."""
from pathlib import Path
import fcntl, hashlib, json, os, re, socket, stat, subprocess as sp, tempfile, uuid
from contextlib import contextmanager

BASE=Path(__file__).resolve().parent.parent
STATE=Path((BASE/"state-path").read_text())
POOL=STATE/"sessions-v1"
# Build-time channel setting. Never use an environment or per-profile override.
MULTI_SESSION=True
NOTICE="Multi account not available in stable build - Coming soon"
DEFAULT="default"
ENTRY=BASE/"desktop"
SIZE=(192,108)

def private(path):
    path.mkdir(exist_ok=True,mode=0o700)
    s=path.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError("Expected private directory at "+str(path))
    return path

def slot_path():
    return private(Path(os.environ["XDG_RUNTIME_DIR"]))/"prism-isolator-stable.lock"

@contextmanager
def slot():
    """One stable worker in the graphical login, even across the two editions."""
    if MULTI_SESSION:
        yield ()
        return
    fd=os.open(slot_path(),os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1:
            raise ValueError("Invalid stable session lock")
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError("Another stable session is running. Stop it before starting this edition.") from None
        yield (fd,)
    finally:os.close(fd)

def inherited_slot():
    if MULTI_SESSION:return ()
    fd=int(os.environ["PRISM_RESERVED"])
    if not os.path.samestat(os.fstat(fd),slot_path().stat()):
        raise ValueError("Wrong stable session lock")
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    os.set_inheritable(fd,False)
    return (fd,)

def stable_idle():
    if MULTI_SESSION:return
    for d in private(POOL).iterdir():
        if not re.fullmatch("[a-f0-9]{32}",d.name):continue
        private(d)
        lock=d/"logs/viewer.lock"
        if not lock.exists():continue
        if lock.resolve()!=lock or not lock.is_file():raise ValueError("Unexpected session lock")
        with lock.open("rb") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise ValueError("Stop existing additional sessions in the previous build first.") from None

def validate(key):
    if not MULTI_SESSION and key!=DEFAULT:raise ValueError(NOTICE)
    if key!=DEFAULT and not re.fullmatch("[a-f0-9]{32}",key): raise ValueError("Unknown session ID")
    return key

def root(key):
    return STATE if validate(key)==DEFAULT else POOL/key

def logs(key):
    return root(key)/"logs"

def options(key):
    return private(root(key)/"preferences-v1")

def atomic(p,content):
    with tempfile.NamedTemporaryFile("w",dir=p.parent,delete=False) as f:
        f.write(content)
    os.replace(f.name,p)

def normal_mode():
    # Mode defaults to Normal. Automation consent is independent.
    import resolution
    return MULTI_SESSION and resolution.normal(STATE,default=True)

def set_mode(mode):
    if not MULTI_SESSION or mode not in ("normal","dev"):
        raise ValueError("Unsupported application mode")
    with transaction():
        if any(busy(key) for key in listing()):
            raise ValueError("Stop all sessions before changing the application mode.")
        atomic(STATE/"session-mode",mode)

def listing():
    private(POOL)
    default_name=POOL/"default-name"
    result={DEFAULT:default_name.read_text() if default_name.is_file() else "Default"}
    if not MULTI_SESSION:return result
    for d in sorted(POOL.iterdir()):
        if not re.fullmatch("[a-f0-9]{32}",d.name): continue
        private(d)
        if (d/"name").is_file():
            result[d.name]=(d/"name").read_text()
    return dict(sorted(result.items(),key=lambda i:(i[0]!=DEFAULT,i[1].casefold())))

@contextmanager
def transaction():
    with (private(POOL)/"changes.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        yield

def checked_name(name):
    name=name.strip()
    if not 1<=len(name)<=48 or not name.isprintable():
        raise ValueError("Use a name of 1–48 visible characters.")
    return name

def rename(key,name):
    name=checked_name(name)
    with transaction():
        names=listing()
        if key not in names:raise ValueError("Unknown session ID")
        if any(other!=key and value.casefold()==name.casefold() for other,value in names.items()):
            raise ValueError("Choose a different session name.")
        if names[key]!=name:
            atomic(POOL/"default-name" if key==DEFAULT else root(key)/"name",name)

#%special
def create(name,sober=False):
#%generic def create(name):
#%end
    if not MULTI_SESSION:raise ValueError(NOTICE)
    name=checked_name(name)
    with transaction():
        if name.casefold() in {n.casefold() for n in listing().values()}:
            raise ValueError("Choose a different session name.")
        key=uuid.uuid4().hex
        root(key).mkdir(mode=0o700)
        private(logs(key))
        #%special
        from revolution_theme import create_profile
        create_profile(root(key)/"profile")
        #%generic private(root(key)/"profile")
        #%end
        atomic(options(key)/"apps.json","{}")
        atomic(root(key)/"name",name)
        return key

def busy(key):
    p=logs(key)/"viewer.lock"
    if not p.exists(): return False
    if p.is_symlink() or not p.is_file():raise ValueError("Unexpected session lock")
    with p.open("r+b") as f:
        try:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            fcntl.lockf(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return True
    return False

def owned_directory(fd):
    info=os.fstat(fd)
    if info.st_uid!=os.getuid() or info.st_mode & 0o022:
        raise ValueError("Unsafe session directory.")


@contextmanager
def stopped_session(key):
    from host_paths import DIRECTORY_FLAGS,open_directory,system_path

    directory=system_path(root(key))
    with open_directory(directory) as root_fd:
        owned_directory(root_fd)
        reset_mount_guard(directory)
        with transaction():
            if key not in listing():
                raise ValueError("Unknown session")
            try:
                os.mkdir("logs",mode=0o700,dir_fd=root_fd)
            except FileExistsError:
                pass
            logs_fd=os.open("logs",DIRECTORY_FLAGS,dir_fd=root_fd)
            try:
                owned_directory(logs_fd)
                lock=os.open("viewer.lock",os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,
                             0o600,dir_fd=logs_fd)
                try:
                    info=os.fstat(lock)
                    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1:
                        raise ValueError("Unsafe session lock.")
                    try:
                        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        fcntl.lockf(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise ValueError("Stop this session before changing its data.") from None
                    yield directory,root_fd,logs_fd
                finally:
                    os.close(lock)
            finally:
                os.close(logs_fd)


def reset_mount_guard(directory):
    """Reject mount points, including bind mounts on the same filesystem."""
    targets=[directory/name for name in ("profile","native-data","logs")]
    with open("/proc/self/mountinfo","rb") as source:
        for row in source:
            value=row.split()[4]
            name=re.sub(rb"\\([0-7]{3})",lambda m:bytes([int(m[1],8)]),value)
            mount=Path(os.fsdecode(name))
            if mount==directory or any(mount.is_relative_to(target) for target in targets):
                raise ValueError("Reset refused because session data contains a mount point.")


def mount_id(fd):
    with open(f"/proc/self/fdinfo/{fd}") as source:
        return next(line.split()[1] for line in source if line.startswith("mnt_id:"))


def remove_staged_tree(fd,mount):
    from host_paths import DIRECTORY_FLAGS
    if mount_id(fd)!=mount:
        raise ValueError("Reset cleanup refused a mounted directory.")
    with os.scandir(fd) as entries:
        for entry in entries:
            if entry.is_dir(follow_symlinks=False):
                child=os.open(entry.name,DIRECTORY_FLAGS,dir_fd=fd)
                try:
                    remove_staged_tree(child,mount)
                finally:
                    os.close(child)
                os.rmdir(entry.name,dir_fd=fd)
            else:
                os.unlink(entry.name,dir_fd=fd)


def reset_data(key):
    """Swap out this session's private data, retaining its identity and lock inode."""
    from host_paths import DIRECTORY_FLAGS

    with stopped_session(key) as (directory,root_fd,logs_fd):
        reset_mount_guard(directory)
        data_names=[]
        for name in ("profile","native-data"):
            try:
                child=os.open(name,DIRECTORY_FLAGS,dir_fd=root_fd)
            except FileNotFoundError:
                continue
            try:
                owned_directory(child)
                if mount_id(child)!=mount_id(root_fd):
                    raise ValueError("Reset refused to move mounted session data.")
            finally:
                os.close(child)
            data_names.append(name)

        stage=Path(tempfile.mkdtemp(prefix=".session-reset-",dir=directory))
        stage_fd=os.open(stage.name,DIRECTORY_FLAGS,dir_fd=root_fd)
        try:
            mounted=mount_id(root_fd)
            moved=[]
            seeded=False
            try:
                #%special
                from revolution_theme import create_profile
                create_profile(stage/"fresh-profile")
                #%generic (stage/"fresh-profile").mkdir(mode=0o700)
                #%end
                os.mkdir("logs",mode=0o700,dir_fd=stage_fd)
                saved_logs=os.open("logs",DIRECTORY_FLAGS,dir_fd=stage_fd)
                try:
                    for name in data_names:
                        os.rename(name,name,src_dir_fd=root_fd,dst_dir_fd=stage_fd)
                        moved.append((name,root_fd,stage_fd))
                    for name in os.listdir(logs_fd):
                        if name!="viewer.lock":
                            os.rename(name,name,src_dir_fd=logs_fd,dst_dir_fd=saved_logs)
                            moved.append((name,logs_fd,saved_logs))
                    os.rename("fresh-profile","profile",src_dir_fd=stage_fd,dst_dir_fd=root_fd)
                    seeded=True
                except OSError:
                    try:
                        for name,original,backup in reversed(moved):
                            os.rename(name,name,src_dir_fd=backup,dst_dir_fd=original)
                    except OSError as exc:
                        raise ValueError("Reset rollback was incomplete. Private recovery data: "
                                         f"{stage}") from exc
                    moved.clear()
                    raise
                finally:
                    os.close(saved_logs)
            finally:
                if not seeded and not moved:
                    remove_staged_tree(stage_fd,mounted)
                    os.rmdir(stage.name,dir_fd=root_fd)
            # Session contents have been reset. If cleanup fails, keep the private
            # stage for recovery; never follow a symlink or cross a mount.
            try:
                remove_staged_tree(stage_fd,mounted)
                os.rmdir(stage.name,dir_fd=root_fd)
            except (OSError,ValueError,RecursionError) as exc:
                raise ValueError("The session was reset, but old data could not be fully deleted. "
                                 f"Private leftovers: {stage}") from exc
        finally:
            os.close(stage_fd)


def archive(key):
    if key==DEFAULT:
        raise ValueError("Default cannot be removed.")
    with stopped_session(key) as (_,root_fd,_):
        os.rename("name","archived-name",src_dir_fd=root_fd,dst_dir_fd=root_fd)

def archives():
    if not MULTI_SESSION:return {}
    private(POOL)
    return {d.name:(d/"archived-name").read_text() for d in POOL.iterdir()
            if re.fullmatch("[0-9a-f]{32}",d.name) and not d.is_symlink() and (d/"archived-name").is_file()}

def restore(key):
    with transaction():
        if validate(key) not in archives(): raise ValueError("Unknown archived session")
        names={n.casefold() for n in listing().values()}
        name=archives()[key]
        if name.casefold() in names:
            index=1
            while (name[:38]+" ("+str(index)+")").casefold() in names: index+=1
            name=name[:38]+" ("+str(index)+")"
        atomic(root(key)/"name",name)
        (root(key)/"archived-name").unlink()

def endpoint(key):
    runtime=private(Path(os.environ["XDG_RUNTIME_DIR"]))
    digest=hashlib.sha256(os.fsencode(root(key).resolve())).hexdigest()[:24]
    return str(runtime/("ri-"+digest+".sock"))

def thumbnail(key,worker_identity=None):
    # A fresh connection asks only for one raw image. No network or files.
    n=SIZE[0]*SIZE[1]*3
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(3)
        s.connect(endpoint(key))
        #%special
        if worker_identity is not None:verify_viewer(s,key,worker_identity)
        #%end
        data=bytearray()
        while len(data)<n:
            chunk=s.recv(n-len(data))
            if not chunk: return
            data.extend(chunk)
        return bytes(data)

class Preview:
    def __init__(self,key,GLib):
        self.addr=endpoint(key)
        self.listener=socket.socket(socket.AF_UNIX)
        self.listener.setblocking(False)
        p=Path(self.addr)
        if p.is_socket(): p.unlink()
        self.listener.bind(self.addr)
        self.listener.listen(2)
        self.waiting=[]
        GLib.io_add_watch(self.listener.fileno(),GLib.PRIORITY_DEFAULT,GLib.IO_IN,self.request)
    def request(self,*_):
        try:
            sock,_=self.listener.accept()
            sock.setblocking(False)
            if len(self.waiting)<2: self.waiting.append(sock)
            else: sock.close()
        except OSError: pass
        return True
    def deliver(self,pix,GdkPixbuf):
        data=pix.scale_simple(*SIZE,GdkPixbuf.InterpType.BILINEAR).get_pixels()
        while self.waiting:
            with self.waiting.pop() as client:
                try: client.sendall(data)
                except OSError: pass

#%special
def verify_viewer(connection,key,identity):
    import struct
    from ownership import belongs
    from types import SimpleNamespace
    from session_memory import worker
    pid,uid,_=struct.unpack("3i",connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    if (uid!=os.getuid() or worker(logs(key))!=identity or
            not belongs(pid,SimpleNamespace(pid=identity[0],poll=lambda:None))):
        raise ValueError("Private viewer ownership could not be verified.")


def screenshot(key,identity):
    import struct,time
    from resolution import PRESETS
    from session_memory import worker
    directory=logs(key)
    deadline=time.monotonic()+5
    with socket.socket(socket.AF_UNIX) as connection:
        def receive(count):
            data=bytearray()
            while len(data)<count:
                left=deadline-time.monotonic()
                if left<=0:raise TimeoutError()
                connection.settimeout(left)
                chunk=connection.recv(count-len(data))
                if not chunk:raise OSError("Incomplete private capture")
                data.extend(chunk)
            return bytes(data)
        connection.settimeout(2)
        connection.connect(endpoint(key)+".full")
        verify_viewer(connection,key,identity)
        width,height=struct.unpack("!HH",receive(4))
        if (width,height) not in PRESETS.values():raise ValueError("Invalid private capture dimensions.")
        image=receive(width*height*3)
        if worker(directory)!=identity or not busy(key):
            raise ValueError("The private session changed during capture.")
        return (width,height),image


class FullPreview:
    """One fresh frame at a time, using the viewer's existing private frame queue."""
    def __init__(self,key,GLib):
        self.addr=endpoint(key)+".full"
        self.listener=socket.socket(socket.AF_UNIX)
        self.listener.setblocking(False)
        p=Path(self.addr)
        if p.is_socket():p.unlink()
        self.listener.bind(self.addr)
        self.listener.listen(1)
        self.waiting=None
        self.armed=None
        self.sending=False
        GLib.io_add_watch(self.listener.fileno(),GLib.PRIORITY_DEFAULT,GLib.IO_IN,self.request)

    def request(self,*_):
        try:
            client,_=self.listener.accept()
            if self.waiting or self.armed or self.sending:client.close()
            else:
                client.settimeout(2)
                self.waiting=client
        except OSError:pass
        return True

    def begin_frame(self):
        self.armed,self.waiting=self.waiting,None

    def deliver(self,data,width,height):
        import struct,threading
        client,self.armed=self.armed,None
        if client is None:return
        self.sending=True
        def write():
            try:
                with client:
                    client.sendall(struct.pack("!HH",width,height)+data)
            except OSError:pass
            finally:self.sending=False
        threading.Thread(target=write,daemon=True).start()
#%end

def request(key,cmd):
    if cmd not in ("show","hide","stop"): raise ValueError("Bad command")
    if not busy(key): raise ValueError("Session is stopped")
    if cmd in ("show","hide"):
        (logs(key)/("show-request" if cmd=="hide" else "hide-request")).unlink(missing_ok=True)
    (logs(key)/(cmd+"-request")).touch()

def start(key,visible=False,mode="start"):
    with transaction():
        if key not in listing(): raise ValueError("Unknown session")
        if busy(key):
            if visible: request(key,"show")
            return
        stable_idle()
        directory=logs(key)
        lock=(directory/"viewer.lock").open("a+")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for filename in ("memory-worker","memory-status","private-memory-scope","restart-request","demo","stop-request","hide-request","show-request","visible","ready","failed"):
            (directory/filename).unlink(missing_ok=True)
        #%special
        (options(key)/"startup-abort").unlink(missing_ok=True)
        #%end
        if mode=="demo":(directory/"demo").touch()
        from diagnostics import desktop
        with slot() as gate,desktop(directory) as log:
            # The worker gets its own process group and no inherited manager pipes.
            p=sp.Popen([str(ENTRY),"worker",key,mode,"show" if visible else "hidden"],
                stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,start_new_session=True,pass_fds=(lock.fileno(),*gate),env=dict(os.environ,RI_RESERVED=str(lock.fileno()),
                PRISM_RESERVED=str(gate[0]) if gate else ""))
        lock.close()
        return p
