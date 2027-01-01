#!/usr/bin/python3 -I
"""Private, verified Revolution runtime only. No general command execution endpoint."""
import os,re,socket,sys
from pathlib import Path

START="roblox://experiences/start?placeId="
PLACE=r"([1-9][0-9]{0,19})"
CODE=r"([A-Za-z0-9_-]{1,128})"
MAX_PLACE=(1<<64)-1

def destination(msg):
    """Validate one typed packet. Never drop the private selector on a parse error."""
    if msg in ("open","close"):return ""
    m=re.fullmatch("place "+PLACE,msg)
    if m and int(m[1])<=MAX_PLACE:return START+m[1]
    m=re.fullmatch("private "+PLACE+" "+CODE,msg)
    if m and int(m[1])<=MAX_PLACE:return START+m[1]+"&linkCode="+m[2]
    raise ValueError("Unsupported client request")

def launch(args):
    # Deliberately reject browser tickets, unknown parameters and opaque links.
    if not args:return "open"
    if len(args)!=1:return
    if len(args[0])>200 or not args[0].isascii():return
    m=re.fullmatch(r"(?i)roblox(?:-player)?://(?:(?:experiences/start)?[?])?placeid="+PLACE,args[0])
    if m and int(m[1])<=MAX_PLACE:return "place "+m[1]
    # Revolution's short form or Cordial's documented canonical form only.
    m=re.fullmatch(r"roblox://(?:experiences/start[?])?placeId="+PLACE+"&linkCode="+CODE,args[0])
    if m and int(m[1])<=MAX_PLACE:return "private "+m[1]+" "+m[2]

def request(name,args):
    if name in ("xdg-open","dispatch"):return launch(args) if len(args)==1 else None
    if not args or args[0]!="--host":return
    i=1
    while i<len(args) and (args[i]=="--clear-env" or args[i] in ("--watch-bus","--") or
        re.fullmatch(r"--(?:directory=.{1,512}|env=(?:PATH|HOME|USER|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS|DISPLAY|XAUTHORITY)=.{1,4096})",args[i])):
        i+=1
    if i>=len(args):return
    cmd,rest=args[i],args[i+1:]
    if cmd in ("xdg-open","/usr/bin/xdg-open","/usr/local/bin/xdg-open"):
        return request("xdg-open",rest)
    if cmd not in ("flatpak","/usr/bin/flatpak"):return
    app="org.vinegarhq.Sober"
    if rest==["kill",app]:return "close"
    if not rest or rest[0]!="run":return
    rest=rest[1:]
    while rest and rest[0] in ("--user","--system","--branch=stable","--arch=x86_64","--command=sober","--file-forwarding"):
        rest=rest[1:]
    if not rest or rest[0] not in (app,app+"//stable","app/"+app+"/x86_64/stable"):return
    return launch(rest[2:] if rest[1:2]==["--"] else rest[1:])

def main():
    name=Path(sys.argv[0]).name
    args=sys.argv[1:]
    if name=="flatpak-spawn" and "--host" not in args:
        os.execv("/usr/bin/flatpak-spawn",["flatpak-spawn",*args])
    msg=request(name,args)
    if not msg:
        # Ignore unrelated Flatpak probes. Report only a fixed reason for
        # unsupported game links, never the supplied arguments.
        if not any(arg.startswith(("roblox:","roblox-player:")) for arg in args):return 1
        msg="invalid"
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
        s.settimeout(17)
        s.connect(str(Path(os.environ["XDG_RUNTIME_DIR"])/"revo-open"/"client.sock"))
        challenge=s.recv(17)
        if len(challenge)!=16:return 1
        s.sendall(challenge+msg.encode("ascii"))
        return 0 if s.recv(2)==b"ok" else 1

if __name__=="__main__":
    try:sys.exit(main())
    except Exception:sys.exit(1)
