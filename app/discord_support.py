"""Discover Discord support without enabling the bot or accessing its keyring."""
import importlib
import importlib.util
import os
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path


def require_discord():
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


def manager_can_import(app):
    # Match the managed Bash launcher's interpreter and normal user-site visibility.
    try:
        result = subprocess.run(
            ["/usr/bin/python3", "-B", "-c", "from discord_support import require_discord; require_discord()"],
            cwd=app, capture_output=True, timeout=8,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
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


def offer(app, check_only):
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
    if not discord:
        print("Discord setup: The manager cannot load system discord.py 2.x. On Debian or Ubuntu review setup in a terminal. On other systems see the Discord guide. A user-site shadow can also block import.")
    if not keyring:
        print("Discord setup: secret-tool is unavailable. Saved-token reconnect needs desktop Secret Service; Dev can use a memory-only connection.")
