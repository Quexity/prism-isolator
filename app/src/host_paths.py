"""Open host directories without following arbitrary symlinks."""
from contextlib import contextmanager
from pathlib import Path
import os
import stat

ROOT = Path("/")
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _trusted_directory(path):
    info = path.lstat()
    return stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022


def system_path(path):
    """Use the canonical spelling only for the trusted Fedora Atomic home alias."""
    parts = Path(path).absolute().parts[1:]
    if ".." in parts:
        raise ValueError("Invalid directory")
    if parts[:1] == ("home",):
        home = ROOT / "home"
        try:
            info = home.lstat()
        except FileNotFoundError:
            pass
        else:
            if (stat.S_ISLNK(info.st_mode) and info.st_uid == 0
                    and os.readlink(home) in ("var/home", "/var/home")
                    and all(_trusted_directory(ROOT / name) for name in ("", "var", "var/home"))):
                parts = ("var", *parts)
    return Path("/", *parts)


@contextmanager
def open_directory(path):
    """Open a canonical absolute path one component at a time."""
    fd = os.open(ROOT, DIRECTORY_FLAGS)
    try:
        for part in path.parts[1:]:
            child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)
