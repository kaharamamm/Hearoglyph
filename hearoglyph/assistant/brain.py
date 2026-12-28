"""Writes the answers. Any engine with ask(text), cancel(), close() and the same events can take Claude's place."""
import json, os, re, subprocess, tempfile, threading, time
from . import claude, start
from .words import rules, t


class Claude:
    """One conversation, kept open. event(kind, (question number, value)): "words" a whole sentence, "answer" the finished text, "brain" error text."""
    def __init__(self, event, knowledge="", model="sonnet"):
        self.event, self.n, self.asked, self.done = event, 0, 0, 0
        self.times = {}
        self.f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf8", delete=False)          # too long for a command line
        self.f.write(rules() + (knowledge.strip() or t("no_knowledge"))); self.f.close()
        cmd = [claude() or "claude", "-p", "--model", model, "--input-format", "stream-json", "--output-format", "stream-json", "--include-partial-messages", "--verbose",
               "--strict-mcp-config", "--setting-sources", "", "--tools", "", "--no-session-persistence", "--system-prompt-file", self.f.name]
        self.p = start(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf8", cwd=tempfile.gettempdir(),
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self._read, daemon=True).start()

    def ask(self, text):
        self.n += 1; self.asked = self.n; self.times[self.n] = time.monotonic()
        try:
            self.p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"); self.p.stdin.flush()
        except OSError:
            self.event("brain", (self.n, t("no_claude")))
        return self.n

    def cancel(self):
        self.asked = 0

    def _read(self):
        n, text, sent = 1, "", 0
        def pieces(final):
            nonlocal sent
            while True:
                m = re.search(r"[.!?…]+(?=\s|$)" if final else r"[.!?…]+(?=\s)", text[sent:][25:])
                end = sent + 25 + m.end() if m else len(text) if final else 0
                s = text[sent:end].strip()
                if not end or not s: return
                sent = end
                if n == self.asked: self.event("words", (n, s))
        for line in self.p.stdout:
            try: d = json.loads(line)
            except ValueError: continue
            e = d.get("event", {})
            if d.get("type") == "stream_event" and e.get("type") == "content_block_delta" and "text" in e["delta"]:
                text += e["delta"]["text"]; pieces(False)
            elif d.get("type") == "result":
                if d.get("is_error"):
                    if n == self.asked: self.event("brain", (n, str(d.get("result"))[:200]))
                else:
                    pieces(True)
                    if n == self.asked: self.event("answer", (n, text.strip()))
                self.done, n, text, sent = n, n + 1, "", 0
        self.event("brain", (0, t("claude_gone")))

    def close(self):
        self.cancel()
        try: self.p.stdin.close(); self.p.wait(2)
        except (OSError, subprocess.TimeoutExpired): self.p.kill()
        try: os.remove(self.f.name)
        except OSError: pass
