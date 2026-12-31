"""Local-only tests, with dummy data and temporary paths. No clipboard required."""
import os,sys,tempfile,subprocess as sp
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"app/src"))
import diagnostics as d
import presets

with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    a=root/"a"
    b=root/"b"
    for p in (a,b):p.mkdir(0o700)
    def report():return d.report(a,"wayland","1366x768",False)
    assert "No recent error" in report()
    (b/"private").write_text("fatal OtherSession")
    (a/"start-session.log").symlink_to(b/"private")
    os.link(b/"private",a/"desktop.log")
    os.mkfifo(a/"app-0000000000000000.log")
    (a/"app-2222222222222222.log").write_bytes(b"bad\0Fatal Binary")
    (a/"other.log").write_text("Fatal ForeignFile")
    assert "OtherSession" not in report() and "Binary" not in report() and "ForeignFile" not in report()
    (root/"alias").symlink_to(b)
    (b/"desktop.log").write_text("Fatal ForeignSession")
    assert "ForeignSession" not in d.report(root/"alias","x11","1280x720",True)
    bad=["Authorization: Bearer","user-password:","token=","webhook ","Cookie:","https://example.invalid/","discord.com/api/webhooks/","privateServerLink:","roblox://","/home/","?code=","api_key:","sessionid=","--auth-ticket=", "email:","login:"]
    for n,line in enumerate(bad):
        assert "Canary" not in d.scrub("Error: "+line+"CanaryX"+str(n)),line
    (a/'app-1111111111111111.log').write_text("stale\n"+"filler\n"*40+"nearby\nFATAL application aborted\nfollowing\npassword=Canary\n")
    (a/'app-1111111111111111.log.1').write_text("Gtk:ERROR: failed to load icon\nSIGABRT: abort\n")
    value=report()
    assert all(x in value for x in ["nearby","FATAL","following","Gtk:ERROR","SIGABRT","previous log"])
    assert all(x not in value for x in ["Canary","stale","OtherSession"])
    good=root/"Exported test.yaml"
    good.write_text("test: true\n")
    assert presets.read_yaml(good)
    (root/"unsafe.yaml").symlink_to(good)
    os.mkfifo(root/"pipe.yml")
    (root/"huge.yaml").write_bytes(b"A"*(presets.MAX+1))
    for p in (root/"unsafe.yaml",root/"pipe.yml",root/"huge.yaml",b/"private"):
        try:presets.read_yaml(p)
        except (OSError,ValueError):continue
        raise AssertionError("unsafe selection")
    f=root/"logs"
    f.mkdir(mode=0o700)
    proc=sp.Popen([sys.executable,"-c","import sys\nfor i in range(3000):print('WIAPP 0123456789abcdef RuntimeError: trial '+str(i),file=sys.stderr)\nprint('password=Canary',file=sys.stderr)\nsys.exit(9)"],stderr=sp.PIPE)
    recorder=d.Recorder(f,"x11","1280x720")
    recorder.start(proc)
    assert proc.wait(timeout=12)==9
    recorder.close()
    r=d.report(f,"x11","1280x720",False)
    assert "Session exit 9" in r and "trial 2999" in r and len(r.encode())<24576
    assert len(list(f.glob("app-*")))==2
    assert all(p.stat().st_size<=d.LIMIT+2048 and b"Canary" not in p.read_bytes() for p in f.iterdir())
    print("PASS missing/rotated/binary logs, secure paths, context, redaction, bounds, real exit and YAML selection")

from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
with tempfile.TemporaryDirectory() as scratch:
    target=Path(scratch)
    recorder=d.Recorder(target,"x11","1280x720")
    other=d.Recorder(target,"x11","1280x720")
    recorder.track_fps("selected")
    tag=hashlib.sha256(b"selected").hexdigest()[:16]
    def sample(rate,game=1):
        return f"2026-12-31T16:07:11.980+00:00 [game {game}]  INFO health: [cordial] health: 605 presents in 30s ({rate}/s), 605 total;"
    rows=[("0"*16,sample("20.2"),"waiting"),(tag,sample("-1.0"),"waiting"),
          (tag,sample("20.2")+"x"*8200,"waiting"),(tag,sample("30.0"),"30.0"),
          (tag,sample("60.0"),"60.0"),(tag,sample("0.0"),"0.0"),
          (tag,sample("25.0",2),"unavailable"),(tag,"Process exit 0 · Cordial","waiting")]
    payload=BytesIO("".join(f"WIAPP {t} {line}\n" for t,line,_ in rows).encode())
    class Pipe:
        def readline(self,n):
            if payload.tell() and payload.getbuffer()[payload.tell()-1]==10:
                expected=rows.pop(0)[2]
                assert expected in recorder.fps_text(),recorder.fps_text()
            return payload.readline(n)
        def close(self):payload.close()
    recorder.drain(SimpleNamespace(stderr=Pipe(),wait=lambda:0))
    assert not rows and other.fps_text()=="Session FPS: unavailable"
    with patch.object(d.time,"monotonic",return_value=10):
        recorder.read_fps(tag,sample("20.2"))
        assert recorder.fps_text()=="Cordial FPS: 20.2 (30s avg)"
    with patch.object(d.time,"monotonic",return_value=56):
        assert "unavailable" in recorder.fps_text()
print("PASS Cordial FPS through Recorder pipe, session isolation, malformed data, stale and reset")
