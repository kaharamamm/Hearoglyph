"""The user's own voice through the virtual microphone, with a stand-in microphone that reads a file: mic.py <folder with q1.wav>"""
import os, sys; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import os, subprocess, sys, threading, time, wave, numpy as np
from hearoglyph.assistant import speak as K
S = sys.argv[1]; w = wave.open(S + "/q1.wav"); x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
x = np.interp(np.arange(0, len(x), w.getframerate() / 48000), np.arange(len(x)), x).astype("f"); say = np.zeros(0, "f")
real = K.pyaudio.PyAudio.open
class Mic:
    """Hands out the sound in 20 ms pieces at the real speed, like a device."""
    def __init__(self, got): self.on = True; threading.Thread(target=self.run, args=(got,), daemon=True).start()
    def run(self, got):
        global say; t = time.perf_counter()
        while self.on:
            a, say = say[:960], say[960:]; got(np.repeat(np.concatenate([a, np.zeros(960 - len(a), "f")]), 2).tobytes()); t += .02; time.sleep(max(0, t - time.perf_counter()))
    def close(self): self.on = False
K.pyaudio.PyAudio.open = lambda self, **k: Mic(k["stream_callback"]) if k.get("input") else real(self, **k)
K.inputs = lambda: [("x", {"defaultSampleRate": 48000, "maxInputChannels": 2, "index": 0})]
rec = subprocess.Popen([sys.executable, os.path.dirname(os.path.abspath(__file__)) + "/record_cable.py", S + "/mik.wav", "%.1f" % (3 * len(x) / 48000 + 5)])
o = K.Out(K.cable, lambda: print("hata")); o.mic_on = True; time.sleep(2)
def play():
    global say; say = x.copy(); time.sleep(len(x) / 48000 + .5)
o.mic_free = True; play(); o.mic_free = False; play(); o.mic_free = True; play(); rec.wait()
w = wave.open(S + "/mik.wav"); y = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels())[:, 0] / 32768
q = x[24000:72000]; size = 2 ** 21; c = np.fft.irfft(np.fft.rfft(y, size) * np.conj(np.fft.rfft(q, size)))[:len(y) - len(q)]; found = []
for _ in range(3):          # each place where the sentence is heard, and how alike it is (1 = the same)
    i = int(c.argmax()); z = y[i:i + len(q)]; found.append((round(i / 48000, 2), round(float(c[i] / (np.linalg.norm(z) * np.linalg.norm(q) + 1e-9)), 3))); c[max(0, i - 48000):i + 48000] = -1
print("cumle uzunlugu %.2f" % (len(x) / 48000), "bulundugu yer ve benzerlik (iki kez olmali, arasi %.1f sn):" % (2 * (len(x) / 48000 + .5)), found); os._exit(0)
