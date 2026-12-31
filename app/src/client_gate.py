#!/usr/bin/python3 -I
"""Private, verified Revolution runtime only. No general command execution endpoint."""
import os,re,socket,sys
from pathlib import Path

def launch(args):
    # Deliberately reject browser tickets, unknown parameters and opaque links.
    if not args:return "open"
    if len(args)!=1:return
    m=re.fullmatch(r"(?i)roblox(?:-player)?://(?:(?:experiences/start)?[?])?placeid=([1-9][0-9]{0,18})",args[0])
    if m:return "place "+m[1]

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
    if not msg:return 1
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
        s.settimeout(17)
        s.connect(str(Path(os.environ["XDG_RUNTIME_DIR"])/"revo-open"/"client.sock"))
        s.sendall(msg.encode("ascii"))
        return 0 if s.recv(2)==b"ok" else 1

if __name__=="__main__":
    try:sys.exit(main())
    except Exception:sys.exit(1)
