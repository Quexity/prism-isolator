"""One-shot startup policy for an approved private Revolution deployment."""
import os
import re
import time
from pathlib import Path

from catalog import CORDIAL_REF, REV, approved, approved_revolution, read_rows

PREFS=Path("/ri-prefs")
CONFIG="startup-revolution"
ABORT="startup-abort"


SETTLE=1.5
GAME_TIMEOUT=90
READY=tuple(re.compile(r"(?:^|\s)"+marker+r"$") for marker in (
    r"\[hotkey\] X11 XInput2 global hotkeys active(?: \(evdev unavailable\))?",
    r"Runtime ready\.",
    r"\[preload\] frontend boot ready via ready-event",
))
ACTIVITY=re.compile(r"\[hotkey\] hotkey fired id=Start\b|\bOpening Roblox\b")


def observe(child,line):
    """Read only the current approved child's output, never stored logs."""
    if ACTIVITY.search(line):child.startup_activity=True
    if getattr(child,"startup_ready_at",None) is not None:return
    seen=getattr(child,"startup_signals",0)
    for index,signal in enumerate(READY):
        if signal.search(line.rstrip()):seen|=1<<index
    child.startup_signals=seen
    if seen==(1<<len(READY))-1:child.startup_ready_at=time.monotonic()


def read(prefs):
    try:
        with (prefs/CONFIG).open("rb") as f:
            value=f.read(16)
    except OSError:return None
    if value==b"open":return 0
    if re.fullmatch(rb"F(?:[1-9]|1[0-2])",value):return int(value[1:])
    return None


def client_ready(rows):
    key=os.getenv("RI_CLIENT")
    if key=="sober":
        return os.getenv("SOBER_SCOPE") in ("--user","--system")
    if not approved(rows.get(key,{})):return False
    home=Path.home()
    store=home/".var/app"/CORDIAL_REF.split("/")[1]/"data/cordial/builds"
    # The pinned client lists a build only with an engine, and needs the APK
    # as well. The client still performs its own integrity and sign-in checks.
    try:
        if store.resolve()!=store:return False
        from itertools import islice
        return any(not entry.name.startswith(".") and not entry.is_symlink() and
                   all((entry/name).is_file() and not (entry/name).is_symlink()
                       for name in ("libroblox.so","base.apk"))
                   for entry in islice(store.iterdir(),128))
    except OSError:return False


class Startup:
    def __init__(self,tasks):
        self.tasks=tasks
        self.key=None
        self.number=read(PREFS)
        self.opened=False
        self.ready_reported=False
        self.waiting_game=False
        self.child=None
        self.done=self.number is None
        self.deadline=time.monotonic()+420

    def allowed(self):
        return not self.done and not (PREFS/ABORT).exists() and read(PREFS)==self.number

    def wait_for_game(self,notice):
        self.waiting_game=True
        self.deadline=time.monotonic()+GAME_TIMEOUT
        self.tasks.report(notice)

    def tick(self,dash,fn):
        from client_port import current_caller,game_identity,verified
        from tasks import ROOT
        if not self.allowed():
            self.done=True
            return
        if time.monotonic()>self.deadline:
            self.done=True
            self.tasks.report("Startup timed out without a verified Cordial game. Check Revolution and Cordial."
                              if self.waiting_game else
                              "Startup key skipped: private readiness or target could not be confirmed.")
            return
        rows=read_rows(ROOT)
        keys=[key for key,row in rows.items() if approved_revolution(row)]
        if len(keys)!=1:
            self.done=True
            self.tasks.report("Startup configuration needs exactly one approved Revolution app.")
            return
        key=keys[0]
        if not self.opened:
            self.key=key
            self.opened=True
            self.tasks.request("startup-open",key)
            if not self.number:self.done=True
            return
        if key!=self.key:
            self.done=True
            return
        child=self.tasks.running.get(key)
        if self.child is not None and (child is not self.child or not current_caller(self.tasks,rows,child)):
            self.done=True
            self.tasks.report("Startup monitoring ended: the Revolution process or approval changed.")
            return
        if child is None or not current_caller(self.tasks,rows,child):return
        if child is not getattr(self.tasks,"startup_child",None):return
        self.child=child
        client_key=os.getenv("RI_CLIENT")
        game=self.tasks.running.get(client_key)
        client=rows.get(client_key,{})
        if game and approved(client):
            for window in dash.prop(dash.root,"_NET_CLIENT_LIST"):
                try:matched=game_identity(dash,window,game,client["commit"])
                except (OSError,ValueError,KeyError,RuntimeError):continue
                if matched:
                    self.done=True
                    self.tasks.report("Startup complete: verified Cordial game window is running.")
                    return
        if self.waiting_game:return
        if getattr(child,"startup_activity",False):
            if approved(client):
                self.wait_for_game("Revolution start activity detected. Waiting for the private Cordial game.")
            else:
                self.done=True
                self.tasks.report("Revolution start activity detected. No additional key sent.")
            return
        if self.tasks.setup or not client_ready(rows):return
        ready=getattr(child,"startup_ready_at",None)
        if ready is None:return
        if not self.ready_reported:
            self.ready_reported=True
            self.tasks.report("Revolution startup ready: hotkeys, runtime and frontend confirmed.")
        if time.monotonic()<ready+SETTLE:return
        wid=fn.target()
        if not wid or wid not in self.tasks.ids.get(key,()) or fn.held:return
        pid=dash.pid(wid)
        if not pid or not dash.b.client(wid) or not verified(pid,child,REV,rows[key]["commit"]):return
        if not self.allowed() or getattr(child,"startup_activity",False):return
        if fn.handle(self.number,"tap",wid):
            if approved(client):
                self.wait_for_game("Startup key sent once. Waiting for a verified Cordial game window.")
            else:
                self.done=True
                self.tasks.report("Startup key sent once after readiness. Verify the macro in the viewer.")
        else:
            self.done=True
            self.tasks.report("Startup key skipped: private focus or key state changed.")
