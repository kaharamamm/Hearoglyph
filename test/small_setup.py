"""Downloads the light tier through the app's own code, interrupting it once, then checks the resampler."""
import os, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearoglyph import download as d, engine as e
import numpy as np
c = threading.Event(); seen = []
def p(a, b):
    seen.append(a)
    if a > 60e6: c.set()
try: d.fetch("light", p, c); print("not interrupted?")
except d.Cancelled: print("interrupted at %.0f MB" % (seen[-1] / 1e6), [f.name for f in (d.DATA / "models/small").iterdir()])
seen2 = []; t = time.time()
d.fetch("light", lambda a, b: seen2.append((a, b)), threading.Event())
print("resumed from %.0f MB, finished %.0f of %.0f MB in %.0f s" % (seen2[0][0] / 1e6, seen2[-1][0] / 1e6, seen2[-1][1] / 1e6, time.time() - t), d.missing("light"))
for rate in (44100, 48000, 96000):
    r = e.Resampler(rate); t = np.arange(rate * 2) / rate
    for f, want in ((440, 1), (6500, 1), (9000, 0), (15000, 0)):
        r = e.Resampler(rate); x = np.sin(2 * np.pi * f * t).astype("f")
        y = np.concatenate([r(b) for b in np.array_split(x, 37)])
        ref = np.sin(2 * np.pi * f * np.arange(len(y)) / 16000) * want
        print(rate, f, len(y), "max error %.5f" % np.abs(y - ref)[400:-400].max())
print("NVIDIA GB %.1f" % d.nvidia_memory(), d.recommended(d.nvidia_memory()), {k: d.size(k) // 10**6 for k in d.TIERS})
