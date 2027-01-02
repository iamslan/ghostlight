"""What the Ghost knows about Destiny 2.

The weekly and daily resets and Xûr's visits follow a fixed clock, so they need no account and no network.
With a Bungie API key (free, from bungie.net/en/Application) it also answers about Xûr's wares, the raids and events of
the week, your Guardian, rank, triumphs, clan and career, and it tells the legend of any weapon or armour that has one.  python destiny.py "when is the reset?"
"""
import difflib, gzip, http.client, json, random, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from tongue import T, fold, now_in, plural, spoken_list, use
UTC = timezone.utc
API = "https://www.bungie.net/Platform"
XUR, NIGHTFALL = 2190858386, 1942283261
CLASSES = {0: "Titan", 1: "Hunter", 2: "Warlock"}
EVENTS = ("Trials of Osiris", "Iron Banner")
WEAPONS = {"AutoRifle": "auto rifle", "BeamRifle": "trace rifle", "Bow": "bow", "FusionRifle": "fusion rifle", "Glaive": "glaive", "GrenadeLauncher": "grenade launcher", "HandCannon": "hand cannon", "MachineGun": "machine gun", "PulseRifle": "pulse rifle",
           "RocketLauncher": "rocket launcher", "ScoutRifle": "scout rifle", "Shotgun": "shotgun", "SideArm": "sidearm", "Sniper": "sniper rifle", "Submachinegun": "submachine gun", "Sword": "sword"}

def number(x):
    """A number with one digit behind the point, as it is written here"""
    s = "%.1f" % x; return s if now_in() == "en" else s.replace(".", ",")
def next_time(now, weekday=None, hour=17):
    """The next moment it is 17:00 UTC (on that weekday; Monday = 0)."""
    t = now.astimezone(UTC).replace(hour=hour, minute=0, second=0, microsecond=0)
    while t <= now or (weekday is not None and t.weekday() != weekday): t += timedelta(days=1)
    return t
def weekly_reset(now): return next_time(now, 1)
def daily_reset(now): return next_time(now)
def xur(now):
    """(is he here, when that changes). He comes on Friday and leaves with the weekly reset on Tuesday."""
    come, go = next_time(now, 4), next_time(now, 1)
    return (True, go) if go < come else (False, come)

def until(t, now):
    m = max(1, round((t - now).total_seconds() / 60)); d, h, m = m // 1440, m // 60 % 24, m % 60
    parts = [(d, "day"), (h, "hour")] if d else [(h, "hour"), (m, "minute")]
    return T("in {0}", spoken_list([plural(n, w) for n, w in parts if n]))
def moment(t, now):
    t, now = t.astimezone(), now.astimezone(); days = (t.date() - now.date()).days
    day = "today" if days == 0 else "tomorrow" if days == 1 else "on " + "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()[t.weekday()]
    return T(day + " at {0}", t.strftime("%H:%M"))

class NoKey(Exception): pass
class Bungie:
    """The few public questions we ask bungie.net. Answers are kept for ten minutes, names for good."""
    def __init__(self, key="", player="", fetch=None): self.token = lambda: None; self.key, self.player, self.kept, self.names, self.fetch, self.lock = key, player, {}, {}, fetch or self._fetch, threading.Lock(); self.tales, self.load = {}, self._load
    def _load(self, path):
        """One of the big tables of the game, a plain file on bungie.net."""
        try:
            with urllib.request.urlopen(urllib.request.Request("https://www.bungie.net" + path, headers={"User-Agent": "Ghostlight", "Accept-Encoding": "gzip"}), timeout=30) as r:
                with (gzip.GzipFile(fileobj=r) if r.headers.get("Content-Encoding") == "gzip" else r) as f: return json.loads(f.read(200_000_000))
        except (EOFError, gzip.BadGzipFile) as e: raise OSError("Bungie's answer was cut off") from e
        except http.client.HTTPException as e: raise OSError("Bungie's answer was cut off") from e
    def _fetch(self, path, body):
        r = urllib.request.Request(API + path, None if body is None else json.dumps(body).encode(), {"X-API-Key": self.key, "Content-Type": "application/json", "User-Agent": "Ghostlight"}); t = self.token()
        if t: r.add_header("Authorization", "Bearer " + t)
        try:
            try: raw = urllib.request.urlopen(r, timeout=8).read(25_000_000)
            except urllib.error.HTTPError as e: raw = e.read(100_000)
        except http.client.HTTPException as e: raise OSError("Bungie's answer was cut off") from e   # a dropped body is a network problem, not a crash
        return json.loads(raw)
    def ask(self, path, body=None, fresh=False):
        if not self.key: raise NoKey()
        k = path + json.dumps(body)
        with self.lock:
            if not fresh and k in self.kept and self.kept[k][0] > time.monotonic(): return self.kept[k][1]
        d = self.fetch(path, body)
        if d.get("ErrorCode") != 1: raise OSError({5: "Bungie is doing maintenance", 2101: "Bungie does not accept the key", 2102: "Bungie does not accept the key", 1642: "Bungie found no room for it"}.get(d.get("ErrorCode"), "Bungie said: %s" % d.get("Message", "nothing useful")))
        if not fresh:
            with self.lock: self.kept[k] = (time.monotonic() + 600, d["Response"])
        return d["Response"]
    def define(self, kind, h):
        l = now_in(); k = (kind, h, l)                               # the names of the game in the language of the answer
        if k not in self.names: self.names[k] = self.ask("/Destiny2/Manifest/Destiny%sDefinition/%d/%s" % (kind, int(h), "" if l == "en" else "?lc=" + l))
        return self.names[k]
    def xur_sells(self):
        sales = self.ask("/Destiny2/Vendors/?components=402")["sales"]["data"].get(str(XUR), {}).get("saleItems", {})
        from guide import together
        out = []
        for d in together(lambda i: self.define("InventoryItem", i["itemHash"]), list(sales.values())[:40]):        # one by one this took ten seconds
            if d.get("inventory", {}).get("tierType") == 6 and d.get("itemType") in (2, 3) and d["displayProperties"]["name"] not in out: out.append(d["displayProperties"]["name"])
        return out
    def nightfall(self):
        for a in self.ask("/Destiny2/Milestones/").get(str(NIGHTFALL), {}).get("activities", []):
            d = self.define("Activity", a["activityHash"]); name = d["displayProperties"].get("description") or d["displayProperties"]["name"]
            if name: return name.split("\n")[0]
        return None
    def milestones(self): return self.ask("/Destiny2/Milestones/")
    def title(self, kind, h):
        """(its English name, its name in the language of the answer)"""
        with use("en"): e = self.define(kind, h).get("displayProperties", {}).get("name", "")
        return e, self.define(kind, h).get("displayProperties", {}).get("name") or e
    def challenges(self):
        """Names of the raids and dungeons that carry a challenge this week"""
        return [self.title("Milestone", h)[1] for h, m in self.milestones().items() if any(a.get("challengeObjectiveHashes") for a in m.get("activities") or [])]
    def events(self):
        """{event: its name here} for the events that run now"""
        found = {}
        for h in self.milestones():
            e, here = self.title("Milestone", h)
            for x in EVENTS:
                if x in e: found[x] = here
        return found
    def profile(self, parts): t, i = self.member(); return self.ask("/Destiny2/%d/Profile/%s/?components=%s" % (t, urllib.parse.quote(i), parts))
    def career(self):
        """Everything ever counted, over all Guardians: {"allPvE": {name: number}, "allPvP": {...}}"""
        t, i = self.member(); d = self.ask("/Destiny2/%d/Account/%s/Stats/" % (t, urllib.parse.quote(i))).get("mergedAllCharacters", {}).get("results") or {}
        return {m: {k: (v.get("basic") or {}).get("value", 0) for k, v in ((d.get(m) or {}).get("allTime") or {}).items()} for m in ("allPvE", "allPvP")}
    def finished(self):
        """(raids, dungeons) brought to an end, over all Guardians"""
        t, i = self.member(); d = self.ask("/Destiny2/%d/Account/%s/Character/0/Stats/?modes=4,82" % (t, urllib.parse.quote(i)))
        return tuple(int((((d.get(m) or {}).get("allTime") or {}).get("activitiesCleared", {}).get("basic") or {}).get("value", 0)) for m in ("raid", "dungeon"))
    def clan(self):
        """(name, members, members online) or None"""
        t, i = self.member(); r = self.ask("/GroupV2/User/%d/%s/0/1/" % (t, urllib.parse.quote(i))).get("results")
        if not r: return None
        g = r[0]["group"]; l = self.ask("/GroupV2/%d/Members/" % int(g["groupId"])).get("results") or []
        return g["name"], g.get("memberCount") or len(l), sum(bool(x.get("isOnline")) for x in l)
    def legend(self, name, near=.82):
        """(title, text) of a weapon, an armour or a page of the game's books, in the language of the answer, or None"""
        l = now_in()
        if l not in self.tales:
            d = self.load(self.ask("/Destiny2/Manifest/")["jsonWorldComponentContentPaths"][l]["DestinyLoreDefinition"]); t = {}
            for x in d.values():
                p = x.get("displayProperties") or {}; k = bare(p.get("name", ""))
                if k and len(p.get("description") or "") > max(40, len(t.get(k, ("", ""))[1])): t[k] = (p["name"], p["description"])
            self.tales[l] = t
        t = self.tales[l]; k = bare(name); n = [k] if k in t else difflib.get_close_matches(k, t, 1, near) if k else []
        return t[n[0]] if n else None
    def member(self):
        """(platform, id) of the player"""
        m = re.fullmatch(r"(.+)#(\d{1,4})", self.player.strip())
        if not m: raise LookupError("I need your Bungie name, with its number, in my settings.")
        found = self.ask("/Destiny2/SearchDestinyPlayerByBungieName/-1/", {"displayName": m[1], "displayNameCode": int(m[2])})
        if not found: raise LookupError("I can't find a Guardian with that Bungie name.")
        p = next((x for x in found if x.get("crossSaveOverride") in (0, x["membershipType"])), found[0])
        return p["membershipType"], p["membershipId"]
    def guardians(self):
        t, i = self.member(); c = self.ask("/Destiny2/%d/Profile/%s/?components=200" % (t, urllib.parse.quote(i))).get("characters", {}).get("data")
        if not c: raise LookupError("Your Guardians are hidden by your privacy settings on bungie dot net.")
        return sorted(((CLASSES.get(x["classType"], "Guardian"), x["light"], int(x["minutesPlayedTotal"]) // 60, x["dateLastPlayed"]) for x in c.values()), key=lambda x: x[3], reverse=True)

def bare(name):
    """A name as the ear keeps it: no accents, no article, no signs."""
    s = re.sub(r"[^a-z0-9]+", " ", fold(name)).strip(); return re.sub(r"^(?:the|le|la|les|l|der|die|das|el|los|las) (?=.)", "", s)
def shorten(text, most=750):
    """The beginning of a long text, up to the end of a sentence"""
    s = re.sub(r"\s+", " ", re.sub(r"[*_#|]+|\[[^\]]*\]", " ", text)).strip()
    if len(s) <= most: return s, False
    c = max(s.rfind(x, 0, most) for x in (". ", "! ", "? ", ".\" ", "… ", ".” ", ".» ")); return s[:c + 1 if c > 100 else most].strip(), True

UNKNOWN = "I don't know that one yet. "
HELP = "Ask me about your Guardian, your rank, your triumphs, your clan, your career, your vault or your loadouts. About Xûr, the raids and events of the week, or the legend of a weapon. I can also keep time: say, remind me in ten minutes."
# an order to a device in the home, not a Destiny question: hand these to Home Assistant instead of guessing from a keyword
HOME = re.compile(r"\b(turn|switch|power|flip)\b.*\b(on|off)\b|\b(dim|brighten|lock|unlock|reset|restart|reboot|unplug)\b.*\bthe\b|\bset\b.*\bto\b|\b(open|close|shut)\b.*\bthe\b")
LEGEND = re.compile(r"(?i)\b(?:(?P<sure>(?:lore|story|legend|history|tale) (?:of|about|behind))|tell me about|what do you know about) (?P<x>.+)")
OURS = re.compile(r"(?i)^(?:your(?:self| life)?|you|my|me|a|an|this|that|it)\b")
class Destiny:
    def __init__(self, key="", player="", fetch=None, now=lambda: datetime.now(UTC)): self.api, self.now = Bungie(key, player, fetch), now
    def answer(self, question):
        q = " " + re.sub(r"[^a-z0-9' ]+", " ", question.lower().replace("û", "u").replace("’", "'")) + " "
        if HOME.search(q): return T(UNKNOWN) + T(HELP)                 # a home-control command: route it onward to Home Assistant
        has = lambda *w: any(re.search(r"\b" + x + r"\b", q) for x in w); now = self.now()
        try:
            if has("xur", "zur", "exur", "agent of the nine"): return self.xur(now, has("sell\\w*", "sale", "have", "has", "got", "wares", "inventory", "bring", "brought", "what"))
            s = self.legend(question) or self.career(has) or self.world(has)
            if s: return s
            if has("nightfall", "strike"):
                n = self.api.nightfall(); return T("This week's Nightfall is {0}.", n) if n else T("I see no Nightfall this week.")
            if has("daily") and has("reset", "when"): t = daily_reset(now); return T("The daily reset is {0}, {1}.", until(t, now), moment(t, now))
            if has("reset", "weekly"): t = weekly_reset(now); return T("The weekly reset is {0}, {1}.", until(t, now), moment(t, now))
            if has("my power", "power level", "light level", "my guardian", "my character\\w*", "my (titan|hunter|warlock)", "played"):
                g = self.api.guardians()
                if has("hours", "played", "long"): return T("You have spent {0} as a Guardian. I counted every one.", plural(sum(x[2] for x in g), "hour"))
                want = next((x for x in g if has(x[0].lower())), g[0]); return T("Your {0} is at {1} power.", T(want[0]), want[1])
            if has("what time is it", "what's the time", "tell me the time", "what is the time"): return T("It is {0}.", now.astimezone().strftime("%H:%M"))
            if has("who are you", "your name"): return T("I'm your Ghost. The old network went dark, so somebody gave me a new light.")
            if has("hello", "hi", "hey", "good (morning|evening|night)", "are you there") and len(q.split()) < 5: return T(random.choice(["Hello, Guardian.", "I'm here, Guardian.", "Guardian. Good to hear from you."]))
            if has("thanks?", "thank you"): return T(random.choice(["Any time, Guardian.", "That's what I'm here for."]))
            if has("help", "what can (you|i)"): return T(HELP)
        except NoKey: return T("For that I need a Bungie key. You can add one in my settings.")
        except LookupError as e: return T(str(e) if e.args and " " in str(e) else "Bungie's answer made no sense to me.")
        except (OSError, ValueError, TypeError) as e: return T("I can't reach Bungie right now." if not str(e).startswith("Bungie") else str(e) + ".")
        return T(UNKNOWN) + T(HELP)
    def legend(self, question):
        """Reads the legend of a thing aloud, when the question asks for one and the game has one."""
        m = LEGEND.search(question); x = m and m["x"].strip(" ?!.,\"'«»“”")
        if not x or OURS.match(x) or not m["sure"] and re.search(r"(?i)\b(?:x[uû]r|nightfall|reset|raids?|trials|iron banner|clan|season|week)\b", x): return None
        if not self.api.key and not m["sure"]: return None
        found = self.api.legend(x, .78 if m["sure"] else .9)
        if not found: return None
        text, more = shorten(found[1]); return found[0].strip(" .") + ". " + text + (" " + T("There is more to it, for another day.") if more else "")
    def career(self, has):
        """What the player has become over the years."""
        if has("guardian rank", "my rank", "what rank"):
            p = self.api.profile("100").get("profile", {}).get("data") or {}; n, best = p.get("currentGuardianRank"), p.get("lifetimeHighestGuardianRank") or 0
            if not n: raise LookupError("Your Guardians are hidden by your privacy settings on bungie dot net.")
            s = T("You are Guardian Rank {0}, {1}.", n, self.api.title("GuardianRank", n)[1]); return s + " " + T("Your best ever is rank {0}.", best) if best > n else s
        if has("triumphs?( score)?"):
            p = self.api.profile("900").get("profileRecords", {}).get("data") or {}
            if "activeScore" not in p: raise LookupError("Your Guardians are hidden by your privacy settings on bungie dot net.")
            return T("Your triumph score is {0}, and {1} over your whole life.", p["activeScore"], p.get("lifetimeScore", p["activeScore"]))
        if has("clan"):
            c = self.api.clan(); return T("You are not in a clan. Your Ghost counts as one.") if not c else T("Your clan is {0}. {1} of its {2} members are online.", c[0], c[2], c[1]) if c[2] else T("Your clan is {0}. Nobody of its {1} members is online.", c[0], c[1])
        if has("(raids?|dungeons?)") and has("how many", "finished", "completed", "cleared"):
            r, d = self.api.finished(); return T("Raids finished: {0}. Dungeons finished: {1}.", r, d)
        if has("crucible", "pvp") and has("my", "i", "record", "won", "wins?", "matches", "stats"):
            v = self.api.career()["allPvP"]; e, w = int(v.get("activitiesEntered", 0)), int(v.get("activitiesWon", 0))
            return T("In the Crucible you won {0} of {1} matches, with {2} kills for every death.", w, e, number(v.get("killsDeathsRatio", 0))) if e else T("You have not been in the Crucible yet.")
        if has("career", "statistics", "stats", "how many (kills|enemies|deaths|times)", "favou?rite weapon", "best weapon", "kill count"):
            c = self.api.career(); a, b = c["allPvE"], c["allPvP"]; n = lambda k: int(a.get(k, 0) + b.get(k, 0))
            guns = {w: n("weaponKills" + k) for k, w in WEAPONS.items()}; top = max(guns, key=guns.get)
            if not n("kills"): return T("I have nothing to count yet.")
            s = T("You have defeated {0} enemies and died {1} times. I brought you back every time.", n("kills"), n("deaths")); return s + " " + T("You do your best work with the {0}.", T(top)) if guns[top] else s
        return None
    def world(self, has):
        """What goes on in the game this week."""
        for e, words in zip(EVENTS, (("trials", "osiris"), ("iron banner",))):
            if has(*words):
                live = self.api.events().get(e); return T("Yes, {0} is on.", live) if live else T("I don't see {0} this week.", T(e))
        if has("raids?", "dungeons?") and has("week", "weekly", "today", "now", "challenges?", "featured", "which", "what"):
            r = self.api.challenges(); return T("This week there is a challenge in {0}.", spoken_list(r[:5])) if r else T("I see no raid challenge this week.")
        if has("season", "episode", "expansion"):
            h = self.api.ask("/Settings/").get("destiny2CoreSettings", {}).get("currentSeasonHash"); return T("We are in {0}.", self.api.title("Season", h)[1]) if h else T("Bungie's answer made no sense to me.")
        return None
    def arrivals(self):
        """Lines for the events that began since the last look. The first look only remembers."""
        if not self.api.key: return []
        now = self.api.events(); before, self.live = getattr(self, "live", None), set(now)
        return [] if before is None else [T("{0} has begun, Guardian.", now[e]) for e in EVENTS if e in now and e not in before]
    def xur(self, now, wares):
        here, t = xur(now)
        if not here: return T("Xûr is away. He arrives {0}, {1}.", until(t, now), moment(t, now))
        s = T("Xûr is here. He leaves {0}, {1}.", until(t, now), moment(t, now))
        if wares:
            try: w = self.api.xur_sells()
            except NoKey: return s
            if w: s += " " + T("He is selling {0}.", spoken_list(w[:8]))
        return s
    def news(self, before, now):
        """What to say by itself, for everything that happened between two moments."""
        out = []
        for t, line in ((next_time(before, 1), "The weekly reset is here, Guardian. New challenges are waiting."), (next_time(before, 4), "Xûr has arrived, Guardian. He stays until Tuesday."),
                        (next_time(before, 1) - timedelta(hours=1), "One hour until the weekly reset. Finish what you started, Guardian.")):
            if before < t <= now: out.append(T(line))
        return out

if __name__ == "__main__": print(Destiny().answer(" ".join(sys.argv[1:]) or "help"))
