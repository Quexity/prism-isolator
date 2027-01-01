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

RELEASE_REPO="nosyliam/revolution-macro"
RELEASE_API="https://api.github.com/repos/"+RELEASE_REPO+"/releases/latest"
RELEASE_BUNDLE="RevolutionMacro.flatpak"

def release_asset(release):
    """Validate metadata for display only. It never authorizes a deployment."""
    import re
    if not isinstance(release,dict) or release.get("draft") is not False or release.get("prerelease") is not False:
        raise ValueError("Not a stable published release")
    tag=release.get("tag_name","")
    if not isinstance(tag,str) or not re.fullmatch(r"v[0-9][a-zA-Z0-9._-]{0,63}",tag):
        raise ValueError("Invalid release tag")
    repo="https://github.com/"+RELEASE_REPO
    if release.get("html_url")!=repo+"/releases/tag/"+tag:
        raise ValueError("Unexpected release repository")
    candidates=[a for a in release.get("assets",[]) if isinstance(a,dict) and a.get("name")==RELEASE_BUNDLE]
    if len(candidates)!=1:raise ValueError("No unique Flatpak asset")
    asset=candidates[0]
    if asset.get("state")!="uploaded" or asset.get("browser_download_url")!=repo+"/releases/download/"+tag+"/"+RELEASE_BUNDLE:
        raise ValueError("Unexpected Flatpak asset")
    digest=asset.get("digest")
    if not isinstance(digest,str) or not re.fullmatch(r"sha256:[a-f0-9]{64}",digest):
        raise ValueError("Official digest unavailable")
    return tag,digest[7:]

def official_release():
    import json
    import urllib.request as http
    class NoRedirect(http.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    request=http.Request(RELEASE_API,headers={"Accept":"application/vnd.github+json","User-Agent":"Prism-Isolator"})
    with http.build_opener(NoRedirect()).open(request,timeout=5) as response:
        data=response.read(1048577)
    if len(data)>1048576:raise ValueError("Oversized GitHub response")
    return release_asset(json.loads(data))

def release_rank(tag):
    import re
    match=re.fullmatch(r"v([0-9]{1,4})\.([0-9]{1,4})(?:\.([0-9]{1,4}))?([a-z])?(?:-hotfix([0-9]{1,4}))?",tag)
    if not match:return None
    major,minor,patch,letter,hotfix=match.groups()
    return int(major),int(minor),int(patch or 0),letter or "",int(hotfix or 0)

def download_revolution(tag,expected,path):
    import hashlib,re
    import urllib.request as http
    from urllib.parse import urlsplit
    if release_rank(tag) is None or not re.fullmatch("[a-f0-9]{64}",expected):
        raise ValueError("Invalid official release identity")
    class AssetRedirect(http.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            url=urlsplit(newurl)
            if url.scheme!="https" or url.netloc not in (
                    "release-assets.githubusercontent.com","objects.githubusercontent.com"):
                raise ValueError("Unexpected release download redirect")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    url="https://github.com/"+RELEASE_REPO+"/releases/download/"+tag+"/"+RELEASE_BUNDLE
    checksum=hashlib.sha256()
    total=0
    with http.build_opener(AssetRedirect()).open(url,timeout=8) as response, path.open("xb") as out:
        while data:=response.read(1024**2):
            total+=len(data)
            if total>256*1024**2:raise ValueError("Official bundle exceeds size limit")
            checksum.update(data)
            out.write(data)
    if checksum.hexdigest()!=expected:raise ValueError("Official bundle digest mismatch")

def official_updates(registry):
    try:
        with (registry.root/"official-updates").open("rb") as policy:
            return policy.read(8)==b"allow"
    except OSError:return False

def set_official_updates(registry,allow):
    import tempfile
    with registry.locked():
        with tempfile.NamedTemporaryFile("w",dir=registry.root,delete=False) as f:
            f.write("allow" if allow else "off")
        os.replace(f.name,registry.root/"official-updates")

def official_target(rows,tag,digest):
    """Return a stable key to replace, or refuse an ambiguous or older update."""
    from catalog import REV,REV_REF,TRUSTED,approved_revolution,require
    rank=release_rank(tag)
    require(rank is not None,"Unknown official version ordering")
    candidates=[(k,r) for k,r in rows.items() if r.get("ref","").split("/")[1:2]==[REV]]
    if not candidates:return None,None
    require(len(candidates)==1,"Multiple Revolution registrations. Resolve them in App library.")
    key,row=candidates[0]
    require(row.get("ref")==REV_REF and not row.get("removed") and not row.get("official_paused"),
            "Existing Revolution registration is archived, incompatible or paused.")
    if row.get("hash")==digest:return key,row
    previous=release_rank(row.get("official_tag") or TRUSTED.get(row.get("hash"),""))
    require(previous is not None and rank>previous and approved_revolution(row),
            "Existing Revolution version or approval cannot be safely replaced.")
    return key,row

def update_official(registry,tag,digest,ss):
    """Publish one generation by switching its catalogue row atomically."""
    from pathlib import Path
    import fcntl,tempfile,uuid,shutil
    from catalog import REV_REF,read_rows,require,revolution_identity,approved_revolution
    with (registry.root/".official-check.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return "Official Revolution update already checking"
        with ss.transaction(),registry.locked():
            require(official_updates(registry),"Official Revolution updates are off")
            key,old=official_target(read_rows(registry.root,include_removed=True),tag,digest)
            if old and old.get("hash")==digest:
                require(approved_revolution(old),"Approve the existing manual registration first.")
                if old.get("official_tag")==tag:return "Official Revolution "+tag+" is ready"
            if any(ss.busy(k) for k in ss.listing()):
                return "Official Revolution update deferred. Stop sessions, then reopen the manager."
        with tempfile.TemporaryDirectory(dir=registry.root,prefix=".official-download-") as work:
            path=Path(work)/RELEASE_BUNDLE
            sp.run([sys.executable,"-IB",__file__,"--download-release",tag,digest,str(path)],
                   stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True,timeout=150)
            def confirmed(info):
                return (info.get("ref")==REV_REF and info.get("arch")=="x86_64"
                        and info.get("hash")==digest)
            with registry.stage(path,"flatpak",confirmed,replace=True) as staged:
                require(staged is not None,"Official bundle identity did not match")
                item,info=staged
                with ss.transaction(),registry.locked():
                    require(official_updates(registry),"Official updates were turned off during verification")
                    if any(ss.busy(k) for k in ss.listing()):
                        return "Official Revolution update deferred. Stop sessions, then reopen the manager."
                    rows=read_rows(registry.root,include_removed=True)
                    current_key,current=official_target(rows,tag,digest)
                    require(current_key==key and (current or {}).get("hash")== (old or {}).get("hash"),
                            "Revolution registration changed during verification")
                    if current:
                        require(approved_revolution(current),"Revolution integration approval changed during verification.")
                    generation=uuid.uuid4().hex
                    location=registry.root/(".official-"+generation)
                    # The old row and deployment remain valid until apps.json is replaced.
                    item.rename(location)
                    info.update(official_generation=generation,official_tag=tag,
                                version=tag+" · "+info["commit"][:12],
                                scope="Official Revolution · existing private network, GPU and integration access",
                                revolution_approval=revolution_identity(info))
                    if current:
                        info.update({name:current[name] for name in ("name","auto","args") if name in current})
                    rows[key or uuid.uuid4().hex]=info
                    try:registry.save(rows)
                    except Exception:
                        shutil.rmtree(location,ignore_errors=True)
                        raise
        return "Official Revolution "+tag+" verified and ready"

def official_release_status(registry,ss=None):
    """Called in a daemon thread. The subprocess timeout bounds the whole request."""
    import json
    try:
        result=sp.run([sys.executable,"-IB",__file__,"--official-release"],stdin=sp.DEVNULL,
                      capture_output=True,timeout=8,check=True)
        tag,digest=json.loads(result.stdout)
    except (OSError,ValueError,sp.SubprocessError):
        return "Official Revolution release check unavailable"
    if ss is not None and official_updates(registry):
        try:return update_official(registry,tag,digest,ss)
        except (OSError,ValueError,RuntimeError,sp.SubprocessError):
            return "Official Revolution setup paused or failed. Existing registration kept."
    from catalog import REV_REF
    if any(row.get("ref")==REV_REF and row.get("hash")==digest for row in registry.rows().values()):
        return "Official Revolution "+tag+" is registered"
    return "Official Revolution "+tag+" · automatic updates off"

if __name__=="__main__":
    import sys
    if len(sys.argv)==5 and sys.argv[1]=="--download-release":
        from pathlib import Path
        try:download_revolution(sys.argv[2],sys.argv[3],Path(sys.argv[4]))
        except (OSError,ValueError):sys.exit(1)
        sys.exit()
    if sys.argv[1:]==["--official-release"]:
        import json
        try:print(json.dumps(official_release()))
        except (OSError,ValueError,TypeError):sys.exit(1)
        sys.exit()
    try:print(sober_scope())
    except RuntimeError:print("disabled")
