"""Opens the window without models, checks copying, the switch and every page, and takes pictures into test/shots."""
import os, subprocess, sys, tempfile
from pathlib import Path
T = Path(__file__).resolve().parent
os.environ["HEAROGLYPH_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(T.parent))
import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
from hearoglyph import app as A, download, engine
from PIL import ImageGrab
engine.Engine.run = lambda self: self.quit.wait()
real_missing = download.missing
(T / "shots").mkdir(exist_ok=True)
w = A.App(); w.attributes("-topmost", True)
clip = []
def shot(name, win=None):
    win = win or w
    win.attributes("-topmost", True); win.lift()
    for _ in range(4): win.update(); win.after(60)
    x, y = win.winfo_rootx(), win.winfo_rooty()
    ImageGrab.grab((x, y, x + win.winfo_width(), y + win.winfo_height()), all_screens=True).save(T / "shots" / f"{name}.png")
def give(*e):
    for x in e: w.events.put(x)
    w.page.take_events(); w.update()
def pages(ui):
    en = ui == "en"
    w.ui = ui; w.settings["source"] = "them"
    w.show(A.SetupPage); shot(f"setup-{ui}")
    w.page.running = True; w.page.marks = []; w.page.bar.pack(side="bottom", fill="x", pady=(0, 6)); w.page.got.put((7e8, 47e8)); w.page.take_progress(); shot(f"progress-{ui}")
    w.page.got.put(OSError("getaddrinfo failed")); w.page.take_progress(); assert not w.page.running; shot(f"error-{ui}")
    download.missing = lambda tier: []
    if not w.engine: w.start("best")
    w.show(A.MainPage)
    copy = lambda: str(w.page.copy["state"]); screen = lambda: w.page.text.get("1.0", "end").strip()
    q = "How would you design a cache?" if en else "Bir önbelleği nasıl tasarlarsın?"
    give(("ready", True), ("level", ("them", .4)), ("final", ("them", q, False)), ("live", ("them", "And what if" if en else "Peki ya", False)))
    assert copy() == "disabled"; w.page.copy_question(); assert not clip; shot(f"live-{ui}")
    w.page.copy_question(wait=True); assert not clip          # the shortcut key waits for the text to settle
    give(("final", ("them", "it fails?", False)))
    assert clip.pop() == q + " it fails?" and not w.paragraphs and w.engine.tracks["them"].reset.is_set()
    assert w.page.copy["text"] == w.t("copied") and copy() == "disabled"; shot(f"copied-{ui}")
    give(("final", ("them", "Second.", False))); assert copy() == "normal"; w.page.copy.invoke(); assert clip.pop() == "Second."
    w.page.switch.flip(); assert not w.engine.on.is_set() and w.page.status["text"] == w.t("off")
    w.show(A.HistoryPage); shot(f"history-{ui}")
    f = os.path.join(os.environ["HEAROGLYPH_DATA"], "x.txt"); w.page.write(f); saved = open(f, encoding="utf-8-sig").read()
    assert q in saved and "Second." in saved and w.page.note["text"] == w.t("saved"); w.page._again("Second."); assert clip.pop() == "Second."
    w.show(A.SettingsPage); shot(f"settings-{ui}")
    w.settings["source"] = "both"; w.show(A.MainPage); assert not w.page.switch.on; w.page.switch.flip(); assert w.engine.on.is_set()
    assert set(w.listeners) == {"them", "me"}, w.page.problem
    me = "I would start from how it is read." if en else "Önce nasıl okunduğuna bakardım."
    give(("final", ("them", q, False)), ("final", ("me", me, False)), ("live", ("them", "Why?" if en else "Neden?", False)))
    assert screen() == f"{w.t('them')}: {q}\n\n{w.t('me')}: {me}\n\n{w.t('them')}: " + ("Why?" if en else "Neden?"); shot(f"both-{ui}")
    give(("live", ("them", "", False))); w.page.copy.invoke(); assert clip.pop() == f"{w.t('them')}: {q}\n\n{w.t('me')}: {me}"
    w.settings["source"] = "them"; w.page._devices(); assert set(w.listeners) == {"them"} and not w.engine.tracks["me"].active
    give(("final", ("them", "One", False)), ("live", ("them", "Two", True))); assert screen() == "One\n\nTwo"
    w.page.clear(); give(("live", ("them", "", False)), ("error", "test")); assert "test" in w.page.status["text"]
    w.state = ("ready", True); download.missing = real_missing; w.history.clear()
w.to_clipboard = clip.append  # leave the person's clipboard alone
pages("en"); pages("tr")
if w.keys.start():
    u = ctypes.windll.user32
    for m in (1, 2): u.PostThreadMessageW(w.keys.id, 0x312, m, 0)
    import time; time.sleep(.3); assert w.keys.pressed() == ["copy", "listen"]; w.keys.stop(); assert not w.keys.running(); print("keys ok")
else: print("keys taken by another program")
print("window ok"); w.quit_app()
