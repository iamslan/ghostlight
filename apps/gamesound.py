"""Lights that follow whatever this PC is playing: a game, a film, music. Windows only.

It reads the loudness meter Windows keeps for the speakers. It records nothing and never touches the game.
  python gamesound.py          shows the meter
"""
import ctypes, os, sys, threading, time

class Meter:
    """The loudness of the PC's sound output, 0 to 1. Use it from the thread that made it."""
    def __init__(self):
        if os.name != "nt": raise OSError("Following the PC's sound works on Windows only.")
        self.ole = ctypes.OleDLL("ole32"); self.device = self.meter = None
        self.ole.CoInitializeEx(None, 0); self.all = self._make("{BCDE0395-E52F-467C-8E3D-C4579291692E}", "{A95664D2-9614-4F35-A746-DE8DB63617E6}"); self.open()
    def _guid(self, s): b = (ctypes.c_byte * 16)(); self.ole.CLSIDFromString(ctypes.c_wchar_p(s), b); return b
    def _make(self, cls, iface): p = ctypes.c_void_p(); self.ole.CoCreateInstance(self._guid(cls), None, 23, self._guid(iface), ctypes.byref(p)); return p
    def _call(self, obj, slot, *args, types=()):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(table[slot])(obj, *args)
    def _free(self, obj):
        if obj: ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0][2])(obj)
    def open(self):
        """Follows the current output again, for when headphones were plugged in."""
        d, m = ctypes.c_void_p(), ctypes.c_void_p()
        self._call(self.all, 4, 0, 0, ctypes.byref(d), types=(ctypes.c_int, ctypes.c_int, ctypes.c_void_p))                                              # GetDefaultAudioEndpoint
        try: self._call(d, 3, self._guid("{C02216F6-8C67-4B5B-9D00-D008E73E0064}"), 23, None, ctypes.byref(m), types=(ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p))  # Activate
        except OSError: self._free(d); raise
        self._free(self.meter); self._free(self.device); self.device, self.meter = d, m
    def read(self): f = ctypes.c_float(); self._call(self.meter, 3, ctypes.byref(f), types=(ctypes.c_void_p,)); return f.value
    def close(self):
        """Releases the COM objects and the apartment, on the thread that made them."""
        self._free(self.meter); self._free(self.device); self._free(self.all); self.meter = self.device = self.all = None
        try: self.ole.CoUninitialize()
        except OSError: pass

class Mixer:
    """Loudness in, three lights out: the eye follows every sound, the outer lights breathe with the scene, red marks sudden loud moments."""
    def __init__(self): self.top, self.fast, self.slow, self.red = 0.1, 0.0, 0.0, 0.0
    def step(self, loud):
        self.top = max(0.05, loud, self.top * 0.998)                    # a quiet PC still gets the whole range of light
        x = min(1.0, loud / self.top) if loud > 0.003 else 0.0
        jump = x - self.slow; self.fast = x if x > self.fast else self.fast * 0.7 + x * 0.3; self.slow += (x - self.slow) * 0.12
        self.red = 1.0 if jump > 0.5 and x > 0.75 else self.red * 0.75
        return {"Inner light": self.fast ** 2, "Outer lights": self.slow ** 1.5, "Red light": self.red if self.red > 0.08 else 0.0}

class SoundLights:
    """Sends the lights about 12 times a second, and only when they change. `free()` says whether they may be used now."""
    def __init__(self, ghost, free=lambda: True, meter=Meter): self.ghost, self.free, self.make, self.on, self.problem, self.thread, self.busy, self.before = ghost, free, meter, False, "", None, False, None
    def start(self):
        if self.on: return
        self.on, self.problem = True, ""; self.thread = threading.Thread(target=self._run, daemon=True); self.thread.start()
    def stop(self):
        self.on = False
        if self.thread and self.thread is not threading.current_thread(): self.thread.join(3)
    def _run(self):
        try: meter = self.make()
        except OSError as e: self.on, self.problem = False, str(e) if "Windows only" in str(e) else "Windows shows no sound output."; return
        mix, sent, g, last_open = Mixer(), {}, None, time.monotonic(); self.before = None
        def put_back():
            if g and self.before and not g.closed:
                try:
                    for n, (on, b, e) in self.before.items(): g.light(n, bool(on), b or 1.0, e or "None", borrow=True)
                except OSError: pass
        while self.on:
            time.sleep(0.08)
            try:
                if time.monotonic() - last_open > 5: last_open = time.monotonic(); meter.open()
                loud = meter.read()
            except OSError: loud = 0.0
            now = self.ghost()
            if now is None or now.closed: g = self.before = None; self.busy = False; continue
            if not self.free():
                if self.before: put_back(); self.before = None
                self.busy = False
                continue
            self.busy = True
            if now is not g or self.before is None: g, sent = now, {}; self.before = {n: (l.get("on"), l.get("brightness"), l.get("effect")) for n, l in g.lights.items()}
            try:
                for n, v in mix.step(loud).items():
                    v = round(v * 20) / 20
                    if n in g.lights and sent.get(n) != v: g.light(n, v > 0, max(v, 0.05), "None", borrow=True); sent[n] = v
            except OSError: pass
        put_back(); self.before = None; self.busy = False; getattr(meter, "close", lambda: None)()   # free the COM objects, or each restart leaks them

if __name__ == "__main__":
    m = Meter()
    for _ in range(100): v = m.read(); sys.stdout.write("\r%-60s" % ("#" * int(v * 60))); sys.stdout.flush(); time.sleep(0.1)
    print()
