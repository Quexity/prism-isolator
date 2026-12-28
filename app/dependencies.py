#!/usr/bin/python3
import sys, subprocess as sp
SOBER="org.vinegarhq.Sober"
def output(*args):
    r=sp.run(args,capture_output=True,text=True)
    return r.stdout.strip() if not r.returncode else ""
def sober_scope():
    for scope in ("--system","--user"):
        origin=output("flatpak","info",scope,"--show-origin",SOBER)
        ref=output("flatpak","info",scope,"--show-ref",SOBER)
        if not origin or ref!="app/"+SOBER+"/x86_64/stable": continue
        for row in output("flatpak","remotes",scope,"--columns=name,url").splitlines():
            if row.split()==[origin,"https://dl.flathub.org/repo/"] or row.split()==[origin,"https://flathub.org/repo/"]:
                return scope
    raise RuntimeError("Install org.vinegarhq.Sober stable from https://flathub.org/apps/org.vinegarhq.Sober")
if __name__=="__main__":
    print(sober_scope())
