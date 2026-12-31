#!/usr/bin/python3
import sys, subprocess as sp
SOBER="org.vinegarhq.Sober"
import os
REF="app/"+SOBER+"/x86_64/stable"
URLS=("https://dl.flathub.org/repo/","https://flathub.org/repo/")
SOURCE="https://flathub.org/repo/flathub.flatpakrepo"

def query(*args,optional=False):
    try:
        p=sp.run(["flatpak",*args],stdin=sp.DEVNULL,capture_output=True,text=True,
                 env=dict(os.environ,LC_ALL="C"),timeout=20)
    except (OSError,sp.TimeoutExpired) as e:raise RuntimeError("Cannot inspect Flatpak. Check your installation.") from e
    if p.returncode and not optional:raise RuntimeError("Flatpak inspection failed. No automatic installation attempted.")
    return p.stdout.strip() if not p.returncode else ""

def official(scope,name):
    rows=[s.split() for s in query("remotes",scope,"--columns=name,url,options").splitlines()]
    matches=[r for r in rows if r and r[0]==name]
    if not matches:return False
    if len(matches)!=1 or len(matches[0])<2 or matches[0][1] not in URLS or any(
            x in " ".join(matches[0][2:]) for x in ("no-gpg-verify","disabled")):
        raise RuntimeError("Conflicting or unverified Flatpak remote. Check its URL and signature settings. Left unchanged.")
    return True

class Missing(RuntimeError):pass

def sober_scope():
    found=False
    for scope in ("--system","--user"):
        if SOBER not in query("list",scope,"--app","--columns=application").splitlines():continue
        found=True
        origin=query("info",scope,"--show-origin",REF,optional=True)
        if origin and query("info",scope,"--show-ref",REF,optional=True)==REF and official(scope,origin):
            return scope
    if found:raise RuntimeError("Existing Sober is not verified as stable x86_64 from Flathub. Left unchanged.")
    raise Missing("Missing stable org.vinegarhq.Sober. Install it manually from Flathub.")


BUNDLE="Cordial-v0.37.8-x86_64.flatpak"
REMOTE="https://github.com/luohoa97/cordial/releases/download/v0.37.8/"+BUNDLE
SIZE=10848976
RUNTIME="runtime/org.gnome.Platform/x86_64/50"

def download(path):
    import urllib.request as http
    from urllib.parse import urlsplit
    class Official(http.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            u=urlsplit(newurl)
            if u.scheme!="https" or u.netloc not in ("github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"):
                raise ValueError("Unexpected redirect")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    with http.build_opener(Official()).open(REMOTE,timeout=35) as response, path.open("xb") as dest:
        data=response.read(SIZE+1)
        if len(data)!=SIZE:raise ValueError("Unexpected bundle size")
        dest.write(data)

def prompt(graphical=False):
    from installer_ui import interactive,TITLE
    body=("Download Cordial 0.37.8 x86_64 (10.8 MB) from the official luohoa97/cordial GitHub release and verify its SHA-256 and commit? "
          "Register in your private app library for all sessions and allow outbound network access through the private session and GPU rendering. "
          "Each session keeps its own files. Without a keyring, Cordial may save sign-ins in plain text. No host bus, audio or profile access. This does not start Cordial, install a game or switch your client. Requires GNOME Platform 50.")
    if not graphical and interactive():
        print(body)
        try:v=input("Optional Cordial setup [i = install, s = skip future offers, Enter = later] ").strip().lower()
        except EOFError:return "later"
        return {"i":"install","s":"skip"}.get(v,"later")
    if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):return "later"
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk
    if not Gtk.init_check([])[0]:return "later"
    d=Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.NONE,text="Add Cordial (experimental)?")
    d.set_title(TITLE+" · Optional client")
    d.format_secondary_text(body)
    d.add_button("Later",Gtk.ResponseType.CANCEL)
    d.add_button("Skip future offers",11)
    d.add_button("Download and approve",Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.CANCEL)
    try:return {11:"skip",Gtk.ResponseType.OK:"install"}.get(d.run(),"later")
    finally:d.destroy()

def optional_client(state,force=False,skip=False,*,graphical=False):
    from pathlib import Path
    import tempfile
    from catalog import Registry,CORDIAL_REF,CORDIAL_COMMIT,CORDIAL_DIGEST,digest
    reg=Registry(state/"catalog")
    flag=reg.root/"skip-cordial"
    if skip:
        with reg.locked():
            with tempfile.NamedTemporaryFile(dir=reg.root,delete=False) as f:pass
            os.replace(f.name,flag)
        return "Cordial offers skipped."
    if (flag.exists() and not force):return "Cordial offers skipped."
    if any(v.get("ref")==CORDIAL_REF for v in list(reg.rows().values())+list(reg.archived().values())):
        return "Cordial registration retained. Use App library for access or Restore."
    answer=prompt(graphical=True) if graphical else prompt()
    if answer=="skip":return optional_client(state,skip=True)
    if answer!="install":return "Cordial skipped. Use --offer-cordial on Update or import manually."
    if query("info","--show-ref",RUNTIME,optional=True)!=RUNTIME:
        return "Cordial skipped. Install org.gnome.Platform//50 before retrying."
    with tempfile.TemporaryDirectory(dir=reg.root) as folder:
        path=Path(folder)/BUNDLE
        download(path)
        if digest(path)!=CORDIAL_DIGEST:raise ValueError("Wrong release hash")
        key=reg.add(path,"flatpak",lambda info:info.get("ref")==CORDIAL_REF and
                info.get("commit")==CORDIAL_COMMIT and info.get("hash")==CORDIAL_DIGEST)
        if not key:raise ValueError("Unexpected metadata")
    return "Cordial 0.37.8 verified and added. Select it in the viewer."

if __name__=="__main__":
    try:print(sober_scope())
    except RuntimeError:print("disabled")
