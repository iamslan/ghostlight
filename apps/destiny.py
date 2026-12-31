"""What the Ghost knows about Destiny 2.

The weekly and daily resets and Xûr's visits follow a fixed clock, so they need no account and no network.
With a Bungie API key (free, from bungie.net/en/Application) it also answers about Xûr's wares, this week's
Nightfall and your own Guardian.  python destiny.py "when is the reset?"
"""
import http.client, json, random, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from tongue import T, now_in, plural, spoken_list
UTC = timezone.utc
API = "https://www.bungie.net/Platform"
XUR, NIGHTFALL = 2190858386, 1942283261
CLASSES = {0: "Titan", 1: "Hunter", 2: "Warlock"}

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
    def __init__(self, key="", player="", fetch=None): self.token = lambda: None; self.key, self.player, self.kept, self.names, self.fetch, self.lock = key, player, {}, {}, fetch or self._fetch, threading.Lock()
    def _fetch(self, path, body):
        r = urllib.request.Request(API + path, None if body is None else json.dumps(body).encode(), {"X-API-Key": self.key, "Content-Type": "application/json", "User-Agent": "Ghostlight"}); t = self.token()
        if t: r.add_header("Authorization", "Bearer " + t)
        try:
            try: raw = urllib.request.urlopen(r, timeout=8).read(4_000_000)
            except urllib.error.HTTPError as e: raw = e.read(100_000)
        except http.client.HTTPException as e: raise OSError("Bungie's answer was cut off") from e   # a dropped body is a network problem, not a crash
        return json.loads(raw)
    def ask(self, path, body=None, fresh=False):
        if not self.key: raise NoKey()
        k = path + json.dumps(body)
        with self.lock:
            if not fresh and k in self.kept and self.kept[k][0] > time.monotonic(): return self.kept[k][1]
        d = self.fetch(path, body)
        if d.get("ErrorCode") != 1: raise OSError({5: "Bungie is doing maintenance", 2101: "Bungie does not accept the key", 2102: "Bungie does not accept the key"}.get(d.get("ErrorCode"), "Bungie said: %s" % d.get("Message", "nothing useful")))
        if not fresh:
            with self.lock: self.kept[k] = (time.monotonic() + 600, d["Response"])
        return d["Response"]
    def define(self, kind, h):
        l = now_in(); k = (kind, h, l)                               # the names of the game in the language of the answer
        if k not in self.names: self.names[k] = self.ask("/Destiny2/Manifest/Destiny%sDefinition/%d/%s" % (kind, int(h), "" if l == "en" else "?lc=" + l))
        return self.names[k]
    def xur_sells(self):
        sales = self.ask("/Destiny2/Vendors/?components=402")["sales"]["data"].get(str(XUR), {}).get("saleItems", {})
        out = []
        for i in list(sales.values())[:40]:
            d = self.define("InventoryItem", i["itemHash"])
            if d.get("inventory", {}).get("tierType") == 6 and d.get("itemType") in (2, 3) and d["displayProperties"]["name"] not in out: out.append(d["displayProperties"]["name"])
        return out
    def nightfall(self):
        for a in self.ask("/Destiny2/Milestones/").get(str(NIGHTFALL), {}).get("activities", []):
            d = self.define("Activity", a["activityHash"]); name = d["displayProperties"].get("description") or d["displayProperties"]["name"]
            if name: return name.split("\n")[0]
        return None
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

UNKNOWN = "I don't know that one yet. "
HELP = "You can ask me about the weekly reset, Xûr, the Nightfall, your Guardian, your loadouts or your friends. I can also keep time: say, focus for twenty-five minutes, or remind me in ten minutes."
# an order to a device in the home, not a Destiny question: hand these to Home Assistant instead of guessing from a keyword
HOME = re.compile(r"\b(turn|switch|power|flip)\b.*\b(on|off)\b|\b(dim|brighten|lock|unlock|reset|restart|reboot|unplug)\b.*\bthe\b|\bset\b.*\bto\b|\b(open|close|shut)\b.*\bthe\b")
class Destiny:
    def __init__(self, key="", player="", fetch=None, now=lambda: datetime.now(UTC)): self.api, self.now = Bungie(key, player, fetch), now
    def answer(self, question):
        q = " " + re.sub(r"[^a-z0-9' ]+", " ", question.lower().replace("û", "u").replace("’", "'")) + " "
        if HOME.search(q): return T(UNKNOWN) + T(HELP)                 # a home-control command: route it onward to Home Assistant
        has = lambda *w: any(re.search(r"\b" + x + r"\b", q) for x in w); now = self.now()
        try:
            if has("xur", "zur", "exur", "agent of the nine"): return self.xur(now, has("sell\\w*", "sale", "have", "has", "got", "wares", "inventory", "bring", "brought", "what"))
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
