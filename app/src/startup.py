"""One-shot startup policy for an approved private Revolution deployment."""
import os
import re
import time
from pathlib import Path

from catalog import CORDIAL_REF, REV, approved, approved_revolution, read_rows

PREFS=Path("/ri-prefs")
CONFIG="startup-revolution"
ABORT="startup-abort"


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
        self.done=self.number is None
        self.deadline=time.monotonic()+420

    def allowed(self):
        return not self.done and not (PREFS/ABORT).exists() and read(PREFS)==self.number

    def tick(self,dash,fn):
        from client_port import current_caller, game_identity, verified
        from tasks import ROOT
        if not self.allowed() or time.monotonic()>self.deadline:
            self.done=True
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
        if self.tasks.setup or not client_ready(rows):return
        child=self.tasks.running.get(key)
        if child is None or not current_caller(self.tasks,rows,child):return
        # Never send a key to an earlier launch or to an arbitrary foreground window.
        if child is not getattr(self.tasks,"startup_child",None):return
        game=self.tasks.running.get(os.getenv("RI_CLIENT"))
        client=rows.get(os.getenv("RI_CLIENT"),{})
        if game and approved(client) and any(
                game_identity(dash,w,game,client["commit"])
                for w in dash.prop(dash.root,"_NET_CLIENT_LIST")):
            self.done=True
            return
        if getattr(child,"startup_activity",False):
            self.done=True
            return
        wid=fn.target()
        if not wid or wid not in self.tasks.ids.get(key,()) or fn.held:return
        pid=dash.pid(wid)
        if not pid or not dash.b.client(wid) or not verified(pid,child,REV,rows[key]["commit"]):return
        self.done=True
        if not (PREFS/ABORT).exists() and read(PREFS)==self.number and fn.handle(self.number,"tap",wid):
            self.tasks.report("Startup key sent once. Revolution has no verified idle signal for safe retries.")

