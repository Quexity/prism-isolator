"""Resolve the next session's timezone without changing the host clock."""
import os
from pathlib import Path
import re
import stat
import sys

CONFIG="session-timezone"
LOCALTIME=Path("/etc/localtime")
TIMEZONE=Path("/etc/timezone")
ROOTS=tuple(map(Path,("/usr/share/zoneinfo","/usr/lib/zoneinfo","/etc/zoneinfo",
                      "/run/current-system/sw/share/zoneinfo")))
NIX_ZONES=r"/nix/store/[a-z0-9]{32}-[^/]+/share/zoneinfo"


def roots():
    native=os.environ.get("PRISM_ZONEINFO","")
    extra=(Path(native),) if re.fullmatch(NIX_ZONES,native) else ()
    return (*ROOTS,*extra)


def zone_file(name):
    if not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*",name) or len(name)>100:
        return None
    if name.split("/",1)[0] in ("posix","right"):
        return None
    for root in roots():
        try:
            base=root.resolve(strict=True)
            file=(base/name).resolve(strict=True)
            if not file.is_relative_to(base) or not file.is_file():
                continue
            with file.open("rb") as source:
                if source.read(4)==b"TZif":
                    return file
        except (OSError,RuntimeError):
            continue
    return None


def valid(name):
    return name=="UTC" or zone_file(name) is not None


def small_text(path,limit):
    try:
        with path.open(encoding="ascii") as source:
            return source.read(limit+1).strip()
    except (OSError,UnicodeError):
        return ""


def choices():
    names={"UTC"}
    for root in roots():
        for line in small_text(root/"zone.tab",65536).splitlines():
            if not line.startswith("#"):
                fields=line.split()
                if len(fields)>=3 and valid(fields[2]):
                    names.add(fields[2])
        names.update(file.relative_to(root).as_posix() for file in (root/"Etc").glob("GMT*")
                     if valid(file.relative_to(root).as_posix()))
    return sorted(names)


def host_zone():
    try:
        resolved=LOCALTIME.resolve(strict=True)
        for root in roots():
            if resolved.is_relative_to(root.resolve()):
                name=resolved.relative_to(root.resolve()).as_posix()
                if valid(name):
                    return name
        if "/share/zoneinfo/" in str(resolved):
            prefix,name=str(resolved).rsplit("/share/zoneinfo/",1)
            if re.fullmatch(NIX_ZONES,prefix+"/share/zoneinfo") and valid(name):
                return name
        # Some systems copy localtime. Prefer their declared name only when
        # it agrees with the installed file; otherwise match a canonical zone.
        with resolved.open("rb") as source:
            local=source.read(65537)
        if not local.startswith(b"TZif") or len(local)>65536:
            return None
        declared=small_text(TIMEZONE,100)
        for name in dict.fromkeys((declared,*choices())):
            file=zone_file(name)
            if file:
                with file.open("rb") as source:
                    if source.read(65537)==local:
                        return name
    except (OSError,RuntimeError):
        pass
    return None


def preference(state):
    try:
        fd=os.open(state/CONFIG,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,encoding="ascii") as source:
            info=os.fstat(source.fileno())
            if stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_size<=100:
                return source.read(101).strip() or "Auto"
    except (OSError,UnicodeError):
        pass
    return "Auto"


def effective(preferred):
    if preferred=="Auto":
        detected=host_zone()
        return detected or "UTC", detected is not None
    if valid(preferred):
        return preferred,True
    return "UTC",False


if __name__=="__main__":
    print(effective(preference(Path(sys.argv[1])))[0])
