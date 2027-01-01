"""python test_hearing.py   (the listening itself is tried only where its model is: GHOST_HEARING, or models/whisper-small)"""
import array, base64, hashlib, io, math, os, random, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "tools")]
import hearing, natural
from server import Config, Ghostlight
n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name)
real, files, size = os.environ.get("GHOST_HEARING"), hearing.FILES, hearing.SIZE; os.environ["GHOST_HEARING"] = tempfile.mkdtemp(); blob = b"ear" * 999
hearing.FILES = {"onnx/a": (len(blob), hashlib.sha256(blob).hexdigest())}; urls = []
def net(data): return lambda u: urls.append(u) or io.BytesIO(data)
try: hearing.get(open_=net(blob[:-1] + b"x")); bad = False
except OSError as e: bad = "one piece" in str(e)
ok("a wrong file is refused and removed", bad and not hearing.have() and not os.listdir(os.path.join(hearing.folder(), "onnx")))
part = []; hearing.get(part.append, open_=net(blob)); ok("a right one is kept", hearing.have() and part[-1] == 1 and hearing.REVISION in urls[-1] and urls[-1].startswith("https://huggingface.co/"))
hearing.FILES = files; g = Ghostlight(Config(os.path.join(tempfile.mkdtemp(), "c.json")), connect=None)
def no(f, *a):
    try: f(*a); return ""
    except ValueError as e: return str(e)
ok("without the model it says what to do", "cannot listen yet" in no(g.do, "hear", {"sound": ""}) and g.state()["ear"]["have"] is False); ok("a phone cannot start the download", "on the PC" in no(g.do, "ear", {}, False))
if real: os.environ["GHOST_HEARING"] = real
else: del os.environ["GHOST_HEARING"]
for t, rest in (("Ghost.", ""), ("Hey, Ghost, is Xûr here?", "is Xûr here?"), ("Dispectre.", ""), ("Spectre, quand arrive Xûr ?", "quand arrive Xûr ?"), ("Geist, wann kommt er?", "wann kommt er?"), ("Hoy es espectro.", ""), ("Ghosts are not real", None), ("He looked like a ghost", None), ("Gestern war es kalt", None), ("Le spectacle commence", None)): ok("its name: " + t, hearing.called(t) == rest)
t = g.state()["talk"]; ok("the keys are there, always listening is off", t == {"key": "Ctrl+Alt+G", "taken": False, "always": False, "mic": "", "mics": []})
for k in ("Ctrl+Shift+Space", "Alt+Shift+F4", "F13", "Ctrl+F24"): g.do("talk", {"key": k}); ok("keys " + k, g.state()["talk"]["key"] == k)
for k in ("Ctrl+C", "Alt+F4", "G", "F5", "Win+G", "Ctrl+Alt+", "Ctrl+Alt+é"): ok("not the keys " + k, "Use two of" in no(g.do, "talk", {"key": k}))
g.do("talk", {"taken": True}); ok("keys of another program are reported", g.state()["talk"]["taken"]); g.do("talk", {"key": "", "always": True}); ok("turned off, and always listening on", g.state()["talk"]["key"] == "" and g.state()["talk"]["always"] and Config(g.c.path)["always_listen"] is True)
g.do("talk", {"mics": ["Microphone (A)", "Headset (B)"]}); g.do("talk", {"mic": "Headset (B)"}); t = g.state()["talk"]; ok("another microphone is kept", t["mics"] == ["Microphone (A)", "Headset (B)"] and t["mic"] == "Headset (B)" and Config(g.c.path)["mic"] == "Headset (B)")
ok("a phone cannot turn the microphone on", "on the PC" in no(g.do, "talk", {"always": True}, False)); ok("without a Ghost there is no blip, and no error", g.do("listening", {}) == {"played": False})
if hearing.have() and hearing.can():
    R = random.Random(1); ok("silence and noise are nothing", hearing.hear(bytes(64000)) == "" and hearing.hear(array.array("h", [int(R.gauss(0, 300)) for _ in range(48000)]).tobytes()) == "" and hearing.hear(b"123") == "")
    ok("nonsense is refused", no(g.do, "hear", {"sound": "%%%"}) != "")
    if natural.have():
        import numpy as np
        for l, q, want in (("en", "When does Xûr arrive?", "xûr"), ("fr", "Quel est mon rang de Gardien ?", "rang de gardien"), ("de", "Was ist in meinem Tresor?", "tresor"), ("es", "¿Qué armas llevo?", "armas llevo")):
            r, s = natural.speak(q, l, "M1"); x = np.frombuffer(s, "<i2").astype(float); m = int(len(x) * 16000 / r); y = np.interp(np.arange(m) * r / 16000, np.arange(len(x)), x).astype("<i2").tobytes(); a = g.do("hear", {"sound": base64.b64encode(y).decode(), "lang": l})["text"]; ok("%s: %s" % (l, a), want in a.lower())
    for l, q, called in (("fr", "Spectre, quand arrive Xûr ?", True), ("en", "Most of them went home early.", False)):
            r, s = natural.speak(q, l, "M1"); x = np.frombuffer(s, "<i2").astype(float); m = int(len(x) * 16000 / r); y = np.interp(np.arange(m) * r / 16000, np.arange(len(x)), x).astype("<i2").tobytes(); g.voice.speaks = lambda: ["en", "fr", "de", "es"]; a = g.do("hear", {"sound": base64.b64encode(y).decode(), "lang": "de", "call": True})
            ok("waiting for its name: " + q, a["called"] is called and (a["lang"] == "fr" and "Xûr" in a["text"] if called else list(a) == ["called"]))
    hearing._used[0] = -1e9; hearing.rest(); ok("the memory is given back", not hearing._model)
else: print("SKIP the listening: its model is not here")
print("ALL %d PASS" % n)
