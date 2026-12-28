"""Speaks sentences: hands them to the voice helper and plays what comes back on the chosen output."""
import collections, json, os, struct, subprocess, threading, time
import numpy as np
import pyaudiowpatch as pyaudio

from . import FILES, VOICE, tool
HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice", "helper.py")
RATE = 24000
STEP = 960                 # 20 ms at 48 kHz
ZERO = np.zeros(STEP, "f")
SOUND = threading.RLock()  # PortAudio may be opened, listed and closed by one thread at a time
NOWHERE = "-"             # chosen when the user does not want to hear it


def _devices(way):
    """[(name, device)] of the real ones, Windows' default first, and the virtual microphone's end."""
    SOUND.acquire(); pa = pyaudio.PyAudio()
    try:
        w = pa.get_host_api_info_by_type(pyaudio.paWASAPI); first = w["default%sDevice" % way]
        d = [x for x in pa.get_device_info_generator_by_host_api(host_api_index=w["index"]) if x["max%sChannels" % way] > 0 and not x.get("isLoopbackDevice")]
        d.sort(key=lambda x: x["index"] != first)
        return [(x["name"], x) for x in d if not x["name"].startswith("CABLE ")], next((x for x in d if x["name"].startswith("CABLE Input")), None)
    except OSError:
        return [], None
    finally:
        pa.terminate(); SOUND.release()

def outputs(): return _devices("Output")[0]
def inputs(): return _devices("Input")[0]
def cable(): return _devices("Output")[1]


class Double:
    """24 kHz to 48 kHz, piece by piece."""
    def __init__(self):
        n = np.arange(-32, 33); h = np.sinc(n / 2) * np.kaiser(65, 8); self.h = (h / h.sum() * 2).astype("f"); self.old = np.zeros(64, "f")
    def __call__(self, x):
        z = np.zeros(2 * len(x), "f"); z[::2] = x; z = np.concatenate([self.old, z]); self.old = z[-64:]
        return np.convolve(z, self.h, "valid")


class Out(threading.Thread):
    """One place the voice goes to, in 20 ms steps. The virtual microphone also carries the user's own microphone while nobody else speaks there."""
    def __init__(self, find, bad, name=None):
        super().__init__(daemon=True)
        self.find, self.bad, self.name = find, bad, name
        self.steps, self.mine = collections.deque(), collections.deque(maxlen=6)
        self.mic_name, self.mic_on, self.mic_free = None, False, False; self.missing = False; self.quit = False; self.start()

    def put(self, y): self.steps.append(y)
    def waiting(self): return 0 if self.missing else len(self.steps)
    def clear(self): self.steps.clear()

    def _hear(self, pa):
        d = next((d for n, d in inputs() if n == self.mic_name), None) or (inputs() or [(0, None)])[0][1]
        if not d: return None
        rate, ch = int(d["defaultSampleRate"]), d["maxInputChannels"]
        def got(data, *_):
            x = np.frombuffer(data, "f").reshape(-1, ch).mean(axis=1)
            self.mine.append(x if len(x) == STEP else np.interp(np.linspace(0, len(x) - 1, STEP), np.arange(len(x)), x).astype("f")); return None, pyaudio.paContinue
        s = pa.open(format=pyaudio.paFloat32, channels=ch, rate=rate, input=True, input_device_index=d["index"], frames_per_buffer=rate // 50, stream_callback=got)
        s.wanted = self.mic_name; return s

    def run(self):
        pa = stream = mic = using = None; idle = 0; looked = -9
        def shut():
            nonlocal pa, stream, mic
            with SOUND:
                for s in (mic, stream):
                    try: s and s.close()
                    except OSError: pass
                if pa: pa.terminate()
            pa = stream = mic = None
        while not self.quit:
            now = time.monotonic(); need = self.steps or self.mic_on
            if need: idle = now
            if stream and (using != self.name or now - idle > 20): shut()
            if not stream:
                if not need: time.sleep(.01); continue
                if self.missing and now - looked < 3: self.steps.clear(); time.sleep(.01); continue
                looked = now; d = None
                try:
                    d = self.find(); using = self.name
                    if d:
                        rate, ch = int(d["defaultSampleRate"]), min(2, d["maxOutputChannels"])
                        with SOUND:
                            pa = pyaudio.PyAudio()
                            stream = pa.open(format=pyaudio.paFloat32, channels=ch, rate=rate, output=True, output_device_index=d["index"], frames_per_buffer=rate // 50)
                except (OSError, IndexError): self.bad(); shut()
                self.missing = stream is None; continue
            try:
                if self.mic_on != bool(mic) or mic and mic.wanted != self.mic_name:
                    with SOUND:
                        if mic: mic.close(); mic = None
                        if self.mic_on:
                            try: mic = self._hear(pa)
                            except OSError: self.bad()
                        if not mic: self.mic_on = False
                mine = self.mine.popleft() if self.mine else None
                try: y = self.steps.popleft()
                except IndexError: y = mine if self.mic_free and mine is not None else ZERO
                if y is ZERO and not self.mic_on: time.sleep(.005); continue
                if len(y) < STEP: y = np.concatenate([y, np.zeros(STEP - len(y), "f")]) if not self.steps else y
                if rate != 48000: y = np.interp(np.arange(0, len(y), 48000 / rate), np.arange(len(y)), y).astype("f")
                stream.write(np.repeat(y, ch).astype("f").tobytes())
            except OSError: self.bad(); shut(); self.missing = True
        shut()


class Speaker:
    """event(kind, value): "voice" True when ready, "said" id when a sentence has been heard to its end, "first" id at its first sound."""
    def __init__(self, event, device=None, mic=None):
        self.event = event; bad = lambda: event("output", False)
        self.own = Out(lambda: next((d for n, d in outputs() if n == self.own.name), (outputs() or [(0, None)])[0][1]) if self.own.name != NOWHERE else None, bad, device)
        self.line_out = Out(cable, bad); self.line_out.mic_name = mic; self.outs = (self.own, self.line_out)
        self.next, self.stopped, self.ready, self.closed = 0, 0, False, False
        self.lock, self.wake = threading.Lock(), threading.Event()
        self.line = []                     # (id, samples or None at a sentence's end)
        self.busy = set()                  # sentences not yet heard to the end
        log = open(os.path.join(FILES, "voice.log"), "w", encoding="utf8")
        python, models = tool(); self.p = subprocess.Popen([python, HELPER, VOICE, models], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._play, daemon=True).start()

    def _put(self, d):
        try:
            self.p.stdin.write((json.dumps(d) + "\n").encode()); self.p.stdin.flush()
        except OSError:
            self.event("voice", False)

    def say(self, text, lang="tr"):
        with self.lock:
            self.next += 1; i = self.next; self.busy.add(i)
        self._put({"id": i, "text": text, "lang": lang})
        return i

    def stop(self):
        with self.lock:
            self.stopped = self.next; self.line.clear(); self.busy.clear()
        for o in self.outs: o.clear()
        self._put({"stop": self.stopped})

    def warm(self):
        """Opens the output already, while the answer is being thought."""
        for o in self.outs: o.put(np.zeros(STEP, "f"))

    def speaking(self):
        return bool(self.busy)

    def _read(self):
        f = self.p.stdout
        while True:
            h = f.read(8)
            if len(h) < 8: break
            i, n = struct.unpack("<iI", h); data = f.read(n)
            if i == -1:
                self.ready = True; self.event("voice", True); continue
            with self.lock:
                if i > self.stopped: self.line.append((i, np.frombuffer(data, "<i2").astype("f") / 32768 if n else None))
            self.wake.set()
        self.ready = False; self.event("voice", False)

    def microphone(self, call, free):
        """call: a call is open, so the virtual microphone carries the user's own; free: the other side may hear it now."""
        self.line_out.mic_on, self.line_out.mic_free = call, free

    def _play(self):
        up = Double(); heard = 0
        while not self.closed:
            with self.lock: item = self.line.pop(0) if self.line else None
            if item is None: self.wake.wait(.05); self.wake.clear(); continue
            i, x = item
            if x is not None and i > heard: heard = i; self.event("first", i)
            y = up(np.zeros(int(.12 * RATE), "f") if x is None else x)
            for k in range(0, len(y), STEP):
                while max(o.waiting() for o in self.outs) > 5 and not (i and i <= self.stopped): time.sleep(.005)
                if i and i <= self.stopped: break
                for o in self.outs: o.put(y[k:k + STEP])
            if x is None:
                while any(o.waiting() for o in self.outs) and i > self.stopped: time.sleep(.005)
                with self.lock: self.busy.discard(i)
                if i > self.stopped: self.event("said", i)

    def close(self):
        self.stop(); self.closed = True
        for o in self.outs: o.quit = True
        for o in self.outs: o.join(3)
        try: self.p.stdin.close(); self.p.wait(2)
        except (OSError, subprocess.TimeoutExpired): self.p.kill()
