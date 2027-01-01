"""python test_serial.py   (no hardware: a fake serial port stands in for the Ghost's console)

Checks the serial control path emits exactly the firmware's console commands, never an unsafe one, and
that the app itself does not use it: the cable is for developers."""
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

SAFE = {"info", "light", "volume", "play", "say", "stop", "pause", "resume", "sound", "state"}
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

# --- a newer Ghost says how it is: believed, instead of our own hopes ---
class Telling(FakeSerial):
    player, vol, deaf, l = 1, 50, False, {"outer": "0/255/0", "inner": "1/120/0", "red": "0/255/0"}
    def write(self, data):
        super().write(data); w = data.strip().decode().split(" ")
        if w[0] == "light" and not self.deaf: self.l = {**self.l, w[1]: "%d/%s/%s" % (w[2] != "0", w[2], w[3])}
        if w[0] == "volume" and not self.deaf: self.vol = int(w[1])
    def readfor(self, s):
        if self._last.strip() == b"state": return ("State %d %d 0 %s end\n" % (self.player, self.vol, " ".join(self.l[k] for k in ("outer", "inner", "red")))).encode()
        return super().readfor(s)
ft = Telling(); g = SerialGhost("COM?", open=lambda p: ft); ok("reads the lights at once", g.reports and g.lights["Inner light"]["on"] and round(g.lights["Inner light"]["brightness"] * 255) == 120)
g.light("Red light", True, 1.0, "Blink"); ok("a light that changed", g.lights["Red light"] == {**g.lights["Red light"], "on": True, "effect": "Blink"})
ft.deaf = True; time.sleep(.5); g.light("Red light", False); g.volume(.9); ok("a light and volume that did not change are not believed", g.lights["Red light"]["on"] and g.player["volume"] == .5)
g.say("http://pc/x.mp3"); ft.player = 4; g.refresh(); a = g.player["state"]; ft.player = 1; g.refresh(); ok("sees speech begin and end", (a, g.player["state"]) == (4, 1)); g.close()

# --- the app itself uses Wi-Fi only; the cable is a tool for developers ---
import server as S
tmp = os.path.join(tempfile.mkdtemp(), "c.json"); open(tmp, "w").write('{"serial": "COM7", "ghost": "192.0.2.1"}'); c = S.Config(tmp)
ok("an old cable setting is dropped", "serial" not in c and c["ghost"] == "192.0.2.1" and "serialghost" not in vars(S))

# --- helper programs never flash a window ---
import subprocess
flags, real = [], subprocess.run
def spy(*a, **k): flags.append(k.get("creationflags")); return real(*a, **k)
subprocess.run = spy
try: voice.Voice("ghost", {}).say("A quiet check.")
finally: subprocess.run = real
ok("the voice's helper programs stay hidden", flags and all(x == getattr(subprocess, "CREATE_NO_WINDOW", 0) for x in flags))
if os.name == "nt":                                            # a busy Windows does not answer, and Python used to open a shell to ask again
    import platform
    def busy(*a, **k): raise OSError("busy")
    asked, flags[:] = getattr(platform, "_wmi_query", None), []; platform._wmi_query, platform._uname_cache, subprocess.run = busy, None, spy
    try: v = platform.version(); ok("no shell asks for the version of Windows: " + v, v.startswith("10.0.") and platform.system() == "Windows" and not flags)
    finally: subprocess.run = real; platform._wmi_query, platform._uname_cache = asked, None

# --- the lighter-sound packaging: compresses when it can, always falls back to playable audio ---
data, ext, ctype = voice.package(voice.wav(bytes(44100)))     # ~1 s of silence at 22050 mono
ok("package returns playable audio", isinstance(data, (bytes, bytearray)) and len(data) > 0)
ok("package reports a matching type", (ext, ctype) in (("mp3", "audio/mpeg"), ("wav", "audio/wav")))
if ext == "mp3": ok("compressed sound is much smaller than WAV", len(data) < len(voice.wav(bytes(44100))))
else: print("note: ffmpeg/libmp3lame not available here; package fell back to WAV", flush=True)

print("ALL %d PASS" % n)
