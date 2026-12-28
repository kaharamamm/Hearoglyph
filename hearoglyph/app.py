"""The window."""
import ctypes
import os
import queue
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, ttk

from . import assistant, download, keys, texts
from .paths import DATA, RES, VERSION, load_settings, save_settings

BACK, FIELD, TEXT, FAINT, ACCENT = "#1f2326", "#282d31", "#eceae4", "#9aa0a3", "#d9a441"
RAISED, DONE, BAD = "#363c41", "#3f6b4f", "#e07a5f"
FONT = "Segoe UI"


def gb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB"


class Switch(tk.Canvas):
    def __init__(self, parent, scale, command):
        self.w, self.h = int(40 * scale), int(22 * scale)
        super().__init__(parent, width=self.w, height=self.h, bg=BACK, highlightthickness=0, cursor="hand2")
        self.on, self.command = True, command
        self.bind("<Button-1>", lambda _: self.flip())
        self._draw()

    def flip(self):
        self.on = not self.on
        self._draw()
        self.command(self.on)

    def _draw(self):
        self.delete("all")
        w, h, p = self.w, self.h, max(2, self.h // 7)
        c = ACCENT if self.on else "#444b51"
        self.create_oval(0, 0, h - 1, h - 1, fill=c, outline=c)
        self.create_oval(w - h, 0, w - 1, h - 1, fill=c, outline=c)
        self.create_rectangle(h // 2, 0, w - h // 2, h - 1, fill=c, outline=c)
        x = w - h if self.on else 0
        k = BACK if self.on else FAINT
        self.create_oval(x + p, p, x + h - 1 - p, h - 1 - p, fill=k, outline=k)


class App(tk.Tk):
    def __init__(self):
        super().__init__(className="Hearoglyph")
        self.title("Hearoglyph")
        self.scale = self.winfo_fpixels("1i") / 96
        self.geometry(f"{self.px(640)}x{self.px(520)}")
        self.minsize(self.px(580), self.px(510))
        self.configure(bg=BACK)
        icon = RES / "assets" / "hearoglyph.ico"
        if icon.exists():
            self.iconbitmap(default=str(icon))
        self._style()
        self.settings = load_settings()
        self.ui = self.settings.get("ui") if self.settings.get("ui") in ("en", "tr") else texts.windows_language()
        self.events = queue.Queue()
        self.engine = self.page = None
        self.sections = self._sections() if assistant.possible() else None
        self.installer = None                    # the assistant's, while it runs
        self.listeners = {}                      # who -> Listener
        self.paragraphs, self.live = [], {}      # [(who, text)], who -> (text, new paragraph)
        self.history = []                        # [(time, text)] of what was copied
        self.keys = keys.Keys()
        if self.settings.get("keys"):
            self.keys.start()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        tier = self.settings.get("tier")
        if self.sections and self.settings.get("section") == "assistant" and assistant.ready() and not download.missing("fast"):
            self.open_assistant()
        elif tier in download.TIERS and not download.missing(tier):
            self.start(tier)
        else:
            self.show(SetupPage)
        self.after(80, self._tick)

    def px(self, n):
        return int(n * self.scale)

    def t(self, key, *a):
        s = (texts.TR if self.ui == "tr" else texts.EN)[key]
        return s.format(*a) if a else s

    def keep(self, **changes):
        self.settings.update(changes)
        try:
            save_settings(self.settings)
        except OSError:
            pass

    def show(self, page):
        if self.page:
            self.page.destroy()
        self.page = page(self)
        if self.sections:
            here = "write" if page is MainPage else "assistant" if page.__name__.startswith("Assistant") else None
            for name, b in self.section_buttons.items():
                b.config(style="Main.TButton" if name == here else "TButton")
            self.sections.pack(fill="x") if here else self.sections.pack_forget()
        self.page.pack(fill="both", expand=True)

    def _sections(self):
        """Writing along and the assistant; only one of them is loaded at a time."""
        bar = ttk.Frame(self, padding=(self.px(12), self.px(10), self.px(12), 0))
        self.section_buttons = {}
        for name, command in (("write", self.open_writing), ("assistant", self.open_assistant)):
            b = ttk.Button(bar, text=self.t("section_" + name), command=command)
            b.pack(side="left")
            self.section_buttons[name] = b
        return bar

    def open_writing(self):
        if isinstance(self.page, MainPage):
            return
        self.keep(section="write")
        tier = self.settings.get("tier")
        if tier in download.TIERS and not download.missing(tier):
            self.start(tier)
        else:
            self.show(SetupPage)

    def open_assistant(self):
        from .assistant.page import Assistant
        from .assistant.setup import AssistantSetup
        if isinstance(self.page, Assistant):
            return
        self.keep(section="assistant")
        ready = assistant.ready() and not download.missing("fast")
        if ready:
            self.stop()
        self.minsize(self.px(740), self.px(510 if ready else 590))
        if self.winfo_width() < self.px(740):
            self.geometry(f"{self.px(760)}x{self.px(600)}")
        self.show(Assistant if ready else AssistantSetup)

    def start(self, tier):
        """Loads the models of a tier and opens the main page."""
        if self.engine and self.engine.is_alive() and self.engine.tier == tier:
            return self.show(MainPage)
        from .engine import Engine
        self.stop()
        self.state = ("loading", None)
        events = self.events = queue.Queue()  # late events of a stopped engine go nowhere
        self.engine = Engine(tier, lambda kind, value: events.put((kind, value)))
        self.engine.languages = self.speech_codes()
        self.show(MainPage)
        self.engine.start()

    def stop(self):
        for who in list(self.listeners):
            self.unplug(who)
        if self.engine:
            self.engine.quit.set()
            if self.engine.is_alive():
                self.engine.join(5)
            self.engine = None

    def unplug(self, who):
        listener = self.listeners.pop(who, None)
        if listener:
            listener.close()
        if self.engine:
            self.engine.tracks[who].active = False

    def source(self):
        s = self.settings.get("source")
        return s if s in ("them", "me", "both") else "them"

    def sources(self):
        s = self.source()
        return ["them", "me"] if s == "both" else [s]

    def take_text(self, kind, who, text, new):
        """Keeps live and final text; True when the screen changes."""
        if kind == "live":
            before = self.live.get(who)
            if text:
                self.live[who] = (text, new)
            else:
                self.live.pop(who, None)
            return before != self.live.get(who)
        self.live.pop(who, None)
        if new or not self.paragraphs or self.paragraphs[-1][0] != who:
            self.paragraphs.append((who, text))
        else:
            self.paragraphs[-1] = (who, self.paragraphs[-1][1] + " " + text)
        return True

    def whole_text(self):
        names = self.source() == "both" or len({w for w, _ in self.paragraphs}) > 1
        return "\n\n".join((self.t(w) + ": " if names else "") + x for w, x in self.paragraphs)

    def to_clipboard(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def speech_choice(self):
        s = self.settings.get("speech")
        known = {"any", "tr+en", *texts.SPEECH.values()}
        return s if s in known else "tr+en" if texts.windows_language() == "tr" else "any"

    def speech_codes(self):
        s = self.speech_choice()
        return None if s == "any" else s.split("+")

    def quit_app(self):
        if isinstance(self.page, SetupPage):
            self.page.cancel.set()
        if self.installer:
            self.installer.stop()
        self.keys.stop()
        self.stop()
        self.page.destroy()      # the assistant closes its voice and sound here
        self.destroy()

    def _tick(self):
        pressed = self.keys.pressed()
        if isinstance(self.page, MainPage):
            self.page.take_events()
            self.page.check_devices()
            for k in pressed:
                self.page.copy_question(wait=True) if k == "copy" else self.page.switch.flip()
        elif isinstance(self.page, SetupPage):
            self.page.take_progress()
        self.after(80, self._tick)

    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BACK, foreground=TEXT, font=(FONT, 10), bordercolor=FIELD,
                    lightcolor=FIELD, darkcolor=FIELD, troughcolor=FIELD, focuscolor=FAINT)
        s.configure("TButton", background=RAISED, padding=(12, 6), relief="flat")
        s.map("TButton", background=[("disabled", FIELD), ("active", "#444b51")], foreground=[("disabled", FAINT)])
        s.configure("Main.TButton", background=ACCENT, foreground=BACK)
        s.map("Main.TButton", background=[("disabled", RAISED), ("active", "#e6b65c")], foreground=[("disabled", FAINT)])
        s.map("Done.TButton", background=[("disabled", DONE)], foreground=[("disabled", TEXT)])
        s.configure("TCombobox", fieldbackground=FIELD, background=FIELD, arrowcolor=TEXT, padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
        s.configure("TCheckbutton", indicatorbackground=FIELD, indicatorforeground=ACCENT)
        s.map("TCheckbutton", background=[("active", BACK)], indicatorbackground=[("selected", FIELD)])
        s.configure("Horizontal.TProgressbar", background=ACCENT, thickness=6)
        s.configure("TScrollbar", background="#444b51", arrowcolor=FAINT)
        s.map("TScrollbar", background=[("disabled", FIELD), ("active", "#5a6268")])
        for name, c in (("background", FIELD), ("foreground", TEXT), ("selectBackground", ACCENT), ("selectForeground", BACK)):
            self.option_add(f"*TCombobox*Listbox.{name}", c)

    def text_box(self, parent, size):
        box = ttk.Frame(parent)
        bar = ttk.Scrollbar(box)
        bar.pack(side="right", fill="y")
        t = tk.Text(box, wrap="word", bg=FIELD, fg=TEXT, relief="flat", padx=self.px(12), pady=self.px(10),
                    font=(FONT, size), insertwidth=0, highlightthickness=0, selectbackground=ACCENT,
                    selectforeground=BACK, yscrollcommand=bar.set, width=10, height=4)
        t.pack(fill="both", expand=True)
        bar.config(command=t.yview)
        # Read only, but text can be selected and copied.
        moves = ("Up", "Down", "Prior", "Next", "Home", "End", "Tab")
        t.bind("<Key>", lambda e: None if e.keysym in moves or e.state & 4 and e.keysym.lower() in "ca" else "break")
        t.bind("<<Paste>>", lambda _: "break")
        t.bind("<<Cut>>", lambda _: "break")
        return box, t


class MainPage(ttk.Frame):
    def __init__(self, app):
        super().__init__(app)
        self.app, px, t = app, app.px, app.t
        top = ttk.Frame(self, padding=(px(12), px(10), px(12), 0))
        top.pack(fill="x")
        self.source_names = {t("src_them"): "them", t("src_me"): "me", t("src_both"): "both"}
        self.source = ttk.Combobox(top, state="readonly", width=16, values=list(self.source_names))
        self.source.set(t("src_" + app.source()))
        self.source.pack(side="left")
        self.source.bind("<<ComboboxSelected>>", self._source_chosen)
        self.speech_names = {t("any"): "any", "Türkçe + English": "tr+en", **texts.SPEECH}
        self.speech = ttk.Combobox(top, state="readonly", width=17, values=list(self.speech_names))
        self.speech.set(next(k for k, v in self.speech_names.items() if v == app.speech_choice()))
        self.speech.pack(side="left", padx=px(8))
        self.speech.bind("<<ComboboxSelected>>", self._speech_chosen)
        ttk.Button(top, text=t("settings"), command=lambda: app.show(SettingsPage)).pack(side="right")
        ttk.Button(top, text=t("history"), command=lambda: app.show(HistoryPage)).pack(side="right", padx=px(8))
        self.device_row = ttk.Frame(self, padding=(px(12), px(6), px(12), px(6)))
        self.device_row.pack(fill="x")

        low = ttk.Frame(self, padding=(px(12), px(6), px(12), px(10)))
        low.pack(side="bottom", fill="x")
        self.copy = ttk.Button(low, style="Main.TButton", width=15, state="disabled", command=self.copy_question)
        self.copy.pack(side="left")
        self.copied, self.copy_when_ready = None, False
        ttk.Button(low, text=t("clear"), command=self.clear).pack(side="left", padx=px(8))
        self.level = ttk.Progressbar(low, length=px(60), maximum=1.0)
        self.level.pack(side="right")
        self.levels = {}
        self.status = ttk.Label(low, foreground=FAINT)
        self.status.pack(side="right", padx=(px(8), px(10)))
        self.switch = Switch(low, app.scale, self._switched)
        if not app.engine.on.is_set():
            self.switch.on = False
            self.switch._draw()
        self.switch.pack(side="right")

        box, self.text = app.text_box(self, 13)
        box.pack(fill="both", expand=True, padx=px(12))
        self.text.config(spacing3=px(4))
        self.text.tag_configure("who", foreground=ACCENT)
        self.text.tag_configure("live", foreground=FAINT)
        self.text.tag_raise("sel")
        self.text.bind("<<Copy>>", self._copy_selection)
        app.attributes("-topmost", app.settings.get("top", True))
        self.problem, self.checked = None, time.monotonic()
        self._devices()
        self._copy_again()
        self._draw()

    # ---- sources

    def _source_chosen(self, _):
        self.source.selection_clear()
        self.app.keep(source=self.source_names[self.source.get()])
        self._devices()
        self._copy_again()
        self._draw()

    def _devices(self):
        """A device box for each source in use; listeners that are open stay open."""
        from .engine import devices
        app = self.app
        for w in self.device_row.winfo_children():
            w.destroy()
        self.problem, self.boxes = None, {}
        wanted = app.sources()
        for who in list(app.listeners):
            if who not in wanted:
                app.unplug(who)
        for n, who in enumerate(wanted):
            box = ttk.Combobox(self.device_row, state="readonly")
            box.pack(side="left", fill="x", expand=True, padx=(app.px(8) if n else 0, 0))
            found = devices(who == "me")
            self.boxes[who] = [box, found]
            box.config(values=[x for x, _ in found], postcommand=lambda who=who: self._list_again(who))
            box.bind("<<ComboboxSelected>>", lambda _, who=who: self._connect(who, True))
            if who in app.listeners:
                box.set(app.listeners[who].name)
            elif found:
                names, saved = [x for x, _ in found], app.settings.get("device_" + who)
                box.current(names.index(saved) if saved in names else 0)
                self._connect(who, False)
            else:
                self.problem = "no_mic" if who == "me" else "no_output"
        self._show_status()

    def _list_again(self, who):
        from .engine import devices
        box = self.boxes[who]
        box[1] = devices(who == "me")
        box[0].config(values=[x for x, _ in box[1]])

    def _connect(self, who, chosen):
        from .engine import Listener
        app, (box, found) = self.app, self.boxes[who]
        name, device = found[box.current()]
        box.selection_clear()
        app.unplug(who)
        track = app.engine.tracks[who]
        try:
            listener = Listener(device, track.queue)
        except (OSError, ValueError):
            self.problem = "bad_mic" if who == "me" else "bad_output"
        else:
            listener.name = name
            app.listeners[who] = listener
            track.active = True
            self.problem = None
            if chosen:
                app.keep(**{"device_" + who: name})
        self._show_status()

    def check_devices(self):
        if time.monotonic() - self.checked > 2:
            self.checked = time.monotonic()
            for who, listener in list(self.app.listeners.items()):
                if not listener.alive():
                    self.app.unplug(who)
                    self.problem = "bad_mic" if who == "me" else "lost"
                    self._show_status()

    def _show_status(self):
        kind, value = self.app.state
        if kind == "error":
            text, colour = self.app.t("engine_error", value), BAD
        elif self.problem:
            text, colour = self.app.t(self.problem), BAD
        elif kind == "loading":
            text, colour = self.app.t("loading"), FAINT
        elif not self.app.engine.on.is_set():
            text, colour = self.app.t("off"), FAINT
        else:
            text, colour = self.app.t("listening" if value else "cpu"), FAINT
        self.status.config(text=text if len(text) < 62 else text[:59] + "…", foreground=colour)

    def _switched(self, on):
        (self.app.engine.on.set if on else self.app.engine.on.clear)()
        self._show_status()

    def _speech_chosen(self, _):
        self.speech.selection_clear()
        self.app.keep(speech=self.speech_names[self.speech.get()])
        self.app.engine.languages = self.app.speech_codes()

    # ---- text

    def copy_question(self, wait=False):
        """Copies everything on screen and clears it. wait: copy as soon as the text settles (shortcut key)."""
        app = self.app
        self.take_events()
        if app.live or not app.paragraphs:
            self.copy_when_ready = wait and bool(app.live or app.paragraphs)
            return  # new speech began at the moment of the click: the text has not settled
        text = app.whole_text()
        app.to_clipboard(text)
        app.history.append((time.strftime("%H:%M"), text))
        self.clear()
        self.copy.config(text=app.t("copied"), style="Done.TButton")
        if self.copied:
            self.after_cancel(self.copied)
        self.copied = self.after(1500, self._copy_again)

    def _copy_again(self):
        self.copied = None
        self.copy.config(text=self.app.t("copy" if self.app.source() == "them" else "copy_text"), style="Main.TButton")

    def _copy_selection(self, _):
        if self.text.tag_ranges("sel"):
            self.app.to_clipboard(self.text.get("sel.first", "sel.last"))
            self.text.tag_remove("sel", "1.0", "end")  # a selection holds the text still
            self._draw()
        return "break"

    def clear(self):
        app = self.app
        app.engine.reset()
        self.take_events()
        app.paragraphs, app.live, self.copy_when_ready = [], {}, False
        self.text.tag_remove("sel", "1.0", "end")
        self._draw()

    def _draw(self):
        app = self.app
        ready = bool(app.paragraphs) and not app.live
        self.copy.config(state="normal" if ready else "disabled")
        if ready and self.copied:
            self.after_cancel(self.copied)
            self._copy_again()
        if self.text.tag_ranges("sel"):
            return  # do not move the text under a selection
        at_end = self.text.yview()[1] > 0.98
        names = app.source() == "both" or len({w for w, _ in app.paragraphs}) > 1
        self.text.delete("1.0", "end")
        last = None
        for who, text, tag in [(w, x, ()) for w, x in app.paragraphs] + \
                [(w, x, "live" if new else "joined") for w, (x, new) in app.live.items()]:
            joined = tag == "joined" and last == who
            if last:
                self.text.insert("end", " " if joined else "\n\n")
            if names and not joined:
                self.text.insert("end", app.t(who) + ": ", "who")
            self.text.insert("end", text, "live" if tag else ())
            last = who
        if at_end:
            self.text.see("end")

    def take_events(self):
        app, changed = self.app, False
        while not app.events.empty():
            kind, value = app.events.get_nowait()
            if kind == "level":
                self.levels[value[0]] = value[1]
                self.level["value"] = min(1.0, max(self.levels.values()) * 1.5)
            elif kind in ("ready", "error"):
                app.state = (kind, value)
                self._show_status()
            else:
                changed |= app.take_text(kind, *value)
        if changed:
            self._draw()
            if self.copy_when_ready and app.paragraphs and not app.live:
                self.copy_question()


class HistoryPage(ttk.Frame):
    """What was copied since the start; kept only in memory."""

    def __init__(self, app):
        super().__init__(app, padding=(app.px(24), app.px(16), app.px(24), app.px(14)))
        self.app, px, t = app, app.px, app.t
        head = ttk.Frame(self)
        head.pack(fill="x", pady=(0, px(6)))
        ttk.Label(head, text=t("history"), font=(FONT, 16)).pack(side="left")
        ttk.Button(head, text=t("back"), command=lambda: app.show(MainPage)).pack(side="right")
        self.save = ttk.Button(head, text=t("save"), command=self._save)
        self.save.pack(side="right", padx=px(8))
        self.note = ttk.Label(self, text=t("history_hint" if app.history else "history_empty"), foreground=FAINT)
        self.note.pack(anchor="w", pady=(0, px(8)))
        if not app.history and not app.paragraphs:
            self.save.config(state="disabled")
        box, text = app.text_box(self, 11)
        box.pack(fill="both", expand=True)
        text.config(cursor="arrow", spacing3=px(3))
        text.tag_configure("time", foreground=ACCENT)
        for n, (when, what) in enumerate(reversed(app.history)):
            tag = f"e{n}"
            text.insert("end", when + "\n", ("time", tag))
            text.insert("end", what, tag)
            text.insert("end", "\n\n")
            text.tag_bind(tag, "<Enter>", lambda _, g=tag: text.tag_configure(g, background=RAISED))
            text.tag_bind(tag, "<Leave>", lambda _, g=tag: text.tag_configure(g, background=""))
            text.tag_bind(tag, "<ButtonRelease-1>", lambda _, x=what: self._again(x))
        self.text = text

    def _again(self, what):
        if self.text.tag_ranges("sel"):
            return  # selecting a part of it
        self.app.to_clipboard(what)
        self.note.config(text=self.app.t("copied"), foreground=ACCENT)

    def _save(self):
        app = self.app
        name = filedialog.asksaveasfilename(parent=app, defaultextension=".txt", filetypes=[("Text", "*.txt")],
                                            initialfile=time.strftime("Hearoglyph %Y-%m-%d %H.%M.txt"))
        if name:
            self.write(name)

    def write(self, name):
        app = self.app
        parts = [f"[{when}]\n{what}" for when, what in app.history] + ([app.whole_text()] if app.paragraphs else [])
        try:
            with open(name, "w", encoding="utf-8-sig") as f:
                f.write("\n\n".join(parts) + "\n")
            self.note.config(text=app.t("saved"), foreground=ACCENT)
        except OSError as e:
            self.note.config(text=app.t("save_error", e.strerror or e), foreground=BAD)


class SetupPage(ttk.Frame):
    """First start, and changing how it writes: pick a tier, download what is missing."""

    def __init__(self, app):
        super().__init__(app, padding=(app.px(24), app.px(18), app.px(24), app.px(16)))
        self.app, px, t = app, app.px, app.t
        self.cancel, self.running, self.got = threading.Event(), False, queue.Queue()
        known = app.settings.get("tier") in download.TIERS
        if not hasattr(app, "suits"):
            app.suits = download.recommended(download.nvidia_memory())
        self.tier = app.settings["tier"] if known else app.suits
        ttk.Label(self, text=t("setup_title"), font=(FONT, 16)).pack(anchor="w")
        self._line(t("setup_text"), (px(4), 0))
        self._line(t("setup_first") + " " + t("consent"), (px(4), px(10)))
        self.cards = {}
        for tier in download.TIERS:
            self._card(tier)
        self.note = ttk.Label(self, foreground=FAINT, justify="left")
        low = ttk.Frame(self)
        low.pack(side="bottom", fill="x")
        self.note.pack(side="bottom", fill="x", pady=(0, px(8)))
        self.bar = ttk.Progressbar(self, maximum=1.0)
        self.go = ttk.Button(low, style="Main.TButton", width=15, command=self._go)
        self.go.pack(side="left")
        self.back = ttk.Button(low, text=t("back"), command=lambda: app.show(SettingsPage))
        if app.engine:
            self.back.pack(side="left", padx=px(8))
        app.attributes("-topmost", False)
        self.bind("<Configure>", lambda e: self.note.config(wraplength=max(200, e.width - px(50))))
        self._choose(self.tier)

    def _line(self, text, pady):
        l = ttk.Label(self, text=text, foreground=FAINT, justify="left", wraplength=self.app.px(530))
        l.pack(anchor="w", pady=pady)
        self.bind("<Configure>", lambda e, l=l: l.config(wraplength=max(200, e.width - self.app.px(50))), add="+")

    def _card(self, tier):
        app, px = self.app, self.app.px
        c = tk.Frame(self, bg=FIELD, highlightthickness=px(2), cursor="hand2", padx=px(12), pady=px(7))
        c.pack(fill="x", pady=(0, px(7)))
        head = tk.Frame(c, bg=FIELD)
        head.pack(fill="x")
        n = download.size(tier)
        tk.Label(head, text=app.t(tier), bg=FIELD, fg=TEXT, font=(FONT, 11)).pack(side="left")
        if tier == app.suits:
            tk.Label(head, text=app.t("for_you"), bg=FIELD, fg=ACCENT, font=(FONT, 9)).pack(side="left", padx=px(10))
        tk.Label(head, text=app.t("to_get", gb(n)) if n else app.t("have"), bg=FIELD, fg=FAINT, font=(FONT, 9)).pack(side="right")
        body = tk.Label(c, text=app.t(tier + "_text"), bg=FIELD, fg=FAINT, font=(FONT, 9), justify="left", anchor="w")
        body.pack(fill="x")
        c.bind("<Configure>", lambda e: body.config(wraplength=max(200, e.width - px(30))))
        for w in (c, head, body, *head.winfo_children()):
            w.bind("<Button-1>", lambda _: self._choose(tier))
        self.cards[tier] = c

    def _choose(self, tier):
        if self.running:
            return
        self.tier = tier
        for k, c in self.cards.items():
            c.config(highlightbackground=ACCENT if k == tier else FIELD)
        self.go.config(text=self.app.t("download" if download.missing(tier) else "use"))
        self.note.config(text="", foreground=FAINT)
        self.bar.pack_forget()

    def _go(self):
        app = self.app
        if self.running:
            self.cancel.set()
            self.go.config(state="disabled")
            return
        if not download.missing(self.tier):
            return self._finished()
        self.running, self.cancel = True, threading.Event()
        self.bar.pack(side="bottom", fill="x", pady=(0, app.px(6)))
        self.go.config(text=app.t("cancel"))
        self.back.config(state="disabled")
        self.marks = []
        got, cancel, tier = self.got, self.cancel, self.tier

        def work():
            try:
                download.fetch(tier, lambda a, b: got.put((a, b)), cancel)
                got.put("done")
            except download.Cancelled:
                got.put("paused")
            except download.NoSpace:
                got.put("space")
            except Exception as e:
                got.put(OSError(str(getattr(e, "reason", e)) or type(e).__name__))
        threading.Thread(target=work, daemon=True).start()

    def take_progress(self):
        app, last, end = self.app, None, None
        while not self.got.empty():
            x = self.got.get_nowait()
            if isinstance(x, tuple):
                last = x
            else:
                end = x
        if last:
            done, total = last
            now = time.monotonic()
            self.marks = [m for m in self.marks if now - m[0] < 5] + [(now, done)]
            self.bar["value"] = done / total
            line = app.t("progress", gb(done), gb(total))
            span = now - self.marks[0][0]
            if done >= total:
                line = app.t("checking")
            elif span > 1:
                line += "   " + app.t("speed", gb(max(0, done - self.marks[0][1]) / span))
            self.note.config(text=line, foreground=FAINT)
        if end is None:
            return
        self.running = False
        self.back.config(state="normal")
        self.go.config(state="normal", text=app.t("resume"))
        if end == "done":
            self._finished()
        elif end == "space":
            need = download.size(self.tier) + (1 << 30)
            self.note.config(text=app.t("no_space", DATA.drive, gb(need)), foreground=BAD)
        elif isinstance(end, OSError):
            self.note.config(text=app.t("net_error", end), foreground=BAD)

    def _finished(self):
        self.app.keep(tier=self.tier)
        self.app.start(self.tier)


class SettingsPage(ttk.Frame):
    """Settings and About."""

    def __init__(self, app):
        super().__init__(app, padding=(app.px(24), app.px(16), app.px(24), app.px(14)))
        self.app, px, t = app, app.px, app.t
        head = ttk.Frame(self)
        head.pack(fill="x", pady=(0, px(8)))
        ttk.Label(head, text=t("settings"), font=(FONT, 16)).pack(side="left")
        ttk.Button(head, text=t("back"), command=lambda: app.show(MainPage)).pack(side="right")

        grid = ttk.Frame(self)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        ttk.Label(grid, text=t("ui_language")).grid(row=0, column=0, sticky="w", pady=px(3))
        names = {"English": "en", "Türkçe": "tr"}
        ui = ttk.Combobox(grid, state="readonly", values=list(names), width=17)
        ui.set(next(k for k, v in names.items() if v == app.ui))
        ui.grid(row=0, column=1, sticky="e")

        def language(_):
            app.ui = names[ui.get()]
            app.keep(ui=app.ui)
            for name, b in getattr(app, "section_buttons", {}).items():
                b.config(text=app.t("section_" + name))
            app.show(SettingsPage)
        ui.bind("<<ComboboxSelected>>", language)
        ttk.Label(grid, text=f'{t("quality")}: {t(app.engine.tier)}').grid(row=1, column=0, sticky="w", pady=px(3))
        ttk.Button(grid, text=t("change"), command=lambda: app.show(SetupPage)).grid(row=1, column=1, sticky="e", pady=px(3))
        top = tk.BooleanVar(self, app.settings.get("top", True))
        ttk.Checkbutton(grid, text=t("top"), variable=top, command=lambda: app.keep(top=top.get())).grid(row=2, column=0, sticky="w")
        on = tk.BooleanVar(self, app.keys.running())

        def switch_keys():
            if on.get() and not app.keys.start():
                on.set(False)
                self.keys_box.config(text=t("keys_taken"))
            elif not on.get():
                app.keys.stop()
            app.keep(keys=on.get())
        self.keys_box = ttk.Checkbutton(grid, text=t("keys"), variable=on, command=switch_keys)
        self.keys_box.grid(row=3, column=0, columnspan=2, sticky="w")

        tk.Frame(self, bg=RAISED, height=1).pack(fill="x", pady=px(10))
        about = ttk.Frame(self)
        about.pack(fill="x")
        about.columnconfigure(1, weight=1)
        self.icon, self.logo = (tk.PhotoImage(file=str(RES / "assets" / f)) for f in ("icon-64.png", "mcvc-games.png"))
        ttk.Label(about, image=self.icon).grid(row=0, column=0, rowspan=2, padx=(0, px(12)))
        ttk.Label(about, text="Hearoglyph", font=(FONT, 14)).grid(row=0, column=1, sticky="sw")
        ttk.Label(about, text=t("version", VERSION), foreground=FAINT).grid(row=1, column=1, sticky="nw")
        self._link(about, t("source_code"), "https://github.com/kaharamamm/Hearoglyph").grid(row=2, column=1, sticky="w")
        ttk.Label(about, image=self.logo).grid(row=0, column=2, rowspan=2)
        self._link(about, "mcvcgames.com", "https://mcvcgames.com/").grid(row=2, column=2)

        self._small(" ".join((t("l1"), t("l2"), t("l3"))), px(6))
        self._small(t("parts"), px(2))
        self._small(f'{t("data_text")} {DATA}', px(2))
        if app.sections:
            self._small(t("assistant_text"), px(2))
        row = ttk.Frame(self)
        row.pack(fill="x", pady=(px(8), px(6)))
        ttk.Button(row, text=t("licence"), command=lambda: self._read("LICENSE")).pack(side="left")
        ttk.Button(row, text=t("notices"), command=lambda: self._read("THIRD-PARTY-NOTICES.txt")).pack(side="left", padx=px(8))
        ttk.Button(row, text=t("open"), command=lambda: os.startfile(DATA)).pack(side="left")
        foot = ttk.Frame(self)
        foot.pack(fill="x", side="bottom")
        ttk.Label(foot, text="© 2026 MCVC Games ·", foreground=FAINT, font=(FONT, 9)).pack(side="left")
        self._link(foot, "Ahmet Kadir Zengin", "https://ahmetkadirzengin.com/").pack(side="left")
        self._link(foot, "mcvcgamesdev@gmail.com", "mailto:mcvcgamesdev@gmail.com").pack(side="right")
        ttk.Label(foot, text=t("contact"), foreground=FAINT, font=(FONT, 9)).pack(side="right")
        app.attributes("-topmost", False)

    def _small(self, text, gap):
        l = ttk.Label(self, text=text, foreground=FAINT, justify="left", font=(FONT, 9), wraplength=self.app.px(530))
        l.pack(anchor="w", pady=(gap, 0))
        self.bind("<Configure>", lambda e, l=l: l.config(wraplength=max(200, e.width - self.app.px(50))), add="+")

    def _link(self, parent, text, url):
        l = ttk.Label(parent, text=text, foreground=ACCENT, cursor="hand2", font=(FONT, 9))
        l.bind("<Button-1>", lambda _: webbrowser.open(url))
        return l

    def _read(self, name):
        app = self.app
        w = tk.Toplevel(app, bg=BACK)
        w.title(name)
        w.geometry(f"{app.px(620)}x{app.px(480)}")
        w.transient(app)
        ttk.Button(w, text=app.t("close"), command=w.destroy).pack(side="bottom", pady=app.px(8))
        box, t = app.text_box(w, 10)
        box.pack(fill="both", expand=True)
        t.insert("end", (RES / name).read_text(encoding="utf8"))
        w.bind("<Escape>", lambda _: w.destroy())
        w.focus_set()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MCVCGames.Hearoglyph")
    except (AttributeError, OSError):
        pass
    k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    k.CreateMutexW(None, False, "MCVCGames.Hearoglyph")  # the installer looks for it too
    if ctypes.get_last_error() == 183:  # already open: bring it forward
        u.FindWindowW.restype = ctypes.c_void_p
        h = u.FindWindowW(None, "Hearoglyph")
        if h:
            u.ShowWindow(ctypes.c_void_p(h), 9)
            u.SetForegroundWindow(ctypes.c_void_p(h))
        return
    App().mainloop()


def selftest(sound, report):
    """Hearoglyph.exe --selftest speech.wav report.txt: writes what the installed models make of a file."""
    import wave
    import numpy as np
    from .engine import RATE, Engine, Resampler, devices
    lines = []
    try:
        with wave.open(sound) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).mean(axis=1) / 32768
            x = Resampler(w.getframerate())(x.astype(np.float32)) if w.getframerate() != RATE else x.astype(np.float32)
        tier = next((k for k in download.TIERS if not download.missing(k)), "none")
        e = Engine(tier, lambda *v: lines.append(repr(v)))
        e.live_model, e.final_model = e._load()
        for final in (False, True):
            lines.append(e.write(x, final))
        lines += [f"tier {tier}, {VERSION}, times {e.times}", f"outputs {len(devices())}, microphones {len(devices(True))}"]
    except Exception as err:
        lines.append(f"FAILED {err!r}")
    with open(report, "w", encoding="utf8") as f:
        f.write("\n".join(lines))
