import hashlib, subprocess as sp, time
from PIL import ImageGrab
def xd(*args):
    return sp.check_output(["xdotool",*args],text=True).strip()
target=xd("search","--onlyvisible","--name","^glxgears$").splitlines()[0]
while True:
    if xd("getwindowfocus")!=target: break
    im=ImageGrab.grab(xdisplay=":83").crop((200,210,620,430))
    print("focused-sample",hashlib.sha256(im.tobytes()).hexdigest()[:12],flush=True)
    time.sleep(.15)
