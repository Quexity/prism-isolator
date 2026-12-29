"""Private namespace only. Authorize a single live descendant of the trusted app."""
import os,re,socket,struct,time,secrets
from pathlib import Path
from catalog import REV,TRUSTED,read_rows

def belongs(pid,app):
    for _ in range(48):
        if pid<=1: return False
        if pid==app.pid: return app.poll() is None
        status=Path("/proc",str(pid),"status").read_text()
        pid=int(re.search(r"^PPid:\s*([0-9]+)$",status,re.M)[1])
    return False

class Requests:
    def __init__(self,tasks):
        self.tasks=tasks
        self.pending=None
        self.server=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        self.server.bind(os.environ["XDG_RUNTIME_DIR"]+"/revo-open/signin")
        self.server.listen(1)
        self.server.setblocking(False)

    def close(self):
        if self.pending: self.pending[1].close()
        self.pending=None

    def poll(self):
        if self.pending:
            key,s,app,end=self.pending
            if time.monotonic()>=end or app.poll() is not None: self.close()
            return b""
        try: client,_=self.server.accept()
        except OSError: return b""
        try:
            pid,uid,_=struct.unpack("3i",client.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            if uid!=os.getuid(): return b""
            for key,row in read_rows(Path("/catalog")).items():
                if not row.get("ref","").startswith("app/"+REV+"/") or row.get("hash") not in TRUSTED: continue
                app=self.tasks.running.get(key)
                if app and belongs(pid,app):
                    token=secrets.token_hex(16)
                    self.pending=(token,client,app,time.monotonic()+150)
                    return b"\x01"+token.encode()
        except Exception: pass
        finally:
            if not self.pending: client.close()
        return b""

    def deliver(self,key,value):
        if not self.pending or self.pending[0]!=key: return
        _,client,app,end=self.pending
        try:
            if value=="-": return
            if app.poll() is not None or time.monotonic()>=end:
                self.tasks.report("Sign-in request expired")
                return
            if not re.fullmatch("[A-Za-z0-9._~+/=-]{8,512}",value): return
            client.settimeout(4)
            client.send(value.encode("ascii"))
            if client.recv(2)==b"1":
                self.tasks.report("Sign-in response delivered. Check Revolution.")
            else: self.tasks.report("Revolution declined the sign-in response")
        except OSError: self.tasks.report("Sign-in request expired")
        finally: self.close()

