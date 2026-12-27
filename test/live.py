"""Plays test speech into a silent virtual output, listens to it, feeds a second voice as the microphone, prints text and delays."""
import sys, threading, time, wave
from pathlib import Path
T = Path(__file__).resolve().parent; sys.path.insert(0, str(T.parent))
from hearoglyph import engine as E
import numpy as np, pyaudiowpatch as P
TIER = sys.argv[1] if len(sys.argv) > 1 else "best"; OUT = "Steam Streaming Speakers"
def read(n, rate):
    with wave.open(str(T / n)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype("f") / 32768; r = w.getframerate()
    x = np.trim_zeros(np.where(abs(x) < .003, 0, x)); return np.interp(np.arange(0, len(x), r / rate), np.arange(len(x)), x).astype("f")
ev = []; t0 = time.perf_counter()
e = E.Engine(TIER, lambda k, v: ev.append((time.perf_counter(), k, v))); e.languages = ["tr", "en"]; e.start()
while not any(k in ("ready", "error") for _, k, _ in ev): time.sleep(.05)
print(TIER, "loaded in %.1f s" % (time.perf_counter() - t0), [x[1:] for x in ev if x[1] in ("ready", "error")])
dev = next(d for n, d in E.devices() if OUT in n); l = E.Listener(dev, e.tracks["them"].queue); e.tracks["them"].active = True
p = P.PyAudio(); api = p.get_host_api_info_by_type(P.paWASAPI)["index"]
to = next(d for d in (p.get_device_info_by_index(i) for i in range(p.get_device_count())) if OUT in d["name"] and d["hostApi"] == api and d["maxOutputChannels"])
s = p.open(format=P.paFloat32, channels=2, rate=48000, output=True, output_device_index=to["index"])
play = lambda n: s.write(np.repeat(read(n, 48000), 2).tobytes())
def finals(since): return [("%+.1f" % (t - end), *v) for t, k, v in ev if k == "final" and t > since]
a = time.perf_counter(); play("tr1.wav"); end = time.perf_counter(); time.sleep(4); print("them:", finals(a))
def mic():
    x = read("en1.wav", 16000)
    for c in np.array_split(x, len(x) // 800): e.tracks["me"].queue.put(c); time.sleep(.05)
e.tracks["me"].active = True; a = time.perf_counter(); m = threading.Thread(target=mic); m.start(); play("tr2.wav"); end = time.perf_counter(); m.join(); time.sleep(6 if TIER != "light" else 11)
print("both at once:", *finals(a), sep="\n  "); e.tracks["me"].active = False
play("tr1.wav"); e.reset(); a = time.perf_counter(); end = a; time.sleep(3); print("after clearing (empty):", finals(a))
e.on.clear(); time.sleep(.2); a = time.perf_counter(); play("tr2.wav"); time.sleep(1); print("switched off (empty):", finals(a)); e.on.set()
mics = E.devices(True); q = E.queue.Queue()
if mics:
    x = E.Listener(mics[0][1], q); time.sleep(1); x.close(); print("microphone opens, samples in 1 s:", sum(len(q.get()) for _ in range(q.qsize())))  # counted, not looked at
v = {f: [s for g, s in e.times if g == f] for f in (False, True)}
print("live %.2f s, final mean %.2f max %.2f s; errors:" % (np.mean(v[False]), np.mean(v[True]), max(v[True])), [x for x in ev if x[1] == "error"])
e.quit.set(); s.close(); l.close(); p.terminate()
