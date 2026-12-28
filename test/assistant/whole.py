"""The whole way with real sound; run with pythonw: whole.py <folder with q0-q4.wav from questions.py>"""
import os, sys; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import time, subprocess
S = sys.argv[1]; sys.stdout = sys.stderr = open(S + "/log.txt", "w", encoding="utf8", buffering=1)
from hearoglyph import app as A; from hearoglyph.assistant import page as a
A.load_settings = lambda: {"section": "assistant", "tier": "best", "ui": "tr", "top": False}; A.save_settings = lambda s: None       # the person's settings stay as they are
a.keep = lambda **k: None; B = a.knowledge; B.DIR, B.OPEN = S + "/knowledge", S + "/unanswered.txt"; import sample_files; sample_files.make(S + "/asil")
[B.add(S + "/asil/" + n) for n in os.listdir(S + "/asil")]; t0 = time.time(); out = next(n for n, _ in a.speak.outputs() if "Steam" in n); a.load = lambda: {"output": out, "name": "Deniz"}; r = A.App(); w = r.page; k = w.talk; r.geometry("+40+40"); r.lower()
old, put = w.hear, k.put
def hear(kind, v):
    if kind in ("line", "error"): print("%.2f" % time.time(), kind, v)
    old(kind, v)
k.tell = hear
def seen(kind, v=None):
    if kind in ("first", "words"): print("%.2f" % time.time(), kind, v)
    put(kind, v)
k.speaker.event = seen; k.put = seen; k.engine.event = seen
def run(s, until=lambda: False):
    t = time.time()
    while time.time() - t < s and not until(): w.update(); time.sleep(.005)
run(100, lambda: k.ready); print("hazir %.1f s" % (time.time() - t0)); k.mode = "self"; k.source = "python"; k.think("(deneme) [quiet] yaz."); run(6); rec = subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "python.exe"), ROOT + "/test/assistant/record_cable.py", S + "/karsi.wav", "72"], creationflags=0x08000000)
p = subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "python.exe"), ROOT + "/test/assistant/whole_player.py", S], creationflags=0x08000000)
run(.8); k.switch(True); run(75, lambda: p.poll() is not None); print("dinlenen", k.heard_name(), k.following, "tap hatasi", k.tap and k.tap.error); run(4); print("cevapsiz", B.unanswered()); rec.wait(); r.quit_app(); print('kapandi')
