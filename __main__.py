#!/usr/bin/python3
import argparse, os, platform, sys, subprocess as sp, shutil, tempfile, zipfile
from pathlib import Path
def run(src):
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(src/"app"))
    import runtime as rt
    #%special
    from dependencies import sober_scope,SOBER,output
    #%end
    parser=argparse.ArgumentParser(description="Wayland Isolator 1.4.8 • Linux desktop installer")
    parser.add_argument("--check",action="store_true",help="read-only prerequisite report")
    parser.add_argument("--backend",choices=["auto","weston","kwin","local-weston"],default="auto")
    parser.add_argument("--local-weston",action="store_true",help="extract Weston from configured APT sources for this user")
    parser.add_argument("--install-system",action="store_true",help="preview missing native packages and require typed confirmation")
    #%special
    parser.add_argument("--with-apps",action="store_true",help="offer the Flathub Sober dependency with confirmation")
    #%end
    parser.add_argument("--remove",action="store_true",help="remove the user launcher, keeping data")
    parser.add_argument("--upgrade",action="store_true",help="upgrade an unchanged managed install with rollback")
    parser.add_argument("--readme",action="store_true")
    parser.add_argument("--local-schemas",action="store_true",help="build private Marco schemas only, using APT for any missing XML")
    x11=parser.add_mutually_exclusive_group()
    x11.add_argument("--no-x11",action="store_true",help="skip automatic per-user Xvfb setup on this install or upgrade")
    x11.add_argument("--local-x11",action="store_true",help="extract Xvfb only from APT for the optional standalone X11 session")
    args=parser.parse_args()
    if args.readme: print((src/"README.md").read_text()); return
    if os.getuid()==0: raise SystemExit("Do not use sudo to launch this installer.")
    if platform.machine()!="x86_64" or sys.platform!="linux" or sys.version_info<(3,10):
        raise SystemExit("Requires Linux x86_64 and Python 3.10 or newer.")
    if (args.local_schemas or args.local_x11) and not args.check:
        from optional import provision,setup_x11
        if args.local_schemas: provision("schemas")
        if args.local_x11: setup_x11(explicit=True)
        return
    if args.check:
        from optional import report
        report()
    if args.remove and not args.check:
        sp.run([sys.executable,"-B",str(src/"install.py"),"remove"],check=True)
        return
    mode="local-weston" if args.local_weston else args.backend
    if args.local_weston and not args.check and not rt.LOCAL.exists(): rt.provision_local()
    selected,missing=rt.check(mode)
    if missing and args.install_system and not args.check:
        if selected=="local-weston" and "weston" in missing: raise SystemExit("Use --local-weston for a local runtime.")
        rt.system(missing)
        selected,missing=rt.check(mode)
    if missing:
        raise SystemExit("Review the preview. Use --install-system for assisted setup or --local-weston for APT extraction.")
    #%special
    if not Path("/usr/share/dbus-1/services/org.freedesktop.Flatpak.service").is_file():
        raise SystemExit("The native Flatpak session helper service is missing.")
    #%end
    if not os.access("/dev/net/tun",os.R_OK|os.W_OK) or not list(Path("/dev/dri").glob("renderD*")):
        raise SystemExit("A usable GPU render node and /dev/net/tun are required. No permissions were changed.")
    #%special
    try: print("Sober verified on Flathub",sober_scope())
    except RuntimeError as e:
        if args.check or not args.with_apps: raise SystemExit(str(e)+" or use --with-apps")
        remotes=output("flatpak","remotes","--user","--columns=name,url").splitlines()
        if not any(r.split() in (["flathub","https://dl.flathub.org/repo/"],["flathub","https://flathub.org/repo/"]) for r in remotes):
            if any(r.split() and r.split()[0]=="flathub" for r in remotes):
                raise SystemExit("A different remote already uses the flathub name. It was left unchanged.")
            c=["flatpak","remote-add","--user","flathub","https://flathub.org/repo/flathub.flatpakrepo"]
            rt.approve(c); sp.run(c,check=True)
        c=["flatpak","install","--user","flathub",SOBER]
        rt.approve(c); sp.run(c,check=True)
        print("Sober verified",sober_scope())
    #%end
    if args.local_weston and not args.check and not args.upgrade and (Path.home()/".local/share/revolution-isolated/installed.json").is_file():
        print("Local Weston is available for the next launch. Run --upgrade separately to upgrade the application.")
        return
    if args.check: print("Prerequisites found. Use the gears demo to check graphics."); return
    cmd=[sys.executable,"-B",str(src/"install.py")]
    env=dict(os.environ,RI_BACKEND=selected)
    if args.upgrade:
        import upgrade
        upgrade.replace(src,cmd,env)
    else: sp.run(cmd,check=True,env=env)
    if args.no_x11:
        print("Automatic X11 setup skipped. Existing runtimes kept.")
    else:
        from optional import setup_x11
        setup_x11()
if __name__=="__main__":
    os.umask(0o077)
    try:
        if zipfile.is_zipfile(sys.argv[0]):
            with tempfile.TemporaryDirectory(prefix="revolution-setup-") as d:
                with zipfile.ZipFile(sys.argv[0]) as z: z.extractall(d)
                run(Path(d))
        else: run(Path(__file__).resolve().parent)
    except (OSError,RuntimeError,sp.CalledProcessError) as e: sys.exit(str(e))
