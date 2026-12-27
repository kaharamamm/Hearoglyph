"""Shortcut keys that work in every program (off until the person turns them on)."""
import ctypes
import queue
import threading
from ctypes import wintypes

KEYS = {1: ("copy", 0x78), 2: ("listen", 0x79)}  # Ctrl+F9, Ctrl+F10
CONTROL, NO_REPEAT, WM_HOTKEY, WM_QUIT = 0x2, 0x4000, 0x312, 0x12


class Keys:
    def __init__(self):
        self.queue, self.thread, self.id = queue.Queue(), None, 0

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        """False when another program has the keys."""
        if self.running():
            return True
        ready, ok = threading.Event(), []

        def work():
            u = ctypes.windll.user32
            self.id = ctypes.windll.kernel32.GetCurrentThreadId()
            taken = [i for i, (_, key) in KEYS.items() if u.RegisterHotKey(None, i, CONTROL | NO_REPEAT, key)]
            ok.append(len(taken) == len(KEYS))
            ready.set()
            m = wintypes.MSG()
            while ok[0] and u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
                if m.message == WM_HOTKEY and m.wParam in KEYS:
                    self.queue.put(KEYS[m.wParam][0])
            for i in taken:
                u.UnregisterHotKey(None, i)
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()
        ready.wait(2)
        return bool(ok and ok[0])

    def stop(self):
        if self.running():
            ctypes.windll.user32.PostThreadMessageW(self.id, WM_QUIT, 0, 0)
            self.thread.join(2)

    def pressed(self):
        out = []
        while not self.queue.empty():
            out.append(self.queue.get_nowait())
        return out
