"""One-time help after the trusted first-run Cordial setup opens a window."""
import fcntl

PENDING="quick-login-pending"
ACK="quick-login-acknowledged"


def mark_pending(directory):
    try:
        if not (directory/ACK).exists():(directory/PENDING).touch()
    except OSError:pass


def is_pending(directory):
    return (directory/PENDING).is_file() and not (directory/ACK).exists()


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
        message_type=Gtk.MessageType.INFO,text="Use Quick Log In for Roblox")
    window.format_secondary_text(
        "The normal username and password sign-in does not work in this isolated Cordial setup. "
        "On the Roblox login page, choose Quick Log In (sometimes labelled Log In with Another Device). "
        "Use a device already signed in to Roblox to approve the login. Keep the code private.")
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
