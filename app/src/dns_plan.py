"""Use only system-configured DNS. No host bus, resolver socket, or public fallback."""
import ipaddress,os,sys
from pathlib import Path

def servers(s):
    result=[]
    for line in s.splitlines():
        row=line.split()
        if len(row)<2 or row[0]!="nameserver" or "%" in row[1]: continue
        try: ip=ipaddress.ip_address(row[1])
        except ValueError: continue
        if ip.is_unspecified or ip.is_multicast or (ip.version==6 and ip.is_link_local): continue
        if ip not in result: result.append(ip)
    return result

def read_servers():
    for path in ("/etc/resolv.conf","/run/systemd/resolve/resolv.conf","/run/NetworkManager/resolv.conf"):
        try: addresses=servers(Path(path).read_text(errors="replace"))
        except OSError: continue
        if addresses: return addresses
    raise SystemExit("No configured DNS resolver found. Check the host network, then restart the private session.")

def plan(addresses):
    result=[];args=[];mapped=set()
    for ip in addresses:
        if ip.is_loopback:
            if ip.version in mapped: continue
            mapped.add(ip.version)
            private="169.254.77.53" if ip.version==4 else "fd00:abcd:77::53"
            args.extend(["--dns-forward",private,"--dns-host",str(ip)])
        else: private=str(ip)
        result.append(private)
        args.extend(["--dns",private])
        if len(result)==3: break
    return result,args
if __name__=="__main__":
    target=Path("/etc/resolv.conf").resolve()
    if target!=Path("/etc/resolv.conf") and not any(target.is_relative_to(p) for p in
        ("/run/systemd/resolve","/run/resolvconf","/run/NetworkManager","/etc/resolvconf")):
        raise SystemExit("Unsupported resolver location. Cannot safely mount private DNS.")
    values,args=plan(read_servers())
    Path(sys.argv[1]).write_text("".join("nameserver "+v+"\n" for v in values)+"options timeout:3 attempts:2\n")
    print(str(target),*args,sep="\n")

