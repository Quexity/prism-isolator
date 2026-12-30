#!/usr/bin/python3
import sys, subprocess as sp
SOBER="org.vinegarhq.Sober"
import os
REF="app/"+SOBER+"/x86_64/stable"
URLS=("https://dl.flathub.org/repo/","https://flathub.org/repo/")
SOURCE="https://flathub.org/repo/flathub.flatpakrepo"

def query(*args,optional=False):
    try:
        p=sp.run(["flatpak",*args],stdin=sp.DEVNULL,capture_output=True,text=True,
                 env=dict(os.environ,LC_ALL="C"),timeout=20)
    except (OSError,sp.TimeoutExpired) as e:raise RuntimeError("Cannot inspect Flatpak. Check your installation.") from e
    if p.returncode and not optional:raise RuntimeError("Flatpak inspection failed. No automatic installation attempted.")
    return p.stdout.strip() if not p.returncode else ""

def official(scope,name):
    rows=[s.split() for s in query("remotes",scope,"--columns=name,url,options").splitlines()]
    matches=[r for r in rows if r and r[0]==name]
    if not matches:return False
    if len(matches)!=1 or len(matches[0])<2 or matches[0][1] not in URLS or any(
            x in " ".join(matches[0][2:]) for x in ("no-gpg-verify","disabled")):
        raise RuntimeError("Conflicting or unverified Flatpak remote. Check its URL and signature settings. Left unchanged.")
    return True

class Missing(RuntimeError):pass

def sober_scope():
    found=False
    for scope in ("--system","--user"):
        if SOBER not in query("list",scope,"--app","--columns=application").splitlines():continue
        found=True
        origin=query("info",scope,"--show-origin",REF,optional=True)
        if origin and query("info",scope,"--show-ref",REF,optional=True)==REF and official(scope,origin):
            return scope
    if found:raise RuntimeError("Existing Sober is not verified as stable x86_64 from Flathub. Left unchanged.")
    raise Missing("Missing stable org.vinegarhq.Sober. Run this installer interactively or install Sober from Flathub.")

def approve(label,description):
    from installer_ui import interactive,read,TITLE,EDITION
    if interactive():
        print(description)
        if label=="Install Sober":print("Type skip to continue with Sober disabled.")
        answer=read(label+"? [y/N] ")
        if label=="Install Sober" and answer=="skip":return False
        ok=answer in ("yes","y")
    else:
        hint="Sober needs separate approval. Rerun in a terminal or GTK desktop, or install stable org.vinegarhq.Sober from Flathub first."
        if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):raise SystemExit(hint)
        try:
            import gi
            gi.require_version("Gtk","3.0")
            from gi.repository import Gtk
            if not Gtk.init_check([])[0]:raise RuntimeError()
        except (ValueError,ImportError,RuntimeError):raise SystemExit(hint)
        d=Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.NONE,text=label+"?")
        d.set_title(TITLE+" · "+EDITION+" · "+label)
        d.format_secondary_text(description)
        cancel=d.add_button("Cancel",Gtk.ResponseType.CANCEL)
        if label=="Install Sober":d.add_button("Continue without Sober",11)
        d.add_button(label,Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        cancel.grab_focus()
        try:
            value=d.run()
            if value==11 and label=="Install Sober":return False
            ok=value==Gtk.ResponseType.OK
        finally:d.destroy()
    if not ok:raise SystemExit("Dependency setup cancelled. No Flatpak changes made.")
    return True

def change(*args):
    try:
        sp.run(["flatpak",*args],stdin=sp.DEVNULL,timeout=900,check=True)
    except (OSError,sp.SubprocessError) as e:
        raise RuntimeError("Flatpak "+args[0]+" failed. Check Flathub connectivity and user remotes. Any approved remote already added is kept.") from e

def ensure(check=False):
    try:return sober_scope()
    except Missing:
        if check:raise
    add=not official("--user","flathub")
    if not approve("Install Sober","Sober is the default client. Install stable org.vinegarhq.Sober (x86_64). Download and install it and required runtimes from official Flathub for your user account? It will remain installed if the launcher is removed."):return "disabled"
    if add:
        approve("Add Flathub","Also add the official Flathub remote named flathub for your user account? It will remain available for other Flatpak installs.\n\n"+SOURCE)
    # Recheck after all prompts, before either write. Never replace an existing app.
    try:return sober_scope()
    except Missing:pass
    if add and not official("--user","flathub"):
        change("remote-add","--user","--from","flathub",SOURCE)
    if not official("--user","flathub"):raise RuntimeError("Official user Flathub remote unavailable. Sober was not installed.")
    change("install","--user","--noninteractive","--assumeyes","flathub",REF)
    scope=sober_scope()
    if scope!="--user":raise RuntimeError("Could not verify the new user installation.")
    print("Sober installed and verified on Flathub.")
    return scope

if __name__=="__main__":print(sober_scope())
