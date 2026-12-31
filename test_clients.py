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
    assert choice(a)==choice(b)=="sober" and list(available(reg,True))==["sober"]
    assert available(reg,False)=={}
    set_sober(cat,False)
    assert available(reg,True)=={}
    key="a"*32
    row=dict(kind="flatpak",ref=CORDIAL_REF,hash=CORDIAL_DIGEST,commit=CORDIAL_COMMIT,private_network=True,name="Client",auto=False)
    item=home/"item"
    item.mkdir()
    (item/"payload").write_bytes(b"corrupt")
    reg.register(key,item,row)
    (a/"client").write_text(key)
    assert choice(a)==key and choice(b)=="sober" and list(available(reg,False))==[key]
    reg.approve_client(key,False)
    assert not approved(reg.rows()[key]) and available(reg,True)=={}
    try:reg.approve_client(key,True)
    except ValueError:pass
    else:raise AssertionError("accepted changed bundle")
    assert not approved(dict(row,commit="other"))
    assert not approved(dict(row,hash="other"))
    (a/"client").write_text("../../invalid")
    assert choice(a)=="none"
    set_sober(cat,True)
    assert list(available(reg,True))==["sober"]
    assert not (cat/"sober-disabled").exists()
    with patch("dependencies.prompt",side_effect=AssertionError):
        assert "retained" in dependencies.optional_client(home)
    fresh=home/"new"
    with patch("dependencies.prompt",return_value="install"),patch("dependencies.query",return_value=dependencies.RUNTIME),patch("dependencies.download",side_effect=lambda dest:dest.write_bytes(b"corrupt")):
        try:dependencies.optional_client(fresh)
        except ValueError:pass
        else:raise AssertionError("accepted corrupt download")
    assert list(Registry(fresh/"catalog").rows())==["sober"]
print("PASS profile precedence, independent choices, revoked access, corrupted bundles, no silent substitution")
