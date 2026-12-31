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
    tasks.commands.put_nowait((("client",url),key))
    return True
