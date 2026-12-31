"""A pretend Ghost for trying the apps without the real one: python fakeghost.py  (then: server.py --ghost 127.0.0.1)
It fetches and measures the sounds it is told to play."""
import os, socket, struct, sys, threading, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from ghostclient import field, parse, varint, u32, f32, text
LIGHTS = {1: "Inner light", 2: "Outer lights", 3: "Red light"}; EFFECTS = ["Pulse", "Blink", "Flicker", "Sound", "Auto"]
class FakeGhost:
    def __init__(self, port=6053):
        self.light = {k: [k == 1, 1.0, "None"] for k in LIGHTS}; self.volume, self.muted, self.state, self.heard, self.clients = 0.5, False, 1, [], []
        self.s = socket.create_server(("127.0.0.1", port)); threading.Thread(target=self.run, daemon=True).start()
    def run(self):
        while True:
            try: c, _ = self.s.accept()
            except OSError: return
            self.clients.append(c); threading.Thread(target=self.serve, args=(c,), daemon=True).start()
    def send(self, c, t, b=b""):
        try: c.sendall(b"\0" + varint(len(b)) + varint(t) + b)
        except OSError: pass
    def k(self, n): return b"\x0d" + struct.pack("<I", n)
    def tell(self, c=None):
        for x in [c] if c else self.clients:
            for k, (on, b, e) in self.light.items(): self.send(x, 24, self.k(k) + field(2, on) + field(3, b) + field(9, e))
            self.send(x, 64, self.k(9) + field(2, self.state) + field(3, self.volume) + field(4, self.muted))
    def play(self, url):
        self.state = 4; self.tell()
        try: d = urllib.request.urlopen(url, timeout=5).read()
        except OSError as e: d = repr(e).encode()
        self.heard.append(d); time.sleep(min(2, len(d) / 44100)); self.state = 1; self.tell()
    def serve(self, c):
        f = c.makefile("rb")
        def number():
            v = s = 0
            while True:
                x = f.read(1)[0]; v |= (x & 127) << s; s += 7
                if x < 128: return v
        try:
            while f.read(1) == b"\0":
                n = number(); t = number(); m = parse(f.read(n))
                if t == 1: self.send(c, 2, field(1, 1) + field(2, 9))
                elif t == 9: self.send(c, 10, field(2, "ghost-fake") + field(3, "02:00:00:00:00:01") + field(9, "pretend"))
                elif t == 11:
                    for k, n in LIGHTS.items(): self.send(c, 15, field(1, "l%d" % k) + b"\x15" + struct.pack("<I", k) + field(3, n) + b"".join(field(11, e) for e in EFFECTS))
                    self.send(c, 63, field(1, "speaker") + b"\x15" + struct.pack("<I", 9) + field(3, "Speaker"))
                elif t == 20: self.tell(c)
                elif t == 7: self.send(c, 8)
                elif t == 32:
                    l = self.light[u32(m)]
                    if 2 in m: l[0] = bool(m.get(3, [0])[0])
                    if 4 in m: l[1] = f32(m, 5)
                    if 18 in m: l[2] = text(m, 19)
                    self.tell()
                elif t == 65:
                    if 4 in m: self.volume = f32(m, 5); self.tell()
                    if 2 in m and m.get(3, [0])[0] in (3, 4): self.muted = m[3][0] == 3; self.tell()
                    if 6 in m: threading.Thread(target=self.play, args=(text(m, 7),), daemon=True).start()
        except (OSError, IndexError, ValueError): pass
        if c in self.clients: self.clients.remove(c)
if __name__ == "__main__": FakeGhost(); print("A pretend Ghost is listening.", flush=True); threading.Event().wait()
