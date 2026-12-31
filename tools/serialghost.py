"""Control a Ghost over its USB serial console: a stand-in for ghostclient.Ghost that needs no network.

The firmware has a plain-text console on the USB line (115200 8N1). This drives the Ghost through it, so
one on the desk answers over the cable with no Wi-Fi discovery and no network round-trip. Audio still goes
over Wi-Fi: 'say URL' only tells the Ghost to fetch the sound itself, so the Ghost must still be on the
network for anything to be heard. Lights, volume and stop are fully local.

Only the safe control commands are ever written: light, volume, play, say, stop, info, sound, state. Never
forget, join, restart, key, or anything that writes settings; the console text is plain ASCII, which can
never match the firmware's flash trigger (that needs zero bytes).

    with SerialGhost("COM7") as g:
        g.light("Red light", brightness=0.5, effect="Pulse")
        g.say("http://my-pc:8750/sound/hello.mp3")
"""
import re, threading, time
from serialport import SerialPort

LIGHT = {"Outer lights": "outer", "Inner light": "inner", "Red light": "red"}      # firmware lights.c
EFFECT = {"None": 0, "Pulse": 1, "Blink": 2, "Flicker": 3, "Sound": 4, "Auto": 5}             # firmware lights.h enum order
EFFECTS = ["Pulse", "Blink", "Flicker", "Sound", "Auto"]
STATE = {"idle": 1, "playing": 2, "paused": 3, "announcing": 4, "?": 0}            # firmware player_report names
DEFAULTS = {"Outer lights": (False, 1.0, "None"), "Inner light": (True, 120 / 255, "None"), "Red light": (False, 1.0, "None")}


class SerialGhost:
    def __init__(self, port, open=SerialPort, timeout=6):
        self.port = open(port); self.lock = threading.Lock(); self.closed = False
        self.player = {"state": 1, "volume": 0.5, "muted": False}
        self.lights = {n: {"on": o, "brightness": b, "effect": e, "effects": list(EFFECTS), "modes": None} for n, (o, b, e) in DEFAULTS.items()}
        self.keys = {}; self.reports = False; self.sent = 0; self._lit = 0.0       # reports: this Ghost can say how it is (0.17.1 or newer)
        reply = self._ask("info", timeout)
        m = re.search(r"Ghost firmware (\S+)", reply)
        if not m: self.close(); raise OSError("no Ghost answered on " + str(port))
        self.info = {"version": m.group(1), "name": "ghost", "mac": "", "model": "Ghost", "project": "ghostlight", "raw": {}}
        a = re.search(r"address (\d+\.\d+\.\d+\.\d+)", reply)
        if a: self.info["address"] = a.group(1)
        self.refresh()

    def __enter__(self): return self
    def __exit__(self, *a): self.close()

    # ---- the wire ----
    def _send(self, line):
        line = line.encode("ascii", "ignore")                   # ASCII only: never a zero byte, never the flash trigger
        with self.lock:
            if self.closed: raise OSError("closed")
            self.sent += 1
            try: self.port.write(line + b"\r\n")
            except OSError: self._gone(); raise

    def _ask(self, line, timeout=2.0):
        with self.lock:
            if self.closed: raise OSError("closed")
            try:
                self.port.read()                                # drop anything already waiting
                self.port.write(line.encode("ascii", "ignore") + b"\r\n")
                return self.port.readfor(timeout).decode("latin-1", "ignore")
            except OSError: self._gone(); raise

    def _gone(self):
        self.closed = True
        try: self.port.close()
        except OSError: pass

    def close(self): self._gone()

    # ---- control (mirrors ghostclient.Ghost) ----
    def light(self, name, on=True, brightness=None, effect=None, borrow=False):
        if name not in LIGHT: raise ValueError("no such light: %r" % name)
        cur = self.lights[name]
        b = cur["brightness"] if brightness is None else float(brightness)
        e = cur["effect"] if effect is None else effect
        if e not in EFFECT: raise ValueError("no such effect: %r" % e)
        v = 0 if not on else max(1, min(255, round(b * 255)))
        self._send("light %s %d %d" % (LIGHT[name], v, EFFECT[e]))
        quick, self._lit = time.monotonic() - self._lit < 0.4, time.monotonic()
        if self.reports and not quick: self.refresh()           # what the Ghost really did, not what we hoped
        else: cur.update(on=bool(on) and v > 0, brightness=b, effect=e)

    def volume(self, v):
        v = min(1.0, max(0.0, float(v)))
        self._send("volume %d" % round(v * 100))
        if self.reports: self.refresh()
        else: self.player["volume"] = v

    def play(self, url, announcement=False):
        url = str(url)
        if any(c in url for c in "\r\n") or not url: raise ValueError("bad url")
        self._send(("say " if announcement else "play ") + url)
        self.player["state"] = 4 if announcement else 2

    def say(self, url): self.play(url, True)

    def command(self, c):
        word = {"stop": "stop", "pause": "pause", "resume": "resume", "play": "resume"}.get(c)
        if not word: return                                     # mute / volume steps have no console verb: ignore rather than guess
        self._send(word)
        if word == "stop": self.player["state"] = 1
        elif word == "pause": self.player["state"] = 3

    # ---- state, polled from the console ----
    def refresh(self):
        """Asks the Ghost how it is. An answer that a newer command has overtaken is thrown away."""
        before = self.sent
        try:
            m = re.search(r"State (\d) (\d+) (\d)((?: \d/\d+/\d+){3}) end", self._ask("state", 0.8))
            if m:
                self.reports = True
                if self.sent != before: return
                self.player.update(state=int(m.group(1)), volume=int(m.group(2)) / 100, muted=m.group(3) == "1")
                for n, x in zip(LIGHT, m.group(4).split()):
                    on, b, e = map(int, x.split("/")); self.lights[n].update(on=on == 1, effect=(["None"] + EFFECTS)[e] if e <= len(EFFECTS) else "None")
                    if on: self.lights[n]["brightness"] = b / 255
                return
            if self.reports: return
            text = self._ask("sound", 1.5)
        except OSError: return
        m = re.search(r"Player (\w+), volume (\d+)%", text)
        if m:
            self.player["state"] = STATE.get(m.group(1), self.player["state"])
            self.player["volume"] = int(m.group(2)) / 100
            self.player["muted"] = "muted" in text

    def wait(self, test, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if test(): return True
            self.refresh(); time.sleep(0.5)
        return bool(test())

    def wait_idle(self, timeout=60):
        time.sleep(0.5); return self.wait(lambda: self.player.get("state") == 1, timeout)
