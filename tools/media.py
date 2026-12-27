"""README pictures and GIF from the running app: real speech through a silent virtual output, the real models. Clipboard untouched."""
import ctypes, os, subprocess, sys, tempfile, threading, time, wave
from pathlib import Path
R = Path(__file__).resolve().parent.parent; W = R / "build/media"; OUT = R / "docs/media"; sys.path.insert(0, str(R))
ctypes.windll.shcore.SetProcessDpiAwareness(1)
from hearoglyph import app as A, download, engine as E, paths
import numpy as np, pyaudiowpatch as P
from PIL import Image, ImageDraw, ImageFont, ImageGrab
OUTPUT = "Steam Streaming Speakers"; V = paths.VERSION
A.load_settings = lambda: {"ui": "en", "tier": "best", "speech": "tr+en", "top": True}; A.save_settings = lambda s: None
real = E.devices
E.devices = lambda mic=False: [("Microphone" if mic else "Speakers", next(d for n, d in real(mic) if mic or OUTPUT in n))]
A.tk.Tk.winfo_fpixels = (lambda f: lambda self, n: f(self, n) * 1.5)(A.tk.Tk.winfo_fpixels)  # sharp pictures: drawn at 150 %
w = A.App(); w.tk.call("tk", "scaling", w.scale * 96 / 72); w.to_clipboard = lambda t: None; w.show(A.MainPage); w.update(); w.attributes("-disabled", True)  # nobody clicks into the pictures
def pump(s, frames=None):
    end = time.perf_counter() + s; nxt = 0
    while (n := time.perf_counter()) < end:
        w.update()
        if frames is not None and n >= nxt: frames.append(grab()); nxt = n + .1
        time.sleep(.01)
def grab():
    x, y = w.winfo_rootx(), w.winfo_rooty()
    return ImageGrab.grab((x, y, x + w.winfo_width(), y + w.winfo_height()), all_screens=True)
def save(name): pump(.3); grab().save(OUT / f"hearoglyph-{name}-v{V}.png", optimize=True)
def read(n, rate):
    with wave.open(str(W / n)) as f: x = np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32768; r = f.getframerate()
    x = np.trim_zeros(np.where(abs(x) < .003, 0, x)); return np.interp(np.arange(0, len(x), r / rate), np.arange(len(x)), x).astype("f")
p = P.PyAudio(); api = p.get_host_api_info_by_type(P.paWASAPI)["index"]
to = next(d for d in map(p.get_device_info_by_index, range(p.get_device_count())) if OUTPUT in d["name"] and d["hostApi"] == api and d["maxOutputChannels"])
s = p.open(format=P.paFloat32, channels=2, rate=48000, output=True, output_device_index=to["index"])
def play(*names):
    for n in names: s.write(np.repeat(np.append(read(n, 48000), np.zeros(9600, "f")), 2).tobytes())
def say(*names, frames=None):
    t = threading.Thread(target=play, args=names); t.start()
    while t.is_alive(): pump(.1, frames)
def settle(frames=None, most=12):
    end = time.perf_counter() + most; pump(.8, frames)
    while time.perf_counter() < end and (w.live or not w.paragraphs): pump(.1, frames)
while w.state[0] == "loading": pump(.1)
print(w.state); pump(1)
frames = []; pump(.6, frames); say("q1.wav", frames=frames); settle(frames); pump(1.3, frames); print(w.paragraphs)
w.page.copy.state(["pressed"]); pump(.25, frames); w.page.copy.state(["!pressed"]); w.page.copy.invoke(); pump(1.8, frames)
fr = W / "f"; fr.mkdir(exist_ok=True); [x.unlink() for x in fr.glob("*.png")]
for i, f in enumerate(frames): f.save(fr / f"{i:03}.png")
print(len(frames), "frames")
say("q2.wav"); settle(); w.page.copy.invoke(); pump(.5)
w.settings["source"] = "both"; w.show(A.MainPage); pump(.5)
w.unplug("me"); me = w.engine.tracks["me"]; me.active = True   # the room is not recorded: a test voice stands in for the microphone
say("q1.wav"); settle(); pump(2.5)
for c in np.array_split(x := read("a1.wav", 16000), len(x) // 800): me.queue.put(c); pump(.05)
pump(.8); settle(); pump(3)
t = threading.Thread(target=play, args=("q2.wav",)); t.start(); pump(1.9); grab().save(OUT / f"hearoglyph-both-sides-v{V}.png", optimize=True)
while t.is_alive(): pump(.1)
settle(); print(w.paragraphs)
w.show(A.HistoryPage); save("history"); w.show(A.SetupPage); save("setup")
w.quit_app(); s.close(); p.terminate()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "10", "-i", str(fr / "%03d.png"), "-vf", "scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none", str(OUT / f"hearoglyph-copy-a-question-v{V}.gif")], check=True)
# the hero: the icon, the name and the real window
F = lambda n, b="": ImageFont.truetype(f"segoeui{b}.ttf", n)
win = Image.open(OUT / f"hearoglyph-both-sides-v{V}.png").convert("RGB"); H = Image.new("RGB", (1600, 900), "#16191b"); d = ImageDraw.Draw(H)
m = Image.new("L", win.size); ImageDraw.Draw(m).rounded_rectangle((0, 0, win.width - 1, win.height - 1), 14, fill=255)
d.rounded_rectangle((1600 - win.width - 62, 58, 1600 - 58, 62 + win.height), 16, fill="#3a4045"); H.paste(win, (1600 - win.width - 60, 60), m)
ic = Image.open(R / "assets/hearoglyph-1024.png").resize((190, 190), Image.LANCZOS); H.paste(ic, (70, 180), ic)
d.text((70, 400), "Hearoglyph", font=F(82, "sb" if (Path("C:/Windows/Fonts/segoeuisb.ttf")).exists() else ""), fill="#eceae4")
d.multiline_text((74, 525), "What people say,\nas text you can copy.", font=F(42), fill="#dca544", spacing=10)
d.multiline_text((74, 665), "Live. On your own computer.", font=F(30), fill="#9aa0a3")
H.save(OUT / f"hearoglyph-hero-v{V}.png", optimize=True)
