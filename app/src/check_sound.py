"""Require just the private output and silent virtual input, both routed."""
import sys,json
try:
    graph=json.load(sys.stdin)
    expected={"Audio/Sink":"private_output","Audio/Source":"private_input"}
    nodes=[n["info"]["props"] for n in graph if n.get("type")=="PipeWire:Interface:Node"]
    audio=[(p["media.class"],p.get("node.name")) for p in nodes
           if p.get("media.class","").startswith(("Audio/Sink","Audio/Source"))]
    defaults={m["key"]:m["value"]["name"] for o in graph for m in o.get("metadata",[])
              if m.get("key") in ("default.audio.sink","default.audio.source")}
    good=sorted(audio)==sorted(expected.items()) and defaults=={
        "default.audio.sink":"private_output","default.audio.source":"private_input"}
except (ValueError,TypeError,AttributeError,KeyError):
    good=False
sys.exit(0 if good else 1)
