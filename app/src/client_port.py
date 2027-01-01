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

def status(dash,reason):
    # State transitions only. Cap changing failure reasons per runtime.
    child=dash.tasks.match_target[1]
    last,previous,count=getattr(dash.tasks,"match_log",(None,None,0))
    if last is not child:previous,count=None,0
    if previous==reason:return
    dash.tasks.match_log=(child,reason,count+1)
    if count<12 or reason in ("class applied","class restored"):
        emit(dash.tasks.match_target[0],"Prism X11 "+reason)

def match_window(dash):
    """Main display thread only. WM_CLASS is never proof of ownership."""
    import ctypes as c
    from client_menu import autoplay
    target=getattr(dash.tasks,"match_target",None)
    if not target or os.getenv("PRIVATE_BACKEND")!="xvfb" or os.getenv("DISPLAY")!=":83":return
    key,child,caller=target
    if child.poll() is not None or dash.tasks.running.get(key) is not child:
        status(dash,'runtime stopped')
        dash.match_saved=None
        dash.tasks.match_target=None
        return
    prefs=Path("/ri-prefs")
    saved=getattr(dash,"match_saved",None)
    enabled=(caller.poll() is None and os.getenv("RI_CLIENT")==key and
             autoplay(prefs,key,getattr(dash.tasks,"match_setting","cordial-play")) and autoplay(prefs,key,"cordial-class"))
    if not enabled and not saved:return status(dash,"recognition disabled or caller exited")
    row=read_rows(ROOT).get(key,{})
    enabled=enabled and approved(row)
    if not enabled and not saved:return status(dash,"client approval unavailable")
    alias=b"sober\0org.vinegarhq.Sober\0"
    from catalog import CORDIAL_COMMIT
    with dash.b.locked():
        ids=dash.prop(dash.root,"_NET_CLIENT_LIST")
        if saved and (saved[0] is not child or saved[1] not in ids):
            dash.match_saved=saved=None
        reason="waiting for game class" if ids else "no mapped windows"
        for wid in ([saved[1]] if saved else ids):
            raw=dash.classes(wid,raw=True)
            if not saved and (not enabled or not raw or len(raw.split(b"\0"))!=3
                    or raw.split(b"\0")[1].lower() not in (b"cordial",b"io.github.luohoa97.cordial")):continue
            reason="window owner or deployment unverified"
            pid=dash.pid(wid)
            if not pid or not verified(pid,child,CORDIAL_REF.split("/")[1],CORDIAL_COMMIT):continue
            reason="waiting for game executable"
            if os.readlink(f"/proc/{pid}/exe")!="/app/bin/cordial-run":continue
            identity=(child,wid,pid,dash.b.client(wid))
            reason="XRes identity unavailable"
            if not identity[-1]:continue
            if saved:
                if identity!=saved[:4] or raw!=alias:
                    dash.match_saved=None
                    return status(dash,"window identity or class changed")
                if enabled:return
                data=saved[4]
            else:
                if not raw.endswith(b"\0"):continue
                data=alias
            dash.x.XChangeProperty(dash.d,wid,dash.atom("WM_CLASS"),31,8,0,c.c_char_p(data),len(data))
            dash.match_saved=(*identity,raw) if enabled else None
            return status(dash,"class applied" if enabled else "class restored")
        status(dash,reason)
