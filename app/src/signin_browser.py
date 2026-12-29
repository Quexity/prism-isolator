"""Single-use Revolution browser handoff. Never receives a guest URL or port."""
import os, re, secrets, socket, threading, time
from urllib.parse import quote, parse_qsl

ORIGIN="https://dashboard.revolutionmacro.com"
LIMIT=120

class Return:
    def __init__(self):
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1",0))
        self.sock.listen(4)
        self.sock.settimeout(.25)
        self.host="127.0.0.1:"+str(self.sock.getsockname()[1])
        # The dashboard accepts exactly /callback and sets sessionId with
        # URL.searchParams.set. Put the capability in a separate parameter.
        self.path="/callback"
        self.state=secrets.token_urlsafe(32)
        self.rejected=False
        self.deadline=time.monotonic()+LIMIT
        self.used=False

    def address(self):
        return ORIGIN+"/login?clientCallback="+quote("http://"+self.host+self.path+"?ri_state="+self.state,safe="")

    def close(self):
        self.used=True
        self.sock.close()

    def parse(self,request):
        if self.used or time.monotonic()>=self.deadline: return
        if not request.endswith(b"\r\n\r\n") or len(request)>12288: return
        line,*headers=request[:-4].decode("ascii").split("\r\n")
        fields={}
        for h in headers:
            k,sep,v=h.partition(":")
            k=k.lower()
            if not sep or not re.fullmatch("[a-z0-9-]+",k) or k in fields: return
            fields[k]=v.strip()
        if fields.get("host")!=self.host or fields.get("content-length","0")!="0" or "transfer-encoding" in fields: return
        if fields.get("sec-fetch-mode","navigate")!="navigate" or fields.get("sec-fetch-dest","document")!="document": return
        # Top-level cross-origin GET navigations can omit Origin and Referer.
        # Neither replaces the mandatory per-request state. Reject foreign headers.
        if fields.get("origin",ORIGIN)!=ORIGIN: return
        if "referer" in fields and not fields["referer"].startswith(ORIGIN+"/"): return
        m=re.fullmatch(r"GET /callback[?]([A-Za-z0-9._~%&=-]{1,1800}) HTTP/1[.]1",line)
        if not m: return
        try:
            pairs=parse_qsl(m[1],strict_parsing=True,max_num_fields=2,keep_blank_values=True,encoding="ascii",errors="strict")
        except (ValueError,UnicodeError): return
        args=dict(pairs)
        if set(args)!={"ri_state","sessionId"}: return
        if not secrets.compare_digest(args["ri_state"],self.state): return
        value=args["sessionId"]
        if not re.fullmatch("[A-Za-z0-9._~+/=-]{8,512}",value): return
        self.used=True
        return value

    def wait(self):
        try:
            while not self.used and time.monotonic()<self.deadline:
                try: client,_=self.sock.accept()
                except socket.timeout: continue
                with client:
                    try:
                        request=b""
                        end=time.monotonic()+2
                        while len(request)<=12288 and b"\r\n\r\n" not in request:
                            client.settimeout(max(.01,end-time.monotonic()))
                            data=client.recv(4096)
                            if not data or time.monotonic()>end: break
                            request+=data
                        value=self.parse(request)
                        if not value and request.startswith(b"GET /callback?"): self.rejected=True
                        status=b"200 OK" if value else b"400 Bad Request"
                        body=(b"Return to Revolution Macro to check sign-in." if value else b"Invalid or expired request.")
                        try:
                            client.sendall(b"HTTP/1.1 "+status+b"\r\nContent-Type: text/plain\r\nConnection: close\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nContent-Security-Policy: default-src 'none'\r\n\r\n"+body)
                        except OSError: pass
                        if value: return value
                    except (UnicodeError,OSError): pass
        except OSError: pass
        finally: self.close()

def portal(url):
    from gi.repository import Gio,GLib
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    bus.call_sync("org.freedesktop.portal.Desktop","/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.OpenURI","OpenURI",GLib.Variant("(ssa{sv})",("",url,{})),
        GLib.VariantType.new("(o)"),Gio.DBusCallFlags.NONE,5000,None)

class Login:
    def __init__(self,win,send,notify):
        self.win,self.send,self.notify=win,send,notify
        self.current=self.dialog=self.pending=None

    def cancel(self):
        if self.dialog: self.dialog.destroy()
        if self.current: self.current.close()
        self.dialog=self.current=self.pending=None

    def abort(self):
        key=self.pending
        self.cancel()
        if key:
            try: self.send("login "+key+" -")
            except (ValueError,OSError): pass
            self.notify("Sign-in cancelled")

    def show(self,key):
        from gi.repository import Gtk,GLib
        if self.pending or not re.fullmatch("[0-9a-f]{32}",key): return
        self.pending=key
        d=self.dialog=Gtk.MessageDialog(transient_for=self.win,modal=True,buttons=Gtk.ButtonsType.CANCEL,
            message_type=Gtk.MessageType.QUESTION,text="Sign in to Revolution Macro in your browser?")
        d.format_secondary_text("Only continue if you just clicked Sign In in this session. Open dashboard.revolutionmacro.com and return one sign-in result to this private Revolution window. The local callback expires in two minutes.")
        d.add_button("Open browser",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        def finish(value=None):
            if self.pending!=key: return False
            if value:
                outcome="Browser returned · checking Revolution"
                event="response accepted"
            elif self.current:
                if self.current.rejected:
                    outcome="Return rejected · retry Sign In"
                    event="return rejected"
                else:
                    outcome="No browser return · retry Sign In"
                    event="no browser return"
            else:
                outcome="Sign-in cancelled"
                event="cancelled"
            self.cancel()
            try: self.send("login "+key+" "+(value or "-"))
            except (OSError,ValueError):
                outcome="Private session unavailable"
                event="session unavailable"
            print("Revolution sign-in:",event,flush=True)
            self.notify(outcome)
            return False
        def answer(_,response):
            if self.dialog!=d: return
            self.dialog=None
            d.destroy()
            if response!=Gtk.ResponseType.OK: return finish()
            try:
                listener=self.current=Return()
                portal(listener.address())
                def poll(): GLib.idle_add(finish,listener.wait())
                threading.Thread(target=poll,daemon=True).start()
                print("Revolution sign-in: waiting for browser",flush=True)
                self.notify("Waiting for Revolution sign-in")
            except Exception:
                self.abort()
                print("Revolution sign-in: browser unavailable",flush=True)
                self.notify("Could not open the desktop browser")
        def expire():
            if self.dialog==d: finish()
            return False
        d.connect("response",answer)
        GLib.timeout_add_seconds(25,expire)
        d.show_all()

