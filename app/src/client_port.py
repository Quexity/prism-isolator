"""Session-local receiver for the selected alternative. No URI, shell or token channel."""
import configparser,os,re,socket,struct,threading,time
from pathlib import Path
from catalog import REV,TRUSTED,approved,read_rows,CORDIAL_REF
from ownership import belongs
from tasks import ROOT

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
                    pid,uid,_=struct.unpack("3i",conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                    if uid!=os.getuid() or pid<=1:continue
                    msg=conn.recv(64)
                    if not re.fullmatch(rb"open|close|place [1-9][0-9]{0,18}",msg):continue
                    rows=read_rows(ROOT)
                    callers=[dash.tasks.running.get(k) for k,r in rows.items()
                        if r.get("ref")=="app/"+REV+"/x86_64/master" and r.get("hash") in TRUSTED
                        and verified(pid,dash.tasks.running.get(k),REV,r["commit"])]
                    if len(callers)!=1 or not approved(rows.get(key,{})):continue
                    ok=route(dash,key,rows[key],msg.decode("ascii"),callers[0])
                    conn.sendall(b"ok" if ok else b"no")
                except Exception:
                    dash.tasks.report("Private client request declined")
    threading.Thread(target=run,daemon=True).start()

def route(dash,key,row,msg,caller):
    tasks=dash.tasks
    url="roblox://experiences/start?placeId="+msg[6:] if msg.startswith("place ") else ""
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
    if not approved(rows.get(key,{})):return False
    tasks.commands.put_nowait((("client",url,caller),key))
    return True

def match_window(dash):
    """Main display thread only. WM_CLASS is never proof of ownership."""
    import ctypes as c
    from client_menu import autoplay
    target=getattr(dash.tasks,"match_target",None)
    if not target or os.getenv("PRIVATE_BACKEND")!="xvfb" or os.getenv("DISPLAY")!=":83":return
    key,child,caller=target
    if child.poll() is not None or dash.tasks.running.get(key) is not child:
        dash.match_saved=None
        dash.tasks.match_target=None
        return
    prefs=Path("/ri-prefs")
    saved=getattr(dash,"match_saved",None)
    enabled=(caller.poll() is None and os.getenv("RI_CLIENT")==key and
             autoplay(prefs,key) and autoplay(prefs,key,"cordial-class"))
    if not enabled and not saved:return
    row=read_rows(ROOT).get(key,{})
    enabled=enabled and approved(row)
    alias=b"sober\0org.vinegarhq.Sober\0"
    from catalog import CORDIAL_COMMIT
    with dash.b.locked():
        ids=dash.prop(dash.root,"_NET_CLIENT_LIST")
        if saved and (saved[0] is not child or saved[1] not in ids):
            dash.match_saved=saved=None
        for wid in ([saved[1]] if saved else ids):
            raw=dash.classes(wid,raw=True)
            if not saved and (not enabled or not raw or len(raw.split(b"\0"))!=3
                    or raw.split(b"\0")[1].lower() not in (b"cordial",b"io.github.luohoa97.cordial")):continue
            pid=dash.pid(wid)
            if not pid or not verified(pid,child,CORDIAL_REF.split("/")[1],CORDIAL_COMMIT):continue
            if os.readlink(f"/proc/{pid}/exe")!="/app/bin/cordial-run":continue
            identity=(child,wid,pid,dash.b.client(wid))
            if not identity[-1]:continue
            if saved:
                if identity!=saved[:4] or raw!=alias:
                    dash.match_saved=None
                    return
                if enabled:return
                data=saved[4]
            else:
                if not raw.endswith(b"\0"):continue
                data=alias
            dash.x.XChangeProperty(dash.d,wid,dash.atom("WM_CLASS"),31,8,0,c.c_char_p(data),len(data))
            dash.match_saved=(*identity,raw) if enabled else None
            return
