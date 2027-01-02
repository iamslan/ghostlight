"""Ghostlight on your PC: a small web page to talk to your Ghost, and an address other programs can use.

  python server.py --ghost 192.168.1.50        (remembered in config.json after the first time)
"""
import argparse, hmac, http.server, ipaddress, json, os, secrets, socket, socketserver, sys, threading, time
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "tools"))
FROZEN = getattr(sys, "frozen", False); DATA = getattr(sys, "_MEIPASS", HERE)     # the page and icon live here when frozen into the companion
import assistants, base64, claudelink, discover, hearing, natural, re
from assistant import Assistant
from companion import Account, Companion, scene
from chatter import OFTEN, Chatter
from desk import Desk
from destiny import HOME, LEGEND, OURS, UNKNOWN, Destiny, NoKey
from tongue import spoken_list
from gamesound import SoundLights
from guide import CHANGED, Guide
from ghostclient import Ghost
from evening import Evening
from gear import Gear
from thinker import Thinker
from twitch import Twitch
import journal, tongue, updates
from tongue import LANGS, T
from voice import STYLES, Voice, levels, listening, package
SWITCHES = ("speak_up", "guide", "follow_game", "game_lights", "pc_sound", "twitch_chat", "claude_lights", "check_updates")
SETUP = ("bungie_key", "bungie_name", "bungie_client", "bungie_secret", "ha_url", "ha_token", "ha_agent", "ai_key", "twitch")
# questions for advice or an explanation: our keywords would only catch a word of them, so the AI goes first when there is one
ADVICE = re.compile(r"\b(?:how (?:do|to|can|should|does)|should i|why|explain|recommend|best (?!ever)|better|comment (?:battre|faire|obtenir|avoir|fonctionne|marche|on|je|tuer|reussir|puis)|pourquoi|explique\w*|conseill\w*|meilleure?s?|wie (?:besiege|bekomme|kriege|kann|funktioniert|macht|schaffe)|warum|erklar\w*|empfiehl\w*|beste[nrs]?|como (?:consigo|puedo|se|funciona|derroto|hago|vencer)|por que|explica\w*|recomiend\w*|mejor(?:es)?)\b")

KEYS = re.compile(r"(?=.*\+.*\+)(?:Ctrl\+)?(?:Alt\+)?(?:Shift\+)?(?:[A-Z0-9]|Space|F(?:[1-9]|1\d|2[0-4]))|(?:Ctrl\+|Alt\+|Shift\+)?F(?:1[3-9]|2[0-4])")      # one of them alone would take away Ctrl+C or Alt+F4 everywhere; F13 and up are the macro keys of gaming keyboards
class Config(dict):
    def __init__(self, path):
        self.path = path; super().__init__(ghost="", port=8750, code="", bungie_key="", bungie_name="", style="ghost", gender="female", lang="en", voices={}, people={}, speak_up=False, chatter="some", claude_lights=True, check_updates=True, quiet=[22, 8],
                         follow_game=False, guide=False, game_lights=True, pc_sound=False, twitch="", twitch_chat=True, talk_key="Ctrl+Alt+G", always_listen=False, mic="", bungie_client="", bungie_secret="", bungie_pass={}, ha_url="", ha_token="", ha_agent="", ai_key="", reminders=[], raid_nights=[]); self.lock = threading.RLock()
        if os.path.exists(path): self.update(json.load(open(path, encoding="utf-8"))); self.pop("serial", None); self.pop("light_sound", None)      # older versions could also use a cable, and send the sound uncompressed
        if not self["code"]: self["code"] = secrets.token_urlsafe(9)
    def save(self):
        with self.lock:
            with open(self.path + ".new", "w", encoding="utf-8") as f: json.dump(self, f, indent=1, ensure_ascii=False)
            os.replace(self.path + ".new", self.path)

class Ghostlight:
    def __init__(self, config, connect=Ghost, voice=None, exe=None):
        journal.knows(config); self.why = ""
        self.c, self.connect, self.ghost, self.sounds, self.lock, self.stop, self.exe = config, connect, None, {}, threading.Lock(), False, exe
        self.voice, self.said = voice or Voice(config["style"], config["voices"], config["gender"], config["people"]), ""; tongue.usual["lang"] = config["lang"] if config["lang"] in LANGS else "en"; self.destiny = Destiny(config["bungie_key"], config["bungie_name"])
        self.account = Account(config, config.save); self.destiny.api.token = self.account.token; self.companion = Companion(self.destiny.api, self.account); self.guide = Guide(self.companion); self.gear = Gear(self.companion); self.evening = Evening(self.companion, self.guide); self.desk = Desk(config, config.save); self.chatter = Chatter(config, notes=self.companion.notes); self.claude = claudelink.ClaudeLink(); self.assistant = Assistant(config); self.thinker = Thinker(config)
        self.sound = SoundLights(lambda: self.ghost, lambda: self.wish is None and self.painted is None); self.wish = self.painted = self.base = None; self.twitch = None; self.problem = ""; self.queue, self.more = [], threading.Condition(); self.speaker = None
        self.now = lambda: datetime.now().astimezone(); self._looked = (-1e9, []); self.fetch = {"part": None, "problem": ""}; self.fetch_ear = {"part": None, "problem": ""}; self.key_taken = False; self.mics = []; self.live = threading.Condition(); self._next = self._voice = None; self._turn = 0; self._gen = 0        # bumps whenever the address is set by hand
        self._seen = 0.0; self._last = {"version": None, "lights": {}, "player": {}}   # hold "connected" over a brief drop on a weak link
        self.updates = {"checked": False, "app": {"have": False}, "ghost": {"have": False}}; self._latest = None; self._checked_at = -1e9
    def _try(self, target):
        try: self.ghost = self.connect(target); print("Connected to the Ghost, version %s." % self.ghost.info["version"]); self.why = ""; return True
        except OSError as e:
            if self.why != repr(e): self.why = repr(e); print("The Ghost at %s does not answer: %s" % (target, repr(e)[:200]))      # once, not every three seconds
            self.ghost = None; return False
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
                    if g is not None: print("Lost the connection to the Ghost.")
                    self.ghost = None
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
            except Exception as e:                                  # a background program must never let this thread die
                print("Problem while connecting:", repr(e)[:300])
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
    def say(self, text, chime=False, lang=None):
        """lang: when we know it. Otherwise the text itself tells, and in doubt it is the language of the app."""
        g = self.need(); self._play(g, self.voice.say(text, chime, lang or tongue.language(text, tongue.now_in()))); self.said = text
    def _play(self, g, clip):
        name = secrets.token_urlsafe(16)
        data, ext, ctype = package(clip)      # always small: a short hole in the Wi-Fi is then not heard
        with self.lock:
            self.sounds[name] = (data, ctype)
            while len(self.sounds) > 12: self.sounds.pop(next(iter(self.sounds)))
        with self.live: self._next = (time.monotonic(), levels(clip)); g.changed = lambda: self._heard(g)
        g.say("http://%s:%d/sound/%s.%s" % (self._my_ip(), self.c["port"], name, ext))
    def _heard(self, g):
        """The Ghost began or stopped to speak: the picture in the page follows."""
        with self.live:
            now = time.monotonic(); on = g.player.get("state") == 4
            if on and not self._voice and self._next and now - self._next[0] < 20: self._voice = (now, self._next[1]); self._next = None
            elif not on and self._voice: self._voice = None
            else: return
            self._turn += 1; self.live.notify_all()
    def _fetch(self):
        try: natural.get(lambda p: self.fetch.update(part=round(p, 3)), lambda: self.stop); self.fetch = {"part": None, "problem": ""}; print("The natural voices are here.")
        except InterruptedError: pass
        except Exception as e: print("Could not get the voices:", repr(e)[:200]); self.fetch = {"part": None, "problem": str(e) if str(e).endswith(".") else "The voices could not be fetched. Check the internet connection and try again."}
    def _fetch_ear(self):
        try: hearing.get(lambda p: self.fetch_ear.update(part=round(p, 3)), lambda: self.stop); self.fetch_ear = {"part": None, "problem": ""}; print("The ear is here.")
        except InterruptedError: pass
        except Exception as e: print("Could not get the ear:", repr(e)[:200]); self.fetch_ear = {"part": None, "problem": str(e) if str(e).endswith(".") else "It could not be fetched. Check the internet connection and try again."}
    def speaking(self, turn, wait=15):
        """Waits until its voice begins or ends, so the picture starts together with the sound."""
        with self.live:
            self.live.wait_for(lambda: self._turn != turn or self.stop, wait); v = self._voice
            return {"turn": self._turn, "levels": v and v[1], "at": v and round(time.monotonic() - v[0], 3)}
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
            if self.c["follow_game"] or self.c["guide"]:
                try:
                    now = datetime.now(timezone.utc); lines = self.companion.look(now)
                    if not self.c["follow_game"]: lines = []; self.evening.reset()
                    for line in lines + (self.guide.watch(now) if self.c["guide"] else []): self.tell(line)
                    if self.c["follow_game"]:
                        for line in self.evening.tick(now):
                            if not self.quiet_now(now): self.tell(line)
                    self.problem = ""
                except NoKey: self.problem = "Following your game needs a Bungie key."
                except LookupError as e: self.problem = str(e) if " " in str(e) else "Bungie's answer made no sense."; wait = pause * 4
                except (OSError, ValueError, TypeError, AttributeError) as e: self.problem = str(e) + "." if str(e).startswith("Bungie") else "Bungie does not answer."; wait = pause * 4
                except Exception: self.problem = "Bungie does not answer."; wait = pause * 4      # a cut-off reply or the like must not kill this thread
            elif self.companion.where or self.companion.show: self.companion.reset(); self.guide.reset(); self.evening.reset()
            time.sleep(wait)
    def lights_wanted(self, now):
        left = self.desk.left(now)
        if left is not None: return {"Outer lights": (max(.05, round(left * 20) / 20), "None"), "Inner light": (.3, "None"), "Red light": (0, "None")}
        c = self.claude.show() if self.c["claude_lights"] else None
        if c == "waiting" or c and not self.sound.on and not (self.c["follow_game"] and self.c["game_lights"] and self.companion.show): return dict(zip(("Outer lights", "Inner light", "Red light"), claudelink.LIGHTS[c]))
        if self.sound.on or not (self.c["follow_game"] and self.c["game_lights"]) or not self.companion.show: return None
        return dict(zip(("Outer lights", "Inner light", "Red light"), scene(self.companion.show)))
    def own_lights(self, lights):
        """What the owner chose, while Claude, a game or the sound borrows the lights; None when nobody does."""
        kept = self.base or self.sound.before
        return kept and {n: {**l, **(dict(zip(("on", "brightness", "effect"), kept[n])) if n in kept else {})} for n, l in lights.items()}
    def choose(self, g, name, on, b, effect):
        """The owner sets a light. If Claude, a game or the sound borrows it right now, this is what it goes back to."""
        for kept in (self.base, self.sound.before):
            if kept and name in kept: x = kept[name]; kept[name] = (on, x[1] if b is None else b, effect or x[2])
        g.light(name, on, b, effect)
    def paint(self):
        """Shows the focus timer or the game on the lights, and puts them back afterwards. The sound lights wait meanwhile."""
        g = self.ghost; self.wish = want = self.lights_wanted(self.now())
        if g is None or g.closed: self.painted = self.base = None; return
        if want == self.painted or want and self.sound.busy: return
        if want and self.base is None: self.base = {n: (l.get("on"), l.get("brightness"), l.get("effect")) for n, l in g.lights.items()}
        if want:
            for n, (b, e) in want.items():
                if n in g.lights: g.light(n, b > 0, max(b, .05), e, borrow=True)
        elif self.base:
            for n, (on, b, e) in self.base.items(): g.light(n, bool(on), b or 1.0, e or "None", borrow=True)
            self.base = None; time.sleep(.3)                             # the Ghost confirms before anybody else looks at the lights
        self.painted = want
    def tick(self):
        before = self.now()
        while not self.stop:
            time.sleep(.5); now = self.now(); natural.rest(); hearing.rest()
            try:
                for line in self.desk.tick(now): self.tell(line, 60)
                line = self.claude.tick()
                if line and not self.quiet_now(now): self.tell(line, 1)
                r = self.desk.raid(now, before) if (now - before).total_seconds() < 3600 else None
                if r:
                    try: f = self.companion.friends()
                    except Exception: f = None
                    self.tell(T("Raid night, Guardian. We leave in thirty minutes." if r == "soon" else "It's time. The raid is waiting.") + (" " + T("{0} is already online." if len(f) == 1 else "{0} are already online.", spoken_list(f[:6])) if f else ""))
                line = self.chatter.tick(now, lambda: self.free(now))
                if line: self.tell(line, 1)
                self.paint()
            except (OSError, KeyError, StopIteration) as e: print("Problem:", repr(e)[:200])
            before = now
    def free(self, now):
        """Would a little story bother nobody right now?"""
        g = self.ghost
        return bool(g and not g.closed and not self.queue and not self.quiet_now(now) and g.player.get("state") in (None, 1) and not g.player.get("muted") and self.desk.left(now) is None
                    and self.claude.show() != "waiting" and not self.sound.busy)
    def listen(self):
        """Joins or leaves the Twitch channel in the settings."""
        if self.twitch: self.twitch.stop(); self.twitch = None
        if self.c["twitch"]: self.twitch = Twitch(self.c["twitch"], self.tell, self.c["twitch_chat"]); self.twitch.start()
    def answer(self, asked):
        q = tongue.understand(tongue.now_in(), asked); a = self.desk.answer(q, self.now())
        if a: return a
        ai = self.thinker.answer if self.thinker.ready else None; order = HOME.search(q.lower()) or tongue.now_in() in tongue.HOME and re.search(tongue.HOME[tongue.now_in()], tongue.fold(asked))
        if order: ai = None                                         # an order for the house is no question: it never leaves
        m = LEGEND.search(q); legend = m and not OURS.match(m["x"])
        if not order and self.destiny.api.key:                       # the way through the game: before the AI, which does not know how far this player is
            try: a = self.guide.answer(q) or self.gear.answer(q, asked) or self.evening.answer(q)
            except LookupError as e: a = T(str(e) if " " in str(e) else "Bungie's answer made no sense to me.")
            except (OSError, ValueError, TypeError) as e: a = T(str(e) + "." if str(e).startswith("Bungie") else "I can't reach Bungie right now.")
            if a: return a
        if ai and not legend and ADVICE.search(tongue.fold(asked)): return ai(asked)
        if not legend and re.search(r"\btell me (?:something|more|a (?:story|joke)|about (?:yourself|your life))\b|\ba (?:joke|story)\b", q.lower()): return self.chatter.line()
        if self.destiny.api.key:
            try: a = self.companion.answer(q)
            except LookupError as e: a = T(str(e) if " " in str(e) else "Bungie's answer made no sense to me.")
            except (OSError, ValueError, TypeError) as e: a = T(str(e) + "." if str(e).startswith("Bungie") else "I can't reach Bungie right now.")
            if a: return a
        a = self.destiny.answer(q)
        if not a.startswith(T(UNKNOWN)): return a
        return self.assistant.answer(asked, ai) if self.assistant.ready else ai(asked) if ai else a
    def quiet_now(self, now): a, b = self.c["quiet"]; h = now.astimezone().hour; return (a <= h or h < b) if a > b else a <= h < b
    def watch(self, clock=lambda: datetime.now(timezone.utc), pause=20):
        before = clock(); looked = -1e9
        while not self.stop:
            time.sleep(pause); now = clock()
            if self.c["speak_up"] and time.monotonic() - looked > 900:          # Trials and the Iron Banner: bungie.net knows when they begin
                looked = time.monotonic()
                try:
                    for line in self.destiny.arrivals():
                        if not self.quiet_now(now): self.tell(line)
                except Exception: pass                                          # no news is no trouble
            if self.c["speak_up"] and not self.quiet_now(now) and (now - before).total_seconds() < 3600:      # after sleep mode, old news stays unsaid
                for line in self.destiny.news(before, now): self.tell(line)
            before = now
    def _check_updates(self, force=False):
        """Look on GitHub for a newer Ghostlight, at most a few times a day. Quiet on any trouble, offline included."""
        if not self.exe or not self.c.get("check_updates", True): return         # only the installed PC program, and only when wanted
        now = time.monotonic()
        if not force and now - self._checked_at < 6 * 3600: return
        self._checked_at = now
        info = updates.latest()
        self._latest = info
        self.updates = updates.state(journal.VERSION, self._last.get("version"), info)
    def updates_loop(self, pause=1800):
        time.sleep(20)                                                           # let the first Ghost contact settle, so we know its version
        while not self.stop:
            try: self._check_updates()
            except Exception: pass
            try:                                                                 # the owner said yes in the installer, but GitHub did not answer then
                onpc = __import__("onpc")
                if self.exe and onpc.counted() == "later": updates.count(); onpc.counted("yes")
            except Exception: pass
            time.sleep(pause)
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
                "lights": (g.lights if live else last["lights"]) if on else {}, "own": self.own_lights(g.lights) if live else None, "player": (g.player if live else last["player"]) if on else {}, "said": self.said,
                "speak_up": self.c["speak_up"], "bungie": bool(self.destiny.api.key), "style": self.voice.style, "styles": list(STYLES), "gender": self.voice.gender, "natural": {"can": natural.can(), "have": natural.have(), "person": self.voice.people[self.voice.gender], "people": natural.VOICES[self.voice.gender], "size": natural.SIZE, **self.fetch}, "ear": {"can": hearing.can(), "have": hearing.have(), "size": hearing.SIZE, **self.fetch_ear}, "talk": {"key": self.c["talk_key"], "taken": self.key_taken, "always": self.c["always_listen"], "mic": self.c["mic"], "mics": self.mics}, "chatter": self.c["chatter"], "lang": self.c["lang"], "speaks": self.voice.speaks(),
                **{k: self.c[k] for k in SWITCHES}, "set": [k for k in SETUP if self.c[k]], "bungie_name": self.c["bungie_name"], "twitch": self.c["twitch"], "twitch_joined": bool(self.twitch and self.twitch.joined),
                "focus": f and {"left": max(0, int((f["end"] - self.now()).total_seconds())), "rest": f["rest"]}, "reminders": sorted(self.c["reminders"], key=lambda r: r["at"]), "raid_nights": self.c["raid_nights"],
                "game": {"where": c.name, "kind": c.show, "problem": self.problem, "behind": c.lag, "signed_in": self.account.signed_in}, "sound_problem": self.sound.problem,
                "claude": self.watched(), "app_version": journal.VERSION, "update": self.updates if self.exe else None, "count": bool(here and self.exe and on and not __import__("onpc").counted()),
                "on_pc": self.exe and {"autostart": __import__("onpc").autostart_on(self.exe), "ghost": self.c["ghost"], **({"link": self.phone_link(), "pid": os.getpid()} if here else {})}}
    def watched(self):
        """The assistants on this PC, and what the one that matters most is doing."""
        if time.monotonic() - self._looked[0] > 4: c = claudelink.status(); self._looked = (time.monotonic(), [{"id": "claude", "name": "Claude", **c}] + assistants.status())      # not from the disk every second
        l = self._looked[1]
        return {"here": any(x["here"] for x in l), "on": any(x["on"] for x in l), "all": l, "show": self.claude.show(), "who": self.claude.who(), "plan": self.claude.progress()}
    def do(self, what, a, here=True):
        what, _, query = what.partition("?")
        if what.startswith("ai/"):                                  # another assistant on this PC reports
            who = what[3:]; e = here and who in assistants.ALL and assistants.translate(who, a, query.partition("event=")[2])
            line = e and self.claude.event(e, assistants.ALL[who][0])
            if line and not self.quiet_now(self.now()): self.tell(line, 2)
            return {}
        if what == "assistant" and a["id"] != "claude":
            if not here: raise ValueError("Assistants can only be connected on the PC that runs Ghostlight.")
            name = assistants.ALL[a["id"]][0]; self._looked = (-1e9, [])
            if a["on"]: assistants.connect(a["id"], self.c["port"]); self.tell(T("I'm listening to {0} now, Guardian. I'll tell you when it needs you.", name), 1)
            else: assistants.disconnect(a["id"])
            return {}
        if what == "assistant": what = "claude"; a = {"on": a["on"]}
        if what == "say": self.say(str(a["text"]), bool(a.get("chime"))); return {"said": self.said}
        if what == "ask":
            lang = a["lang"] if a.get("lang") in LANGS else tongue.now_in()
            with tongue.use(lang): answer = self.answer(str(a["text"])[:300])
            r = {"answer": answer, "spoken": True}
            try: self.say(answer, lang=lang)
            except ConnectionError: r["spoken"] = False
            return r
        if what == "hear":                                          # what was said into the page's microphone, as text; nothing is kept
            if not hearing.have(): raise ValueError("Your Ghost cannot listen yet. Click the microphone to add it.")
            try: sound = base64.b64decode(a["sound"], validate=True)
            except (ValueError, TypeError): raise ValueError("That request makes no sense.") from None
            text, lang = hearing.listen(sound, a["lang"] if a.get("lang") in LANGS else tongue.now_in(), self.voice.speaks() or (), bool(a.get("call")))      # any language it can also answer in
            if not a.get("call"): return {"text": text[:300], "lang": lang}
            rest = hearing.called(text)                             # everything said in the room comes by here: only what begins with its name goes on
            return {"called": False} if rest is None else {"called": True, "text": rest[:300], "lang": lang}
        if what == "listening":                                     # the Ghost blips: now speak
            if self.ghost is None or self.ghost.closed: return {"played": False}
            self._play(self.need(), listening()); return {"played": True}
        if what == "talk":                                          # the keys that work everywhere, and waiting for its name
            if not here: raise ValueError("That can only be done on the PC that runs Ghostlight.")
            if "mics" in a: self.mics = [str(m)[:120] for m in a["mics"]][:30]; return {}      # from the window too: the first is the one Windows uses
            if "mic" in a: self.c["mic"] = str(a["mic"])[:120]
            if "taken" in a: self.key_taken = bool(a["taken"]); return {}      # from the window: another program has these keys
            if "key" in a:
                if a["key"] and not KEYS.fullmatch(str(a["key"])): raise ValueError("Use two of Ctrl, Alt and Shift, with a letter, a number or an F key.")
                self.c["talk_key"] = str(a["key"]); self.key_taken = False
            if "always" in a: self.c["always_listen"] = bool(a["always"])
            self.c.save(); return {}
        if what == "ear":                                           # fetch what it takes to listen, after a click
            if not here: raise ValueError("That can only be done on the PC that runs Ghostlight.")
            if self.fetch_ear["part"] is None and not hearing.have(): self.fetch_ear = {"part": 0, "problem": ""}; threading.Thread(target=self._fetch_ear, daemon=True).start()
            return {}
        if what == "light":
            g = self.need(); b = a.get("brightness")
            if a["name"] not in g.lights: raise ValueError("There is no such light.")
            if a.get("effect") is not None and a["effect"] not in ["None"] + g.lights[a["name"]]["effects"]: raise ValueError("There is no such effect.")
            b = None if b is None else min(1.0, max(0.0, float(b))); self.choose(g, a["name"], bool(a.get("on", True)), b, a.get("effect")); return {}
        if what == "auto":                                          # all three lights by themselves, or a plain steady eye
            g = self.need()
            if not all("Auto" in l["effects"] for l in g.lights.values()): raise ValueError("Your Ghost needs an update for this. Open the Ghostlight app and choose Update my Ghost.")
            for n in g.lights: self.choose(g, n, bool(a["on"]) or n == "Inner light", 1.0 if a["on"] else .5, "Auto" if a["on"] else "None")
            return {}
        if what == "volume": self.need().volume(min(1.0, max(0.0, float(a["level"])))); return {}
        if what == "stop": self.need().command("stop"); return {}
        if what == "mute": self.need().command("mute" if a["on"] else "unmute"); return {}
        if what == "settings":
            for k in SWITCHES:
                if k in a: self.c[k] = bool(a[k])
            if "pc_sound" in a: self.sound.start() if self.c["pc_sound"] else self.sound.stop()
            if "twitch_chat" in a and self.twitch: self.twitch.chat = self.c["twitch_chat"]
            if "raid_nights" in a: self.c["raid_nights"] = [{"day": str(r["day"])[:9], "time": time.strftime("%H:%M", time.strptime(str(r["time"]), "%H:%M"))} for r in a["raid_nights"][:7]]
            if a.get("style") in STYLES: self.c["style"] = self.voice.style = a["style"]
            if a.get("chatter") in OFTEN: self.c["chatter"] = a["chatter"]
            for k, l in natural.VOICES.items():
                if a.get("person") in l: self.voice.people[k] = a["person"]; self.c["people"] = dict(self.voice.people)
            if a.get("gender") in ("male", "female"): self.c["gender"] = self.voice.gender = a["gender"]
            if here and a.get("lang") in LANGS: self.c["lang"] = tongue.usual["lang"] = a["lang"]
            if "check_updates" in a and self.c["check_updates"]: threading.Thread(target=self._check_updates, args=(True,), daemon=True).start()
            self.c.save(); return {}
        if what == "report":
            if not here: raise ValueError("That can only be done on the PC that runs Ghostlight.")
            import onpc
            text = journal.report(self, onpc.data_dir()); p = journal.save(text)
            if os.name == "nt" and a.get("show", True): __import__("subprocess").Popen('explorer.exe /select,"%s"' % p)
            return {"file": os.path.basename(p), "text": text, "issues": journal.ISSUES}
        if what == "chatter": self.tell(self.chatter.line(self.now()), 1); return {}
        if what == "natural":                                       # fetch the natural voices, after a click
            if not here: raise ValueError("The voices can only be added on the PC that runs Ghostlight.")
            if self.fetch["part"] is None and not natural.have(): self.fetch = {"part": 0, "problem": ""}; threading.Thread(target=self._fetch, daemon=True).start()
            return {}
        if what == "voices":                                        # Windows' own page for adding a voice
            if not here or os.name != "nt": raise ValueError("That can only be done on the PC that runs Ghostlight.")
            os.startfile("ms-settings:speech"); return {}
        if what == "focus":
            r = self.desk.start_focus(self.now(), int(a["minutes"])) if a.get("minutes") else self.desk.stop_focus(); self.tell(r); return {"answer": r}
        if what == "claude":
            if "hook_event_name" in a:                                # Claude Code itself, on this PC
                line = here and self.claude.event(a)
                if line and not self.quiet_now(self.now()): self.tell(line, 2)
                return {}
            if not here: raise ValueError("Claude can only be connected on the PC that runs Ghostlight.")
            self._looked = (-1e9, [])
            if a.get("on"): claudelink.connect(self.c["port"]); self.tell(T("I'm listening to {0} now, Guardian. I'll tell you when it needs you.", "Claude"), 1)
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
        if what in ("who", "guide"):                                 # for the page: is the name right, and the way ahead
            with tongue.use(a.get("lang") if a.get("lang") in LANGS else self.c["lang"]):
                try:
                    if what == "guide": return {**self.guide.steps(), "changed": [T(x) for x in CHANGED]}
                    g = self.destiny.api.guardians()[0]; return {"who": T(g[0]), "power": g[1]}
                except NoKey: raise ValueError(T("For that I need a Bungie key. You can add one in my settings."))
                except LookupError as e: raise ValueError(T(str(e) if " " in str(e) else "Bungie's answer made no sense to me."))
                except (OSError, TypeError, ValueError) as e: raise ValueError(T(str(e) + "." if str(e).startswith("Bungie") else "I can't reach Bungie right now."))
        if what == "count":
            if not here or not self.exe: raise ValueError("That can only be done on the PC that runs Ghostlight.")
            import onpc
            if a.get("yes"):
                try: updates.count()
                except (OSError, ValueError): raise ValueError("GitHub did not answer. Try again later.")
            onpc.counted("yes" if a.get("yes") else "no"); return {}
        if what == "update":
            if not here or not self.exe: raise ValueError("Updates can only be installed on the PC that runs Ghostlight.")
            which = a.get("what")
            if which == "check":                                     # look again right now, then report what we have
                self._check_updates(force=True); return self.updates
            if which in ("app", "ghost"):
                if not self._latest: raise ValueError("There is no update to install.")
                import onpc
                paths = updates.stage(self._latest, onpc.data_dir())
                if not paths["updater"]: raise ValueError("This release has no Windows installer.")
                flag = "--update-app" if which == "app" else "--update-ghost"
                __import__("subprocess").Popen([paths["updater"], flag], cwd=onpc.data_dir(), close_fds=True)
                if which == "app":                                   # the installer will replace this program's folder: step aside so its files are free
                    threading.Thread(target=lambda: (time.sleep(1.2), os._exit(0)), daemon=True).start()
                return {"started": True}
            raise ValueError("unknown update")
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
            self.c.update(new); self.c.save(); self.destiny.api.key, self.destiny.api.player = self.c["bungie_key"], self.c["bungie_name"]; self.guide.reset()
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
            if path == "/api/live": t = self.path.partition("?")[2]; return self.reply(200, app.speaking(int(t) if t.isascii() and t.isdigit() and len(t) < 9 else -1))
            self.reply(404, {"error": "There is nothing here."})
        do_HEAD = do_GET
        def do_POST(self):
            self.close_connection = True
            # asking for JSON makes browsers refuse such requests from other web sites
            if not self.allowed() or self.headers.get("Content-Type", "").split(";")[0] != "application/json" or not self.path.startswith("/api/"): return self.reply(403, {"error": "Not allowed."})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 <= n <= (4_000_000 if self.path.startswith(("/api/claude", "/api/ai/")) else 1_000_000 if self.path == "/api/hear" else 8192): return self.reply(413, {"error": "That is too long."})
                a = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(a, dict): raise ValueError("That request makes no sense.")
                began = time.monotonic(); r = app.do(self.path[5:], a, ipaddress.ip_address(self.client_address[0]).is_loopback)
                if "hook_event_name" not in a and not self.path.startswith("/api/ai/"): print("Did: %s, %.1f s" % (self.path[5:], time.monotonic() - began))       # what kind of thing, never its words
                self.reply(200, r)
            except ConnectionError as e: print("Refused:", self.path[5:], "-", e); self.reply(503, {"error": str(e)})
            except KeyError as e: self.reply(400, {"error": "Missing: %s" % e})
            except LookupError: self.reply(404, {"error": "There is nothing here."})
            except (ValueError, TypeError) as e: print("Refused:", self.path[5:40], "-", str(e)[:200]); self.reply(400, {"error": str(e)})
            except Exception as e: print("Problem:", __import__("traceback").format_exc()[-3000:]); self.reply(500, {"error": "Something went wrong on your PC. Try again."})
    return H
class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = os.name != "nt"
    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], ConnectionError): super().handle_error(request, address)      # a page that was closed is no problem

def serve(c, exe=None):
    """Starts the web page and the background workers, and returns the server to run. Binding fails if one is already up."""
    app = Ghostlight(c, exe=exe); s = Server(("0.0.0.0", c["port"]), handler(app))
    for t in (app.keep_connected, app.watch, app.tick, app.follow, app.updates_loop): threading.Thread(target=t, daemon=True).start()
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
