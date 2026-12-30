"""Ghostlight on your PC: a small web page to talk to your Ghost, and an address other programs can use.

  python server.py --ghost 192.168.1.50        (remembered in config.json after the first time)
"""
import argparse, hmac, http.server, ipaddress, json, os, secrets, socket, socketserver, sys, threading, time
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "tools"))
from destiny import Destiny
from ghostclient import Ghost
from voice import STYLES, Voice

class Config(dict):
    def __init__(self, path):
        self.path = path; super().__init__(ghost="", port=8750, code="", bungie_key="", bungie_name="", style="ghost", voices={}, speak_up=False, quiet=[22, 8])
        if os.path.exists(path): self.update(json.load(open(path, encoding="utf-8")))
        if not self["code"]: self["code"] = secrets.token_urlsafe(9)
    def save(self):
        with open(self.path + ".new", "w", encoding="utf-8") as f: json.dump(self, f, indent=1, ensure_ascii=False)
        os.replace(self.path + ".new", self.path)

class Ghostlight:
    def __init__(self, config, connect=Ghost, voice=None):
        self.c, self.connect, self.ghost, self.sounds, self.lock, self.stop = config, connect, None, {}, threading.Lock(), False
        self.voice, self.said = voice or Voice(config["style"], config["voices"]), ""; self.destiny = Destiny(config["bungie_key"], config["bungie_name"])
    def keep_connected(self):
        while not self.stop:
            g = self.ghost
            if g is None or g.closed:
                self.ghost = None
                try: self.ghost = self.connect(self.c["ghost"]); print("Connected to the Ghost, version %s." % self.ghost.info["version"])
                except OSError: pass
            time.sleep(3)
    def need(self):
        g = self.ghost
        if g is None or g.closed: raise ConnectionError("The Ghost is not connected.")
        return g
    def say(self, text, chime=False):
        g = self.need(); wav = self.voice.say(text, chime); name = secrets.token_urlsafe(16)
        with self.lock:
            self.sounds[name] = wav
            while len(self.sounds) > 12: self.sounds.pop(next(iter(self.sounds)))
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect((self.c["ghost"], 9)); me = s.getsockname()[0]; s.close()
        g.say("http://%s:%d/sound/%s.wav" % (me, self.c["port"], name)); self.said = text
    def quiet_now(self, now): a, b = self.c["quiet"]; h = now.astimezone().hour; return (a <= h or h < b) if a > b else a <= h < b
    def watch(self, clock=lambda: datetime.now(timezone.utc), pause=20):
        before = clock()
        while not self.stop:
            time.sleep(pause); now = clock()
            if self.c["speak_up"] and not self.quiet_now(now) and (now - before).total_seconds() < 3600:      # after sleep mode, old news stays unsaid
                for line in self.destiny.news(before, now):
                    try: self.say(line, True)
                    except Exception as e: print("Could not say it:", e)
            before = now
    def state(self):
        g = self.ghost; on = g is not None and not g.closed
        return {"connected": on, "version": g.info.get("version") if on else None, "lights": g.lights if on else {}, "player": g.player if on else {}, "said": self.said,
                "speak_up": self.c["speak_up"], "bungie": bool(self.c["bungie_key"]), "style": self.voice.style, "styles": list(STYLES)}
    def do(self, what, a):
        if what == "say": self.say(str(a["text"]), bool(a.get("chime"))); return {"said": self.said}
        if what == "ask":
            answer = self.destiny.answer(str(a["text"])[:300]); r = {"answer": answer, "spoken": True}
            try: self.say(answer)
            except ConnectionError: r["spoken"] = False
            return r
        if what == "light":
            g = self.need(); b = a.get("brightness")
            if a["name"] not in g.lights: raise ValueError("There is no such light.")
            if a.get("effect") is not None and a["effect"] not in ["None"] + g.lights[a["name"]]["effects"]: raise ValueError("There is no such effect.")
            g.light(a["name"], bool(a.get("on", True)), None if b is None else min(1.0, max(0.0, float(b))), a.get("effect")); return {}
        if what == "volume": self.need().volume(min(1.0, max(0.0, float(a["level"])))); return {}
        if what == "stop": self.need().command("stop"); return {}
        if what == "settings":
            if "speak_up" in a: self.c["speak_up"] = bool(a["speak_up"])
            if a.get("style") in STYLES: self.c["style"] = self.voice.style = a["style"]
            self.c.save(); return {}
        raise LookupError(what)

def handler(app):
    page = open(os.path.join(HERE, "page.html"), encoding="utf-8").read().encode(); icon = open(os.path.join(HERE, "..", "brand", "icon.svg"), "rb").read()
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"; timeout = 30; server_version = "Ghostlight"; sys_version = ""
        def log_message(self, *a): pass
        def reply(self, code, body, kind="application/json", **more):
            if not isinstance(body, bytes): body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff")
            if kind.startswith("text/html"): self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'"); self.send_header("Referrer-Policy", "no-referrer")
            for k, v in more.items(): self.send_header(k.replace("_", "-"), v)
            self.end_headers()
            if self.command != "HEAD": self.wfile.write(body)
        def allowed(self):
            """This PC is trusted. Everything else on the network needs the code from the link."""
            host = self.headers.get("Host", "").rsplit(":", 1)[0].strip("[]")          # a foreign web site cannot pose as us with its own name
            try: named = host == "localhost" or bool(ipaddress.ip_address(host))
            except ValueError: named = host.lower() == socket.gethostname().lower()
            if not named: return False
            if ipaddress.ip_address(self.client_address[0]).is_loopback: return True
            got = [c.split("=", 1)[1] for c in self.headers.get("Cookie", "").split("; ") if c.startswith("ghostlight=")] + [self.headers.get("X-Ghostlight-Code", "")]
            return any(hmac.compare_digest(g.encode(), app.c["code"].encode()) for g in got)
        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path.startswith("/sound/"):                                            # the Ghost has no code; the names cannot be guessed
                w = app.sounds.get(path[7:-4]); return self.reply(200, w, "audio/wav") if w else self.reply(404, {"error": "gone"})
            if path == "/" and query == "code=" + app.c["code"]: return self.reply(303, b"", "text/plain", Location="/", Set_Cookie="ghostlight=%s; HttpOnly; SameSite=Strict; Max-Age=31536000; Path=/" % app.c["code"])
            if path == "/icon.svg": return self.reply(200, icon, "image/svg+xml")
            if not self.allowed(): return self.reply(403, "Open the link that Ghostlight shows on your PC. It contains the code for this device.".encode(), "text/plain; charset=utf-8")
            if path == "/": return self.reply(200, page, "text/html; charset=utf-8")
            if path == "/api/state": return self.reply(200, app.state())
            self.reply(404, {"error": "There is nothing here."})
        do_HEAD = do_GET
        def do_POST(self):
            self.close_connection = True
            # asking for JSON makes browsers refuse such requests from other web sites
            if not self.allowed() or self.headers.get("Content-Type", "").split(";")[0] != "application/json" or not self.path.startswith("/api/"): return self.reply(403, {"error": "Not allowed."})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 <= n <= 8192: return self.reply(413, {"error": "That is too long."})
                a = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(a, dict): raise ValueError("That request makes no sense.")
                self.reply(200, app.do(self.path[5:], a))
            except ConnectionError as e: self.reply(503, {"error": str(e)})
            except KeyError as e: self.reply(400, {"error": "Missing: %s" % e})
            except LookupError: self.reply(404, {"error": "There is nothing here."})
            except (ValueError, TypeError) as e: self.reply(400, {"error": str(e)})
            except Exception as e: print("Problem:", repr(e)[:300]); self.reply(500, {"error": "The voice did not work. The window of Ghostlight says why."})
    return H
class Server(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = os.name != "nt"

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--ghost"); p.add_argument("--port", type=int); p.add_argument("--config", default=os.path.join(HERE, "config.json"))
    a = p.parse_args(); c = Config(a.config)
    if a.ghost: c["ghost"] = str(ipaddress.ip_address(a.ghost))
    if a.port: c["port"] = a.port
    if not c["ghost"]: p.error("tell me the Ghost's address once: --ghost 192.168.1.50")
    c.save(); app = Ghostlight(c); s = Server(("0.0.0.0", c["port"]), handler(app))
    for t in (app.keep_connected, app.watch): threading.Thread(target=t, daemon=True).start()
    print("Ghostlight is running.\n  On this PC:            http://localhost:%d\n  On your phone:         http://%s:%d/?code=%s" % (c["port"], socket.gethostbyname(socket.gethostname()), c["port"], c["code"]), flush=True)
    try: s.serve_forever()
    except KeyboardInterrupt: pass
if __name__ == "__main__": main()
