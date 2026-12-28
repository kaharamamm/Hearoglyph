"""The conversation: decides when to answer, in which way, and when to be quiet. No window in here.

tell(kind, value) goes to the screen: "line" (who, text, note) | "live" text | "draft" text | "state" | "error" text
"""
import os, queue, re, time
from . import brain, knowledge, listen, speak, words
from .words import intro, opening, t as say

SILENCE = 0.05      # after a finished sentence: how long nothing may follow before it answers (s)


class Talk:
    def __init__(self, engine_class, tell, mode="ask", source="auto", output=None, on=False, thinker=brain.Claude, mic=None):
        self.tell, self.mode, self.source, self.brain_class = tell, mode, source, thinker
        self.events = queue.Queue(); put = lambda k, v=None: self.events.put((k, v))
        self.put = put
        self.engine = engine_class("fast", put); self.track = self.engine.tracks["them"]; self.track.active = True
        self.on = on; (self.engine.on.set if on else self.engine.on.clear)(); self.engine.start()
        self.speaker = speak.Speaker(put, output, mic); self.brain = None; self.said_so_far = []; self.names = []; self.stale = False
        self.progs, self.call, self.following, self.tap = {}, None, None, None
        self.pending, self.live, self.last = [], "", 0.0
        self.question, self.words, self.draft, self.taken = None, [], "", False
        self.greeted = self.ready = False; self.spoken = None; self.sound_at = {}; self.looked = 0.0; self.delays = []
        self.new_talk()

    # --- what is listened to
    def look(self):
        """Every second: which programs there are, is one in a call, is the right one followed."""
        self.progs = listen.programs(); before, self.call = self.call, listen.in_call(self.progs)
        want = self.call if self.source == "auto" else self.source if self.source in self.progs else None
        aim = ("one", self.progs[want]["pid"]) if want else ("all", os.getpid()) if self.source == "auto" else None
        if not self.on: aim = None
        if self.tap and (self.tap.error or not self.tap.is_alive()): self.tap = None; self.following = None
        if aim != self.following:
            if self.tap: self.tap.close(); self.tap = None
            if aim: self.tap = listen.Tap(aim[1], self.track.queue, exclude=aim[0] == "all")
            self.following = aim
        if self.call != before and self.on:
            self.new_talk()
            if self.call and self.answers() and self.mode == "self": self.greet(opening())
        if self.answers() and self.brain is None: self.begin(); self.brain.ask(say("warm"))          # Claude has read what it knows before the first question
        self.floor(); self.tell("state", None)

    def floor(self):
        """The user's own microphone reaches the call unless the assistant answers by itself."""
        self.speaker.microphone(self.call is not None, not self.on or self.taken or self.mode != "self")

    def heard_name(self):
        e = self.call if self.source == "auto" else self.source
        return self.progs[e]["name"] if e in self.progs else listen.NAMES.get(e, e) if e else say("everything")

    def answers(self):
        """In Automatic it answers only while a call is open."""
        return self.on and not self.taken and (self.source != "auto" or self.call is not None)

    # --- the user's hand
    def set_source(self, exe):
        self.source = exe; self.new_talk(); self.look()

    def set_mode(self, mode):
        self.mode = mode; self.hush(); self.floor(); self.tell("state", None)

    def switch(self, on):
        self.on = on
        if on: self.engine.reset(); self.engine.on.set()
        else: self.engine.on.clear(); self.hush(); self.pending.clear()
        self.look()

    def take(self):
        self.taken = not self.taken; self.hush(); self.pending.clear(); self.floor(); self.tell("state", None)

    def hush(self):
        """Stops the answer being thought, shown or spoken."""
        if self.brain: self.brain.cancel()
        self.speaker.stop(); self.question, self.words, self.draft = None, [], ""; self.tell("draft", "")

    def say_draft(self):
        if self.draft:
            t = self.draft; self.spoken = None; self.draft = ""; self.tell("draft", ""); self.tell("line", ("me", clean(t), self.note(t))); self.speak(t)

    def new_talk(self):
        self.hush(); self.pending.clear(); self.greeted = False; self.said_so_far = []
        if self.brain: self.brain.close()
        self.brain = None

    def begin(self):
        if self.brain: self.brain.close()
        self.stale = False; self.names = knowledge.sources(); self.brain = self.brain_class(self.put, knowledge.text())

    def learned(self):
        """What it knows has changed: the next question goes to a Claude that knows it."""
        self.stale = True

    def think(self, text):
        ask = text
        if self.brain is None or self.stale or self.brain.p.poll() is not None:
            self.begin()
            if self.said_so_far: ask = say("so_far", "\n".join(self.said_so_far[-20:]), text)
        self.said_so_far.append(say("them_said", text))
        self.question = (self.brain.ask(ask), text); self.asked_at = time.monotonic(); self.words = []; self.tell("state", None)

    # --- speaking: always opens by saying that it is an AI
    def greet(self, text, lang=None):
        self.greeted = True; self.tell("line", ("me", text, "")); return self.speaker.say(text, lang or words.language)

    def speak(self, text):
        lang = language(text) or self.spoken or words.language
        if not self.greeted: self.greet(intro(lang), lang)
        return self.speaker.say(clean(text), lang) if clean(text) else 0

    # --- everything that happens, on the window's thread
    def step(self):
        now = time.monotonic()
        if now - self.looked > 1: self.looked = now; self.look()
        while True:
            try: k, v = self.events.get_nowait()
            except queue.Empty: break
            if k == "live":
                self.live = v[1]; self.tell("live", v[1])
                if v[1]: self.last = now
                if len(v[1].split()) >= 2 and self.speaker.speaking() and self.mode == "self": self.hush()       # the other side talks: let them
            elif k == "final":
                self.live = ""; self.last = now; self.tell("live", ""); self.tell("line", ("them", v[1], ""))
                if self.answers(): self.pending.append(v[1]); self.speaker.warm()
            elif k == "words" and self.question and v[0] == self.question[0]:
                if "[quiet]" in v[1]: continue
                if not self.words: self.spoken = language(v[1])
                self.words.append(v[1])
                if self.mode == "self": self.said = self.speak(v[1])
            elif k == "answer" and self.question and v[0] == self.question[0]:
                t = v[1]; q = self.question[1]; self.question = None
                if "[quiet]" in t: self.tell("state", None); continue
                if "[?]" in t: knowledge.not_known(q)
                self.said_so_far.append(say("i_said", clean(t)))
                if self.mode == "ask": self.draft = t; self.tell("draft", clean(t))
                else: self.tell("line", ("me", clean(t), self.note(t)))
                self.tell("state", None)
            elif k == "brain" and (not v[0] or self.question): self.question = None; self.tell("error", v[1]) if v[0] else None
            elif k == "first": self.sound_at[v] = now; self.delays.append(now - self.last)
            elif k == "error": self.tell("error", v)
            elif k == "output": self.tell("error", say("no_output"))
            elif k == "voice" and not v: self.tell("error", say("voice_gone"))
            if k in ("ready", "voice", "said"):
                self.ready = self.speaker.ready and hasattr(self.engine, "live_model"); self.tell("state", None)
        if self.pending and not self.live and now - self.last > SILENCE and not self.speaker.speaking():
            if self.question: self.brain.cancel()
            text = " ".join(self.pending); self.pending.clear(); self.draft = ""; self.tell("draft", ""); self.think(text)

    def note(self, t):
        if "[?]" in t: return say("not_known")
        n = [int(x) for g in re.findall(r"\[([\d,\s]+)\]", t) for x in re.findall(r"\d+", g)]
        n = [self.names[i - 1] for i in dict.fromkeys(n) if 0 < i <= len(self.names)]
        return say("from", ", ".join(n)) if n else ""

    def close(self):
        if self.tap: self.tap.close()
        self.engine.quit.set(); self.speaker.close()
        if self.brain: self.brain.close(); self.brain = None
        if self.engine.is_alive(): self.engine.join(8)      # its models leave the graphics card before the other section loads its own


def clean(t): return re.sub(r"\s*\[(\?|en|tr|quiet|\d+(?:\s*,\s*\d+)*)\]\s*", " ", t).strip()
def language(t): return "en" if "[en]" in t else "tr" if "[tr]" in t else None
