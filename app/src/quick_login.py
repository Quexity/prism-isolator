"""One-time help after the trusted first-run Cordial setup opens a window."""
import base64
import fcntl
from pathlib import Path

PENDING="quick-login-pending"
ACK="quick-login-acknowledged"


def mark_pending(directory):
    try:
        if not (directory/ACK).exists():(directory/PENDING).touch()
    except OSError:pass


def is_pending(directory):
    return (directory/PENDING).is_file() and not (directory/ACK).exists()


def reference():
    from gi.repository import Gtk,GdkPixbuf,GLib
    loader=GdkPixbuf.PixbufLoader.new_with_type("png")
    try:
        image=Path(__file__).with_name("quick-login-reference.b64")
        loader.write(base64.b64decode(image.read_bytes()))
        loader.close()
    except (OSError,ValueError,GLib.Error):
        return None
    pix=loader.get_pixbuf()
    if (pix.get_width(),pix.get_height())!=(1366,768):return None
    width=620
    height=round(width*pix.get_height()/pix.get_width())
    picture=Gtk.Image.new_from_pixbuf(pix.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR))
    picture.get_accessible().set_name("Roblox login running in Cordial, with Quick Sign-in circled in red.")
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
    box.add(picture)
    caption=Gtk.Label(label="Roblox login in Cordial")
    caption.get_style_context().add_class("dim-label")
    box.add(caption)
    return box


def show(parent,directory):
    if not is_pending(directory):return False
    from gi.repository import Gtk
    try:lock=(directory/"quick-login-notice.lock").open("a")
    except OSError:return False
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        lock.close()
        return False
    if not is_pending(directory):
        lock.close()
        return False
    window=Gtk.MessageDialog(
        transient_for=parent,destroy_with_parent=True,modal=False,buttons=Gtk.ButtonsType.NONE,
        message_type=Gtk.MessageType.INFO,text="Use Quick Sign-in for Roblox")
    window.format_secondary_text(
        "The normal username and password sign-in does not work in this isolated Cordial setup. "
        "On the Roblox login page, choose Quick Sign-in. "
        "Use a device already signed in to Roblox to approve the login. Keep the code private.")
    picture=reference()
    if picture is not None:window.get_content_area().add(picture)
    window.add_button("Got it",Gtk.ResponseType.OK)
    def dismiss(dialog,response):
        if response in (Gtk.ResponseType.OK,Gtk.ResponseType.DELETE_EVENT):
            try:
                (directory/ACK).touch()
                (directory/PENDING).unlink(missing_ok=True)
            except OSError:pass
        dialog.destroy()
    window.connect("response",dismiss)
    window.connect("destroy",lambda *_:lock.close())
    window.show_all()
    return True
