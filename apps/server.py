"""Ghostlight on your PC: a small web page to talk to your Ghost, and an address other programs can use.

  python server.py --ghost 192.168.1.50        (remembered in config.json after the first time)
"""
import argparse, hmac, http.server, ipaddress, json, os, secrets, socket, socketserver, sys, threading, time
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "tools"))
FROZEN = getattr(sys, "frozen", False); DATA = getattr(sys, "_MEIPASS", HERE)     # the page and icon live here when frozen into the companion
import claudelink, discover
from assistant import Assistant
from companion import Account, Companion, scene
from desk import Desk
from destiny import UNKNOWN, Destiny, NoKey, spoken_list
from gamesound import SoundLights
from ghostclient import Ghost
from serialghost import SerialGhost
from twitch import Twitch
from voice import STYLES, Voice, package
SWITCHES = ("speak_up", "follow_game", "game_lights", "pc_sound", "twitch_chat", "light_sound")
SETUP = ("bungie_key", "bungie_name", "bungie_client", "bungie_secret", "ha_url", "ha_token", "ha_agent", "twitch")

class Config(dict):
    def __init__(self, path):
        self.path = path; super().__init__(ghost="", serial="", light_sound=False, port=8750, code="", bungie_key="", bungie_name="", style="ghost", voices={}, speak_up=False, quiet=[22, 8],
                         follow_game=False, game_lights=True, pc_sound=False, twitch="", twitch_chat=True, bungie_client="", bungie_secret="", bungie_pass={}, ha_url="", ha_token="", ha_agent="", reminders=[], raid_nights=[]); self.lock = threading.RLock()
        if os.path.exists(path): self.update(json.load(open(path, encoding="utf-8")))
        if not self["code"]: self["code"] = secrets.token_urlsafe(9)
    def save(self):
        with self.lock:
            with open(self.path + ".new", "w", encoding="utf-8") as f: json.dump(self, f, indent=1, ensure_ascii=False)
            os.replace(self.path + ".new", self.path)

class Ghostlight:
    def __init__(self, config, connect=Ghost, voice=None, exe=None, sconnect=SerialGhost):
        self.c, self.connect, self.sconnect, self.ghost, self.sounds, self.lock, self.stop, self.exe = config, connect, sconnect, None, {}, threading.Lock(), False, exe
        self.voice, self.said = voice or Voice(config["style"], config["voices"]), ""; self.destiny = Destiny(config["bungie_key"], config["bungie_name"])
        self.account = Account(config, config.save); self.destiny.api.token = self.account.token; self.companion = Companion(self.destiny.api, self.account); self.desk = Desk(config, config.save); self.claude = claudelink.ClaudeLink(); self.assistant = Assistant(config)
        self.sound = SoundLights(lambda: self.ghost, lambda: self.wish is None and self.painted is None); self.wish = self.painted = self.base = None; self.twitch = None; self.problem = ""; self.queue, self.more = [], threading.Condition(); self.speaker = None
        self.now = lambda: datetime.now().astimezone(); self._gen = 0        # bumps whenever the address is set by hand
        self._seen = 0.0; self._usb = False; self._last = {"version": None, "lights": {}, "player": {}}   # hold "connected" over a brief drop on a weak link
    def _try(self, target, connect=None):
        try: self.ghost = (connect or self.connect)(target); self._usb = connect is self.sconnect; print("Connected to the Ghost, version %s%s." % (self.ghost.info["version"], " over USB" if connect is self.sconnect else "")); return True
        except OSError: self.ghost = None; return False
    def _is_ghost(self, g):
        """True when the device we reached calls itself a Ghost, so a stray ESPHome device on the network is not adopted."""
        getattr(g, "wait", lambda *a, **k: None)(lambda: getattr(g, "info", None), 2)   # its description arrives just after the handshake
        marks = ((getattr(g, "info", None) or {}).get("project", "") + " " + (getattr(g, "info", None) or {}).get("model", "")).lower()
        return "ghost" in marks or not marks.strip()                                     # it says it is a Ghost, or said nothing, so we do not reject it
    def keep_connected(self):
        scan = None
        while not self.stop:
            try:
                g = self.ghost
                if g is None or g.closed:
                    self.ghost = None
                    if self.c["serial"] and self._try(self.c["serial"], self.sconnect):
                        pass                                       # a USB cable is preferred when it is there; otherwise fall through to the network
                    else:
                        want, gen = self.c["ghost"], self._gen      # the saved address is usually right; try it first
                        if want and self._try(want):
                            if self.c["ghost"] != want and self.ghost:  # it was changed by hand while we were connecting
                                self.ghost.close(); self.ghost = None
                        else:
                            if scan is None: scan = discover.Scanner()  # otherwise listen for the Ghost's announcements
                            for ip in scan.poll():                      # try every address heard, since another device may answer too
                                if ip == want or not self._try(ip): continue
                                if not self._is_ghost(self.ghost): self.ghost.close(); self.ghost = None; continue   # some other ESPHome device: do not adopt or save it
                                if self._gen == gen:
                                    if ip != self.c["ghost"]: self.c["ghost"] = ip; self.c.save()   # remember it (also follows a move)
                                elif self.ghost:
                                    self.ghost.close(); self.ghost = None                            # a hand-set address wins
                                break
            except Exception:                                       # a background program must never let this thread die
                self.ghost = None
            time.sleep(3)
    def need(self):
        g = self.ghost; end = time.monotonic() + 6
        while (g is None or g.closed) and self._seen and end - 26 < self._seen and time.monotonic() < end:   # it was here a moment ago: give it time to come back
            time.sleep(.2); g = self.ghost
        if g is None or g.closed: raise ConnectionError("The Ghost is not connected.")
        self._seen = time.monotonic()
        return g
    def _my_ip(self):
        """This PC's address on the home network, so the Ghost knows where to fetch a sound. Works even
        when the Ghost's own address is unknown (connected over USB)."""
        toward = self.c["ghost"] or (self.ghost.info.get("address") if self.ghost else "") or "10.255.255.255"
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try: s.connect((toward, 9)); return s.getsockname()[0]
        except OSError: return socket.gethostbyname(socket.gethostname())
        finally: s.close()
    def say(self, text, chime=False):
        g = self.need(); clip = self.voice.say(text, chime); name = secrets.token_urlsafe(16)
        data, ext, ctype = package(clip) if self.c["light_sound"] else (clip, "wav", "audio/wav")
        with self.lock:
            self.sounds[name] = (data, ctype)
            while len(self.sounds) > 12: self.sounds.pop(next(iter(self.sounds)))
        g.say("http://%s:%d/sound/%s.%s" % (self._my_ip(), self.c["port"], name, ext)); self.said = text
    def tell(self, text, minutes=5):
        """Says it when the Ghost is free: lines wait for each other, and for a Ghost that is away for a moment."""
        with self.more:
            if len(self.queue) < 10: self.queue.append((time.monotonic() + minutes * 60, text)); self.more.notify()
            if self.speaker is None: self.speaker = threading.Thread(target=self._speak, daemon=True); self.speaker.start()
    def _speak(self):
        while not self.stop:
            with self.more:
                while not self.queue: self.more.wait()
                end, text = self.queue[0]
            if time.monotonic() < end:
                try: self.say(text, True)
                except FileNotFoundError as e: print("The voice needs ffmpeg, which was not found; dropping the line:", e)   # a missing program will not appear: do not retry it forever
                except (ConnectionError, OSError): time.sleep(1); continue
                except Exception as e: print("Could not say it:", repr(e)[:200])
                time.sleep(0.6); g = self.ghost
                if g: g.wait(lambda: g.closed or g.player.get("state") != 4, 60)
            with self.more: self.queue.pop(0)
    def follow(self, pause=15):
        """The game companion: asks Bungie every quarter of a minute, less often when that fails."""
        while not self.stop:
            wait = pause
            if self.c["follow_game"]:
                try:
                    for line in self.companion.look(datetime.now(timezone.utc)): self.tell(line)
                    self.problem = ""
                except NoKey: self.problem = "Following your game needs a Bungie key."
                except LookupError as e: self.problem = str(e) if " " in str(e) else "Bungie's answer made no sense."; wait = pause * 4
                except (OSError, ValueError, TypeError, AttributeError) as e: self.problem = str(e) + "." if str(e).startswith("Bungie") else "Bungie does not answer."; wait = pause * 4
                except Exception: self.problem = "Bungie does not answer."; wait = pause * 4      # a cut-off reply or the like must not kill this thread
            elif self.companion.where or self.companion.show: self.companion.reset()
            time.sleep(wait)
    def lights_wanted(self, now):
        left = self.desk.left(now)
        if left is not None: return {"Outer lights": (max(.05, round(left * 20) / 20), "None"), "Inner light": (.3, "None"), "Red light": (0, "None")}
        c = self.claude.show()
        if c == "waiting" or c and not self.sound.on and not (self.c["follow_game"] and self.c["game_lights"] and self.companion.show): return dict(zip(("Outer lights", "Inner light", "Red light"), claudelink.LIGHTS[c]))
        if self.sound.on or not (self.c["follow_game"] and self.c["game_lights"]) or not self.companion.show: return None
        return dict(zip(("Outer lights", "Inner light", "Red light"), scene(self.companion.show)))
    def paint(self):
        """Shows the focus timer or the game on the lights, and puts them back afterwards. The sound lights wait meanwhile."""
        g = self.ghost; self.wish = want = self.lights_wanted(self.now())
        if g is None or g.closed: self.painted = self.base = None; return
        if want == self.painted or want and self.sound.busy: return
        if want and self.base is None: self.base = {n: (l.get("on"), l.get("brightness"), l.get("effect")) for n, l in g.lights.items()}
        if want:
            for n, (b, e) in want.items():
                if n in g.lights: g.light(n, b > 0, max(b, .05), e)
        elif self.base:
            for n, (on, b, e) in self.base.items(): g.light(n, bool(on), b or 1.0, e or "None")
            self.base = None; time.sleep(.3)                             # the Ghost confirms before anybody else looks at the lights
        self.painted = want
    def tick(self):
        before = self.now()
        while not self.stop:
            time.sleep(.5); now = self.now()
            try:
                for line in self.desk.tick(now): self.tell(line, 60)
                line = self.claude.tick()
                if line and not self.quiet_now(now): self.tell(line, 1)
                r = self.desk.raid(now, before) if (now - before).total_seconds() < 3600 else None
                if r:
                    try: f = self.companion.friends()
                    except Exception: f = None
                    self.tell(("Raid night, Guardian. We leave in thirty minutes." if r == "soon" else "It's time. The raid is waiting.") + (" %s already online." % (spoken_list(f[:6]) + (" is" if len(f) == 1 else " are")) if f else ""))
                self.paint()
            except (OSError, KeyError, StopIteration) as e: print("Problem:", repr(e)[:200])
            before = now
    def listen(self):
        """Joins or leaves the Twitch channel in the settings."""
        if self.twitch: self.twitch.stop(); self.twitch = None
        if self.c["twitch"]: self.twitch = Twitch(self.c["twitch"], self.tell, self.c["twitch_chat"]); self.twitch.start()
    def answer(self, q):
        a = self.desk.answer(q, self.now())
        if a: return a
        if self.c["bungie_key"]:
            try: a = self.companion.answer(q)
            except LookupError as e: a = str(e) if " " in str(e) else "Bungie's answer made no sense to me."
            except (OSError, ValueError, TypeError) as e: a = str(e) + "." if str(e).startswith("Bungie") else "I can't reach Bungie right now."
            if a: return a
        a = self.destiny.answer(q); return self.assistant.answer(q) if a.startswith(UNKNOWN) and self.assistant.ready else a
    def quiet_now(self, now): a, b = self.c["quiet"]; h = now.astimezone().hour; return (a <= h or h < b) if a > b else a <= h < b
    def watch(self, clock=lambda: datetime.now(timezone.utc), pause=20):
        before = clock()
        while not self.stop:
            time.sleep(pause); now = clock()
            if self.c["speak_up"] and not self.quiet_now(now) and (now - before).total_seconds() < 3600:      # after sleep mode, old news stays unsaid
                for line in self.destiny.news(before, now): self.tell(line)
            before = now
    def phone_link(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try: s.connect(("10.255.255.255", 1)); ip = s.getsockname()[0]       # the PC's own address on the home network
        except OSError: ip = socket.gethostbyname(socket.gethostname())
        finally: s.close()
        return "http://%s:%d/?code=%s" % (ip, self.c["port"], self.c["code"])
    def state(self, here=False):
        g = self.ghost; live = g is not None and not g.closed; f = self.desk.focus; c = self.companion
        if live:                                                    # remember the last good moment, so a lossy Wi-Fi link does not flicker "offline"
            self._seen = time.monotonic(); self._last = {"version": g.info.get("version"), "lights": g.lights, "player": g.player}
        on = bool(live or self._seen and time.monotonic() - self._seen < 20)   # hold "connected" for 20 s after the last contact
        last = self._last if on else {"version": None, "lights": {}, "player": {}}
        return {"connected": on, "version": (g.info.get("version") if live else last["version"]) if on else None,
                "lights": (g.lights if live else last["lights"]) if on else {}, "player": (g.player if live else last["player"]) if on else {}, "said": self.said,
                "speak_up": self.c["speak_up"], "bungie": bool(self.c["bungie_key"]), "style": self.voice.style, "styles": list(STYLES),
                **{k: self.c[k] for k in SWITCHES}, "set": [k for k in SETUP if self.c[k]], "bungie_name": self.c["bungie_name"], "twitch": self.c["twitch"], "twitch_joined": bool(self.twitch and self.twitch.joined),
                "focus": f and {"left": max(0, int((f["end"] - self.now()).total_seconds())), "rest": f["rest"]}, "reminders": sorted(self.c["reminders"], key=lambda r: r["at"]), "raid_nights": self.c["raid_nights"],
                "game": {"where": c.name, "kind": c.show, "problem": self.problem, "behind": c.lag, "signed_in": self.account.signed_in}, "sound_problem": self.sound.problem,
                "usb": self._usb and on, "claude": {**claudelink.status(), "show": self.claude.show(), "plan": self.claude.progress()},
                "on_pc": self.exe and {"autostart": __import__("onpc").autostart_on(self.exe), "ghost": self.c["ghost"], "serial": self.c["serial"], "light_sound": self.c["light_sound"], **({"link": self.phone_link()} if here else {})}}
    def do(self, what, a, here=True):
        if what == "say": self.say(str(a["text"]), bool(a.get("chime"))); return {"said": self.said}
        if what == "ask":
            answer = self.answer(str(a["text"])[:300]); r = {"answer": answer, "spoken": True}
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
            for k in SWITCHES:
                if k in a: self.c[k] = bool(a[k])
            if "pc_sound" in a: self.sound.start() if self.c["pc_sound"] else self.sound.stop()
            if "twitch_chat" in a and self.twitch: self.twitch.chat = self.c["twitch_chat"]
            if "raid_nights" in a: self.c["raid_nights"] = [{"day": str(r["day"])[:9], "time": time.strftime("%H:%M", time.strptime(str(r["time"]), "%H:%M"))} for r in a["raid_nights"][:7]]
            if a.get("style") in STYLES: self.c["style"] = self.voice.style = a["style"]
            self.c.save(); return {}
        if what == "focus":
            r = self.desk.start_focus(self.now(), int(a["minutes"])) if a.get("minutes") else self.desk.stop_focus(); self.tell(r); return {"answer": r}
        if what == "claude":
            if "hook_event_name" in a:                                # Claude Code itself, on this PC
                line = here and self.claude.event(a)
                if line and not self.quiet_now(self.now()): self.tell(line, 2)
                return {}
            if not here: raise ValueError("Claude can only be connected on the PC that runs Ghostlight.")
            if a.get("on"): claudelink.connect(self.c["port"]); self.tell("I'm listening to Claude now, Guardian. I'll tell you when it needs you.", 1)
            else: claudelink.disconnect(); self.claude.forget()
            return {}
        if what == "forget": self.c["reminders"][:] = [r for r in self.c["reminders"] if r != a["reminder"]]; self.c.save(); return {}
        if what == "ghost":
            if not here: raise ValueError("The Ghost's address can only be set on the PC that runs Ghostlight.")
            ip = str(a.get("address", "")).strip()
            self.c["ghost"] = str(ipaddress.ip_address(ip)) if ip else ""; self.c.save()      # empty goes back to finding it by itself
            self._gen += 1                                                                    # tell keep_connected the address just changed
            g = self.ghost; self.ghost = None
            if g: g.close()                                                                   # reconnect to the new address at once
            return {}
        if what == "serial":
            if not here: raise ValueError("The USB connection can only be set on the PC that runs Ghostlight.")
            self.c["serial"] = str(a.get("port", "")).strip()[:40]; self.c.save()             # a COM port (Windows) or /dev path; empty goes back to Wi-Fi
            self._gen += 1
            g = self.ghost; self.ghost = None
            if g: g.close()                                                                   # reconnect over the new path at once
            return {}
        if what in ("autostart", "quit"):
            if not here or not self.exe: raise ValueError("That can only be done on the PC that runs Ghostlight.")
            import onpc
            if what == "autostart": onpc.set_autostart(bool(a["on"]), self.exe); return {}
            threading.Thread(target=lambda: (time.sleep(0.4), os._exit(0)), daemon=True).start(); return {}
        if what in ("setup", "signin", "signout"):
            if not here: raise ValueError("Keys and accounts can only be changed on the PC that runs Ghostlight.")
            if what == "signout": self.account.forget(); return {}
            if what == "signin":
                if "address" in a: self.account.finish(str(a["address"])); return {}
                return {"open": self.account.link()}
            new = {k: str(a[k]).strip()[:600] for k in SETUP if k in a}
            if new.get("ha_url") and not new["ha_url"].startswith(("http://", "https://")): raise ValueError("The Home Assistant address starts with http:// or https://")
            self.c.update(new); self.c.save(); self.destiny.api.key, self.destiny.api.player = self.c["bungie_key"], self.c["bungie_name"]
            if "twitch" in new: self.listen()
            return {}
        raise LookupError(what)

def handler(app):
    page = open(os.path.join(DATA, "page.html"), encoding="utf-8").read().encode(); icon = open(os.path.join(DATA, "icon.svg") if FROZEN else os.path.join(HERE, "..", "brand", "icon.svg"), "rb").read()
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
                try: self.connection.setsockopt(*((socket.IPPROTO_IP, 76, 576) if os.name == "nt" else (socket.IPPROTO_TCP, socket.TCP_MAXSEG, 536)))   # small packets, for weak links: see ghostota.connect
                except OSError: pass
                w = app.sounds.get(path[7:].rsplit(".", 1)[0]); return self.reply(200, w[0], w[1]) if w else self.reply(404, {"error": "gone"})
            if path == "/" and query == "code=" + app.c["code"]: return self.reply(303, b"", "text/plain", Location="/", Set_Cookie="ghostlight=%s; HttpOnly; SameSite=Strict; Max-Age=31536000; Path=/" % app.c["code"])
            if path == "/icon.svg": return self.reply(200, icon, "image/svg+xml")
            if not self.allowed(): return self.reply(403, "Open the link that Ghostlight shows on your PC. It contains the code for this device.".encode(), "text/plain; charset=utf-8")
            if path == "/": return self.reply(200, page, "text/html; charset=utf-8")
            if path == "/api/state": return self.reply(200, app.state(ipaddress.ip_address(self.client_address[0]).is_loopback))
            self.reply(404, {"error": "There is nothing here."})
        do_HEAD = do_GET
        def do_POST(self):
            self.close_connection = True
            # asking for JSON makes browsers refuse such requests from other web sites
            if not self.allowed() or self.headers.get("Content-Type", "").split(";")[0] != "application/json" or not self.path.startswith("/api/"): return self.reply(403, {"error": "Not allowed."})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 <= n <= (4_000_000 if self.path == "/api/claude" else 8192): return self.reply(413, {"error": "That is too long."})
                a = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(a, dict): raise ValueError("That request makes no sense.")
                self.reply(200, app.do(self.path[5:], a, ipaddress.ip_address(self.client_address[0]).is_loopback))
            except ConnectionError as e: self.reply(503, {"error": str(e)})
            except KeyError as e: self.reply(400, {"error": "Missing: %s" % e})
            except LookupError: self.reply(404, {"error": "There is nothing here."})
            except (ValueError, TypeError) as e: self.reply(400, {"error": str(e)})
            except Exception as e: print("Problem:", repr(e)[:300]); self.reply(500, {"error": "Something went wrong on your PC. Try again."})
    return H
class Server(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = os.name != "nt"

def serve(c, exe=None):
    """Starts the web page and the background workers, and returns the server to run. Binding fails if one is already up."""
    app = Ghostlight(c, exe=exe); s = Server(("0.0.0.0", c["port"]), handler(app))
    for t in (app.keep_connected, app.watch, app.tick, app.follow): threading.Thread(target=t, daemon=True).start()
    app.listen()
    if c["pc_sound"]: app.sound.start()
    where = "On your phone:         http://%s:%d/?code=%s" % (socket.gethostbyname(socket.gethostname()), c["port"], c["code"])
    print("Ghostlight is running.\n  On this PC:            http://localhost:%d\n  %s" % (c["port"], where), flush=True)
    return s, app

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--ghost"); p.add_argument("--port", type=int); p.add_argument("--config", default=os.path.join(HERE, "config.json"))
    a = p.parse_args(); c = Config(a.config)
    if a.ghost: c["ghost"] = str(ipaddress.ip_address(a.ghost))
    if a.port: c["port"] = a.port
    if not c["ghost"] and not FROZEN: p.error("tell me the Ghost's address once: --ghost 192.168.1.50  (or let it find the Ghost on its own)")
    c.save(); s, app = serve(c)
    try: s.serve_forever()
    except KeyboardInterrupt: pass
if __name__ == "__main__": main()
