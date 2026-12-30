"""Shared, read-only Xvfb discovery for the installer, manager and sandbox."""
import hashlib, os, shutil, stat, sys
from pathlib import Path

LOCAL=Path.home()/".local/share/revolution-isolated-x11"
NATIVE=(Path("/usr/bin/Xvfb"),Path("/bin/Xvfb"))

def inspect_binary(path):
    # Never run a candidate just to discover it. The pre-1.4.4 extractor
    # installed a bare executable, so a receipt is optional for legacy copies.
    st=path.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o6022 or not os.access(path,os.X_OK):
        raise ValueError("Expected an executable Xvfb without elevated or shared write permissions")
    if not 4096<=st.st_size<=64*1024*1024:
        raise ValueError("Unexpected Xvfb binary size")
    raw=path.read_bytes()
    if (not raw.startswith(b"\x7fELF\x02\x01") or raw[18:20]!=b"\x3e\x00" or
        not all(flag in raw for flag in (b"-pixdepths",b"-fbdir",b"-screen"))):
        raise ValueError("Expected an x86-64 Linux Xvfb executable")
    return hashlib.sha256(raw).hexdigest()

def local_binary(root):
    p=root/"usr/bin/Xvfb"
    for part in (root,root/"usr",root/"usr/bin",p):
        st=part.lstat()
        if stat.S_ISLNK(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o022:
            raise ValueError("Unsafe user-local Xvfb path or permissions")
    digest=inspect_binary(p)
    receipt=root/"Xvfb.sha256"
    if os.path.lexists(receipt):
        if receipt.is_symlink() or not receipt.is_file() or receipt.stat().st_size>66 or receipt.read_text().strip()!=digest:
            raise ValueError("User-local Xvfb failed its integrity check")
    return p

def find():
    issues=[]
    for path in NATIVE:
        if not os.path.lexists(path): continue
        try:
            inspect_binary(path)
            return path,""
        except (OSError,ValueError) as exc: issues.append(str(exc))
    if os.path.lexists(LOCAL):
        try: return local_binary(LOCAL),""
        except (OSError,ValueError) as exc:
            issues.append(f"Existing runtime at {LOCAL} left untouched ({exc}). Check its files and permissions.")
    return None," ".join(issues)

def debian():
    return Path("/etc/debian_version").is_file()

def guidance():
    if Path("/run/ostree-booted").exists():
        return "Optional Fedora Atomic package xorg-x11-server-Xvfb. Review rpm-ostree status before layering manually, then boot the new deployment."
    if Path("/usr/share/prism-fhs").exists():return "Check the xorg-server package in your prism-env module."
    if debian():
        return "On Debian or Ubuntu retry --local-x11 with working APT sources and dpkg-deb, or install the native xvfb package."
    packages={"dnf":"Fedora/RHEL: xorg-x11-server-Xvfb","pacman":"Arch: xorg-server-xvfb",
              "zypper":"openSUSE: xvfb (provider of /usr/bin/Xvfb)"}
    for manager,package in packages.items():
        if shutil.which(manager,path="/usr/bin:/bin"):
            return "Install the native Xvfb package separately ("+package+")."
    return "Provide /usr/bin/Xvfb using your distribution's package manager. Fedora: xorg-x11-server-Xvfb, Arch: xorg-server-xvfb, openSUSE: xvfb. NixOS is untested."

def require():
    path,issue=find()
    if not path: raise ValueError("Standalone X11 is unavailable. "+issue+" "+guidance())
    return path

if __name__=="__main__":
    try: print(require())
    except ValueError as exc: sys.exit(str(exc))
