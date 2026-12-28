"""Going from one section to the other and closing, with the real models: how long, and is anything left behind."""
import os, sys; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import subprocess, threading, time
from hearoglyph import app as A; from hearoglyph.assistant import page as a
A.load_settings = lambda: {"section": "assistant", "tier": "best", "ui": "tr", "top": False}; A.save_settings = lambda s: None       # the person's settings stay as they are
def gpu(): return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=0x08000000).stdout.split()[0])
g0 = gpu(); r = A.App(); r.lower()
def until(what, s=70):
    t = time.time()
    while not what():
        assert time.time() - t < s, "too long"
        r.update(); time.sleep(.01)
    return round(time.time() - t, 1)
def go(f): t = time.time(); f(); return round(time.time() - t, 1)
for n in range(2):
    print("asistan hazir", until(lambda: r.page.talk.ready), "sn, ekran karti +%d MB" % (gpu() - g0)); p, b = r.page.talk.speaker.p, r.page.talk
    print("yaziya gecis", go(r.open_writing), "sn"); assert p.poll() is not None and not b.engine.is_alive() and not any(o.is_alive() for o in b.speaker.outs) and a.E.SENTENCE_END == .8; del p, b
    if n: break
    print("yazi hazir", until(lambda: r.state[0] != "loading"), r.state, "+%d MB" % (gpu() - g0)); assert r.listeners
    print("asistana gecis", go(r.open_assistant), "sn"); assert not r.listeners and a.E.SENTENCE_END == .6
until(lambda: r.state[0] != "loading"); print("kapanis", go(r.quit_app), "sn"); time.sleep(1); print("kalan +%d MB, is parcacigi" % (gpu() - g0), [t.name for t in threading.enumerate()]); print("gecis tamam")
