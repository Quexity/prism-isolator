"""Require a routed, silent, private graph before exposing the socket to Sober."""
import sys,json
try:
    graph=json.load(sys.stdin)
    props=[o.get("info",{}).get("props",{}) for o in graph]
    sinks=[p.get("node.name") for p in props if p.get("media.class")=="Audio/Sink"]
    ready=any(m.get("key")=="default.audio.sink" and m.get("value",{}).get("name")=="private_output"
              for o in graph for m in o.get("metadata",[]))
    good=ready and sinks==["private_output"] and not any(p.get("media.class")=="Audio/Source" for p in props)
except (ValueError,TypeError,AttributeError):
    good=False
sys.exit(0 if good else 1)
