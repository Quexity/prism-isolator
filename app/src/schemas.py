"""Preflight the exact GLib schema sets accessible inside Bubblewrap."""
import os,sys
from pathlib import Path
REQUIRED={
 "org.mate.peripherals-mouse":"mouse-schema",
 "org.mate.interface":"desktop-schemas",
 "org.mate.applications-terminal":"desktop-schemas",
 **{"org.mate.Marco."+s:"marco-schemas" for s in ("general","workspace-names","global-keybindings","keybinding-commands","window-keybindings")}
}
def missing(private=None,system=Path("/usr/share/glib-2.0/schemas")):
    from gi.repository import Gio,GLib
    source=None
    for p in (system,private):
        if not p or not (p/"gschemas.compiled").is_file(): continue
        try: source=Gio.SettingsSchemaSource.new_from_directory(str(p),source,False)
        except GLib.Error: continue
    return [k for k in REQUIRED if not source or not source.lookup(k,True)]
if __name__=="__main__":
    bad=missing(Path("/ri-schemas"))
    if bad: sys.exit("Missing Marco settings inside the sandbox: "+", ".join(bad)+". Run the installer --check or --local-schemas.")
    print("Marco settings schemas verified")

