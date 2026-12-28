"""The voice as a helper program, kept warm. Runs in the voice tool's own Python.

stdin, one JSON a line: {"id": 3, "text": "...", "lang": "tr"} | {"stop": 3} (drops everything up to that id)
stdout: 8 bytes (id, byte count) then 16-bit mono 24 kHz sound; count 0 = that sentence is finished; id -1 = ready.
"""
import json, os, queue, struct, sys, threading
pipe = os.fdopen(os.dup(1), "wb"); os.dup2(2, 1)          # the libraries print; the sound has a pipe of its own
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import fast

class Stop(Exception): pass
jobs, stopped = queue.Queue(), [0]

def read():
    for line in sys.stdin.buffer:
        d = json.loads(line)
        if "stop" in d: stopped[0] = max(stopped[0], d["stop"])
        else: jobs.put(d)
    os._exit(0)

def send(i, data=b""):
    pipe.write(struct.pack("<iI", i, len(data)) + data); pipe.flush()

v = fast.Voice(sys.argv[2]); v.use(sys.argv[1])
for T in v.paint.SIZES[:6]: v.paint.record(T)
v.stream("Merhaba, bir saniye bakıyorum.", lambda y: None)
threading.Thread(target=read, daemon=True).start()
send(-1)
while True:
    d = jobs.get(); i = d["id"]
    def play(y):
        if i <= stopped[0]: raise Stop
        send(i, (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    try:
        if i > stopped[0]: v.stream(d["text"], play, lang=d.get("lang", "tr"))
    except Stop: pass
    except Exception as e: print("voice:", type(e).__name__, e, file=sys.stderr, flush=True)
    send(i)
