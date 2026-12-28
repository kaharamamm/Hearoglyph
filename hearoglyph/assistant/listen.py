"""What can be listened to: the programs that make sound, whether one is in a call, and the sound of one of them."""
import ctypes as C, os, threading, time, uuid, winreg
from ctypes import wintypes as T
import numpy as np

P, U, H = C.c_void_p, C.c_uint32, C.c_long
def guid(s): return (C.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)
CLIENT, CAPTURE = guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317")
ENUMERATOR, IENUM = guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
MANAGER, CONTROL2, METER = guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), guid("C02216F6-8C67-4B5B-9D00-D008E73E0064")
OK_IIDS = {uuid.UUID(x).bytes_le for x in ("00000000-0000-0000-C000-000000000046", "41D949AB-9862-444A-80F6-C261334DA5EB", "94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90")}
class Params(C.Structure): _fields_ = [("type", C.c_int), ("pid", U), ("mode", C.c_int)]
class Blob(C.Structure): _fields_ = [("vt", C.c_ushort), ("r", C.c_ushort * 3), ("size", U), ("data", P)]
class Fmt(C.Structure): _pack_ = 1; _fields_ = [("tag", C.c_ushort), ("ch", C.c_ushort), ("rate", U), ("bps", U), ("align", C.c_ushort), ("bits", C.c_ushort), ("cb", C.c_ushort)]
class Entry(C.Structure): _fields_ = [("size", U), ("use", U), ("pid", U), ("heap", C.c_size_t), ("mod", U), ("threads", U), ("parent", U), ("pri", C.c_long), ("flags", U), ("exe", C.c_wchar * 260)]
QI = C.WINFUNCTYPE(H, P, P, C.POINTER(P)); RF = C.WINFUNCTYPE(U, P); AC = C.WINFUNCTYPE(H, P, P)
ole, k32 = C.windll.ole32, C.windll.kernel32
k32.CreateToolhelp32Snapshot.restype = P; k32.CloseHandle.argtypes = [P]
k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [P, P]

NAMES = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "opera": "Opera", "brave": "Brave", "ms-teams": "Teams", "discord": "Discord", "zoom": "Zoom",
         "whatsapp": "WhatsApp", "whatsapp.root": "WhatsApp", "telegram": "Telegram", "skype": "Skype", "slack": "Slack"}
BROWSERS = {"chrome", "msedge", "firefox", "opera", "brave"}
# these hold the microphone without being a call
NOT_CALLS = ("nvidia broadcast", "obs64", "obs32", "voicemeeter", "steam", "python", "sesli", "hearoglyph", "audacity", "ngenuity", "steelseries")


def call(o, i, types, *a):
    f = C.cast(C.cast(o, C.POINTER(P))[0], C.POINTER(P))[i]
    r = C.WINFUNCTYPE(H, P, *types)(f)(o, *a)
    if r < 0: raise OSError(f"0x{r & 0xffffffff:08X} at {i}")
    return r

def free(o):
    if o: C.WINFUNCTYPE(U, P)(C.cast(C.cast(o, C.POINTER(P))[0], C.POINTER(P))[2])(o)

def processes():
    """{pid: (parent, exe name without .exe, lower case)}"""
    s = k32.CreateToolhelp32Snapshot(2, 0); e = Entry(size=C.sizeof(Entry)); out = {}
    ok = k32.Process32FirstW(s, C.byref(e))
    while ok:
        n = e.exe.lower(); out[e.pid] = (e.parent, n[:-4] if n.endswith(".exe") else n); ok = k32.Process32NextW(s, C.byref(e))
    k32.CloseHandle(s)
    return out

def programs():
    """{exe: {"name", "pid" (its topmost process), "peak"}} of the programs with a sound session, ourselves left out."""
    ole.CoInitializeEx(None, 0); tree = processes(); me = os.getpid(); out = {}
    en, col, n = P(), P(), U()
    ole.CoCreateInstance(ENUMERATOR, None, 23, IENUM, C.byref(en))
    if not en: return out
    try:
        call(en, 3, (C.c_int, U, P), 0, 1, C.byref(col)); call(col, 3, (P,), C.byref(n))
        for i in range(n.value):
            dev, man, ses, c = P(), P(), P(), C.c_int()
            try:
                call(col, 4, (U, P), i, C.byref(dev)); call(dev, 3, (P, U, P, P), MANAGER, 23, None, C.byref(man)); call(man, 5, (P,), C.byref(ses)); call(ses, 3, (P,), C.byref(c))
                for j in range(c.value):
                    a, b, m = P(), P(), P()
                    try:
                        call(ses, 4, (C.c_int, P), j, C.byref(a)); call(a, 0, (P, P), CONTROL2, C.byref(b)); call(a, 0, (P, P), METER, C.byref(m))
                        pid, v = U(), C.c_float(); call(b, 14, (P,), C.byref(pid)); call(m, 3, (P,), C.byref(v)); pid = pid.value
                        if not pid or pid not in tree or pid == me or tree[pid][0] == me or tree[pid][1] == "nvidia broadcast": continue
                        exe = tree[pid][1]; top = pid
                        while tree.get(tree[top][0], (0, ""))[1] == exe: top = tree[top][0]
                        d = out.setdefault(exe, {"name": NAMES.get(exe) or exe[:1].upper() + exe[1:], "pid": top, "peak": 0.0, "browser": exe in BROWSERS})
                        d["peak"] = max(d["peak"], v.value)
                    except OSError: pass
                    finally: free(m); free(b); free(a)
            except OSError: pass
            finally: free(ses); free(man); free(dev)
    except OSError: pass
    finally: free(col); free(en)
    return out

def in_call(progs):
    """The exe of a program that has the microphone open and can be heard, or None."""
    root = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    for sub in (r"\NonPackaged", ""):
        try: h = winreg.OpenKey(winreg.HKEY_CURRENT_USER, root + sub)
        except OSError: continue
        for i in range(winreg.QueryInfoKey(h)[0]):
            k = winreg.EnumKey(h, i)
            try:
                if winreg.QueryValueEx(winreg.OpenKey(h, k), "LastUsedTimeStop")[0]: continue
            except OSError: continue
            n = k.split("#")[-1].lower(); n = n[:-4] if n.endswith(".exe") else n
            if n.startswith(NOT_CALLS): continue
            for exe in progs:
                if exe == n or exe in n and len(exe) > 4: return exe
    return None


class Tap(threading.Thread):
    """Puts the sound of one program (and its children) into a queue, or of everything except that program."""
    def __init__(self, pid, into, exclude=False):
        super().__init__(daemon=True)
        self.pid, self.into, self.exclude, self.quit, self.error = pid, into, exclude, threading.Event(), None
        self.start()

    def run(self):
        try: self._run()
        except OSError as e: self.error = str(e)

    def _run(self):
        ole.CoInitializeEx(None, 0); done = threading.Event()
        def qi(this, iid, pp):
            if C.string_at(iid, 16) in OK_IIDS: pp[0] = this; return 0
            pp[0] = None; return -2147467262
        fs = (QI(qi), RF(lambda t: 2), RF(lambda t: 1), AC(lambda t, op: done.set() or 0))
        vt = (P * 4)(*[C.cast(f, P).value for f in fs]); obj = (P * 1)(C.addressof(vt))
        pr = Params(1, self.pid, 1 if self.exclude else 0); b = Blob(vt=65, size=C.sizeof(pr), data=C.addressof(pr)); op = P()
        r = C.windll.mmdevapi.ActivateAudioInterfaceAsync(C.c_wchar_p("VAD\\Process_Loopback"), CLIENT, C.byref(b), C.byref(obj), C.byref(op))
        if r < 0 or not done.wait(5): raise OSError(f"activate 0x{r & 0xffffffff:08X}")
        hr, cl = H(), P(); call(op, 3, (P, P), C.byref(hr), C.byref(cl))
        if hr.value < 0: raise OSError(f"result 0x{hr.value & 0xffffffff:08X}")
        f = Fmt(1, 1, 16000, 32000, 2, 16, 0)
        call(cl, 3, (C.c_int, U, C.c_int64, C.c_int64, P, P), 0, 0x20000 | 0x80000000, 2000000, 0, C.byref(f), None)
        cap = P(); call(cl, 14, (P, P), CAPTURE, C.byref(cap)); call(cl, 10, ())
        while not self.quit.is_set():
            n = U(); call(cap, 5, (P,), C.byref(n))
            if not n.value: time.sleep(.01); continue
            d, k, fl = P(), U(), U(); call(cap, 3, (P, P, P, P, P), C.byref(d), C.byref(k), C.byref(fl), None, None)
            x = np.zeros(k.value, "f") if fl.value & 2 else np.frombuffer(C.string_at(d, k.value * 2), "<i2").astype("f") / 32768
            call(cap, 4, (U,), k); self.into.put(x)
        call(cl, 11, ()); free(cap); free(cl); free(op)

    def close(self): self.quit.set()
