"""Setting the assistant up: what is missing, the page that shows it, and the installer of the voice tool."""
import os, queue, shutil, subprocess, sys, threading, time, webbrowser, zipfile
import tkinter as tk
from tkinter import ttk

from .. import app as H, download
from ..paths import DATA, FROZEN, HERE, ROOT
from . import FILES, VOICE, claude, keep, load, ready, start, tool_ready, words
from .words import t

TOOL = os.path.join(FILES, "tool")
CHATTERBOX = "https://github.com/resemble-ai/chatterbox/archive/ab55923c27757c90cfcc407baa57dc25a7d25217.zip"
UNPACKED = 7 << 30          # what the packages need besides the downloads
QUIET = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "creationflags": subprocess.CREATE_NO_WINDOW}


def needed():
    """The files still to download: the speech models it listens with, and the voice tool unless there is one."""
    return download.missing("fast") + ([] if tool_ready() else download.absent("voice" if os.path.exists(os.path.join(TOOL, "done.txt")) else "voice+tool"))


class Installer(threading.Thread):
    """Downloads and installs, resumable; goes on while other pages are open. state: ("get", done, total) | ("install", step, steps) | ("done",) | ("paused",) | ("space", bytes) | ("error", text)"""
    def __init__(self):
        super().__init__(daemon=True); self.cancel, self.p, self.state = threading.Event(), None, ("get", 0, 1); self.start()

    def run(self):
        try:
            has = tool_ready(); done = os.path.join(TOOL, "done.txt")
            download.fetch_files(needed(), lambda a, b: setattr(self, "state", ("get", a, b)), self.cancel, 0 if has or os.path.exists(done) else UNPACKED)
            if not has and not os.path.exists(done): self._install(done)
            self.state = ("done",)
        except download.Cancelled: self.state = ("paused",)
        except download.NoSpace as e: self.state = ("space", e.args[0] if e.args else 0)
        except Exception as e: self.state = ("paused",) if self.cancel.is_set() else ("error", str(getattr(e, "reason", e)) or type(e).__name__)

    def _install(self, done):
        get, venv = os.path.join(TOOL, "get"), os.path.join(TOOL, "venv"); py = os.path.join(venv, "Scripts", "python.exe"); uv = os.path.join(TOOL, "uv.exe")
        with zipfile.ZipFile(os.path.join(get, "uv.zip")) as z, z.open("uv.exe") as a, open(uv, "wb") as b: shutil.copyfileobj(a, b)
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV", "UV_", "PIP_"))},
                    "UV_CACHE_DIR": os.environ.get("HEAROGLYPH_UV_CACHE") or os.path.join(TOOL, "cache"), "UV_PYTHON_INSTALL_DIR": os.path.join(TOOL, "python"), "UV_PYTHON_PREFERENCE": "only-managed",
                    "UV_PYTHON_INSTALL_BIN": "0", "UV_PYTHON_INSTALL_REGISTRY": "0", "UV_NO_CONFIG": "1", "UV_HTTP_TIMEOUT": "120", "UV_NO_PROGRESS": "1"}
        into = [uv, "pip", "install", "--python", py, "--no-deps"]
        wheels = [os.path.join(get, f) for f in os.listdir(get) if f.endswith(".whl")]
        steps = [[uv, "venv", "--clear", "--python", "3.12.15", venv], [*into, *wheels], [*into, "--require-hashes", "-r", str(HERE / "assistant" / "voice" / "packages.txt")], [*into, CHATTERBOX],
                 [py, "-I", "-c", "import torch, chatterbox.mtl_tts; assert torch.cuda.is_available(), 'the NVIDIA driver is too old for the voice tool'"]]
        with open(os.path.join(FILES, "install.log"), "w", encoding="utf8") as log:
            for n, cmd in enumerate(steps):
                self.state = ("install", n + 1, len(steps)); self.p = start(cmd, env=self.env, text=True, encoding="utf8", errors="replace", cwd=TOOL, **QUIET)
                if self.cancel.is_set(): self.stop()
                last = ""
                for line in self.p.stdout: log.write(line); log.flush(); last = line.strip() or last
                if self.cancel.is_set(): raise download.Cancelled
                if self.p.wait(): raise OSError(last)
        open(done, "w").write("1")
        for d in (get, os.path.join(TOOL, "cache")): shutil.rmtree(d, ignore_errors=True)
        os.remove(uv)

    def stop(self):
        """Stops at once; what is downloaded stays."""
        self.cancel.set()
        if self.p and self.p.poll() is None: subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def signed_in():
    """Whether Claude Code has an account or a key."""
    try: return start([claude(), "auth", "status"], **QUIET).wait(30) == 0
    except (OSError, subprocess.TimeoutExpired): return False


def record():
    """Opens the voice recorder, a window of its own."""
    return start([sys.executable, "--record"] if FROZEN else [sys.executable, "-m", "hearoglyph.assistant.record"], cwd=ROOT)


class AssistantSetup(ttk.Frame):
    """The first time: what the assistant needs, one line each."""
    def __init__(self, app):
        super().__init__(app, padding=app.px(12)); self.app, self.px = app, app.px; words.language, words.name = app.ui, load().get("name") or ""
        p = self.px; self.asked, self.account, self.answers, self.shown, self.drawn = None, None, queue.Queue(), None, None
        app.attributes("-topmost", False)
        ttk.Label(self, text=t("assistant"), font=(H.FONT, 15)).pack(anchor="w")
        about = ttk.Label(self, text=t("set_about"), foreground=H.FAINT, justify="left", wraplength=p(700)); about.pack(anchor="w", pady=(p(4), p(12)))
        self.rows = ttk.Frame(self); self.rows.pack(fill="x")
        row = ttk.Frame(self); row.pack(fill="x", pady=(p(6), 0))
        ttk.Label(row, text=t("name"), foreground=H.FAINT).pack(side="left"); who = self.who = tk.StringVar(self, words.name)
        tk.Entry(row, textvariable=who, bg=H.FIELD, fg=H.TEXT, insertbackground=H.TEXT, relief="flat", font=(H.FONT, 11), width=24).pack(side="left", padx=p(10), ipady=p(3))
        said = ttk.Label(self, text=t("first") + ": " + words.opening(), foreground=H.FAINT); said.pack(anchor="w", pady=(p(6), 0))
        def named(*_): words.name = " ".join(who.get().split())[:40]; said.config(text=t("first") + ": " + words.opening()); keep(name=words.name)
        who.trace_add("write", named)
        low = ttk.Frame(self); low.pack(side="bottom", fill="x")
        self.go = ttk.Button(low, style="Main.TButton", width=15); self.go.pack(side="left")
        self.note = ttk.Label(low, foreground=H.FAINT, justify="left", wraplength=p(560)); self.note.pack(side="left", padx=p(12))
        self.bar = ttk.Progressbar(self, maximum=1.0); self.marks = []
        if not hasattr(app, "card"): app.card = download.nvidia_memory()
        self.back = app.bind("<FocusIn>", lambda e: e.widget is app and self.look(), add="+"); self.look(); self.tick()

    def look(self):
        """What is there now; the account is asked in the background."""
        from . import speak
        self.cable = speak.cable() is not None; self.left = needed(); found = claude()
        if found and not self.account and not (self.asked and self.asked.is_alive()):
            self.asked = threading.Thread(target=lambda: self.answers.put(signed_in()), daemon=True); self.asked.start()
        if not found: self.account = None

    def tick(self):
        while not self.answers.empty(): self.account = self.answers.get()
        w = getattr(self.app, "installer", None); state = w.state if w else None
        if state == ("done",): self.app.installer = None; state = None; self.look()
        self.draw(state); self.next = self.after(300, self.tick)

    def draw(self, state):
        from .page import Row
        found, busy = claude(), bool(state) and state[0] in ("get", "install")
        tool_there = not self.left and tool_ready(); now = (tool_there, sum(f["size"] for f in self.left), bool(found), self.account, os.path.exists(VOICE), self.cable, busy)
        fit = tool_there and found and self.account and now[4]
        if now != self.drawn:
            self.drawn = now
            for c in self.rows.winfo_children(): c.destroy()
            def line(name, small, there, right, command):
                r = Row(self.rows, self, name, small, t("ready") if there else right, False, None if there or not command else command); r.pack(fill="x", pady=(0, self.px(8)))
                r.right.config(fg=H.FAINT if there or not command else H.ACCENT)
            line(t("set_tool"), t("set_tool_text"), tool_there, t("set_working") if busy else self.app.t("to_get", H.gb(now[1])) if now[1] else t("set_install"), None if busy else self.install)
            line(t("set_claude"), t("set_claude_text"), bool(self.account), t("set_get") if not found else t("set_sign") if self.account is False else "…",
                 (lambda: webbrowser.open("https://code.claude.com/docs/en/setup")) if not found else self.sign if self.account is False else None)
            line(t("set_voice"), t("set_voice_text"), now[4], t("rec_go"), record)
            line(t("mic"), t("set_mic_text"), self.cable, t("set_get"), lambda: webbrowser.open("https://vb-audio.com/Cable/"))
            if tool_there: self.go.config(text=t("set_start"), command=self.app.open_assistant, state="normal" if fit else "disabled")
            else: self.go.config(text=t("set_stop" if busy else "set_install"), command=self.stop if busy else self.install, state="normal")
        self.progress(state)

    def progress(self, state):
        text, colour, part = "", H.FAINT, None
        if not state:
            if self.app.card < 7.5: text, colour = t("set_card"), H.BAD
        elif state[0] == "get":
            now = time.monotonic(); self.marks = [m for m in self.marks if now - m[0] < 5] + [(now, state[1])]; part = state[1] / max(1, state[2])
            text = self.app.t("progress", H.gb(state[1]), H.gb(state[2])); span = now - self.marks[0][0]
            if span > 1: text += "   " + self.app.t("speed", H.gb(max(0, state[1] - self.marks[0][1]) / span))
        elif state[0] == "install": text, part = t("set_step", *state[1:]), (state[1] - 1) / state[2]
        elif state[0] == "paused": text = t("set_paused")
        elif state[0] == "space": text, colour = self.app.t("no_space", DATA.drive, H.gb(state[1])), H.BAD
        elif state[0] == "error": text, colour = t("set_error", state[1][:160]), H.BAD
        if (text, part) != self.shown:
            self.shown = text, part; self.note.config(text=text, foreground=colour)
            if part is None: self.bar.pack_forget()
            else: self.bar.pack(side="bottom", fill="x", pady=(0, self.px(10))); self.bar["value"] = part

    def install(self): self.marks = []; self.app.installer = Installer()
    def stop(self): self.app.installer.stop()

    def sign(self):
        """Claude Code's own sign-in, in a window of its own."""
        self.account = None; p = start([claude(), "auth", "login"], creationflags=subprocess.CREATE_NEW_CONSOLE)
        self.asked = threading.Thread(target=lambda: (p.wait(), self.answers.put(signed_in())), daemon=True); self.asked.start()

    def destroy(self):
        self.after_cancel(self.next); self.app.unbind("<FocusIn>", self.back); super().destroy()


def selftest(report):
    """Hearoglyph.exe --selftest-assistant report.txt: installs what is missing, then speaks, asks Claude and reads a PDF put in the knowledge folder."""
    from . import brain, knowledge, speak
    began, seen = time.monotonic(), []
    with open(report, "w", encoding="utf8") as f:
        def note(*a): print("%6.1f" % (time.monotonic() - began), *a, file=f, flush=True)
        try:
            i = Installer()
            while i.is_alive() or i.state[0] in ("get", "install"):
                k = i.state[0] if i.state[0] != "install" else i.state
                if k not in seen: seen.append(k); note(i.state)
                time.sleep(.2)
                if not i.is_alive() and i.state[0] in ("get", "install"): break
            note(i.state, "ready", ready())
            note("knows", [(n, len(x)) for n, x, _ in knowledge.items()])
            got = queue.Queue(); b = brain.Claude(lambda k, v: got.put((k, v))); b.ask("Hello, who are you?"); kind = None
            while kind not in ("answer", "brain"): kind, v = got.get(timeout=60); note(kind, v)
            b.close()
            if os.path.exists(VOICE):
                s = speak.Speaker(lambda k, v: got.put((k, v)), speak.NOWHERE)
                while got.get(timeout=180) != ("voice", True): pass
                note("voice ready"); n = s.say("Merhaba, bu bir deneme."); kinds = []
                while ("said", n) not in kinds: kinds.append(got.get(timeout=60))
                note(kinds); s.close()
            note("OK")
        except Exception as e: note("FAILED", repr(e))
