"""Session-local receiver for the selected alternative. Only typed operations from approved private peers."""
import configparser,os,re,socket,struct,threading,time
from pathlib import Path
from catalog import REV,approved_revolution,approved,read_rows,CORDIAL_REF
from ownership import belongs
from tasks import ROOT
from client_gate import destination
from diagnostics import emit

def current_caller(tasks,rows,process):
    return process.poll() is None and any(tasks.running.get(k) is process
        and approved_revolution(r) and getattr(process,"prism_identity",None)==(r["hash"],r["commit"])
        for k,r in rows.items())

def packet(conn):
    # One challenge and one bounded record per authenticated connection. A
    # previously captured record is not valid on a retry or a different socket.
    challenge=os.urandom(16)
    conn.sendall(challenge)
    data,_,flags,_=conn.recvmsg(192)
    if flags & (socket.MSG_TRUNC|socket.MSG_CTRUNC) or data[:16]!=challenge:
        raise ValueError("Invalid client packet")
    return data[16:].decode("ascii")


def owner(pid):
    cfg=configparser.ConfigParser(interpolation=None,strict=False)
    with open(f"/proc/{pid}/root/.flatpak-info","rb") as f:
        cfg.read_string(f.read(65536).decode("utf-8"))
    return cfg["Application"]["name"],cfg["Instance"]["app-commit"]

def verified(pid,process,app,commit):
    return process is not None and belongs(pid,process) and owner(pid)==(app,commit) and process.poll() is None

def serve(dash):
    key=os.environ.get("RI_CLIENT","")
    if not re.fullmatch("[a-f0-9]{32}",key):return
    addr=Path(os.environ["XDG_RUNTIME_DIR"])/"revo-open"/"client.sock"
    listener=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
    listener.bind(str(addr))
    listener.listen(3)
    def run():
        while True:
            conn,_=listener.accept()
            with conn:
                try:
                    conn.settimeout(2)
                    ok=handle(dash,key,conn)
                    conn.sendall(b"ok" if ok else b"no")
                except Exception:
                    emit(key,"Prism route declined - peer or connection unavailable")
    threading.Thread(target=run,daemon=True).start()

def handle(dash,key,conn):
    def decline(reason):
        emit(key,"Prism route declined - "+reason)
        return False
    pid,uid,_=struct.unpack("3i",conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    if uid!=os.getuid() or pid<=1:return decline("peer identity")
    rows=read_rows(ROOT)
    callers=[dash.tasks.running.get(k) for k,r in rows.items()
             if approved_revolution(r) and verified(pid,dash.tasks.running.get(k),REV,r["commit"])]
    if len(callers)!=1 or not current_caller(dash.tasks,rows,callers[0]):
        return decline("caller not approved")
    if os.getenv("RI_CLIENT")!=key or not approved(rows.get(key,{})):
        return decline("client not selected or approved")
    try:
        msg=packet(conn)
        url=destination(msg)
    except ValueError:return decline("unsupported or malformed request")
    kind=msg.split(" ",1)[0]
    if kind=="private":
        from client_menu import autoplay
        if not autoplay(Path("/ri-prefs"),key,"cordial-private"):
            return decline("enable Auto-play private links")
    callers[0].startup_activity=True
    if not route(dash,key,rows[key],kind,url,callers[0]):
        return decline("window ownership, close or approval changed")
    emit(key,"Prism route accepted - "+kind)
    return True

def route(dash,key,row,msg,url,caller):
    tasks=dash.tasks
    old=tasks.running.get(key)
    with dash.b.locked():
        groups,owners=dash.discover(dash.catalogue())
        if key in groups:
            ident=CORDIAL_REF.split("/")[1]
            target=dash.verified(key,groups,owners,ident)
            if not target or not verified(target[1],old,ident,row["commit"]):return False
            if msg=="open":return bool(dash.request_window("focus",key,groups,owners))
            if not dash.request_window("close",key,groups,owners):return False
        elif old and old.poll() is None:return False
    if old:
        for _ in range(80):
            if old.poll() is not None:break
            time.sleep(.1)
        else:return False
    if msg=="close":return True
    if caller.poll() is not None:return False
    rows=read_rows(ROOT)
    if not approved(rows.get(key,{})) or not current_caller(tasks,rows,caller):return False
    tasks.commands.put_nowait((("client",url,caller),key))
    return True

def status(dash,key,child,reason):
    # State transitions only. Cap changing failure reasons per runtime.
    last,previous,count=getattr(dash.tasks,"match_log",(None,None,0))
    if last is not child:previous,count=None,0
    if previous==reason:return
    dash.tasks.match_log=(child,reason,count+1)
    if count<12 or reason in ("class applied","class restored"):
        emit(key,"Prism X11 "+reason)

def visible_macro(dash,rows,windows):
    """Require a real approved Revolution window in this private X server."""
    for key,row in rows.items():
        process=dash.tasks.running.get(key)
        if not approved_revolution(row) or process is None or not current_caller(dash.tasks,rows,process):
            continue
        for wid in windows:
            pid=dash.pid(wid)
            try:
                if pid and dash.b.client(wid) and verified(pid,process,REV,row["commit"]):
                    return True
            except (OSError,ValueError,KeyError,RuntimeError):continue
    return False

def game_identity(dash,wid,child,commit):
    pid=dash.pid(wid)
    if not pid or not verified(pid,child,CORDIAL_REF.split("/")[1],commit):return None
    if os.readlink(f"/proc/{pid}/exe")!="/app/bin/cordial-run":return None
    client=dash.b.client(wid)
    if client:return child,wid,pid,client

def match_window(dash):
    """Main display thread only. WM_CLASS is never proof of ownership."""
    import ctypes as c
    from client_menu import autoplay
    from catalog import CORDIAL_COMMIT
    if os.getenv("PRIVATE_BACKEND") not in ("xvfb","kwin","weston","local-weston") or os.getenv("DISPLAY")!=":83":return
    key=os.getenv("RI_CLIENT","")
    child=dash.tasks.running.get(key)
    saved=getattr(dash,"match_saved",None)
    if child is None or child.poll() is not None:
        if saved:dash.match_saved=None
        return
    rows=read_rows(ROOT)
    consent=autoplay(Path("/ri-prefs"),key,"cordial-class") and approved(rows.get(key,{}))
    if not consent and not saved:return
    alias=b"sober\0org.vinegarhq.Sober\0"
    def change(wid,data):
        dash.x.XChangeProperty(dash.d,wid,dash.atom("WM_CLASS"),31,8,0,c.c_char_p(data),len(data))
    with dash.b.locked():
        windows=dash.prop(dash.root,"_NET_CLIENT_LIST")
        eligible=[]
        for wid in windows:
            raw=dash.classes(wid,raw=True) or b""
            if raw!=alias and not (raw.endswith(b"\0") and len(raw.split(b"\0"))==3 and
                    raw.split(b"\0")[1].lower() in (b"cordial",b"io.github.luohoa97.cordial")):
                continue
            try:identity=game_identity(dash,wid,child,CORDIAL_COMMIT)
            except (OSError,ValueError,KeyError,RuntimeError):continue
            if identity and (raw!=alias or saved and identity==saved[:4]):
                eligible.append((identity,raw))
        enabled=consent and len(eligible)==1 and visible_macro(dash,rows,windows)
        if saved:
            retained=next((identity for identity,raw in eligible if identity==saved[:4] and raw==alias),None)
            if retained and enabled:return
            if retained:
                change(saved[1],saved[4])
                status(dash,key,child,"class restored")
            dash.match_saved=None
        if enabled:
            identity,raw=eligible[0]
            if raw!=alias:
                change(identity[1],alias)
                dash.match_saved=(*identity,raw)
                status(dash,key,child,"class applied")
        elif consent:
            status(dash,key,child,"waiting for one verified game and approved Revolution window")
