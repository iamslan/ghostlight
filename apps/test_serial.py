"""python test_serial.py   (no hardware: a fake serial port stands in for the Ghost's console)

Checks the serial control path emits exactly the firmware's console commands, never an unsafe one, and
that the companion drives a Ghost over serial just as it does over Wi-Fi."""
import os, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import voice
from serialghost import SerialGhost

n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name, flush=True)
def until(f, t=5):
    end = time.monotonic() + t
    while time.monotonic() < end and not f(): time.sleep(0.02)
    return bool(f())

SAFE = {"info", "light", "volume", "play", "say", "stop", "pause", "resume", "sound"}
class FakeSerial:
    """Stands in for the Ghost's console: records what is written, answers 'info' and 'sound'."""
    def __init__(self, port="COM?"): self.port = port; self.written = []; self.closed = False; self._last = b""
    def write(self, data): self.written.append(data); self._last = data
    def read(self): return b""
    def readfor(self, s):
        cmd = self._last.strip().decode("ascii", "ignore")
        if cmd == "info": return b"Ghost firmware 0.12.0 (Dec 30 2026 18:40:33)\n  Wi-Fi connected, address 192.168.9.9, signal -55 dBm\n"
        if cmd == "sound": return b"Player idle, volume 50%, 0 bytes of music, 0 of speech\n"
        return b""
    def close(self): self.closed = True
    def lines(self): return [w.strip().decode("ascii", "ignore") for w in self.written]

# --- the translator speaks the exact console grammar ---
fs = FakeSerial(); g = SerialGhost("COM?", open=lambda p: fs)
ok("reads the version from the console", g.info["version"] == "0.12.0")
ok("reads the Wi-Fi address too", g.info.get("address") == "192.168.9.9")

g.light("Red light", True, 0.4, "Sound")
ok("light maps name, 0-1 brightness and effect to the console", "light red 102 4" in fs.lines())
g.light("Outer lights", False)
ok("off is brightness 0", "light outer 0 0" in fs.lines())
g.light("Inner light", True, 1.0, "Pulse")
ok("full brightness and a named effect", "light inner 255 1" in fs.lines())
g.volume(0.5); ok("volume is a percent", "volume 50" in fs.lines())
g.say("http://pc:8750/sound/a.mp3"); ok("say passes a URL through", "say http://pc:8750/sound/a.mp3" in fs.lines() and g.player["state"] == 4)
g.play("http://pc/stream.mp3"); ok("play passes a URL through", "play http://pc/stream.mp3" in fs.lines() and g.player["state"] == 2)
g.command("stop"); ok("stop", "stop" in fs.lines() and g.player["state"] == 1)

# --- bad input is refused, not guessed ---
for bad in (lambda: g.light("nope"), lambda: g.light("Red light", effect="Strobe"), lambda: g.play("a\nforget")):
    try: bad(); ok("refuses bad input", False)
    except ValueError: ok("refuses bad input", True)

# --- the whitelist: nothing unsafe is ever written ---
ok("only safe verbs are ever sent", all(l.split(" ")[0] in SAFE for l in fs.lines() if l))
ok("never forget / join / restart / key", not any(l.split(" ")[0] in ("forget", "join", "restart", "key", "full-reset-for-revive") for l in fs.lines()))
ok("plain ASCII only, never a zero byte", all(b"\x00" not in w for w in fs.written))

# --- state polled from the console; wait resolves ---
g.player["state"] = 4; ok("wait sees the announcement finish", g.wait(lambda: g.player["state"] == 1, 2))
g.close(); ok("close closes the port", fs.closed and g.closed)

# --- the companion drives a Ghost over serial exactly as over Wi-Fi ---
import server as S
class V:
    style = "plain"
    def say(self, text, chime=False): return b"RIFF" + bytes(200)
ports = []
def opener(port): f = FakeSerial(port); ports.append(f); return f
tmp = tempfile.mkdtemp(); c = S.Config(os.path.join(tmp, "c.json")); c.update(serial="COM_TEST", ghost="", port=8753); c.save()
app = S.Ghostlight(c, voice=V(), sconnect=lambda port: SerialGhost(port, open=opener))
threading.Thread(target=app.keep_connected, daemon=True).start()
ok("companion connects over serial", until(lambda: app.ghost and not app.ghost.closed))
ok("and reads the firmware version", app.ghost.info["version"] == "0.12.0")
app.do("light", {"name": "Red light", "on": True, "brightness": 0.4, "effect": "Sound"})
ok("a light request goes out over serial", any("light red 102 4" == l for l in ports[0].lines()))
app.do("volume", {"level": 0.3}); ok("volume over serial", any("volume 30" == l for l in ports[0].lines()))
app.do("say", {"text": "Eyes up, Guardian."})
said = [l for l in ports[0].lines() if l.startswith("say http://")]
ok("an announcement still works (URL over serial, sound over Wi-Fi)", said and said[-1].endswith(".wav"))
app.do("stop", {}); ok("stop over serial", "stop" in ports[0].lines())
app.stop = True

# --- serial is only a preference: when the cable is gone, the companion falls back to Wi-Fi ---
class WifiLink:
    def __init__(self): self.closed = False; self.info = {"version": "wifi", "model": "Ghost", "project": "ghostlight"}; self.lights = {}; self.player = {}
    def close(self): self.closed = True
    def wait(self, *a, **k): return True
def no_cable(port): raise OSError("no cable")
tmp2 = tempfile.mkdtemp(); c2 = S.Config(os.path.join(tmp2, "c.json")); c2.update(serial="COM_GONE", ghost="192.168.5.5", port=8754); c2.save()
app2 = S.Ghostlight(c2, connect=lambda ip: WifiLink(), sconnect=no_cable)
threading.Thread(target=app2.keep_connected, daemon=True).start()
ok("falls back to Wi-Fi when the USB cable is absent", until(lambda: app2.ghost and not app2.ghost.closed and app2.ghost.info["version"] == "wifi"))
app2.stop = True

# --- the lighter-sound packaging: compresses when it can, always falls back to playable audio ---
data, ext, ctype = voice.package(voice.wav(bytes(44100)))     # ~1 s of silence at 22050 mono
ok("package returns playable audio", isinstance(data, (bytes, bytearray)) and len(data) > 0)
ok("package reports a matching type", (ext, ctype) in (("mp3", "audio/mpeg"), ("wav", "audio/wav")))
if ext == "mp3": ok("compressed sound is much smaller than WAV", len(data) < len(voice.wav(bytes(44100))))
else: print("note: ffmpeg/libmp3lame not available here; package fell back to WAV", flush=True)

print("ALL %d PASS" % n)
