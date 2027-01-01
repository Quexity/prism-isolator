"""No desktop or account needed. Exercise registration and the close-before-F1 guards."""
import sys,tempfile,time
from pathlib import Path
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parent/"app/src"))
import catalog as c
import dashboard as ui

with tempfile.TemporaryDirectory() as t:
    root=Path(t)/"catalog"
    prefs=Path(t)/"prefs"
    prefs.mkdir(mode=0o700)
    r=c.Registry(root)
    local=c.Registry(root,prefs,True)
    local.autostart("sober",False)
    r.remove("sober")
    assert not c.Registry(root).rows()
    key="a"*32
    temp=Path(t)/"sample"
    temp.mkdir()
    (temp/"payload").write_bytes(b"test")
    r.register(key,temp,dict(kind="py",name="Test",auto=False))
    r.autostart(key,True)
    r.remove(key)
    assert not r.rows() and set(r.archived())=={key,"sober"}
    r.restore("sober")
    assert not local.rows()["sober"]["auto"] and r.rows()["sober"]["auto"]
    r.restore(key)
    assert r.rows()[key]["auto"] and (root/key/"payload").read_bytes()==b"test"

key="b"*32
rows={key:dict(hash=next(iter(c.TRUSTED)),ref="app/"+c.REV+"/x86_64/master"),"sober":{}}
proc=Mock()
proc.poll.return_value=None
tasks=SimpleNamespace(report=Mock(),running={key:proc})
fn=SimpleNamespace(root=1,held=set(),_target=Mock(return_value=13),handle=Mock(return_value=True))
bridge=SimpleNamespace(x=None,d=None,fn=fn,locked=nullcontext)
d=ui.Dashboard(bridge,tasks)
d.groups={key:[13],"sober":[14]}
d.owners={13:(99999998,1),14:(99999999,2)}
d.catalogue=lambda:{}
d.discover=lambda aliases:(d.groups,d.owners)
d.flatpak=lambda pid,a:a.get((c.REV if pid==99999998 else c.SOBER).lower())
d.request_window=Mock(return_value=True)
d.instances=Mock(return_value=[c.SOBER,c.REV])
with patch.object(ui,"read_rows",return_value=rows),patch.object(ui,"belongs",return_value=True):
    d.fresh_start(key,15)
    d.request_window.assert_not_called()
    d.groups["sober"].append(16)
    d.fresh_start(key,13)
    d.groups["sober"].pop()
    d.request_window.assert_not_called()
    d.instances.return_value.append(c.SOBER)
    d.fresh_start(key,13)
    d.instances.return_value.pop()
    d.request_window.assert_not_called()
    with patch.object(d,"flatpak",return_value=None):
        d.fresh_start(key,13)
    d.request_window.assert_not_called()
    d.fresh_start(key,13)
    d.request_window.assert_called_once_with("close","sober",d.groups,d.owners)
    d.advance()
    fn.handle.assert_not_called()
    with patch.object(time,"monotonic",return_value=d.pending[0]+1):d.advance()
    assert not d.pending
    d.fresh_start(key,13)
    d.cancel()
    d.advance()
    fn.handle.assert_not_called()
    d.fresh_start(key,13)
    del d.groups["sober"]
    d.instances.return_value=[c.REV]
    d.owners[13]=(99999998,3)
    d.advance()
    assert not d.pending
    fn.handle.assert_not_called()
    d.groups["sober"]=[14]
    d.instances.return_value=[c.SOBER,c.REV]
    d.fresh_start(key,13)
    del d.groups["sober"]
    d.instances.return_value=[c.REV]
    d.advance()
    d.advance()
    fn.handle.assert_called_once_with(1,"tap",13)
print("PASS library persistence, identity checks, stale focus, ambiguity, timeout, cancellation, replacement and single delivery")

# Exercise the actual viewer refresh callback without starting a desktop.
import ast, math, time
from types import SimpleNamespace as NS
viewer_source=Path(__file__).resolve().parent/"app/src/viewer.py"
tree=ast.parse(viewer_source.read_text())
callbacks=[node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef)
           and node.name in ("viewer_visible","capture","frame_tick","refresh")]
assert len(callbacks)==4
for node in callbacks:
    node.body=[ast.copy_location(ast.Global(line.names),line) if isinstance(line,ast.Nonlocal) else line for line in node.body]
probe=compile(ast.Module(body=callbacks,type_ignores=[]),str(viewer_source),"exec")
class Absent:
    def exists(self):return False
sent=[]
updates=[]
preview=NS(waiting=False)
window=NS(mapped=False,iconified=False)
window.get_mapped=lambda:window.mapped
window.is_active=lambda:True
window.get_window=lambda:NS(get_state=lambda:int(window.iconified))
state=dict(win=window,Gdk=NS(WindowState=NS(ICONIFIED=1)),stop=Absent(),hide=Absent(),show=Absent(),
           directory=Path("/invalid-viewer-fixture"),mode="start",stopped=False,
           proc=NS(poll=lambda:None),q=NS(empty=lambda:True),preview=preview,full_preview=None,
           managed=True,active=True,pending=False,collapsed=False,time=time,last_frame=0,login_hint_shown=True,
           frame_source=0,math=math,setup_phase_text="",GLib=NS(timeout_add=lambda *a,**k:1,source_remove=lambda _:None,PRIORITY_DEFAULT_IDLE=1),
           update=lambda:updates.append(1),send=sent.append)
exec(probe,state)
for _ in range(120):assert state["refresh"]()
assert not sent and not updates
window.mapped=window.iconified=True
for _ in range(120):assert state["refresh"]()
assert not sent and not updates
preview.waiting=True
assert state["refresh"]() and sent==["frame"] and not updates
assert state["refresh"]() and sent==["frame"]
window.iconified=preview.waiting=state["pending"]=False
assert state["refresh"]() and sent==["frame"] and updates==[1]
assert not state["frame_tick"]() and sent==["frame","frame"]
for _ in range(40):assert not state["frame_tick"]()
assert sent==["frame","frame"] and updates==[1]
window.iconified=True
assert not state["frame_tick"]() and state["frame_source"]==0
assert state["refresh"]() and sent==["frame","frame"]
# A hidden full-size screenshot is still served through the same mailbox.
from queue import Queue
mailbox=Queue()
full=NS(waiting=True, started=0, frames=[])
def begin():full.started+=1
def deliver(data,w,h):
    full.frames.append((data,w,h))
    full.waiting=False
full.begin_frame=begin
full.deliver=deliver
state.update(q=mailbox,full_preview=full,pending=False,W=2,H=1,feedback=lambda _:None)
assert state["refresh"]() and full.started==1
assert state["refresh"]() and full.started==1
mailbox.put((42,"","",False,"",b"\x01\x02\x03"*2))
assert state["refresh"]() and full.frames==[(b"\x01\x02\x03"*2,2,1)]
assert state["refresh"]() and full.started==1
print("PASS invisible ticks skip widget work; hidden thumbnails, visible frames and full screenshots share one request")

# Exercise the in-session snapshot with many catalogue entries and one window.
import io
catalogue={f"{i:032x}":dict(kind="flatpak",ref=f"app/com.example.App{i}/x86_64/stable") for i in range(32)}
active_key=next(iter(catalogue))
snapshot=ui.Dashboard.__new__(ui.Dashboard)
snapshot.b=SimpleNamespace(locked=nullcontext)
snapshot.discover=Mock(return_value=({active_key:[42]},{42:(123,99)}))
snapshot.prop=Mock(return_value=[3])
snapshot.atom=Mock(return_value=3)
snapshot.icon=Mock(return_value=b"x"*2304)
snapshot.cache={}
snapshot.bundled={}
snapshot.pending=None
snapshot.last=None
snapshot.next=0
with patch.object(ui,"read_rows",return_value=catalogue) as reads,patch.object(snapshot,"app_icon",return_value=b"y"*2304) as fallback:
    output=io.BytesIO()
    snapshot.snapshot(output)
    reads.assert_called_once()
    fallback.assert_not_called()
    assert output.getvalue()[256:]==active_key.encode()+b"\x07"+b"x"*2304
    snapshot.icon.return_value=b""
    snapshot.next=0
    output=io.BytesIO()
    snapshot.snapshot(output)
    fallback.assert_called_once_with(active_key,catalogue[active_key])
    assert output.getvalue()[256:]==active_key.encode()+b"\x07"+b"y"*2304
    assert reads.call_count==2
    snapshot.next=0
    snapshot.discover.return_value=({}, {})
    snapshot.snapshot(io.BytesIO())
    assert fallback.call_count==1 and not snapshot.bundled
print("PASS session snapshot reads once, sends matching icon bytes and skips unopened apps")

# Run the actual toolbar callback with the game, Revolution, and an ambiguous selection.
toolbar=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=="toolbar_tap")
env=dict(available=lambda:True,route=NS(get_active_id=lambda:"session"),focused="game",
         feedback=NS(records={"macro":1,"game":2},rows={"macro":{"approved":True},"game":{}}),
         approved_revolution=lambda row:row.get("approved"),target=42,send=sent.append,
         notify=updates.append,tap=lambda _,number:sent.append(f"fallback {number}"))
exec(compile(ast.Module(body=[toolbar],type_ignores=[]),str(viewer_source),"exec"),env)
sent.clear()
for number in (1,2,3):env["toolbar_tap"](None,number)
assert sent==["target macro 1 42","target macro 2 42","target macro 3 42"]
env["feedback"].records["other"]=3
env["feedback"].rows["other"]={"approved":True}
env["toolbar_tap"](None,3)
assert len(sent)==3 and "Select the Revolution window" in updates[-1]
env["focused"]="macro"
env["toolbar_tap"](None,3)
assert sent[-1]=="target macro 3 42" and len(sent)==4
env["available"]=lambda:False
env["toolbar_tap"](None,3)
assert len(sent)==4
print("PASS actual toolbar callback sends once, refuses ambiguity, and respects viewer readiness")
