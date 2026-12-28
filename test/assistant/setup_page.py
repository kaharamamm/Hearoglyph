"""The set-up page in every state, both languages, without installing anything: setup_page.py <empty folder>"""
import os, sys; S = sys.argv[1]; os.environ["HEAROGLYPH_DATA"] = S + "/data"; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import ctypes, time; from PIL import ImageGrab, Image
ctypes.windll.shcore.SetProcessDpiAwareness(1)
from hearoglyph import app as A, assistant, download; from hearoglyph.assistant import setup as U
import hearoglyph.assistant.page as page
A.App.start = lambda self, tier: self.show(A.SetupPage)
r = A.App(); r.attributes("-topmost", True); r.attributes("-disabled", True); out = []
def run(s):
    e = time.time() + s
    while time.time() < e: r.update(); time.sleep(.01)
class Fake:
    def __init__(self, *s): self.state = s
    def stop(self): pass
def shot(state=None):
    if state: r.installer = Fake(*state)
    run(1.2); r.attributes("-topmost", True); r.lift(); run(.3); x, y = r.winfo_rootx(), r.winfo_rooty(); out.append(ImageGrab.grab((x, y, x + r.winfo_width(), y + r.winfo_height()), all_screens=True))
for ui in ("en", "tr"):
    r.ui = ui; r.installer = None; r.show(A.SetupPage); U.signed_in = lambda: False; r.open_assistant(); P = r.page; assert type(P) is U.AssistantSetup and r.sections.winfo_manager()
    for b in r.section_buttons: r.section_buttons[b].config(text=r.t("section_" + b))
    P.who.set("Deniz"); shot(); assert str(P.go["text"]) == U.t("set_install") and P.left
    shot(("get", 3.1e9, 7.4e9)); assert str(P.go["text"]) == U.t("set_stop")
    shot(("error", "getaddrinfo failed")); assert str(P.go["text"]) == U.t("set_install")
    r.installer = None; keep = U.tool_ready, U.needed, U.os.path.exists; U.tool_ready = lambda: True; U.needed = lambda: []; U.VOICE = __file__; P.account = True; P.look(); shot()
    assert str(P.go["state"]) == "normal" and str(P.go["text"]) == U.t("set_start"); U.tool_ready, U.needed, _ = keep; U.VOICE = S + "/none"
assert assistant.load()["name"] == "Deniz"
W, h = out[0].size; o = Image.new("RGB", (2 * W + 16, 4 * h + 48), "white")
for i, x in enumerate(out): o.paste(x, ((i // 4) * (W + 16), (i % 4) * (h + 16)))
o.save(S + "/setup.png"); out[0].save(S + "/one.png"); r.quit_app(); print("setup page ok")
