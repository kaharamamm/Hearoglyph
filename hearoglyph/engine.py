"""Listens to what the computer plays and turns the speech in it into text (no screen here)."""
import math
import os
import queue
import re
import sys
import threading
import time
import types

import numpy as np
import pyaudiowpatch as pyaudio

from .download import TIERS
from .paths import DATA

# faster-whisper imports PyAV to read audio files and huggingface_hub to fetch models. Hearoglyph passes
# samples and fetches the models itself, so neither is shipped.
for _name in ("av", "huggingface_hub"):
    sys.modules[_name] = types.ModuleType(_name)
_cuda = DATA / "cuda"
if _cuda.is_dir():
    os.add_dll_directory(str(_cuda))
    os.environ["PATH"] = f"{_cuda}{os.pathsep}{os.environ['PATH']}"

RATE = 16000
NONE = np.zeros(0, np.float32)
SENTENCE_END = 0.8    # silence after which a piece becomes final (s)
NEW_QUESTION = 8.0    # silence after which a new paragraph starts (s)
LONGEST = 24.0        # Whisper sees 30 s; a piece is split before that
SHORTEST = 0.25       # shorter sounds are not speech (s)
EVERY = 0.6           # how often the live text is renewed (s)

# Sentences Whisper is known to invent in silence and in scraps of sound.
INVENTED = re.compile(r"(altyazı m ?k|(beni )?izlediğiniz için teşekkür(ler| ederim)|thanks? (you )?for watching)")
INVENTED_SHORT = re.compile(r"(thank you|thanks|you|bye|teşekkürler|teşekkür ederim)")


def invented(text, seconds):
    s = re.sub(r"[^\w\s]", "", text.lower()).strip()
    return bool(INVENTED.fullmatch(s) or seconds < 1.0 and INVENTED_SHORT.fullmatch(s))


def vad_options():
    from faster_whisper.vad import VadOptions
    return VadOptions(min_speech_duration_ms=int(SHORTEST * 1000), min_silence_duration_ms=300, speech_pad_ms=150)


def devices(microphones=False):
    """[(name, device)] of the sound outputs or the microphones, Windows' default first."""
    pa = pyaudio.PyAudio()
    try:
        try:
            default = (pa.get_host_api_info_by_type(pyaudio.paWASAPI)["defaultInputDevice"] if microphones
                       else pa.get_default_wasapi_loopback()["index"])
        except (OSError, LookupError):
            default = None
        if microphones:
            found = [(d["name"], d) for d in pa.get_device_info_generator_by_host_api(host_api_type=pyaudio.paWASAPI)
                     if d["maxInputChannels"] > 0 and not d.get("isLoopbackDevice")]
        else:
            found = [(d["name"].replace(" [Loopback]", ""), d) for d in pa.get_loopback_device_info_generator()]
        found.sort(key=lambda x: x[1]["index"] != default)
        return found
    except OSError:
        return []
    finally:
        pa.terminate()


class Resampler:
    """Streaming windowed-sinc conversion of mono float32 to 16 kHz."""

    def __init__(self, rate):
        g = math.gcd(rate, RATE)
        self.up, self.down = RATE // g, rate // g
        self.half = max(16, int(3.2 * rate / 1000))
        cut = min(0.475 * RATE, 0.475 * rate) / rate
        offset = np.arange(2 * self.half) - (self.half - 1) - np.arange(self.up)[:, None] / self.up
        h = np.sinc(2 * cut * offset) * np.i0(8 * np.sqrt(np.clip(1 - (offset / self.half) ** 2, 0, 1)))
        self.h = (h / h.sum(axis=1, keepdims=True)).astype(np.float32)
        self.buf = np.zeros(self.half - 1, np.float32)
        self.start = -(self.half - 1)   # input position of buf[0]
        self.n = 0                      # next output sample

    def __call__(self, x):
        self.buf = np.concatenate([self.buf, x])
        last = self.start + len(self.buf) - 1 - self.half
        n = np.arange(self.n, ((last + 1) * self.up - 1) // self.down + 1)
        if not len(n):
            return np.zeros(0, np.float32)
        windows = np.lib.stride_tricks.sliding_window_view(self.buf, 2 * self.half)
        at = n * self.down // self.up - (self.half - 1) - self.start
        out = np.einsum("ij,ij->i", windows[at], self.h[n * self.down % self.up])
        self.n = int(n[-1]) + 1
        start = self.n * self.down // self.up - (self.half - 1)
        self.buf, self.start = self.buf[start - self.start:], start
        return out


class Listener:
    """Puts one sound output or microphone into a queue as 16 kHz mono."""

    def __init__(self, device, into):
        self.channels = device["maxInputChannels"]
        rate = int(device["defaultSampleRate"])
        self.into, self.convert = into, Resampler(rate)
        self.pa = pyaudio.PyAudio()
        try:
            self.stream = self.pa.open(
                format=pyaudio.paFloat32, channels=self.channels, rate=rate, input=True,
                input_device_index=device["index"], frames_per_buffer=rate // 20, stream_callback=self._got)
        except Exception:
            self.pa.terminate()
            raise

    def _got(self, data, *_):
        x = np.frombuffer(data, np.float32).reshape(-1, self.channels).mean(axis=1)
        self.into.put(self.convert(x))
        return None, pyaudio.paContinue

    def alive(self):
        try:
            return self.stream.is_active()
        except OSError:
            return False

    def close(self):
        try:
            self.stream.close()
        except OSError:
            pass
        self.pa.terminate()


class Engine(threading.Thread):
    """Turns the queued sound into text.

    There is a track for the computer's sound ("them") and one for the microphone ("me").
    event(kind, value): "ready" (True on the graphics card) | "error" (text) | "level" ((who, 0..1)) |
                        "live" / "final" ((who, text, new_paragraph))
    """

    def __init__(self, tier, event):
        super().__init__(daemon=True)
        self.tier, self.event = tier, event
        self.tracks = {who: Track(self, who) for who in ("them", "me")}
        self.languages = None            # None: any; else a list of codes
        self.quit = threading.Event()
        self.on = threading.Event()      # while off, sound is thrown away
        self.on.set()
        self.times = []
        self.slow = False                # no graphics card

    def reset(self):
        """Forgets the unfinished speech, for a clean screen."""
        for t in self.tracks.values():
            t.reset.set()

    def _load(self):
        from faster_whisper import WhisperModel
        live, final, cuda = TIERS[self.tier]
        path = lambda m: str(DATA / "models" / m)
        if cuda:
            try:
                a = WhisperModel(path(live), device="cuda", compute_type="int8_float16")
                b = a if final == live else WhisperModel(path(final), device="cuda", compute_type="int8_float16")
                for m in {id(a): a, id(b): b}.values():
                    list(m.transcribe(np.zeros(RATE, np.float32), language="en")[0])
                self.event("ready", True)
                return a, b
            except (RuntimeError, ValueError):
                pass
        self.slow = True
        cores = max(2, min(8, (os.cpu_count() or 4) // 2))
        a = WhisperModel(path(live), device="cpu", compute_type="int8", cpu_threads=cores)
        self.event("ready", not cuda)
        return a, a

    def write(self, sound, final, track=None):
        t = time.perf_counter()
        model = self.final_model if final else self.live_model
        allowed = self.languages
        if allowed and len(allowed) == 1:
            language = allowed[0]
        elif self.slow and track and track.language and len(sound) > 3 * RATE:
            language = track.language     # on the processor, look for it only at the start of a piece
        else:
            likely = model.detect_language(sound)[2]
            language = max((x for x in likely if not allowed or x[0] in allowed), key=lambda x: x[1])[0]
            if track:
                track.language = language
        pieces, _ = model.transcribe(
            sound, language=language, beam_size=5 if final else 1, temperature=0.0,
            condition_on_previous_text=False, without_timestamps=True)
        text = " ".join(p.text.strip() for p in pieces
                        if not (p.no_speech_prob > 0.7 and p.avg_logprob < -0.8)).strip()
        self.times.append((final, time.perf_counter() - t))
        return "" if invented(text, len(sound) / RATE) else text

    def run(self):
        try:
            self.live_model, self.final_model = self._load()
            for t in self.tracks.values():  # sound from while the models were loading
                while not t.queue.empty():
                    t.queue.get_nowait()
                t.last_sound = time.monotonic()
            while not self.quit.is_set():
                if not any([t.step() for t in self.tracks.values()]):
                    time.sleep(0.03)
        except Exception as e:
            self.event("error", str(e) or type(e).__name__)


class Track:
    """The speech of one source: finds sentences in it and has them written."""

    def __init__(self, engine, who):
        self.engine, self.who = engine, who
        self.queue, self.reset = queue.Queue(), threading.Event()
        self.language = None
        self.active = False              # whether a listener feeds it
        self.buf, self.quiet = NONE, 0.0  # quiet: silence since the last final piece
        self.last_sound = self.last_look = time.monotonic()
        self.first = self.was_on = True

    def tell(self, kind, text="", new=False):
        self.engine.event(kind, (self.who, text, new))

    def level(self, v):
        self.engine.event("level", (self.who, v))

    def step(self):
        """Takes the sound that has arrived; False when there was nothing to do."""
        from faster_whisper.vad import get_speech_timestamps
        new = []
        try:
            while True:
                new.append(self.queue.get_nowait())
        except queue.Empty:
            pass
        now = time.monotonic()
        on = self.engine.on.is_set() and self.active
        if self.reset.is_set():
            self.reset.clear()
            # Sound that has just arrived stays: someone may be speaking.
            self.buf = np.concatenate(new) if new and on else NONE
            self.quiet, self.first, self.last_sound, self.was_on = 0.0, True, now, on
            self.tell("live")
            return True
        if not on:
            if self.was_on:  # just switched off: write a finished sentence, drop an unfinished one
                self.buf = np.concatenate([self.buf, *new])
                speech = get_speech_timestamps(self.buf, vad_options())
                if speech and speech[-1]["end"] < len(self.buf):
                    a, b = speech[0]["start"], speech[-1]["end"]
                    text = self.engine.write(self.buf[a:b], True)
                    if text and not self.reset.is_set():
                        self.tell("final", text, not self.first and self.quiet + a / RATE >= NEW_QUESTION)
                        self.first = False
                self.tell("live")
                self.level(0.0)
            self.buf, self.quiet, self.last_sound, self.was_on = NONE, NEW_QUESTION, now, False
            return False
        if not self.was_on:
            self.was_on, self.last_sound = True, now
        if new:
            x = np.concatenate(new)
            self.last_sound = now
            self.level(float(np.abs(x).max(initial=0)))
        elif now - self.last_sound > 0.3:
            # Windows sends nothing while nothing plays: count it as silence.
            x = np.zeros(int((now - self.last_sound) * RATE), np.float32)
            self.last_sound = now
            self.level(0.0)
        else:
            return False
        self.buf = buf = np.concatenate([self.buf, x])
        if now - self.last_look < EVERY:
            return True
        self.last_look = now

        speech = get_speech_timestamps(buf, vad_options())
        if not speech:
            keep = min(len(buf), RATE // 2)
            self.quiet += (len(buf) - keep) / RATE
            self.buf = buf[len(buf) - keep:]
            self.tell("live")
            return True
        a, b = speech[0]["start"], speech[-1]["end"]
        new_paragraph = not self.first and self.quiet + a / RATE >= NEW_QUESTION
        if (len(buf) - b) / RATE >= SENTENCE_END:
            cut = b
        elif len(buf) / RATE >= LONGEST:
            cut = speech[-2]["end"] if len(speech) > 1 else len(buf)  # at the last pause, if any
        else:
            text = self.engine.write(buf[a:], False, self)
            if not self.reset.is_set():
                self.tell("live", text, new_paragraph)
            return True
        text = self.engine.write(buf[a:cut], True, self)
        self.language = None
        if self.reset.is_set():
            return True
        if text:
            self.tell("final", text, new_paragraph)
            self.first, self.quiet = False, 0.0
        else:
            self.quiet += cut / RATE
        self.tell("live")
        self.buf = buf[cut:]
        return True
