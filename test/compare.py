"""Word error rate of a model on real speech (FLEURS): python test/compare.py MODEL cuda|cpu CLIPS_PER_LANGUAGE"""
import json, re, subprocess, sys, unicodedata
from pathlib import Path
T = Path(__file__).resolve().parent; sys.path.insert(0, str(T.parent))
from hearoglyph import engine
import numpy as np
from faster_whisper import WhisperModel
name, dev, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
def plain(s, lang):
    s = s.replace("I", "ı").replace("İ", "i") if lang == "tr" else s
    s = unicodedata.normalize("NFKC", s.lower()).replace("'", "").replace("’", "")
    return re.sub(r"[^\w\s]", " ", s).split()
def distance(a, b):
    s = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        o, s[0] = s[0], i
        for j, y in enumerate(b, 1): o, s[j] = s[j], min(s[j] + 1, s[j-1] + 1, o + (x != y))
    return s[-1]
def noisy(x):  # narrow band + 10 dB noise, like a poor call
    r = engine.Resampler(16000); f = np.fft.rfft(x); f[np.fft.rfftfreq(len(x), 1/16000) > 3800] = 0
    y = np.fft.irfft(f, len(x)); g = np.random.default_rng(1).normal(0, 1, len(y))
    return (y + g * np.sqrt((y**2).mean() / 10)).astype("f")
e = engine.Engine("best", lambda *_: None); e.languages = ["tr", "en"]
e.live_model = e.final_model = WhisperModel(str(engine.DATA / "models" / name), device=dev, compute_type="int8" if dev == "cpu" else "int8_float16", cpu_threads=8 if dev == "cpu" else 0)
total, live = {}, []
clips = json.loads((T / "clips/liste.json").read_text(encoding="utf8"))
for f, lang, right in [c for l in ("tr", "en") for c in [x for x in clips if x[1] == l][:count]]:
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(T / "clips" / f), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout, "f")
    for how, s in (("clean", x), ("noisy", noisy(x))):
        a, b = plain(right, lang), plain(e.write(s, True), lang)
        t = total.setdefault((lang, how), [0, 0]); t[0] += distance(a, b); t[1] += len(a)
    if len(live) < 6: e.write(x[:80000], False); live.append(e.times[-1][1])
v = [s for f, s in e.times if f]
print(name, dev, {" ".join(k): f"{100*a/b:.1f}% of {b}" for k, (a, b) in total.items()}, "final mean %.2f max %.2f s, live %.2f s" % (np.mean(v), max(v), np.mean(live)))
