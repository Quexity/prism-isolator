"""Generate an ephemeral NSS files entry for a private login, never a host account."""
from pathlib import Path
import hashlib, os, re, sys

def username(key):
    if not re.fullmatch("[a-f0-9]{32}",key):
        raise ValueError("Invalid additional session")
    return "ri-"+hashlib.sha256(("private-user-v1/"+key).encode()).hexdigest()[:10]

def prepare(key,dest):
    alias=username(key)
    uid,gid=os.getuid(),os.getgid()
    home=os.environ["HOME"]
    if not uid or not home.startswith("/") or any(c in home for c in ":\r\n"):
        raise ValueError("Invalid private home or user")
    # Keep system account lookups intact. Only replace this numeric user.
    lines=[]
    for line in Path("/etc/passwd").read_bytes().split(b"\n"):
        if not line: continue
        fields=line.split(b":")
        if len(fields)>=3 and fields[2]==str(uid).encode(): continue
        if fields[0]==alias.encode(): raise ValueError("Private user name conflict")
        lines.append(line)
    entry=os.fsencode(f"{alias}:x:{uid}:{gid}:{alias}:{home}:/bin/sh")
    with Path(dest).open("xb") as f:
        f.write(b"\n".join([entry,*lines,b""]))
    return alias

if __name__=="__main__":
    print(prepare(*sys.argv[1:]))
