"""Offline selection, approvals, protocol bounds, and profile migration tests."""
import sys,tempfile,os
from pathlib import Path
from unittest.mock import patch
app=Path(__file__).resolve().parent/"app"
sys.path[:0]=[str(app/"src"),str(app)]
from catalog import Registry,CORDIAL_REF,CORDIAL_COMMIT,CORDIAL_DIGEST,set_sober,approved
from client_menu import choice,available
from client_gate import request
from client_port import verified
import runtime,dependencies

public="roblox://experiences/start?placeId=123"
assert request("xdg-open",[public])=="place 123"
assert request("xdg-open",["roblox-player://placeId=45"])=="place 45"
spawn=["--host","--directory=/tmp/fixture","--clear-env","--env=DISPLAY=:83"]
assert request("flatpak-spawn",spawn+["xdg-open",public])=="place 123"
target="org.vinegarhq.Sober"
assert request("flatpak-spawn",spawn+["flatpak","run","--command=sober",target,"--",public])=="place 123"
assert request("flatpak-spawn",spawn+["flatpak","kill",target])=="close"
for arg in ("https://example.invalid/",public+"&ticket=synthetic","roblox-player:1+gameinfo:dummy",
            public+"\n",public+";test",public+"0"*4096,"roblox://placeId=0","roblox://placeId=-4"):
    assert request("xdg-open",[arg]) is None
for tail in (["flatpak","kill","other"],["flatpak","kill",target,"other"],["sh","-c","true"],
             ["flatpak","run","--command=sh",target],["xdg-open",public,public]):
    assert request("flatpak-spawn",spawn+tail) is None
with patch("client_port.belongs",return_value=False):assert not verified(os.getpid(),object(),"any","any")
print("PASS bounded public place routes, denied tickets, unrelated targets and foreign process")
with tempfile.TemporaryDirectory() as td:
    home=Path(td)
    normal=home/".local/state/revolution-isolated"
    legacy=home/"Projects/revolution-isolated"
    assert runtime.native_state(home)==normal
    legacy.mkdir(parents=True)
    (legacy/"isolate").touch()
    assert runtime.native_state(home)==legacy
    record=home/".local/share/revolution-isolated/state-path"
    record.parent.mkdir(parents=True)
    record.write_text(str(normal))
    assert runtime.native_state(home)==normal
    cat=home/"catalog"
    a,b=home/"one",home/"two"
    for d in (a,b):d.mkdir()
    reg=Registry(cat,a)
    assert choice(a)==choice(b)=="sober" and not available(reg)
    assert available(reg)=={}
    set_sober(cat,False)
    assert available(reg)=={}
    key="a"*32
    row=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,private_network=True,name="Client",auto=False)
    item=home/"item"
    item.mkdir()
    (item/"payload").write_bytes(b"corrupt")
    reg.register(key,item,row)
    (a/"client").write_text(key)
    assert choice(a)==key and choice(b)=="sober" and list(available(reg))==[key]
    reg.approve_client(key,False)
    assert not approved(reg.rows()[key]) and available(reg)=={}
    try:reg.approve_client(key,True)
    except ValueError:pass
    else:raise AssertionError("accepted changed bundle")
    assert not approved(dict(row,commit="other"))
    assert not approved(dict(row,hash="other"))
    (a/"client").write_text("../../invalid")
    assert choice(a)=="none"
    set_sober(cat,True)
    assert not available(reg)
    assert not (cat/"sober-disabled").exists()
    with patch("dependencies.download",side_effect=AssertionError):
        try:dependencies.setup_cordial(home)
        except RuntimeError as e:assert "review its access" in str(e)
        else:raise AssertionError("reapproved revoked client")
    fresh=home/"new"
    fresh_reg=Registry(fresh/"catalog")
    assert not dependencies.official_updates(fresh_reg)
    dependencies.initialize_official_updates(fresh_reg)
    assert dependencies.official_updates(fresh_reg)
    dependencies.initialize_official_updates(fresh_reg)
    assert dependencies.official_updates(fresh_reg)
    dependencies.set_official_updates(fresh_reg,False)
    dependencies.initialize_official_updates(fresh_reg)
    assert not dependencies.official_updates(fresh_reg)
    (fresh_reg.root/"skip-cordial").touch()
    with patch("dependencies.query",return_value=None),patch("dependencies.download",side_effect=AssertionError):
        try:dependencies.setup_cordial(fresh)
        except RuntimeError as e:assert "branch 50" in str(e)
        else:raise AssertionError("missing runtime accepted")
    with patch("dependencies.query",return_value=dependencies.RUNTIME),patch("dependencies.download",side_effect=lambda dest:dest.write_bytes(b"corrupt")):
        try:dependencies.setup_cordial(fresh)
        except ValueError:pass
        else:raise AssertionError("accepted corrupt download")
    assert list(fresh_reg.rows())==["sober"]
    def import_verified(path,kind,confirm):
        assert kind=="flatpak" and confirm(row)
        assert not confirm(dict(row,commit="wrong"))
        item.mkdir()
        fresh_reg.register(key,item,row)
        return key
    with patch("dependencies.query",return_value=dependencies.RUNTIME), \
         patch("dependencies.download",side_effect=lambda dest:dest.write_bytes(b"fixture")) as download, \
         patch("catalog.digest",return_value=CORDIAL_DIGEST), \
         patch.object(Registry,"add",side_effect=import_verified), \
         patch.object(Registry,"verify_client") as verify:
        assert "verified and added" in dependencies.setup_cordial(fresh)
        assert "retained" in dependencies.setup_cordial(fresh)
        download.assert_called_once()
        verify.assert_called_once_with(key)
print("PASS profile precedence, independent choices, revoked access, corrupted bundles, no silent substitution")

# The nested sandbox must give a verified client its own persistent XDG
# directories, including when network and GPU access have been revoked.
import tasks
from types import SimpleNamespace
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    app_id=CORDIAL_REF.split("/")[1]
    env={"DISPLAY":":83","LAB_PRIVATE":"1","OUTER_NETWORK":"outside"}
    def flags(home,entry):
        with patch.dict(os.environ,dict(env,HOME=str(home))),patch.object(tasks,"ROOT",root), \
             patch("tasks.digest",return_value=entry["hash"]), \
             patch("tasks.sp.run",return_value=SimpleNamespace(returncode=0,stdout=entry["commit"])):
            return tasks.private_command(key,entry)[0]
    markers=[]
    for label in ("with spaces","second"):
        home=root/label
        home.mkdir(mode=0o700)
        base=home/".var/app"/app_id
        names=("data","config","cache","state")
        for enabled in (True,False,True):
            cmd=flags(home,dict(row,private_network=enabled))
            assert all(o in cmd for o in ("--sandbox","--no-session-bus","--nodevice=all"))
            assert ("--share=network" in cmd)==("--device=dri" in cmd)==enabled
            assert ("--unshare=network" in cmd)!=enabled
            assert {s for s in cmd if s.startswith("--filesystem=")}=={f"--filesystem=~/.var/app/{app_id}/{n}" for n in names}
            assert all(f"--env=XDG_{n.upper()}_HOME={base/n}" in cmd for n in names)
            profile=base/"data/cordial/profiles/default"
            marker=profile/".storage-test"
            if not profile.exists():
                profile.mkdir(parents=True)
                marker.write_text(label)
                markers.append(marker)
            assert marker.read_text()==label
    assert not markers[0].samefile(markers[1])
    for altered in (dict(row,hash="unknown"),dict(row,commit="unknown"),dict(row,ref="app/com.example.Other/x86_64/stable")):
        assert not any(x.startswith("--filesystem=") for x in flags(home,dict(altered,private_network=False)))
    for component in (".var",".var/app/"+app_id+"/config"):
        unsafe=root/("unsafe"+str(len(component)))
        link=unsafe/component
        link.parent.mkdir(parents=True)
        link.symlink_to(home,target_is_directory=True)
        try:flags(unsafe,row)
        except ValueError:pass
        else:raise AssertionError("accepted linked storage")
    env["OUTER_NETWORK"]=os.readlink("/proc/self/ns/net")
    try:flags(home,row)
    except ValueError:pass
    else:raise AssertionError("accepted outer network namespace")
print("PASS pinned session-only storage, independent profiles, offline reuse and link rejection")

# Only a verified, canonical public place and this session's exact opt-in
# may request the CLI equivalent of pressing Play.
with tempfile.TemporaryDirectory() as td:
    prefs=Path(td)
    other=prefs/"other"
    other.mkdir()
    opt=prefs/"cordial-play"
    assert tasks.place_args(public,key,prefs)==[public]
    opt.write_text(key)
    opt.chmod(0o600)
    assert tasks.place_args(public,key,prefs)==["--play","--fullscreen","--place-id","123"]
    assert tasks.place_args(public,key,other)==[public]
    assert tasks.place_args(public,"b"*32,prefs)==[public]
    for bad in ("",public+"&ticket=invalid",public+"\n",public+"&other=1","--play",
                public+"0"*20,public.replace("123","0"),public.replace("123","-1")):
        try:tasks.place_args(bad,key,prefs)
        except ValueError:pass
        else:raise AssertionError("invalid launch argument accepted")
    for marker in ("",key+"\n","sober",key+"0"):
        opt.write_text(marker)
        assert tasks.place_args(public,key,prefs)==[public]
    opt.unlink()
    (other/"cordial-play").write_text(key)
    opt.symlink_to(other/"cordial-play")
    assert tasks.place_args(public,key,prefs)==[public]
print("PASS public place Play opt-in, cancellation, malformed links, linked and mismatched preferences")

from io import BytesIO
for digest,expected in [(CORDIAL_DIGEST,"Profile already in use"),("unverified","Missing file")]:
    proc=SimpleNamespace(stdout=BytesIO(b"no-system-bus: No such file or directory\n"),wait=lambda:3)
    watcher=tasks.Tasks.__new__(tasks.Tasks)
    watcher.running={"test":proc}
    with patch("tasks.emit"),patch.object(watcher,"report") as message:
        watcher.watch("test",proc,dict(kind="flatpak",name="Client",ref=CORDIAL_REF,hash=digest,commit=CORDIAL_COMMIT))
        assert expected in message.call_args.args[0]
print("PASS pinned client exit code 3 takes precedence over bus warning")

from unittest.mock import MagicMock
from client_port import match_window
def check_class():
    key="b"*32
    child=SimpleNamespace(poll=lambda:None)
    dash=MagicMock()
    dash.tasks=SimpleNamespace(running={key:child})
    dash.match_saved=None
    dash.prop.return_value=[73]
    dash.pid.return_value=81
    dash.b.client.return_value=(2,3)
    raw=b"cordial\0Cordial\0"
    dash.classes.return_value=raw
    record=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,private_network=True)
    change=dash.x.XChangeProperty
    with patch.dict(os.environ,dict(RI_CLIENT=key,DISPLAY=":83",PRIVATE_BACKEND="xvfb")), \
         patch("client_port.read_rows",return_value={key:record}), \
         patch("client_menu.autoplay",return_value=True) as consent, \
         patch("client_port.visible_macro",return_value=False) as macro, \
         patch("client_port.verified",return_value=False) as owner, \
         patch("client_port.os.readlink",return_value="/app/bin/cordial-shell") as exe:
        match_window(dash)
        owner.return_value=True
        match_window(dash)
        exe.return_value="/app/bin/cordial-run"
        for name,value in (("RI_CLIENT","sober"),("DISPLAY",":0"),("PRIVATE_BACKEND","outside")):
            with patch.dict(os.environ,{name:value}):match_window(dash)
        record["private_network"]=False
        match_window(dash)
        record["private_network"]=True
        change.assert_not_called()
        match_window(dash)
        change.assert_not_called()
        macro.return_value=True
        dash.prop.return_value=[73,74]
        match_window(dash)
        change.assert_not_called()
        dash.prop.return_value=[73]
        with patch.dict(os.environ,PRIVATE_BACKEND="kwin"):match_window(dash)
        assert change.call_count==1 and dash.match_saved[-1]==raw
        dash.classes.return_value=b"sober\0org.vinegarhq.Sober\0"
        macro.return_value=False
        match_window(dash)
        assert change.call_count==2 and dash.match_saved is None
check_class()
print("PASS X11 private class, shell, owner, consent, backend and restore guards")

import catalog
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    registry=Registry(root/"catalog")
    source=root/"New.flatpak"
    source.write_bytes(b"synthetic unpinned bundle")
    ref=f"app/{catalog.REV}/x86_64/master"
    commit="c"*64
    metadata=dict(ref=ref,commit=commit,runtime="org.gnome.Platform/x86_64/49",name="New",version="new")
    confirmations=[]
    def confirm(info):
        confirmations.append(info["scope"])
        return True
    with patch.object(catalog,"isolated",side_effect=[catalog.json.dumps(metadata).encode(),b"wrong commit",catalog.json.dumps(metadata).encode(),commit.encode()]), \
         patch("import_policy.install") as policy, \
         patch.object(catalog.sp,"run",return_value=SimpleNamespace(returncode=0,stdout=commit)):
        try:
            registry.add(source,"flatpak",confirm)
        except ValueError as error:
            assert "commit verification" in str(error)
        else:
            raise AssertionError("Mismatched commit accepted")
        key=registry.add(source,"flatpak",confirm)
        assert policy.call_count==2 and all("Unverified Revolution" in s for s in confirmations)
        with patch.object(tasks,"ROOT",registry.root):
            row=registry.rows()[key]
            cmd,_=tasks.private_command(key,row)
            assert "--unshare=network" in cmd and "--no-session-bus" in cmd
            for digest in catalog.TRUSTED:
                with patch.object(tasks,"digest",return_value=digest), patch("tasks.Path.touch"):
                    assert tasks.private_command(key,dict(row,hash=digest))[0]==["bash","/lab/launch","macro"]
            expected=catalog.revolution_identity(row)
            with patch.object(catalog,"isolated",return_value=b"wrong commit"):
                try:registry.approve_revolution(key,expected,True)
                except ValueError:pass
                else:raise AssertionError("Approved mismatched deployment")
            assert not catalog.approved_revolution(registry.rows()[key])
            with patch.object(catalog,"isolated",return_value=commit.encode()):
                registry.approve_revolution(key,expected,True)
            granted=registry.rows()[key]
            assert catalog.approved_revolution(granted)
            for field in ("commit","hash","ref"):
                assert not catalog.approved_revolution(dict(granted,**{field:"d"*64}))
            with patch("tasks.Path.touch"):
                assert tasks.private_command(key,granted)[0]==["bash","/lab/launch","macro"]
            registry.approve_revolution(key,expected,False)
            assert "--unshare=network" in tasks.private_command(key,registry.rows()[key])[0]
            (registry.root/key/"payload").write_bytes(b"changed")
            try:
                tasks.private_command(key,row)
            except ValueError as error:
                assert "changed" in str(error)
            else:
                raise AssertionError("Changed payload launched")
print("PASS unpinned import, mismatched commit rejection, private launch and existing integrations")

# Private requests are never parsed as a public launch, even when truncated.
from client_gate import destination
import client_port, diagnostics, socket, struct, threading
def private_routes():
    raw="roblox://placeId=123&linkCode="
    code="synthetic_X-987"
    link=public+"&linkCode="+code
    msg="private 123 "+code
    command=spawn+["flatpak","run",target]
    assert request("flatpak-spawn",command+[raw+code])==msg
    assert request("dispatch",[link])==msg and destination(msg)==link
    longest=raw.replace("123",str(2**64-1))+"a"*128
    assert destination(request("xdg-open",[longest])).endswith("a"*128)
    for bad in [raw,raw+"x"*129,raw+"%2f",raw+"ø",raw+"1\n",raw+"x#z",raw+"x y",raw+"a=b",
                link+"&ticket=blocked",link+"&linkCode=y",link+"&placeId=2",link+"&gameinfo=a",
                link.replace("linkCode","privateServerLinkCode"),link.replace("123","0"),
                link.replace("123",str(2**64)),link.replace("123","0123"),
                "https://www.roblox.com/share?code=example&type=Server",
                "https://www.roblox.com.example/games/123?privateServerLinkCode=x"]:
        assert request("flatpak-spawn",command+[bad]) is None
    assert request("flatpak-spawn",command+[link,"--other"]) is None
    with tempfile.TemporaryDirectory() as td:
        prefs=Path(td)
        ckey="3"*32
        opt=prefs/"cordial-private"
        for flag in ("",ckey,"4"*32,ckey+"\n",""):
            opt.write_text(flag)
            if flag==ckey:
                assert tasks.place_args(link,ckey,prefs)==["--play","--fullscreen",link]
                assert tasks.place_args(public,ckey,prefs)==[public]
            else:
                try:tasks.place_args(link,ckey,prefs)
                except ValueError:pass
                else:raise AssertionError("missing or changed private approval ignored")
        (prefs/"cordial-play").write_text(ckey)
        try:tasks.place_args(link,ckey,prefs)
        except ValueError:pass
        else:raise AssertionError("public approval used for private request")

    # Exercise the exact packet reader over local Linux sequenced packets.
    def exchange(payload,replay=None):
        a,b=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        with a,b:
            a.settimeout(1)
            b.settimeout(1)
            sent=[]
            def send():
                nonce=b.recv(16)
                sent.append(replay or nonce+payload)
                b.sendall(sent[0])
            t=threading.Thread(target=send)
            t.start()
            try:return destination(client_port.packet(a)),sent[0]
            except ValueError:return None,None
            finally:t.join()
    received,old=exchange(msg.encode())
    assert received==link and exchange(b"",old)[0] is None
    for bad in (b"private 123 ",b"private 0 abc",b"private 12 a b",b"place 123\n",b"place 123\xff",
                b"private 123 "+b"A"*129,b"private 1 "+b"b"*4096,b"private 1 c\x00"):
        assert exchange(bad)[0] is None

    rev=dict(ref=catalog.REV_REF,hash=next(iter(catalog.TRUSTED)),commit="1"*64)
    client=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,private_network=True)
    rows={"macro":rev,ckey:client}
    caller=SimpleNamespace(poll=lambda:None,prism_identity=(rev["hash"],rev["commit"]))
    dash=MagicMock()
    dash.tasks.running={"macro":caller}
    conn=MagicMock()
    def peer(uid):
        conn.getsockopt.return_value=struct.pack("3i",os.getpid(),uid,0)
    peer(os.getuid())
    with patch.dict(os.environ,RI_CLIENT=ckey),patch("client_port.read_rows",return_value=rows), \
         patch("client_port.verified",return_value=True) as identity,patch("client_port.packet",return_value=msg) as pkt, \
         patch("client_port.emit") as note,patch("client_menu.autoplay",return_value=False) as consent, \
         patch("client_port.route",return_value=True) as launch:
        def try_request():return client_port.handle(dash,ckey,conn)
        assert not try_request()
        consent.return_value=True
        peer(os.getuid()+1)
        assert not try_request()
        peer(os.getuid())
        identity.return_value=False
        assert not try_request()
        identity.return_value=True
        with patch.dict(os.environ,RI_CLIENT="5"*32):assert not try_request()
        with patch.dict(client,private_network=False):assert not try_request()
        with patch.dict(rev,commit="7"*64):assert not try_request()
        with patch.dict(rev,hash="0"*64):assert not try_request()
        pkt.return_value="private 123 "
        assert not try_request()
        launch.assert_not_called()
        pkt.return_value=msg
        assert try_request()
        launch.assert_called_once_with(dash,ckey,client,"private",link,caller)
        assert code not in str(note.call_args_list)
    for text in (msg,link,raw+code,"--join-url "+link,"privateServerLinkCode="+code,"linkCode="+code):
        assert code not in diagnostics.scrub(text)
    rows=["2030-01-01T01:02:03Z Prism X11 class applied","2030-01-01T01:02:04Z Prism route accepted - private"]
    assert diagnostics.excerpt(rows)[1]==rows
private_routes()
print("PASS bounded typed private links, consent, caller/session isolation, replay, redaction and diagnostics")

# First-run setup must never update an existing or ambiguous store.
with tempfile.TemporaryDirectory() as td:
    home=Path(td)
    key="a"*32
    row=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,private_network=True)
    worker=tasks.Tasks.__new__(tasks.Tasks)
    worker.running={}
    worker.ids={}
    worker.quick_login=False
    with patch.dict(os.environ,RI_CLIENT=key,RI_NORMAL_AUTOMATION="1"),patch("tasks.Path.home",return_value=home), \
         patch("tasks.private_command",return_value=(["flatpak","run",CORDIAL_REF],{})), \
         patch.object(worker,"update_build",return_value=1) as update, \
         patch("tasks.read_rows",return_value={key:row}),patch("tasks.emit"), \
         patch.object(worker,"open") as open_app,patch.object(worker,"report"):
        worker.prepare_cordial(key,dict(row,private_network=False))
        worker.prepare_cordial("b"*32,row)
        worker.running[key]=SimpleNamespace(poll=lambda:None)
        worker.prepare_cordial(key,row)
        update.assert_not_called()
        worker.running.clear()
        worker.prepare_cordial(key,row)
        assert update.call_args.args[0][-1]==CORDIAL_REF
        assert worker.setup.startswith("Failed") and not worker.quick_login
        open_app.assert_not_called()
        update.return_value=0
        worker.prepare_cordial(key,row)
        assert not worker.quick_login
        open_app.reset_mock()
        def mapped(*_):
            worker.running[key]=SimpleNamespace(poll=lambda:None)
            worker.ids[key]={42}
        open_app.side_effect=mapped
        worker.prepare_cordial(key,row)
        assert worker.quick_login
        worker.running.clear()
        worker.quick_login=False
        open_app.assert_called_once_with(key,row)
        update.reset_mock()
        base=home/".var/app"/CORDIAL_REF.split("/")[1]
        for path in ("data/cordial/builds","cache/cordial/builds","cache/cordial/build"):
            store=base/path
            store.mkdir(parents=True)
            (store/"existing").touch()
            worker.running.clear()
            worker.prepare_cordial(key,row)
            assert not worker.quick_login
            assert not tasks.empty_cordial_store(home)
            assert tasks.empty_cordial_store(home/"separate-session")
            (store/"existing").unlink()
        update.assert_not_called()
print("PASS approved selected Cordial setup, failure, and no repeat download with existing build data")

from client_menu import autoplay
with tempfile.TemporaryDirectory() as tmp:
    key="a"*32
    prefs=Path(tmp)
    with patch.dict(os.environ,RI_NORMAL="1",RI_NORMAL_AUTOMATION="1",RI_CLIENT=key):
        for setting in ("cordial-play","cordial-private","cordial-class"):
            assert autoplay(prefs,key,setting) and not autoplay(prefs,"b"*32,setting)
    with patch.dict(os.environ,RI_NORMAL="1",RI_NORMAL_AUTOMATION="0",RI_CLIENT=key):
        assert not autoplay(prefs,key)
    assert not list(prefs.iterdir())
print("PASS Normal Cordial consent applies only to the selected session client and keeps Dev settings")

with tempfile.TemporaryDirectory() as td:
    key="a"*32
    entry=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,
               private_network=True,auto=False)
    with patch.dict(os.environ,XDG_RUNTIME_DIR=td,RI_CLIENT=key),patch("tasks.os.mkfifo",side_effect=OSError), \
         patch("tasks.threading.Thread"),patch("tasks.Tasks.report"), \
         patch("tasks.read_rows",return_value={key:entry}),patch("tasks.empty_cordial_store") as empty:
        for normal,has_build,approved_client,expected in (("1",False,True,True),("1",True,True,False),
                                                            ("0",False,True,False),("1",False,False,False)):
            entry["private_network"]=approved_client
            empty.return_value=not has_build
            with patch.dict(os.environ,RI_NORMAL="1",RI_NORMAL_AUTOMATION=normal):
                q=tasks.Tasks().commands
            if expected:assert q.get_nowait()==("prepare-cordial",key)
            assert q.empty()
print("PASS one Normal setup request per start, gated by empty store and client approval")

with tempfile.TemporaryDirectory() as td:
    import json
    home=Path(td)
    prefs=home/"prefs"
    prefs.mkdir()
    marker=prefs/"cordial-fps"
    for raw,val in (("",""),("10",10),("240",240),("241",""),("9",""),("30\n",""),("030","")):
        marker.write_text(raw)
        assert tasks.cordial_fps(prefs)==(val or None)
        assert tasks.cordial_fps(prefs,True)==40
    profile=home/".var/app"/CORDIAL_REF.split("/")[1]/"data/cordial/profiles/default"
    profile.mkdir(parents=True)
    original=profile/"flags.json"
    original.write_text('{"FFlagExisting":true,"DFIntTaskSchedulerTargetFps":"90"}')
    prior=original.read_bytes()
    overlay=tasks.cordial_override(home,prefs,30)
    assert overlay.stat().st_mode & 0o777==0o600
    assert json.loads(overlay.read_text())=={"FFlagExisting":True,"DFIntTaskSchedulerTargetFps":"30"}
    assert original.read_bytes()==prior
    overlay.unlink()
    original.unlink()
    original.symlink_to(marker)
    try:tasks.cordial_override(home,prefs,30)
    except OSError:pass
    else:raise AssertionError("followed a linked flags document")
print("PASS Cordial FPS validation, owner-only merge, original preservation and symlink refusal")

from client_menu import effective_client
with tempfile.TemporaryDirectory() as td:
    prefs=Path(td)
    saved=prefs/"client"
    saved.write_text("sober")
    key="9"*32
    approved_client=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,private_network=True)
    assert effective_client(prefs,{"sober":{}},True)=="none"
    assert effective_client(prefs,{key:dict(approved_client,private_network=False)},True)=="none"
    assert effective_client(prefs,{key:approved_client,"sober":{}},True)==key
    assert effective_client(prefs,{key:approved_client,"sober":{}},False)==key
    assert saved.read_text()=="sober"
    assert catalog.sober_entry("sober",{})
    assert catalog.sober_entry(key,{"ref":"app/org.vinegarhq.Sober/x86_64/stable"})
    assert not catalog.sober_entry(key,approved_client)
print("PASS Normal Cordial selection, missing approval and saved Dev choice")

# Real synthetic updater output exercises the pinned phase-only protocol.
worker=tasks.Tasks.__new__(tasks.Tasks)
worker.setup=""
assert worker.update_build([sys.executable,"-c","print('downloading sample.apk'); print('checking sample.apk')"],os.environ.copy())==0
assert worker.setup=="Verifying Roblox"
fake=MagicMock()
process=fake.__enter__.return_value
process.wait.side_effect=[tasks.sp.TimeoutExpired("fixture",300),0]
process.poll.return_value=None
with patch("tasks.sp.Popen",return_value=fake),patch("tasks.threading.Thread"):
    try:worker.update_build(["fixture"],{})
    except tasks.sp.TimeoutExpired:pass
    else:raise AssertionError("setup timeout swallowed")
    process.kill.assert_called_once()
print("PASS real setup phase stream and updater timeout cancellation")

from dependencies import release_asset, official_release_status, RELEASE_REPO, RELEASE_BUNDLE
tag="v0.9d-hotfix7"
origin="https://github.com/"+RELEASE_REPO
asset=dict(name=RELEASE_BUNDLE,state="uploaded",digest="sha256:"+"a"*64,
           browser_download_url=origin+"/releases/download/"+tag+"/"+RELEASE_BUNDLE)
release=dict(tag_name=tag,html_url=origin+"/releases/tag/"+tag,draft=False,prerelease=False,assets=[asset])
assert release_asset(release)==(tag,"a"*64)
for bad in (dict(release,prerelease=True),dict(release,draft=True),dict(release,html_url="https://example.invalid"),
            dict(release,tag_name="../bad"),dict(release,assets=[asset,asset]),
            dict(release,assets=[dict(asset,digest=None)]),dict(release,assets=[dict(asset,state="new")]),
            dict(release,assets=[dict(asset,browser_download_url=asset["browser_download_url"]+"?extra")])):
    try:release_asset(bad)
    except ValueError:pass
    else:raise AssertionError("Accepted non-official metadata")
reg=SimpleNamespace(rows=lambda:{"fixture":dict(ref=catalog.REV_REF,hash="a"*64)})
with patch("subprocess.run",return_value=SimpleNamespace(stdout=catalog.json.dumps([tag,"a"*64]).encode())):
    assert official_release_status(reg).endswith("is registered")
with patch("subprocess.run",side_effect=OSError):
    assert official_release_status(reg).endswith("check unavailable")
print("PASS official release metadata and safe network failure")

from contextlib import contextmanager,nullcontext
from dependencies import set_official_updates,update_official,official_target
import fcntl
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    reg=Registry(root/"catalog")
    sessions=SimpleNamespace(transaction=nullcontext,listing=lambda:["default"],busy=MagicMock(return_value=False))
    records={}
    wrong_arch=False
    revoke=False
    race=False
    @contextmanager
    def stage(path,kind,confirm,replace):
        token=path.parent
        data=dict(kind=kind,ref=catalog.REV_REF,arch="aarch64" if wrong_arch else "x86_64",
                  hash=records["digest"],commit=records["commit"],name="Revolution",auto=False)
        if not confirm(data):
            yield None
            return
        item=token/"verified"
        item.mkdir()
        (item/"payload").write_text(records["digest"])
        if revoke:set_official_updates(reg,False)
        if race:sessions.busy.return_value=True
        yield item,data
    phases=[]
    def run(tag,symbol):
        phases.clear()
        records.update(digest=symbol*64,commit="c"*64)
        return update_official(reg,tag,records["digest"],sessions,phases.append)
    def rejected(tag,symbol):
        try:run(tag,symbol)
        except (ValueError,OSError):pass
        else:raise AssertionError("Expected refusal")
    def rows():
        return {k:v for k,v in reg.rows().items() if v.get("ref")==catalog.REV_REF}
    with patch.object(reg,"stage",side_effect=stage),patch("dependencies.sp.run") as download:
        rejected("v0.9d-hotfix7","a")
        download.assert_not_called()
        set_official_updates(reg,True)
        sessions.busy.return_value=True
        assert "deferred" in run("v0.9d-hotfix7","a")
        assert phases==[]
        download.assert_not_called()
        sessions.busy.return_value=False
        with (reg.root/".official-check.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert "already checking" in run("v0.9d-hotfix7","a")
        download.assert_not_called()
        wrong_arch=True
        rejected("v0.9d-hotfix7","a")
        assert not rows()
        assert len(phases)==2
        wrong_arch=False
        assert run("v0.9d-hotfix7","a").endswith("ready")
        assert len(phases)==3
        key,row=next(iter(rows().items()))
        prior=catalog.deployment(reg.root,key,row)
        assert catalog.approved_revolution(row) and prior.is_dir()
        download.reset_mock()
        assert run("v0.9d-hotfix7","a").endswith("ready")
        download.assert_not_called()
        assert phases==[]
        custom=dict(row,name="Renamed",args=["fixture"],auto=True)
        reg.update_settings(key,custom)
        settings=root/"prefs"
        settings.mkdir()
        (settings/"apps.json").write_text(catalog.json.dumps({key:{"name":"Session override","auto":False}}))
        saved_preferences=(settings/"apps.json").read_bytes()
        with patch.object(reg,"save",side_effect=OSError):
            rejected("v0.9d-hotfix8","b")
        assert rows()=={key:custom} and prior.is_dir()
        revoke=True
        rejected("v0.9d-hotfix8","b")
        assert rows()=={key:custom}
        revoke=False
        set_official_updates(reg,True)
        race=True
        assert "deferred" in run("v0.9d-hotfix8","b")
        assert rows()=={key:custom}
        race=False
        sessions.busy.return_value=False
        assert run("v0.9d-hotfix8","b").endswith("ready")
        updated=rows()[key]
        assert len(rows())==1 and updated["hash"]=="b"*64 and prior.is_dir()
        assert (updated["name"],updated["args"],updated["auto"])==("Renamed",["fixture"],True)
        assert (settings/"apps.json").read_bytes()==saved_preferences
        assert Registry(reg.root,settings).rows()[key]["name"]=="Session override"
        rejected("v0.9d-hotfix7","a")
        # A mutable GitHub release can have different asset bytes at the same tag.
        download.reset_mock()
        installed=catalog.deployment(reg.root,key,updated)
        payload=(installed/"payload").read_bytes()
        approvals=(reg.root/"apps.json").read_bytes()
        policy=(reg.root/"official-updates").read_bytes()
        rejected("v0.9d-hotfix8","e")
        assert run("v0.9d-hotfix8","b").endswith("ready")
        download.assert_not_called()
        assert rows()=={key:updated}
        assert catalog.deployment(reg.root,key,rows()[key])==installed
        assert (installed/"payload").read_bytes()==payload
        assert (reg.root/"apps.json").read_bytes()==approvals
        assert (reg.root/"official-updates").read_bytes()==policy
        assert (settings/"apps.json").read_bytes()==saved_preferences
        print("PASS changed digest at same official tag refused; identical repeat is a no-op")
        reg.approve_revolution(key,catalog.revolution_identity(updated),False)
        assert not catalog.approved_revolution(rows()[key])
        rejected("v0.9d-hotfix9","d")
print("PASS official first install, same-key update, rollback, ABI refusal, idle race, downgrade and revocation")

from io import BytesIO
from dependencies import download_revolution
with tempfile.TemporaryDirectory() as td:
    dest=Path(td)/"bundle"
    fake_http=SimpleNamespace(open=lambda *args,**kwargs:BytesIO(b"altered bundle"))
    with patch("urllib.request.build_opener",return_value=fake_http):
        try:download_revolution("v0.9d-hotfix7","a"*64,dest)
        except ValueError as e:assert "digest mismatch" in str(e)
        else:raise AssertionError("Accepted corrupted download")
print("PASS corrupted official bundle rejected")

with tempfile.TemporaryDirectory() as tmp:
    import json
    import os
    import subprocess
    lab=Path(tmp)
    src=Path(__file__).resolve().parent/"app/src"
    (lab/"options").write_bytes((src/"options").read_bytes())
    (lab/"backend").write_text("exit 0\n")
    flatpak=lab/"flatpak"
    flatpak.write_text("#!/usr/bin/env python3\nimport json,os,sys\n"
                       'print(json.dumps([sys.argv[1:],os.getenv("WEBKIT_DISABLE_DMABUF_RENDERER")]))\n')
    flatpak.chmod(0o700)
    launch=lab/"launch"
    launch.write_text((src/"launch").read_text().replace("/lab/",str(lab)+"/")
                      .replace("/catalog/sober-disabled",str(lab/"sober-disabled")))
    env={"PATH":str(lab)+":/usr/bin:/bin","XDG_RUNTIME_DIR":tmp,"LAB_PRIVATE":"1","DISPLAY":":83"}
    flag="--env=WEBKIT_DISABLE_DMABUF_RENDERER=1"
    for backend in ("kwin","weston","local-weston","xvfb",""):
        for action in ("macro","game","config"):
            args,global_value=json.loads(subprocess.check_output(
                ["bash",str(launch),action],env=dict(env,PRIVATE_BACKEND=backend,TZ="Pacific/Auckland"),text=True))
            assert (flag in args)==(action=="macro" and backend in ("kwin","weston","local-weston"))
            assert global_value is None
            assert ("--env=TZ=Pacific/Auckland" in args)==(action=="macro")
print("PASS session timezone through the Revolution Flatpak launcher and scoped WebKit setting")
