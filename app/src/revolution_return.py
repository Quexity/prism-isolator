"""Inside the verified Revolution Flatpak. No host filesystem or host browser access."""
import http.client, os, re, socket, sys
from pathlib import Path
from urllib.parse import quote

def owned(port):
    # The app PID namespace and this listener must still match at delivery.
    local="0100007F:%04X"%port
    active={"socket:["+fields[9]+"]" for fields in
            (row.split() for row in Path("/proc/net/tcp").read_text().splitlines()[1:])
            if fields[1]==local and fields[3]=="0A"}
    if len(active)!=1: return
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if not (proc/"comm").read_text().strip().startswith("revolution"): continue
            for fd in (proc/"fd").iterdir():
                try: node=os.readlink(fd)
                except OSError: continue
                if node in active: return (proc.name,node)
        except OSError: continue

def run(address):
    if os.environ.get("FLATPAK_ID")!="com.revolutionmacro.RevolutionMacro": return False
    m=re.fullmatch(r"https://dashboard[.]revolutionmacro[.]com/login[?]clientCallback=http%3A%2F%2F127[.]0[.]0[.]1%3A([1-9][0-9]{3,4})%2Fcallback",address)
    if not m or not 1024<=int(m[1])<=65535: return False
    port=int(m[1])
    owner=owned(port)
    if not owner: return False
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as channel:
        channel.settimeout(155)
        channel.connect(os.environ["XDG_RUNTIME_DIR"]+"/revo-open/signin")
        value=channel.recv(513)
        if not re.fullmatch(rb"[A-Za-z0-9._~+/=-]{8,512}",value): return False
        if owned(port)!=owner: return False
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
        try:
            conn.connect()
            if owned(port)!=owner: return False
            conn.request("GET","/callback?sessionId="+quote(value,safe=""))
            ok=conn.getresponse().status==200
            channel.send(b"1" if ok else b"0")
            return ok
        finally: conn.close()

if __name__=="__main__":
    try: result=run(sys.argv[1])
    except Exception: result=False
    sys.exit(0 if result else 1)

