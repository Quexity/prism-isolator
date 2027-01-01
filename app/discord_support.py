"""Discover Discord support without enabling the bot or accessing its keyring."""
import importlib
from importlib.machinery import PathFinder
import importlib.util
import hashlib
import json
import platform
import os
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path, PurePosixPath
import tempfile
import zipfile


def native_discord():
    spec = importlib.util.find_spec("discord")
    if spec is None or not spec.origin:
        raise ImportError("discord.py is unavailable")
    origin = Path(spec.origin).resolve()
    roots = [Path(path).resolve() for path in site.getsitepackages()]
    if Path(sys.executable).resolve().is_relative_to("/nix/store"):
        roots.append(Path("/nix/store"))
    try:
        trusted = any(origin.is_relative_to(root) for root in roots) and all(
            path.stat().st_uid == 0 and not path.stat().st_mode & 0o022
            for path in (origin, origin.parent)
        )
        if not trusted:
            raise ImportError("discord.py is shadowed by a non-system Python module")
        discord = importlib.import_module("discord")
        if getattr(getattr(discord, "version_info", None), "major", None) != 2:
            raise ImportError("discord.py 2.x is required")
        return discord
    except (OSError, RuntimeError, AttributeError, ValueError) as exc:
        raise ImportError("Could not load discord.py 2.x") from exc


MODULES = frozenset(("discord", "aiohttp", "aiohappyeyeballs", "aiosignal", "attr",
                     "attrs", "frozenlist", "multidict", "propcache", "yarl", "idna",
                     "typing_extensions", "async_timeout", "audioop"))
LOCAL = "discord-local"
_active = None


class PrivateFinder:
    """Find only the known dependencies in this manager process."""
    def __init__(self, directory):
        self.directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if path is None and fullname in MODULES:
            return PathFinder.find_spec(fullname, [str(self.directory)])
        return None


def private_discord(directory):
    global _active
    if _active == directory:
        return sys.modules["discord"]
    if not (directory / "discord" / "__init__.py").is_file():
        raise ImportError("Prism's private Discord support is unavailable")
    if MODULES.intersection(sys.modules):
        raise ImportError("Another dependency was already loaded into this manager")
    finder = PrivateFinder(directory)
    sys.meta_path.insert(0, finder)
    try:
        discord = importlib.import_module("discord")
        if discord.version_info.major != 2 or not Path(discord.__file__).is_relative_to(directory):
            raise ImportError("discord.py 2.x is required")
    except Exception as exc:
        sys.meta_path.remove(finder)
        for name, module in list(sys.modules.items()):
            path = getattr(module, "__file__", None)
            if path and Path(path).is_relative_to(directory):
                sys.modules.pop(name, None)
        raise ImportError("Could not load Prism's private Discord support") from exc
    _active = directory
    return discord


def require_discord():
    try:
        return native_discord()
    except ImportError:
        return private_discord(Path(__file__).resolve().parent / LOCAL)


def manager_can_import(app, private=None):
    # Same interpreter and user-site visibility as the managed Bash launcher.
    source = "from discord_support import native_discord; native_discord()"
    args = []
    if private is not None:
        source = ("import sys; from pathlib import Path; from discord_support import private_discord; "
                  "private_discord(Path(sys.argv[1]))")
        args = [str(private)]
    try:
        result = subprocess.run(["/usr/bin/python3", "-B", "-c", source, *args],
                                cwd=app, capture_output=True, timeout=8)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def wheel_manifest(bundle):
    raw = (bundle/"wheels.json").read_bytes()
    return hashlib.sha256(raw).hexdigest(), json.loads(raw)


def unpack_wheels(bundle, destination):
    receipt, pins = wheel_manifest(bundle)
    for filename, pin in pins.items():
        if Path(filename).name != filename or not filename.endswith(".whl"):
            raise ValueError("Unexpected wheel name")
        if pin["project"] == "audioop-lts" and sys.version_info < (3, 13):
            continue
        blob = bundle/filename
        if hashlib.sha256(blob.read_bytes()).hexdigest() != pin["sha256"]:
            raise ValueError("Discord wheel checksum mismatch")
        with zipfile.ZipFile(blob) as wheel:
            for entry in wheel.infolist():
                name = PurePosixPath(entry.filename)
                if name.is_absolute() or ".." in name.parts or not name.parts:
                    raise ValueError("Unsafe Discord wheel path")
                if entry.is_dir():
                    continue
                path = destination.joinpath(*name.parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                with wheel.open(entry) as src, path.open("xb") as output:
                    shutil.copyfileobj(src, output)
    (destination/".prism-wheelset").write_text(receipt)


def supported():
    return (sys.implementation.name == "cpython" and (3, 10) <= sys.version_info[:2] <= (3, 14)
            and platform.machine() == "x86_64" and platform.libc_ver()[0] == "glibc"
            and not getattr(sys, "abiflags", "").endswith("t"))


def consent():
    from installer_ui import interactive, read

    message = ("Enable optional Discord controls by adding the bundled, verified Python packages "
               "to Prism's managed launcher? This uses no administrator access or download, "
               "and does not connect a bot.")
    if interactive():
        print(message)
        return read("Set up private Discord support? [y/N] ") in ("y","yes")
    if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
        return False
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk
        if not Gtk.init_check([])[0]:
            return False
        dialog = Gtk.MessageDialog(text="Set up private Discord support?",
                                   buttons=Gtk.ButtonsType.YES_NO, message_type=Gtk.MessageType.QUESTION)
        dialog.format_secondary_text(message)
        dialog.set_default_response(Gtk.ResponseType.NO)
        try:
            return dialog.run() == Gtk.ResponseType.YES
        finally:
            dialog.destroy()
    except (ImportError, RuntimeError, ValueError):
        return False


def stage_private(app, existing):
    bundle = app.parent/"vendor"/"discord"
    try:
        receipt, _ = wheel_manifest(bundle)
        previous = existing/LOCAL/".prism-wheelset" if existing is not None else None
        reuse = previous is not None and previous.is_file() and previous.read_bytes() == receipt.encode()
        if not reuse and not consent():
            return False
        with tempfile.TemporaryDirectory(dir=app) as tmp:
            draft = Path(tmp)/LOCAL
            draft.mkdir(mode=0o700)
            unpack_wheels(bundle,draft)
            if not manager_can_import(app,draft):
                raise ValueError("Manager Python could not import the wheel set")
            draft.rename(app/LOCAL)
        print("Discord setup: Private Discord support is ready.")
        return True
    except (OSError,ValueError,KeyError,zipfile.BadZipFile):
        print("Discord setup: Private setup failed. The bot remains optional.")
        return False


def apt_has_discord():
    try:
        result = subprocess.run(["/usr/bin/apt-cache","policy","python3-discord"],
                                capture_output=True,text=True,timeout=5,check=True,
                                env=dict(os.environ,LC_ALL="C"))
        return any(re.fullmatch(r"\s*Candidate:\s+(?:\d+:)?2\..+",line)
                   for line in result.stdout.splitlines())
    except (OSError,subprocess.SubprocessError):
        return False


def offer(app, check_only, existing=None):
    import runtime

    manager = runtime.manager()
    discord = manager_can_import(app)
    keyring = bool(shutil.which("secret-tool"))
    if discord and keyring:
        return
    missing = []
    if not discord and manager == "apt-get" and apt_has_discord():
        missing.append("discord-module")
    if not keyring and manager in ("apt-get","dnf","pacman","rpm-ostree"):
        missing.append("discord-keyring-tool")
    if missing:
        print("Optional Discord controls and keyring support use native packages when available.")
        if check_only:
            print("Discord package preview:",*runtime.plan(manager,missing))
        else:
            try:
                runtime.system(missing,optional=True)
            except (OSError,subprocess.SubprocessError):
                print("Optional Discord package transaction failed.")
            discord = manager_can_import(app)
            keyring = bool(shutil.which("secret-tool"))
    if not discord and manager in (*runtime.MANAGERS,"rpm-ostree") and supported():
        if check_only:
            print("Optional Discord support: bundled private packages available.")
        else:
            discord = stage_private(app,existing)
    if not discord:
        print("Discord setup: The manager cannot load system discord.py 2.x. On Debian or Ubuntu review setup in a terminal. On other systems see the Discord guide. A user-site shadow can also block import.")
    if not keyring:
        print("Discord setup: secret-tool is unavailable. Saved-token reconnect needs desktop Secret Service; Dev can use a memory-only connection.")
