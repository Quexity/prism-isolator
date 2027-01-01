"""Explicit, verified updates of an existing managed Prism installation."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
from select import poll,POLLIN
import stat
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

REPO="Quexity/prism-isolator"
API="https://api.github.com/repos/"+REPO
WEB="https://github.com/"+REPO
MAX_ASSET=64*1024**2
MAX_METADATA=4*1024**2
VERSION_RE=r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})(-experimental)?"
ASSET_HOSTS={"release-assets.githubusercontent.com","objects.githubusercontent.com"}


@dataclass(frozen=True)
class Release:
    version: str
    name: str
    url: str
    size: int
    digest: str


class Redirects(HTTPRedirectHandler):
    max_redirections=2

    def __init__(self,assets):
        self.assets=assets

    def redirect_request(self,req,fp,code,msg,headers,newurl):
        parts=urlsplit(newurl)
        if (not self.assets or parts.scheme!="https" or parts.netloc not in ASSET_HOSTS
                or not parts.path.startswith("/") or parts.fragment):
            raise ValueError("The release redirected to an unexpected location.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def open_official(url,assets=False):
    opener=build_opener(ProxyHandler({}),Redirects(assets))
    accept="application/octet-stream" if assets else "application/vnd.github+json"
    return opener.open(Request(url,headers={"Accept":accept,"User-Agent":"Prism-Isolator"}),timeout=8)


def transfer(response,sink,limit,seconds):
    total=0
    deadline=time.monotonic()+seconds
    digest=hashlib.sha256()
    while True:
        if time.monotonic()>deadline:
            raise TimeoutError("GitHub did not respond in time.")
        part=response.read1(min(65536,limit-total+1))
        if not part:
            return total,digest.hexdigest()
        total+=len(part)
        if total>limit:
            raise ValueError("The GitHub response exceeded the expected size.")
        digest.update(part)
        sink.write(part)


def rank(version):
    match=re.fullmatch(VERSION_RE,version)
    if not match:
        raise ValueError("Unsupported Prism version.")
    return tuple(map(int,match.groups()[:3]))


def select(releases,current,channel,edition):
    if not isinstance(releases,list) or channel not in ("stable","experimental"):
        raise ValueError("Invalid release metadata.")
    current_rank=rank(current)
    eligible=[]
    for item in releases:
        if not isinstance(item,dict) or item.get("draft") is not False:
            continue
        tag=item.get("tag_name")
        if not isinstance(tag,str) or not re.fullmatch("v"+VERSION_RE,tag):
            continue
        experimental=tag.endswith("-experimental")
        if experimental!=(channel=="experimental") or item.get("prerelease") is not experimental:
            continue
        version=tag[1:]
        if rank(version)>current_rank:
            eligible.append((rank(version),version,item))
    if not eligible:
        return None
    _,version,item=max(eligible,key=lambda row:row[0])
    suffix=".sh"
    #%special
    if edition:
        suffix="-Revolution.sh"
    #%end
    name=f"Prism-Isolator-{version}"+suffix
    expected=f"{WEB}/releases/download/v{version}/{name}"
    if item.get("html_url")!=f"{WEB}/releases/tag/v{version}" or not isinstance(item.get("assets"),list):
        raise ValueError("Invalid release metadata.")
    matches=[asset for asset in item["assets"] if isinstance(asset,dict) and asset.get("name")==name]
    if len(matches)!=1:
        raise ValueError("The newer release does not have this edition’s installer.")
    asset=matches[0]
    size,digest=asset.get("size"),asset.get("digest")
    if (asset.get("state")!="uploaded" or asset.get("browser_download_url")!=expected
            or type(size) is not int or not 0<size<=MAX_ASSET
            or not isinstance(digest,str) or not re.fullmatch(r"sha256:[0-9a-f]{64}",digest)):
        raise ValueError("GitHub did not provide a verified installer digest and size.")
    body=item.get("body")
    digest=digest.split(":")[1]
    if isinstance(body,str):
        published=re.findall(r"(?im)\b([0-9a-f]{64})[ \t]+\*?`?"+re.escape(name)+r"`?(?=\s|$)",body)
        if any(value.lower()!=digest for value in published):
            raise ValueError("The release checksums disagree.")
    return Release(version,name,expected,size,digest)


def check(current,channel,edition):
    from io import BytesIO
    data=BytesIO()
    endpoint="/releases/latest" if channel=="stable" else "/releases?per_page=30"
    with open_official(API+endpoint) as response:
        transfer(response,data,MAX_METADATA,12)
    payload=json.loads(data.getvalue())
    return select([payload] if channel=="stable" else payload,current,channel,edition)


def download(release):
    directory=Path(tempfile.mkdtemp(prefix="prism-update-")).resolve()
    try:
        target=directory/release.name
        fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,"wb") as out, open_official(release.url,True) as response:
            result=transfer(response,out,release.size,90)
        if result!=(release.size,release.digest):
            raise ValueError("The downloaded installer did not match GitHub’s size and SHA-256.")
        return target
    except BaseException:
        shutil.rmtree(directory)
        raise


def handoff(asset,release):
    parent=os.pidfd_open(os.getpid())
    try:
        subprocess.Popen([sys.executable,"-IB",__file__,str(asset),str(release.size),release.digest,str(parent)],
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         start_new_session=True,pass_fds=(parent,),cwd="/")
    finally:
        os.close(parent)


def apply(asset,size,digest,parent):
    parent_directory=asset.parent
    info=parent_directory.lstat()
    if (parent_directory.parent!=Path(tempfile.gettempdir()).resolve()
            or not re.fullmatch(r"prism-update-[a-z0-9_]{8}",parent_directory.name)
            or not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid()
            or stat.S_IMODE(info.st_mode)!=0o700):
        raise ValueError("Invalid private updater directory.")
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
    import upgrade
    from installer_ui import open_manager
    ok=False
    notice=""
    try:
        exited=poll()
        exited.register(parent,POLLIN)
        if not exited.poll(10000):
            raise ValueError("The manager did not exit. No update was applied.")
        upgrade.inspect()
        artifact=asset.lstat()
        if (not stat.S_ISREG(artifact.st_mode) or artifact.st_uid!=os.getuid()
                or stat.S_IMODE(artifact.st_mode)!=0o600 or not 0<size<=MAX_ASSET
                or artifact.st_size!=size or hashlib.sha256(asset.read_bytes()).hexdigest()!=digest):
            raise ValueError("The downloaded installer changed.")
        result=subprocess.run(["/bin/bash",str(asset),"--upgrade","--program-only"],
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if result.returncode:
            raise ValueError("The verified installer could not complete the upgrade. Check dependencies and that all sessions are stopped, then retry.")
        upgrade.inspect()
        ok=True
        notice=open_manager() or ""
    except (SystemExit,OSError,ValueError) as exc:
        notice=str(exc)
    finally:
        os.close(parent)
        shutil.rmtree(asset.parent)
    if notice:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk
        dialog=Gtk.MessageDialog(text="Prism update" if ok else "Prism update could not finish",
                                 message_type=Gtk.MessageType.INFO if ok else Gtk.MessageType.ERROR,
                                 buttons=Gtk.ButtonsType.OK)
        dialog.format_secondary_text(notice)
        dialog.run()
        dialog.destroy()


if __name__=="__main__":
    apply(Path(sys.argv[1]),int(sys.argv[2]),sys.argv[3],int(sys.argv[4]))
