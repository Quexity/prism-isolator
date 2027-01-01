"""Seed the verified profile setting before any client can write it."""
from contextlib import suppress
import os
import tempfile


def create_profile(profile):
    """Only called while creating a new Prism profile."""
    config = profile / ".config"
    prefs = config / "RevolutionMacro"
    created = []
    try:
        for directory in (profile, config, prefs):
            directory.mkdir(mode=0o700)
            created.append(directory)
        with tempfile.NamedTemporaryFile(dir=prefs) as draft:
            draft.write(b"theme: dark\n")
            draft.flush()
            os.link(draft.name, prefs / "settings.yaml")
    except OSError:
        for directory in reversed(created):
            with suppress(OSError):
                directory.rmdir()
        raise


def create_state(state):
    """Seed Default only if this edition has never created its state directory."""
    try:
        state.mkdir(mode=0o700, parents=True)
    except FileExistsError:
        if not state.is_dir():
            raise
        return
    try:
        create_profile(state / "profile")
    except OSError:
        with suppress(OSError):
            state.rmdir()
        raise
