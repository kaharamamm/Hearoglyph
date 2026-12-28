"""The voice recorder: shows a text, records the microphone piece by piece into data/assistant/recordings (untouched),
and cuts the assistant's voice, data/assistant/voice.wav, out of the last short one. python -m hearoglyph.assistant.record"""
import os, sys, time, wave, winsound
import tkinter as tk
from tkinter import ttk
import numpy as np

from .. import app as H, engine as E
from ..paths import load_settings
from ..texts import windows_language
from . import FILES, VOICE, words
from .words import t
import pyaudiowpatch as pyaudio

OUT = os.environ.get("KAYIT", os.path.join(FILES, "recordings"))
TEXTS_TR = [
    "Merhaba, hoş geldiniz! Nasıl yardımcı olabilirim? Tabii, hemen bakıyorum, bir saniye. Evet, buldum. Siparişiniz dün yola çıkmış, yarın öğleden sonra elinizde olur. "
    "Başka merak ettiğiniz bir şey var mı? Yoksa size güzel bir gün dilerim.",
    "Şimdi şöyle anlatayım. Ürünü aldıktan sonra on dört gününüz var, bu süre içinde beğenmezseniz geri gönderebiliyorsunuz. Kutusunu açmış olmanız sorun değil, yeter ki kullanılmamış olsun. "
    "Kargo ücretini de biz karşılıyoruz, yani cebinizden bir şey çıkmıyor.",
    "Ya, haklısınız, gerçekten kusura bakmayın. Böyle olmaması gerekiyordu. Bir dakika, ne olduğuna bakayım. Hmm, anladım. Adres eksik yazılmış, o yüzden geri dönmüş. "
    "Merak etmeyin, bugün düzeltip yeniden gönderiyorum. Olur mu?",
    "Geçen gün komik bir şey oldu. Markete ekmek almaya gittim, elimde üç poşetle çıktım, ama ekmeği unutmuşum! Eve gelince fark ettim. Tekrar indim, bu sefer de cüzdanı evde bırakmışım. "
    "Neyse, üçüncüde başardım.",
    "Fiyatı bin iki yüz elli lira. İki tane alırsanız yüzde on indirim yapabiliyoruz. Salı ve perşembe günleri saat dokuzdan altıya kadar açığız. Cumartesi yarım gün, pazar kapalıyız. "
    "Numaranızı alabilir miyim? Sıfır beş yüz otuz iki, sonra?",
    "Bunu şu an bilmiyorum, yanlış bir şey söylemek de istemem. Öğrenip size döneyim, en geç yarına kadar ararım. Öğleden önce mi uygun, öğleden sonra mı? Tamamdır, not aldım. "
    "Çok teşekkür ederim, görüşmek üzere!",
    "Bak, sana bir şey anlatayım. Geçen hafta sonu arkadaşlarla dışarı çıkalım dedik, hava da çok güzeldi. Tam kapıdan çıkıyoruz, bir yağmur başladı, inanamazsın! "
    "Neyse, dedik, geri dönmek yok. Koşa koşa köşedeki kafeye girdik, sırılsıklam olmuşuz. Garson bize baktı, güldü, hiçbir şey sormadan dört çay getirdi. "
    "Sonra ne oldu biliyor musun? Yağmur beş dakikada durdu! Ama biz oradan üç saat kalkmadık. Eski günlerden konuştuk, bol bol güldük. "
    "Açıkçası ben böyle plansız günleri daha çok seviyorum. Her şeyi ayarlayınca o kadar keyifli olmuyor sanki. Sen ne dersin? "
    "Bir dahaki sefere sen de gel, gerçekten. Haber veririm, birlikte çıkarız. Hava nasıl olursa olsun, fark etmez!",
]


TEXTS_EN = [
    "Hello, and thanks for calling! How can I help you today? Sure, let me have a look, just a second. Yes, here it is. Your order went out yesterday, "
    "so it should be with you on Thursday. Is there anything else you'd like to know? If not, have a lovely day.",
    "Let me explain how it works. You have fourteen days after it arrives, and if you don't like it, you can simply send it back. "
    "We pay for the return, so it won't cost you anything.",
    "Oh, you're right, I'm really sorry about that. It shouldn't have happened. Give me a minute, I'll find out what went wrong. Hmm, I see. The address was incomplete. "
    "Don't worry, I'll fix it and send it again today. Is that all right?",
    "Something funny happened the other day. I went out to buy bread, came home with three full bags, and I had forgotten the bread! "
    "So I went back, and I forgot it again. The third time, I finally got it.",
    "It's twelve hundred and fifty. If you take two, we can give you ten percent off. We're open on Tuesdays and Thursdays from nine to six. "
    "Could I have your number, please?",
    "I don't know that right now, and I don't want to tell you something wrong. Let me find out and call you back, by tomorrow at the latest. Would the morning suit you, or the afternoon? "
    "Great, I've written it down. Thank you very much, talk to you soon!",
]
TEXTS, VOICE_TAKE = TEXTS_EN, 5        # the sixth one, asking and friendly, made the closest voice


def make_voice(x, rate):
    """The assistant's voice: up to 10 s, from the start of a take to a breath, at an even loudness. The one before is kept."""
    n = rate // 50
    e = 20 * np.log10(np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)) + 1e-7)
    quiet, pauses, a = np.append(e < -48, False), [], None
    for i, q in enumerate(quiet):
        if q and a is None:
            a = i
        if not q and a is not None:
            if i - a >= 7:
                pauses.append((a * n, i * n))
            a = None
    start = max(0, next((b for a, b in pauses if a == 0), 0) - int(.12 * rate))
    end = max([a for a, b in pauses if start + 6 * rate < a <= start + 9.8 * rate], default=start + int(9.8 * rate))
    y = x[start:end + int(.12 * rate)]
    y = y * 10 ** (-23 / 20) / np.sqrt((y ** 2).mean() + 1e-12)
    y = y * min(1, .95 / np.abs(y).max())
    if os.path.exists(VOICE):
        os.replace(VOICE, VOICE[:-4] + "-before.wav")
    save(VOICE, y, rate)


def save(name, x, rate):
    with wave.open(name, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


class Mic:
    def __init__(self, device):
        self.rate, self.channels = int(device["defaultSampleRate"]), device["maxInputChannels"]
        self.parts, self.on, self.level = [], False, 0.0
        self.pa = pyaudio.PyAudio()
        try:
            self.stream = self.pa.open(format=pyaudio.paFloat32, channels=self.channels, rate=self.rate, input=True,
                                       input_device_index=device["index"], frames_per_buffer=self.rate // 20, stream_callback=self._got)
        except Exception:
            self.pa.terminate()
            raise

    def _got(self, data, *_):
        x = np.frombuffer(data, np.float32).reshape(-1, self.channels).mean(axis=1)
        self.level = float(np.abs(x).max())
        if self.on:
            self.parts.append(x)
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


def judge(x, rate, least):
    """What the owner should know about a take, or ''."""
    n = rate // 20
    if len(x) < least * rate:
        return t("rec_short")
    r = 20 * np.log10(np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1)) + 1e-7)
    loud, quiet = np.percentile(r, 90), np.percentile(r, 5)
    if (np.abs(x) > 0.985).sum() > 5:
        return t("rec_loud")
    if loud < -45:
        return t("rec_low")
    if loud - quiet < 18:
        return t("rec_noise")
    return ""


class Recorder(tk.Tk):
    def __init__(self, devices=None):
        super().__init__()
        self.withdraw()
        self.title(t("rec_title"))
        self.configure(bg=H.BACK)
        self.scale = self.winfo_fpixels("1i") / 96
        H.App._style(self)
        os.makedirs(OUT, exist_ok=True)
        self.i, self.mic, self.began = 0, None, 0
        self.notes = [""] * len(TEXTS)
        px = lambda n: int(n * self.scale)
        box = ttk.Frame(self, padding=px(20))
        box.pack(fill="both", expand=True)
        top = ttk.Frame(box)
        top.pack(fill="x")
        self.dots = tk.Canvas(top, width=px(24 * len(TEXTS)), height=px(16), bg=H.BACK, highlightthickness=0)
        self.dots.pack(side="left")
        self.dots.bind("<Button-1>", lambda e: self.go(int(e.x // px(24))))
        self.clock = ttk.Label(top, foreground=H.FAINT)
        self.clock.pack(side="right")
        self.text = tk.Label(box, bg=H.BACK, fg=H.TEXT, font=(H.FONT, 15), justify="left", anchor="nw", wraplength=px(580), height=6)
        self.text.pack(fill="both", expand=True, pady=(px(16), px(8)))
        self.meter = tk.Canvas(box, height=px(6), bg=H.FIELD, highlightthickness=0)
        self.meter.pack(fill="x")
        self.note = ttk.Label(box, foreground=H.FAINT, wraplength=px(580))
        self.note.pack(fill="x", pady=(px(8), px(14)))
        row = ttk.Frame(box)
        row.pack(fill="x")
        self.main = ttk.Button(row, style="Main.TButton", command=self.toggle)
        self.main.pack(side="left")
        self.hear = ttk.Button(row, text=t("hear"), command=self.play)
        self.hear.pack(side="left", padx=px(8))
        self.next = ttk.Button(row, text=t("rec_next"), command=lambda: self.go(self.i + 1))
        self.next.pack(side="right")
        low = ttk.Frame(box)
        low.pack(fill="x", pady=(px(18), 0))
        ttk.Label(low, text=t("rec_mic"), foreground=H.FAINT).pack(side="left", padx=(0, px(10)))
        self.pick = ttk.Combobox(low, state="readonly")
        self.pick.pack(side="left", fill="x", expand=True)
        self.pick.bind("<<ComboboxSelected>>", lambda _: (self.connect(), self.focus_set()))
        self.found = devices or E.devices(True)
        self.pick["values"] = [n for n, _ in self.found]
        # a program that cleans the sound (NVIDIA Broadcast) also changes the voice: a real microphone first
        best = next((k for k, (n, _) in enumerate(self.found) if "QuadCast" in n),
                    next((k for k, (n, _) in enumerate(self.found) if "Broadcast" not in n), 0))
        if self.found:
            self.pick.current(best)
            self.connect()
        self.bind("<space>", lambda _: self.toggle())
        self.bind_class("TButton", "<space>", lambda _: None)
        self.protocol("WM_DELETE_WINDOW", self.leave)
        self.i = next((k for k in range(len(TEXTS)) if not os.path.exists(self.file(k))), 0)
        self.draw()
        self.resizable(False, False)
        self.deiconify()
        self.tick()

    def file(self, i):
        return os.path.join(OUT, "%02d.wav" % (i + 1))

    def connect(self):
        if self.mic:
            self.mic.close()
        self.mic = None
        try:
            self.mic = Mic(self.found[self.pick.current()][1])
        except OSError:
            pass

    def go(self, i):
        if 0 <= i < len(TEXTS) and not (self.mic and self.mic.on):
            winsound.PlaySound(None, 0)
            self.i = i
            self.draw()

    def toggle(self):
        if not self.mic:
            return
        if self.mic.on:
            self.finish()
        else:
            winsound.PlaySound(None, 0)
            self.mic.parts, self.began, self.mic.on = [], time.monotonic(), True
        self.draw()

    def finish(self):
        self.mic.on = False
        x = np.concatenate(self.mic.parts or [np.zeros(1, np.float32)])
        name = self.file(self.i)
        if os.path.exists(name):
            os.replace(name, name[:-4] + "-before.wav")
        save(name, x, self.mic.rate)
        self.notes[self.i] = judge(x, self.mic.rate, len(TEXTS[self.i]) / 25)
        if self.i == VOICE_TAKE and not self.notes[self.i]:
            make_voice(x, self.mic.rate)

    def play(self):
        winsound.PlaySound(self.file(self.i), winsound.SND_FILENAME | winsound.SND_ASYNC)

    def draw(self):
        on = bool(self.mic and self.mic.on)
        have = [os.path.exists(self.file(k)) for k in range(len(TEXTS))]
        self.text.config(text=TEXTS[self.i], height=6 if len(TEXTS[self.i]) < 330 else 0)
        self.main.config(text=t("rec_end" if on else "rec_again" if have[self.i] else "rec_go"), state="normal" if self.mic else "disabled")
        self.hear.config(state="normal" if have[self.i] and not on else "disabled")
        self.next.config(state="disabled" if on or self.i == len(TEXTS) - 1 else "normal")
        self.pick.config(state="disabled" if on else "readonly")
        if not self.mic:
            note = t("rec_no_mic")
        elif on:
            note = t("rec_on")
        elif self.notes[self.i]:
            note = self.notes[self.i]
        elif all(have):
            note = t("rec_all")
        elif have[self.i]:
            note = t("rec_saved")
        else:
            note = t("rec_hint")
        self.note.config(text=note, foreground=H.ACCENT if self.notes[self.i] and not on or not self.mic else H.FAINT)
        d, s = self.dots, self.scale
        d.delete("all")
        for k, h in enumerate(have):
            x, r = 24 * s * k + 8 * s, 5 * s
            d.create_oval(x - r, 8 * s - r, x + r, 8 * s + r, fill=H.ACCENT if h else H.BACK, outline=H.ACCENT if h or k == self.i else H.FAINT, width=max(1, int(1.5 * s)))
            if k == self.i:
                d.create_line(x - r, 15 * s, x + r, 15 * s, fill=H.TEXT, width=max(1, int(2 * s)))

    def tick(self):
        m = self.mic
        if m and not m.alive():
            if m.on:
                self.finish()
            m.close()
            self.mic = None
            self.draw()
        self.meter.delete("all")
        if m:
            db = max(0, 1 + 20 * np.log10(m.level + 1e-6) / 60)
            self.meter.create_rectangle(0, 0, self.meter.winfo_width() * db, 99, fill=H.ACCENT if m.on else H.FAINT, width=0)
        s = int(time.monotonic() - self.began) if m and m.on else None
        self.clock.config(text="%d:%02d" % divmod(s, 60) if s is not None else "")
        self.after(50, self.tick)

    def leave(self):
        winsound.PlaySound(None, 0)
        if self.mic:
            if self.mic.on:
                self.finish()
            self.mic.close()
        self.destroy()


def main():
    global TEXTS
    H.ctypes.windll.shcore.SetProcessDpiAwareness(1)
    words.language = load_settings().get("ui") or windows_language()
    TEXTS = TEXTS_TR if words.language == "tr" else TEXTS_EN
    Recorder().mainloop()


if __name__ == "__main__":
    main()
