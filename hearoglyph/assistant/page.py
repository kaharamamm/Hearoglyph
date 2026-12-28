"""The assistant's section of the window."""
import os, subprocess, sys
import tkinter as tk
from tkinter import filedialog, ttk

from .. import app as H, engine as E
from ..paths import ROOT
from . import keep, knowledge, load, speak, talk as calls, words
from .words import t
QUICK = (0.6, 0.3)          # end of a sentence and live text: answering needs a quicker end of turn than writing along
MODES = ("self", "ask", "write")


class Row(tk.Frame):
    """One line that can be chosen: name, small text below, small text at the right."""
    def __init__(self, parent, app, name, small="", right="", chosen=False, command=None):
        super().__init__(parent, bg=H.FIELD, highlightthickness=1, highlightbackground=H.ACCENT if chosen else H.FIELD, cursor="hand2" if command else "")
        p = app.px; left = tk.Frame(self, bg=H.FIELD); left.pack(side="left", padx=p(14), pady=p(9))
        tk.Label(left, text=name, bg=H.FIELD, fg=H.TEXT, font=(H.FONT, 11)).pack(anchor="w")
        if small: tk.Label(left, text=small, bg=H.FIELD, fg=H.FAINT, font=(H.FONT, 9)).pack(anchor="w")
        self.right = tk.Label(self, text=right, bg=H.FIELD, fg=H.ACCENT if chosen else H.FAINT, font=(H.FONT, 9)); self.right.pack(side="right", padx=p(14))
        def bind(w):
            w.bind("<Button-1>", lambda _: command())
            for c in w.winfo_children(): bind(c)
        if command: bind(self)


class Assistant(ttk.Frame):
    def __init__(self, app, on=False, output=None):
        super().__init__(app); self.app, self.scale, self.px, self.text_box = app, app.scale, app.px, app.text_box; s = load(); words.language, words.name = app.ui, s.get("name") or ""
        self.normal = E.SENTENCE_END, E.EVERY; E.SENTENCE_END, E.EVERY = QUICK
        self.output = output or s.get("output"); self.mic = s.get("mic"); self.error = ""
        self.pages = {n: ttk.Frame(self, padding=self.px(12)) for n in ("talk", "who", "know", "edit", "voice")}
        self.talk = None; self._talk_page()
        self.talk = calls.Talk(E.Engine, self.hear, s.get("mode", "ask"), s.get("source", "auto"), self.output, on, mic=self.mic)
        app.attributes("-topmost", False); self.show("talk"); self.state_changed(); self.tick()

    def keep(self):
        keep(mode=self.talk.mode, source=self.talk.source, output=self.output, mic=self.mic, name=words.name)

    def show(self, name):
        for p in self.pages.values(): p.pack_forget()
        self.page = name
        if name == "who": self.rows = None; self._who_page()
        if name == "know": self._know_page()
        if name == "voice": self._voice_page()
        self.pages[name].pack(fill="both", expand=True)

    # --- 1: the conversation
    def _talk_page(self):
        f, p = self.pages["talk"], self.px
        top = ttk.Frame(f); top.pack(fill="x")
        self.source = ttk.Button(top, command=lambda: self.show("who")); self.source.pack(side="left")
        ttk.Button(top, text=t("know"), command=lambda: self.show("know")).pack(side="left", padx=p(8))
        ttk.Button(top, text=t("voice"), command=lambda: self.show("voice")).pack(side="left")
        self.modes = {}
        for k in reversed(MODES):
            b = ttk.Button(top, text=t(k), command=lambda k=k: (self.talk.set_mode(k), self.keep())); b.pack(side="right"); self.modes[k] = b
        low = ttk.Frame(f); low.pack(side="bottom", fill="x", pady=(p(14), 0))
        self.main = ttk.Button(low, style="Main.TButton"); self.main.pack(side="left")
        self.second = ttk.Button(low); self.second.pack(side="left", padx=p(8))
        self.word = ttk.Label(low, foreground=H.FAINT, width=9); self.word.pack(side="right")
        self.switch = H.Switch(low, self.scale, lambda on: self.talk.switch(on)); self.switch.pack(side="right", padx=p(8))
        self.offer = tk.Frame(f, bg=H.FIELD, highlightthickness=1, highlightbackground=H.ACCENT)
        self.offer_text = tk.Label(self.offer, bg=H.FIELD, fg=H.TEXT, font=(H.FONT, 12), justify="left", anchor="w"); self.offer_text.pack(fill="x", padx=p(14), pady=p(10))
        self.offer.bind("<Configure>", lambda e: self.offer_text.config(wraplength=e.width - p(32)))
        box, self.text = self.text_box(f, 12); box.pack(fill="both", expand=True, pady=(p(14), 0)); self.box = box
        x = self.text; x.config(spacing3=p(8)); x.tag_config("who", foreground=H.ACCENT); x.tag_config("faint", foreground=H.FAINT); x.tag_config("note", foreground=H.FAINT, font=(H.FONT, 9))
        x.mark_set("live", "end-1c"); x.mark_gravity("live", "left")

    def hear(self, kind, v):
        """From the conversation (same thread)."""
        x = self.text; at_end = x.yview()[1] > .98
        if kind in ("line", "live"):
            x.delete("live", "end-1c")
            if kind == "line":
                who, text, small = v
                x.insert("end-1c", t("me" if who == "me" else "them"), "who"); x.insert("end-1c", text + ("" if small else "\n"))
                if small: x.insert("end-1c", "\n" + small + "\n", "note")
                x.mark_set("live", "end-1c"); x.mark_gravity("live", "left")
                if self.talk and self.talk.live: self._live(self.talk.live)
            elif v: self._live(v)
            if at_end: x.see("end")
        elif kind == "draft":
            if v: self.offer_text.config(text=v); self.offer.pack(side="bottom", fill="x", pady=(self.px(10), 0), before=self.box)
            else: self.offer.pack_forget()
            if self.talk: self.state_changed()
        elif kind == "error": self.error = v; self.state_changed()
        elif self.talk: self.state_changed()

    def _live(self, text):
        self.text.insert("end-1c", t("them"), "who"); self.text.insert("end-1c", text, "faint")

    def state_changed(self):
        k = self.talk
        self.source.config(text=t("heard", k.heard_name()))
        for m, b in self.modes.items(): b.config(style="Main.TButton" if m == k.mode else "TButton")
        if self.switch.on != k.on: self.switch.on = k.on; self.switch._draw()
        self.word.config(text=t("on" if k.on else "off"))
        busy = k.speaker.speaking() or k.question is not None
        if k.mode == "ask":
            self.main.config(text=t("say"), command=k.say_draft, state="normal" if k.draft and k.speaker.ready else "disabled")
            self.second.config(text=t("hush" if k.speaker.speaking() else "skip"), command=k.hush, state="normal" if k.draft or busy else "disabled")
        else:
            self.main.config(text=t("give" if k.taken else "take"), command=k.take, state="normal")
            self.second.config(text=t("cut"), command=k.hush, state="normal" if busy else "disabled")
        note = self.error or ("" if k.ready else t("preparing")) or (t("thinking") if k.question and k.mode != "self" else "")
        if not hasattr(self, "note"): self.note = ttk.Label(self.main.master, foreground=H.FAINT); self.note.pack(side="left", padx=self.px(8))
        self.note.config(text=note, foreground=H.ACCENT if self.error else H.FAINT)
        if self.page == "who": self._who_page()

    # --- 2: who is listened to
    def _who_page(self):
        k = self.talk; now = (k.source, k.call, tuple(sorted((e, d["name"], d["peak"] > .002) for e, d in k.progs.items())))
        if now == self.rows: return
        self.rows = now; f, p = self.pages["who"], self.px
        for c in f.winfo_children(): c.destroy()
        self._head(f, t("who"))
        def choose(e): k.set_source(e); self.keep(); self.show("talk")
        Row(f, self, t("auto"), t("auto_text"), t("now", k.progs[k.call]["name"]) if k.call in k.progs else t("no_call"),
            k.source == "auto", lambda: choose("auto")).pack(fill="x")
        ttk.Label(f, text=t("programs"), foreground=H.FAINT).pack(anchor="w", pady=(p(16), p(6)))
        progs = dict(k.progs)
        if k.source not in progs and k.source != "auto": progs[k.source] = {"name": k.heard_name(), "peak": 0, "gone": True}
        for e, d in sorted(progs.items(), key=lambda x: x[1]["name"]):
            Row(f, self, d["name"], t("tabs") if d.get("browser") else "", t("closed" if d.get("gone") else "sound" if d["peak"] > .002 else "silent"),
                k.source == e, lambda e=e: choose(e)).pack(fill="x", pady=(0, p(8)))

    # --- 3: what it knows
    def _know_page(self, problem=""):
        f, p = self.pages["know"], self.px
        for c in f.winfo_children(): c.destroy()
        self._head(f, t("what"))
        ttk.Label(f, text=t("goes"), foreground=H.FAINT).pack(anchor="w", pady=(0, p(12)))
        f = self._scrolled(f)
        for n, text, size in knowledge.items():
            r = Row(f, self, knowledge.title(n), "", size, command=lambda n=n, x=text: self._edit(n, x)); r.pack(fill="x", pady=(0, p(8)))
            if not text: r.right.config(fg=H.ACCENT)
        row = ttk.Frame(f); row.pack(fill="x", pady=(p(4), 0))
        ttk.Button(row, text=t("add"), command=self._add).pack(side="left"); ttk.Button(row, text=t("note"), command=lambda: self._edit(None, "")).pack(side="left", padx=p(8))
        ttk.Label(row, text=problem, foreground=H.ACCENT).pack(side="left", padx=p(8))
        qs = knowledge.unanswered()
        if qs: ttk.Label(f, text=t("open"), foreground=H.FAINT).pack(anchor="w", pady=(p(20), p(6)))
        for q in reversed(qs):
            r = Row(f, self, q, "", t("answer_it"), command=lambda q=q: self._edit(None, "", q)); r.right.config(fg=H.ACCENT); r.pack(fill="x", pady=(0, p(8)))

    def _scrolled(self, parent):
        """A page that scrolls when it is longer than the window."""
        c = tk.Canvas(parent, bg=H.BACK, highlightthickness=0); bar = ttk.Scrollbar(parent, command=c.yview); inner = ttk.Frame(c); w = c.create_window(0, 0, window=inner, anchor="nw")
        def fit(_=None):
            c.config(scrollregion=(0, 0, 0, max(inner.winfo_reqheight(), c.winfo_height()))); c.itemconfig(w, width=c.winfo_width())
            if inner.winfo_reqheight() > c.winfo_height() > 1: bar.pack(side="right", fill="y", before=c)
            else: bar.pack_forget()
            for l in [x for r in inner.winfo_children() if isinstance(r, Row) for x in r.winfo_children()[0].winfo_children()]: l.config(wraplength=max(self.px(200), c.winfo_width() - self.px(170)), justify="left")
        inner.bind("<Configure>", fit); c.bind("<Configure>", fit); c.config(yscrollcommand=bar.set); c.pack(side="left", fill="both", expand=True)
        self.app.bind("<MouseWheel>", lambda e: c.winfo_exists() and self.page == "know" and c.yview_scroll(-e.delta // 60, "units")); c.config(yscrollincrement=self.px(16))
        return inner

    def _add(self):
        problem = ""
        for path in filedialog.askopenfilenames(parent=self, title=t("add"), filetypes=[(t("documents"), " ".join("*" + k for k in knowledge.KINDS))]):
            try: knowledge.add(path); self.talk.learned()
            except knowledge.Problem as e: problem = "%s: %s" % (os.path.basename(path), e)
        self._know_page(problem)

    def _edit(self, name, text, question=None):
        """Writes a note or an answer; shows what was read from a file."""
        f, p = self.pages["edit"], self.px; fixed = bool(name) and not name.lower().endswith((".txt", ".md"))
        for c in f.winfo_children(): c.destroy()
        top = ttk.Frame(f); top.pack(fill="x", pady=(0, p(14))); ttk.Button(top, text=t("back"), command=lambda: self.show("know")).pack(side="right", anchor="n")
        ttk.Label(top, text=question or (knowledge.title(name) if name else t("new_note")), font=(H.FONT, 15), wraplength=p(560)).pack(side="left")
        low = ttk.Frame(f); low.pack(side="bottom", fill="x", pady=(p(14), 0)); note = ttk.Label(low, foreground=H.ACCENT)
        box, x = self.text_box(f, 12); box.pack(fill="both", expand=True); x.insert("1.0", text)
        def save():
            new = x.get("1.0", "end").strip()
            try:
                if question and new: knowledge.answer(question, new)
                elif not question: knowledge.write(name, new)
                self.talk.learned(); self.show("know")
            except knowledge.Problem as e: note.config(text=str(e))
        def gone():
            if question: knowledge.drop(question)
            else: knowledge.remove(name); self.talk.learned()
            self.show("know")
        if not fixed:
            for e in ("<Key>", "<<Paste>>", "<<Cut>>"): x.unbind(e)
            x.config(insertwidth=2, insertbackground=H.TEXT, undo=True); x.focus_set()
            ttk.Button(low, text=t("save"), style="Main.TButton", command=save).pack(side="left", padx=(0, p(8)))
        if name or question: ttk.Button(low, text=t("remove"), command=gone).pack(side="left")
        note.pack(side="left", padx=p(8)); self.editor = x; self.show("edit")

    def _head(self, f, text):
        top = ttk.Frame(f); top.pack(fill="x", pady=(0, self.px(14)))
        ttk.Label(top, text=text, font=(H.FONT, 15)).pack(side="left"); ttk.Button(top, text=t("back"), command=lambda: self.show("talk")).pack(side="right")

    # --- 4: the voice
    def _voice_page(self):
        f, p, k = self.pages["voice"], self.px, self.talk
        for c in f.winfo_children(): c.destroy()
        self._head(f, t("voice"))
        Row(f, self, t("yours"), t("free"), "", True).pack(fill="x")
        row = ttk.Frame(f); row.pack(fill="x", pady=(p(10), 0))
        ttk.Button(row, text=t("hear"), command=lambda: k.speaker.ready and k.speaker.say(words.opening())).pack(side="left")
        ttk.Button(row, text=t("record"), command=lambda: subprocess.Popen([sys.executable, "-m", "hearoglyph.assistant.record"], cwd=ROOT)).pack(side="left", padx=p(8))
        ttk.Label(f, text=t("there"), foreground=H.FAINT).pack(anchor="w", pady=(p(14), p(6)))
        there = speak.cable() is not None
        Row(f, self, t("mic"), t("mic_text"), t("ready" if there else "not_there"), there).pack(fill="x")
        def pick(label, names, extra, now, chosen):
            ttk.Label(f, text=label, foreground=H.FAINT).pack(anchor="w", pady=(p(14), p(6)))
            c = ttk.Combobox(f, state="readonly", values=[x for x, _ in extra] + names); c.pack(fill="x"); values = [v for _, v in extra] + names
            c.current(values.index(now) if now in values else 0); c.bind("<<ComboboxSelected>>", lambda _: (chosen(values[c.current()]), self.keep()))
        def out(v): self.output = k.speaker.own.name = v; k.speaker.own.missing = False
        def mic(v): self.mic = k.speaker.line_out.mic_name = v
        pick(t("out"), [n for n, _ in speak.outputs()], [(t("default"), None), (t("not_me"), speak.NOWHERE)], self.output, out)
        pick(t("my_mic"), [n for n, _ in speak.inputs()], [(t("default"), None)], self.mic, mic)
        row = ttk.Frame(f); row.pack(fill="x", pady=(p(14), p(6)))
        ttk.Label(row, text=t("name"), foreground=H.FAINT).pack(side="left"); who = tk.StringVar(self, words.name)
        tk.Entry(row, textvariable=who, bg=H.FIELD, fg=H.TEXT, insertbackground=H.TEXT, relief="flat", font=(H.FONT, 11), width=24).pack(side="left", padx=p(10), ipady=p(3))
        said = ttk.Label(f, text=t("first") + ": " + words.opening(), foreground=H.FAINT, wraplength=p(700)); said.pack(anchor="w")
        def named(*_): words.name = " ".join(who.get().split())[:40]; said.config(text=t("first") + ": " + words.opening()); self.keep(); k.learned()
        who.trace_add("write", named)

    def tick(self):
        self.talk.step(); self.next = self.after(30, self.tick)

    def destroy(self):
        """Leaving the section: the voice, Claude and the models close with it."""
        if self.talk:
            self.after_cancel(self.next); self.keep(); self.app.unbind("<MouseWheel>"); self.talk.close(); self.talk = None; E.SENTENCE_END, E.EVERY = self.normal
        super().destroy()
