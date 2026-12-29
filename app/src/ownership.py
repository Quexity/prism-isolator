import re
from pathlib import Path

def belongs(pid,app):
    for _ in range(48):
        if pid<=1: return False
        if pid==app.pid: return app.poll() is None
        status=Path("/proc",str(pid),"status").read_text()
        pid=int(re.search(r"^PPid:\s*([0-9]+)$",status,re.M)[1])
    return False
