"""Talk to a Ghost from Python (standard library only). The Ghost speaks the ESPHome protocol.

    with Ghost("192.168.1.50") as g:
        g.light("Red light", brightness=0.5, effect="Pulse")
        g.say("http://my-pc:8000/hello.mp3")
        g.wait_idle()
"""
import socket, struct, threading, time

def varint(v):
    b = b""
    while v > 127: b += bytes([v & 127 | 128]); v >>= 7
    return b + bytes([v])
def field(n, v):
    if isinstance(v, bool) or isinstance(v, int): return varint(n << 3) + varint(int(v))
    if isinstance(v, float): return varint(n << 3 | 5) + struct.pack("<f", v)
    if isinstance(v, str): v = v.encode()
    return varint(n << 3 | 2) + varint(len(v)) + v
def key(k): return b"\x0d" + struct.pack("<I", k)
def get_varint(b, i):
    v = s = 0
    while True:
        c = b[i]; i += 1; v |= (c & 127) << s; s += 7
        if c < 128: return v, i
def parse(b):
    """{field: [values]}; 32-bit fields come back as 4 raw bytes"""
    out, i = {}, 0
    while i < len(b):
        t, i = get_varint(b, i)
        if t & 7 == 0: v, i = get_varint(b, i)
        elif t & 7 == 5: v = b[i:i + 4]; i += 4
        elif t & 7 == 1: v = b[i:i + 8]; i += 8
        elif t & 7 == 2: n, i = get_varint(b, i); v = b[i:i + n]; i += n
        else: raise ValueError("bad message")
        if i > len(b): raise ValueError("message cut short")
        out.setdefault(t >> 3, []).append(v)
    return out
def u32(m, n=1): return struct.unpack("<I", m[n][0])[0]
def f32(m, n): return struct.unpack("<f", m[n][0])[0] if n in m else 0.0
def text(m, n): return m[n][0].decode() if n in m else ""

IDLE, PLAYING, PAUSED, ANNOUNCING = 1, 2, 3, 4

class Ghost:
    def __init__(self, host, port=6053, timeout=8):
        self.s = socket.create_connection((host, port), timeout); self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); self.buf = b""; self.lock = threading.Lock()
        self.info, self.lights, self.player, self.keys, self.media, self.closed = {}, {}, {}, {}, {}, False
        self.changed = None                                     # called when the player changes
        self._ready = threading.Event(); self._send(1, field(1, "ghostclient") + field(2, 1) + field(3, 14))
        for t in (9, 11, 20): self._send(t)
        self.s.settimeout(20); threading.Thread(target=self._loop, daemon=True).start()
        if not self._ready.wait(timeout): self.close(); raise OSError("the Ghost did not answer")
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
    def close(self):
        self.closed = True
        try: self.s.close()
        except OSError: pass
    def _send(self, t, body=b""):
        with self.lock: self.s.sendall(b"\0" + varint(len(body)) + varint(t) + body)
    def _exact(self, n):
        while len(self.buf) < n:
            d = self.s.recv(4096)
            if not d: raise OSError("closed")
            self.buf += d
        r, self.buf = self.buf[:n], self.buf[n:]; return r
    def _varint(self):
        v = s = 0
        while True:
            c = self._exact(1)[0]; v |= (c & 127) << s; s += 7
            if c < 128: return v
    def _loop(self):
        quiet = 0
        try:
            while not self.closed:
                try:
                    if not self.buf: self.buf = self.s.recv(4096);
                    if not self.buf: break
                except socket.timeout:
                    quiet += 1
                    if quiet > 1: break                           # it did not even answer our ping: the link is dead
                    self._send(7); continue
                quiet = 0
                if self._exact(1) != b"\0": raise ValueError("not an ESPHome device")
                n, t = self._varint(), self._varint(); self._on(t, parse(self._exact(n)))
        except Exception: pass                                   # any error ends the connection; catch all so the thread cannot die with closed still False
        finally: self.close()                                    # always mark it closed and shut the socket, so the daemon reconnects
    def _on(self, t, m):
        if t == 2: self.hello = m
        elif t == 10: self.info = {"name": text(m, 2), "mac": text(m, 3), "version": text(m, 9), "model": text(m, 6), "project": text(m, 8), "raw": m}
        elif t == 15: self.keys[u32(m, 2)] = text(m, 3); self.lights[text(m, 3)] = {"effects": [e.decode() for e in m.get(11, [])], "modes": m.get(12)}
        elif t == 63: self.media = m; self.player_key = u32(m, 2)
        elif t == 24:
            name = self.keys.get(u32(m)) if 1 in m else None     # a light's state can arrive before its description: skip until we know the light
            if name in self.lights: self.lights[name].update(on=bool(m.get(2, [0])[0]), brightness=f32(m, 3), effect=text(m, 9))
        elif t == 64:
            self.player = {"state": m.get(2, [0])[0], "volume": f32(m, 3), "muted": bool(m.get(4, [0])[0])}; self._ready.set()
            if self.changed: self.changed()
        elif t == 7: self._send(8)
    def light(self, name, on=True, brightness=None, effect=None, borrow=False):
        """borrow: only for now. The Ghost does not remember it, and goes back when this connection ends."""
        k = next(k for k, n in self.keys.items() if n == name); b = key(k) + field(2, True) + field(3, on)
        if brightness is not None: b += field(4, True) + field(5, float(brightness))
        if effect is not None: b += field(18, True) + field(19, effect)
        if borrow: b += field(16, True)
        self._send(32, b)
    def play(self, url, announcement=False): self._send(65, key(self.player_key) + field(6, True) + field(7, url) + field(8, True) + field(9, announcement))
    def say(self, url): self.play(url, True)
    def command(self, c): self._send(65, key(self.player_key) + field(2, True) + field(3, {"play": 0, "pause": 1, "stop": 2, "mute": 3, "unmute": 4, "volume_up": 6, "volume_down": 7}[c]))
    def volume(self, v): self._send(65, key(self.player_key) + field(4, True) + field(5, float(v)))
    def wait(self, test, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if test(): return True
            time.sleep(0.05)
        return False
    def wait_idle(self, timeout=60): time.sleep(0.5); return self.wait(lambda: self.player.get("state") == IDLE, timeout)
