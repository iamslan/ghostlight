"""python test_server.py   (starts a pretend Ghost and the server on this PC; makes no sound)"""
import http.client, json, os, tempfile, threading, time
from datetime import datetime, timedelta, timezone
from fakeghost import FakeGhost
from ghostclient import Ghost
import server as S
n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name, flush=True)
def until(f, t=15):
    end = time.monotonic() + t
    while time.monotonic() < end and not f(): time.sleep(0.05)
    return bool(f())
fake = FakeGhost(6054); tmp = tempfile.mkdtemp(); c = S.Config(os.path.join(tmp, "c.json")); c.update(ghost="127.0.0.1", port=8752); c.save()
app = S.Ghostlight(c, lambda h: Ghost(h, 6054)); H = S.handler(app); srv = S.Server(("127.0.0.1", 8752), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def ask(method, path, body=None, host="localhost:8752", kind="application/json", **h):
    k = http.client.HTTPConnection("127.0.0.1", 8752, timeout=30); d = json.dumps(body).encode() if body is not None and not isinstance(body, bytes) else body
    k.request(method, path, d, {"Host": host, **({"Content-Type": kind} if method == "POST" else {}), **{a.replace("_", "-"): b for a, b in h.items()}}); r = k.getresponse(); b = r.read(); k.close()
    try: return r.status, json.loads(b), r
    except ValueError: return r.status, b, r
ok("no Ghost: says so", ask("POST", "/api/say", {"text": "hi"})[0] == 503 and ask("POST", "/api/ask", {"text": "is xur here"})[1]["spoken"] is False)
threading.Thread(target=app.keep_connected, daemon=True).start(); ok("finds the Ghost", until(lambda: ask("GET", "/api/state")[1]["connected"]))
ok("light", ask("POST", "/api/light", {"name": "Red light", "on": True, "brightness": 0.4, "effect": "Sound"})[0] == 200 and until(lambda: fake.light[3][0] and abs(fake.light[3][1] - .4) < .01 and fake.light[3][2] == "Sound"))
ok("wrong light, effect and number", [ask("POST", "/api/light", x)[0] for x in ({"name": "x"}, {"name": "Red light", "effect": "x"}, {"name": "Red light", "brightness": "x"}, {})] == [400] * 4)
ok("volume", ask("POST", "/api/volume", {"level": 7})[0] == 200 and until(lambda: fake.volume == 1.0))
ok("everything on Auto, then steady", ask("POST", "/api/auto", {"on": True})[0] == 200 and until(lambda: all(l == [True, 1.0, "Auto"] for l in fake.light.values())) and ask("POST", "/api/auto", {"on": False})[0] == 200 and until(lambda: [l[0] for l in fake.light.values()].count(True) == 1 and fake.light[1][2] == "None"))
ok("mute and back", ask("POST", "/api/mute", {"on": True})[0] == 200 and until(lambda: app.state()["player"]["muted"]) and ask("POST", "/api/mute", {"on": False})[0] == 200 and until(lambda: not app.state()["player"]["muted"]))
r = ask("POST", "/api/ask", {"text": "when is the weekly reset?"}); ok("answer", r[1]["spoken"] and "weekly reset is in" in r[1]["answer"])
import voice
small = voice.package(voice.wav(bytes(44100)))[1] == "mp3"                # only where ffmpeg can make it
ok("the Ghost got the voice, compressed", until(lambda: fake.heard) and (fake.heard[-1][:3] == b"ID3" or fake.heard[-1][:1] == b"\xff" if small else fake.heard[-1][:4] == b"RIFF") and len(fake.heard[-1]) > 8000)
until(lambda: app._voice is None and app.state()["player"]["state"] == 1); turn = ask("GET", "/api/live?-1")[1]["turn"]; threading.Thread(target=ask, args=("POST", "/api/say", {"text": "Eyes up, Guardian."})).start(); v = ask("GET", "/api/live?%d" % turn)[1]; e = ask("GET", "/api/live?%d" % v["turn"])[1]
ok("the picture speaks along", v["turn"] == turn + 1 and v["at"] < .5 and len(v["levels"]) > 25 and max(v["levels"]) == 99 and min(v["levels"]) >= 0 and e["turn"] == turn + 2 and e["levels"] is None)
ok("starts with the first female voice", app.state()["gender"] == "female" and app.state()["natural"]["person"] == "F1"); ask("POST", "/api/settings", {"gender": "male"})
ok("choose a person", ask("POST", "/api/settings", {"person": "M3"})[0] == 200 and app.state()["natural"]["person"] == "M3" and S.Config(app.c.path)["people"]["male"] == "M3" and ask("POST", "/api/settings", {"person": "X9"})[0] == 200 and app.state()["natural"]["person"] == "M3")
ok("nothing to say", ask("POST", "/api/say", {"text": "  "})[0] == 400 and ask("POST", "/api/say", {})[0] == 400)
ok("other web sites: name", ask("GET", "/api/state", host="evil.example")[0] == 403 and ask("POST", "/api/stop", {}, host="evil.example:8752")[0] == 403)
ok("other web sites: form", ask("POST", "/api/stop", b"{}", kind="text/plain")[0] == 403)
real = H.allowed
class Far: pass
def far(self): self.client_address = ("192.0.2.7", 1); return real(self)
H.allowed = far
ok("other devices need the code", ask("GET", "/")[0] == 403 and ask("GET", "/?code=wrong")[0] == 403 and ask("POST", "/api/stop", {})[0] == 403 and ask("GET", "/", Cookie="ghostlight=wrong")[0] == 403)
r = ask("GET", "/?code=" + c["code"]); ok("the link lets a phone in", r[0] == 303 and ask("GET", "/", Cookie=r[2].getheader("Set-Cookie").split(";")[0])[0] == 200 and ask("POST", "/api/stop", {}, X_Ghostlight_Code=c["code"])[0] == 200)
ok("sounds cannot be guessed", ask("GET", "/sound/x.wav")[0] == 404 and ask("GET", "/sound/../config.json")[0] == 404 and ask("GET", "/config.json", X_Ghostlight_Code=c["code"])[0] == 404)
H.allowed = real
ok("too long, not JSON, a list", ask("POST", "/api/say", b"x" * 9000)[0] == 413 and ask("POST", "/api/say", b"{")[0] == 400 and ask("POST", "/api/say", [])[0] == 400)
ask("POST", "/api/settings", {"speak_up": True, "style": "deep"}); again = S.Config(c.path); ok("settings are kept", again["speak_up"] and again["style"] == "deep" and again["code"] == c["code"])
t0 = datetime(2027, 1, 5, 16, 59, 50, tzinfo=timezone.utc); clock = iter([t0, t0 + timedelta(seconds=20)] + [t0 + timedelta(seconds=40)] * 10**6); app.voice.style = "plain"; k = len(fake.heard)
app.quiet_now = lambda now: False; threading.Thread(target=app.watch, args=(lambda: next(clock), 0.05), daemon=True).start()
ok("speaks up at the weekly reset, once", until(lambda: len(fake.heard) > k) and (time.sleep(2) or len(fake.heard) == k + 1) and app.said.startswith("The weekly reset is here"))
del app.quiet_now; c["quiet"] = [22, 8]; L = lambda h: datetime(2027, 1, 5, h).astimezone(); ok("quiet hours", app.quiet_now(L(23)) and app.quiet_now(L(3)) and not app.quiet_now(L(8)) and not app.quiet_now(L(21)))
app.stop = True; print("ALL %d PASS" % n)
