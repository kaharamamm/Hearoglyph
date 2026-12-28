"""Pictures of every page of the assistant, with made-up content: pictures.py <empty folder> en|tr"""
import os, sys; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import time, ctypes; L = sys.argv[2]; en = L == "en"
from hearoglyph import app as A; from hearoglyph.assistant import page as a
A.load_settings = lambda: {"section": "assistant", "tier": "best", "ui": L, "top": False}; A.save_settings = lambda s: None       # the person's settings stay as they are
from PIL import ImageGrab, Image
ctypes.windll.shcore.SetProcessDpiAwareness(1); a.keep = lambda **k: None; a.load = lambda: {"name": "Deniz"}
r = A.App(); r.attributes("-topmost", True); r.attributes("-disabled", True); w = r.page; k = w.talk; S = []
def run(s):
    t = time.time()
    while time.time() - t < s: r.update(); time.sleep(.01)
def shot():
    if w.winfo_exists(): run(.3)
    else: [(r.update(), time.sleep(.01)) for _ in range(30)]
    x, y = r.winfo_rootx(), r.winfo_rooty(); S.append(ImageGrab.grab((x, y, x + r.winfo_width(), y + r.winfo_height()), all_screens=True))
run(1.5)
k.look = lambda: None; k.on = True; k.ready = True; k.speaker.ready = True
k.progs = {"discord": {"name": "Discord", "pid": 1, "peak": .2, "browser": False}, "chrome": {"name": "Chrome", "pid": 2, "peak": 0, "browser": True}}; k.call = "discord"
T = ("I'd like to return what I bought last week. Do I have to pay for it?", "I don't know that, to be honest. I'll ask Deniz and let you know, all right?", "One second, let me look", "Sure. And are you open tomorrow?", "I don't know our opening hours. I'll ask Deniz and call you right back. Which number is best?",
     "Can I pay in instalments?", "Do you deliver on Saturdays?", "Where is your shop?", "We only sell online.", "No cash on delivery. Bank transfer and cards are fine.") if en else \
    ("Geçen hafta aldığım ürünü iade etmek istiyorum, ücretli mi?", "Onu bilmiyorum açıkçası. Deniz'e sorup size haber vereyim, olur mu?", "Bir saniye, bakıyorum", "Olur, peki yarın açık mısınız?", "Çalışma saatlerini bilmiyorum, Deniz'e sorup hemen döneyim. Sizi hangi numaradan arayalım?",
     "Taksit yapıyor musunuz?", "Cumartesi teslimat var mı?", "Mağazanız nerede?", "Yalnız internetten satıyoruz.", "Kapıda ödeme yok, havale ve kart olur.")
for v in (("me", a.words.opening(), ""), ("them", T[0], ""), ("me", T[1], a.t("not_known"))): w.hear("line", v)
k.mode = "self"; k.live = T[2]; w.hear("live", k.live); w.state_changed(); shot()
k.live = ""; w.hear("line", ("them", T[3], "")); k.mode = "ask"; k.draft = "x"; w.hear("draft", T[4]); w.state_changed(); shot()
w.show("who"); shot(); w.show("voice"); shot()
B = a.knowledge; B.DIR, B.OPEN = sys.argv[1] + "/knowledge", sys.argv[1] + "/unanswered.txt"
import sample_files; sample_files.make(sys.argv[1] + "/asil"); os.makedirs(B.DIR, exist_ok=True)
import shutil; [shutil.copyfile(sys.argv[1] + "/asil/" + n, B.DIR + "/" + (m if en else n)) for n, m in (("iade-kosullari.docx", "returns.docx"), ("urunler-ve-fiyatlar.xlsx", "products-and-prices.xlsx"))]
B._keep([*T[5:8]]); B.answer(T[7], T[8]); w.show("know"); shot()
w._edit(None, T[9], T[5]); shot()
W, h = S[0].size; o = Image.new("RGB", (2 * W + 16, 3 * h + 32), "white")
for i, x in enumerate(S): o.paste(x, ((i % 2) * (W + 16), (i // 2) * (h + 16)))
o.save(sys.argv[1] + "/all.png"); [x.save(sys.argv[1] + "/%d.png" % i) for i, x in enumerate(S)]; w.show("talk"); r.engine = type("Engine", (), {"tier": "best", "is_alive": lambda s: False, "quit": __import__("threading").Event()})(); r.show(A.SettingsPage); S.clear(); shot(); S[0].save(sys.argv[1] + "/settings.png"); r.quit_app()
