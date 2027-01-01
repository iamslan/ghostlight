"""The Ghost follows your Destiny 2 game, on any console or PC, through Bungie's public service.

It says where you arrive, tells you how it went, warns you between activities and puts on a loadout when asked. It also knows
what you carry, what waits at the postmaster and the Tower, how full the vault is and who is in your fireteam.
It knows only what bungie.net knows, and as late as bungie.net knows it. It never touches the game.
"""
import base64, json, random, re, secrets, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from destiny import API, CLASSES, NoKey, until, weekly_reset, xur
from tongue import T, cap, plural, spoken_list
ORBIT, LOST_ITEMS, VAULT, GLIMMER, DUST = 82913930, 215593132, 138197802, 3159615086, 2817410917
SLOTS = (1498876634, 2465295065, 953998645)                        # kinetic, energy, power
RAID, PVP, PATROL, STRIKE, NIGHTFALL, SOCIAL, GAMBIT, DUNGEON, TRIALS = 4, 5, 6, 18, 46, 40, 63, 82, 84
# the outer, inner and red light for a kind of activity: (brightness, effect)
SCENES = {"raid": ((.9, "Pulse"), (1, "None"), (.6, "Pulse")), "fight": ((.5, "None"), (1, "None"), (.8, "None")), "mission": ((.8, "None"), (1, "None"), (0, "None")),
          "calm": ((.25, "Pulse"), (.6, "Pulse"), (0, "None")), "orbit": ((0, "None"), (.5, "Pulse"), (0, "None"))}
ARRIVE = {"raid": ["{name}. Six Guardians, one Ghost. Good luck.", "{name}. Whatever is in there, it doesn't know you're coming."],
          "dungeon": ["{name}. Watch each other's backs.", "{name}. I'll light the way. You handle the rest."],
          "fight": ["{name}. Show them what a Guardian can do.", "{name}. Eyes open. They have Ghosts too."],
          "mission": ["{name}. I'm with you, Guardian.", "{name}. Let's get to work."], "calm": ["{name}. A quiet moment. Enjoy it."]}

def kind(modes):
    m = set(modes)
    return ("raid" if RAID in m else "dungeon" if DUNGEON in m else "fight" if m & {PVP, GAMBIT, TRIALS} else "calm" if m & {SOCIAL, PATROL} else "mission")
def scene(k): return SCENES["raid" if k == "dungeon" else k]
def spoken_time(s): m, s = divmod(int(s), 60); h, m = divmod(m, 60); return spoken_list([plural(n, w) for n, w in ((h, "hour"), (m, "minute"), (s if not h and m < 5 else 0, "second")) if n] or [T("no time at all")])
def date(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

class Account:
    """Signing in to bungie.net. The password stays on bungie.net; we keep only the pass it gives back."""
    def __init__(self, config, save=lambda: None, post=None): self.c, self.save, self.post, self.lock, self.state = config, save, post or self._post, threading.Lock(), None
    def _post(self, form):
        r = urllib.request.Request(API + "/app/oauth/token/", urllib.parse.urlencode(form).encode(), {"X-API-Key": self.c["bungie_key"], "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Ghostlight",
            "Authorization": "Basic " + base64.b64encode(("%s:%s" % (self.c["bungie_client"], self.c["bungie_secret"])).encode()).decode()})
        try: return json.loads(urllib.request.urlopen(r, timeout=10).read(100_000))
        except urllib.error.HTTPError as e:
            if e.code in (400, 401): return {}
            raise
    @property
    def signed_in(self): return bool(self.c["bungie_pass"])
    def link(self):
        if not (self.c["bungie_client"] and self.c["bungie_secret"]): raise ValueError("Signing in needs bungie_client and bungie_secret in the settings file.")
        self.state = secrets.token_urlsafe(16); return "https://www.bungie.net/en/oauth/authorize?" + urllib.parse.urlencode({"client_id": self.c["bungie_client"], "response_type": "code", "state": self.state})
    def finish(self, address):
        """Takes the address of the page bungie.net sent the browser to."""
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(address.strip()).query)
        if not self.state or q.get("state") != [self.state] or not q.get("code"): raise ValueError("That address is not the one bungie.net sent you to. Start again with Sign in.")
        self.state = None
        if not self._keep(self.post({"grant_type": "authorization_code", "code": q["code"][0]})): raise ValueError("Bungie refused the sign-in. Start again.")
    def _keep(self, d):
        if "access_token" not in d: return False
        self.c["bungie_pass"] = {"access": d["access_token"], "until": time.time() + d.get("expires_in", 3600) - 60, "refresh": d.get("refresh_token", ""), "member": d.get("membership_id", "")}; self.save(); return True
    def forget(self): self.c["bungie_pass"] = {}; self.save()
    def token(self):
        with self.lock:
            p = self.c["bungie_pass"]
            if not p: return None
            if p["until"] < time.time() and not (p["refresh"] and self._keep(self.post({"grant_type": "refresh_token", "refresh_token": p["refresh"]}))): self.forget(); return None
            return self.c["bungie_pass"]["access"]

class Companion:
    """`look(now)` asks Bungie once and returns what to say. `show` is the kind of lights that fit, or None."""
    def __init__(self, api, account): self.api, self.account = api, account; self.member = None; self.reset()
    def reset(self): self.where = self.show = self.name = self.since = None; self.lag = None; self.owed = None; self.warned = {}; self.first = True
    def me(self):
        if self.member and self.member[2] == self.api.player: return self.member[:2]
        self.member = self.api.member() + (self.api.player,); return self.member[:2]
    def profile(self, parts, fresh=True): t, i = self.me(); return self.api.ask("/Destiny2/%d/Profile/%s/?components=%s" % (t, urllib.parse.quote(i), parts), fresh=fresh)
    def look(self, now):
        p = self.profile("200,201,202,204" if self.account.signed_in else "200,204"); data = p.get("characterActivities", {}).get("data") or {}
        try: self.lag = max(0, (now - date(p["responseMintedTimestamp"])).total_seconds())
        except (KeyError, ValueError): self.lag = None
        if not data: raise LookupError("Your game is hidden by your privacy settings on bungie dot net. Signing in also solves that.")
        char, a = max(data.items(), key=lambda x: x[1].get("dateActivityStarted", "")); h = a.get("currentActivityHash") or 0
        out = []; began = a.get("dateActivityStarted", ""); here = (char, h, began) if h else None
        self.since = (self.since or now) if h else None
        if here != self.where:
            d = self.api.define("Activity", h) if h and h != ORBIT else None   # fetch the name before we change any state, so a failure here leaves the arrival to be caught next time
            if self.where and self.where[1] != ORBIT and self.fought: self.owed = {"char": self.where[0], "began": self.where[2], "until": now + timedelta(minutes=8)}
            self.where, self.fought, self.name = here, False, None
            if not h: self.show = None
            elif h == ORBIT: self.show, self.name = "orbit", "Orbit"; out += self.warnings(p, char, now)
            else:
                modes = a.get("currentActivityModeTypes") or d.get("activityModeTypes") or []; self.show = kind(modes); self.fought = self.show != "calm"
                n = d.get("displayProperties", {}).get("name") or ""; self.name = n or "Somewhere unknown"
                if n and not self.first and self.show != "calm": out.append(T(random.choice(ARRIVE[self.show]), name=n.split(":")[0].strip()))
        self.first = False
        if self.owed:
            try: out += self.debrief(now)
            except Exception:                                                  # a report that won't load must not drop the rest, nor keep us owing a debrief for ever
                if self.owed and now > self.owed["until"]: self.owed = None
        return out
    def debrief(self, now):
        o = self.owed; got = self.games(o["char"])
        # Bungie files the report a little later; an older one is not the one we want
        if not got or date(got[0]["period"]) < date(o["began"]) - timedelta(minutes=3):
            if now > o["until"]: self.owed = None
            return []
        self.owed = None; return self.report(got[0])
    def games(self, char): t, i = self.me(); return self.api.ask("/Destiny2/%d/Account/%s/Character/%s/Stats/Activities/?count=1&mode=0" % (t, urllib.parse.quote(i), char), fresh=True).get("activities") or []
    def report(self, game):
        v = game.get("values", {}); n = lambda k: (v.get(k, {}).get("basic") or {}).get("value", 0)
        m = game.get("activityDetails", {}); fight = PVP in (m.get("modes") or []); k, d = int(n("kills")), int(n("deaths"))
        if not fight and not n("completed"): return [T("We left before the end. It will still be there tomorrow. {0}.", cap(plural(k, "kill")))] if k else []
        s = T(("Victory!" if n("standing") == 0 else "We'll get them next time.") if fight else "Done."), cap(spoken_time(n("activityDurationSeconds"))), plural(k, "kill")
        if not d: return [T("{0} {1}, {2}, and not a single death. Impressive.", *s)]
        return [T("{0} {1}, {2}, {3}. " + ("You can't blame me for that one." if d == 1 else "We don't talk about the last one." if d < 8 else "My arms are tired, and I don't have arms."), *s, plural(d, "death"))]
    def warnings(self, p, char, now):
        out = []; items = ((p.get("characterInventories", {}).get("data") or {}).get(char) or {}).get("items") or []; lost = sum(i.get("bucketHash") == LOST_ITEMS for i in items)
        if lost >= 18 and self.fresh("post", now, 60): out.append(T("Your postmaster holds {0}. At twenty-one it starts throwing things away.", plural(lost, "item")))
        n = self.rewards(p, char)
        if n and self.fresh("rewards", now, 240): out.append(T("You have {0} waiting at the Tower.", plural(n, "weekly reward")))
        return out
    def rewards(self, p, char):
        ms = ((p.get("characterProgressions", {}).get("data") or {}).get(char) or {}).get("milestones") or {}
        return sum(bool(e.get("earned") and not e.get("redeemed")) for m in ms.values() for c in m.get("rewards") or [] for e in c.get("entries") or [])
    def notes(self, now):
        """{what: a sentence} for what is worth a word now. Only facts; what Bungie does not tell is left out."""
        out = {}; here, t = xur(now); reset = weekly_reset(now)
        if here and t - now < timedelta(hours=24): out["xur"] = T("Xûr leaves {0}.", until(t, now))
        elif reset - now < timedelta(hours=24): out["reset"] = T("The weekly reset is {0}.", until(reset, now))
        if self.since and now - self.since >= timedelta(hours=3): out["pause"] = T("You've been playing for more than {0}, Guardian. Take a break.", plural(int((now - self.since).total_seconds() // 3600), "hour"))
        if not self.api.key or not self.api.player: return out
        try:
            p = self.profile("200,201,202" if self.account.signed_in else "200", fresh=False); c = self.last(p); chars = p["characters"]["data"]
            idle = {k: (now - date(x["dateLastPlayed"])).days for k, x in chars.items()}
            if idle[c] < 7:                                                    # somebody who still plays
                for k, d in idle.items():
                    if 30 <= d < 365 and chars[k].get("classType") in CLASSES: n = CLASSES[chars[k]["classType"]]; out["idle " + n] = T("You haven't played your %s in {0}." % n, plural(d, "day"))
            if self.account.signed_in:
                n = self.rewards(p, c); left = 21 - sum(i.get("bucketHash") == LOST_ITEMS for i in ((p.get("characterInventories", {}).get("data") or {}).get(c) or {}).get("items") or [])
                if n: out["rewards"] = T("You have {0} waiting at the Tower.", plural(n, "weekly reward"))
                if left <= 5: out["post"] = T("Your postmaster only has room for {0}.", plural(left, "item")) if left > 0 else T("Your postmaster is full.")
            t, i = self.me(); g = self.api.ask("/Destiny2/%d/Account/%s/Character/%s/Stats/Activities/?count=2&mode=5" % (t, urllib.parse.quote(i), c)).get("activities") or []
            if g and now - date(g[0]["period"]) < timedelta(hours=24):
                k = [int(x["values"]["kills"]["basic"]["value"]) for x in g]; s = T("{0} in your last Crucible match.", cap(plural(k[0], "kill")))
                out["match " + g[0]["period"]] = s + " " + T("Better than the one before.") if len(k) > 1 and k[0] > k[1] else s
        except Exception: pass                                                 # no news is no reason to stay silent
        return out
    def last(self, p):
        """The Guardian who was played last"""
        c = p.get("characters", {}).get("data") or {}
        if not c: raise LookupError("I can't see your Guardians.")
        return max(c, key=lambda x: c[x].get("dateLastPlayed", ""))
    def belongings(self, q):
        """What the signed-in player has, or None when that is not the question."""
        has = lambda w: re.search(r"\b(?:" + w + r")\b", q)
        what = "post" if has("postmaster|lost items") else "rewards" if has("(?:weekly )?rewards?") and has("waiting|weekly|any|my|collect") else "vault" if has("vault") and has("full|space|room|many|my") and not has("glass") else "money" if has("glimmer|bright dust") else "team" if has("fireteam") else None
        if not what: return None
        if not self.account.signed_in: return T("For that I need you to sign in with Bungie, on my page.")
        if what == "money":
            have = {x.get("itemHash"): x.get("quantity", 0) for x in (self.profile("103").get("profileCurrencies", {}).get("data") or {}).get("items") or []}; return T("You have {0} glimmer and {1} bright dust.", have.get(GLIMMER, 0), have.get(DUST, 0))
        if what == "vault":
            n = sum(x.get("bucketHash") == VAULT for x in (self.profile("102").get("profileInventory", {}).get("data") or {}).get("items") or []); return T("Your vault holds {0} of {1} items.", n, self.api.define("InventoryBucket", VAULT).get("itemCount") or "?")
        if what == "team":
            l = [x.get("displayName") or T("a friend") for x in (self.profile("1000").get("profileTransitoryData", {}).get("data") or {}).get("partyMembers") or []]
            return T("In your fireteam: {0}.", spoken_list(l[:6])) if len(l) > 1 else T("It's just you and me, Guardian.")
        p = self.profile("200,201,202"); c = self.last(p)
        if what == "rewards": n = self.rewards(p, c); return T("You have {0} waiting at the Tower.", plural(n, "weekly reward")) if n else T("No weekly reward is waiting for you.")
        n = sum(i.get("bucketHash") == LOST_ITEMS for i in ((p.get("characterInventories", {}).get("data") or {}).get(c) or {}).get("items") or []); return T("Your postmaster holds {0}. There is room for twenty-one.", plural(n, "item")) if n else T("Your postmaster has nothing for you.")
    def weapons(self):
        p = self.profile("200,205"); c = self.last(p); items = {x.get("bucketHash"): x["itemHash"] for x in ((p.get("characterEquipment", {}).get("data") or {}).get(c) or {}).get("items") or []}
        l = [self.api.title("InventoryItem", items[s])[1] for s in SLOTS if s in items]; return T("You carry {0}.", spoken_list(l)) if l else T("I can't see what you carry.")
    def fresh(self, what, now, minutes):
        if what in self.warned and now - self.warned[what] < timedelta(minutes=minutes): return False
        self.warned[what] = now; return True
    def friends(self):
        """Names of the friends who are playing, or None when we are not signed in."""
        if not self.account.signed_in: return None
        return [re.sub(r"#\d+$", "", f.get("bungieGlobalDisplayName") or T("a friend")) for f in self.api.ask("/Social/Friends/", fresh=True).get("friends") or [] if f.get("onlineStatus") == 1]
    def loadout(self, text):
        """Puts on a loadout by its number or name."""
        if not self.account.signed_in: return T("To change your loadout I need you to sign in with Bungie, on my page.")
        p = self.profile("200,204,206"); acts = p.get("characterActivities", {}).get("data") or {}; chars = p.get("characters", {}).get("data") or {}
        if not chars: raise LookupError("I can't see your Guardians.")
        char = max(chars, key=lambda c: (acts.get(c, {}).get("dateActivityStarted", ""), chars[c].get("dateLastPlayed", "")))
        have = [(i, l) for i, l in enumerate((p.get("characterLoadouts", {}).get("data") or {}).get(char, {}).get("loadouts") or []) if l.get("nameHash") not in (None, 0, 0xFFFFFFFF)]
        named = [(i, (self.api.define("LoadoutName", l["nameHash"]).get("name") or "").strip()) for i, l in have]
        words = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}; m = re.search(r"\b(\d{1,2}|" + "|".join(words) + r")\b", text.lower())
        want = next((x for x in named if x[1] and re.search(r"\b" + re.escape(x[1].lower()) + r"\b", text.lower())), None)
        if want is None and m: n = int(m[1]) if m[1].isdigit() else words[m[1]]; want = next((x for x in named if x[0] == n - 1), None)
        if want is None: return T("I know these loadouts: {0}.", spoken_list([T("number {0}, {1}", i + 1, n) if n else T("number {0}", i + 1) for i, n in named])) if named else T("You have no saved loadouts on this Guardian.")
        try: self.api.ask("/Destiny2/Actions/Loadouts/EquipLoadout/", {"loadoutIndex": want[0], "characterId": char, "membershipType": self.me()[0]}, fresh=True)
        except OSError as e:
            return T("Bungie won't let me do that here. It works in orbit, in the Tower, or before you start the game.") if acts.get(char, {}).get("currentActivityHash") not in (None, 0, ORBIT) else T("That did not work.") + " " + T((str(e) if str(e).startswith("Bungie") else "Bungie did not answer") + ".")
        return T("Loadout {0}, {1}, is on. Looking sharp.", want[0] + 1, want[1]) if want[1] else T("Loadout {0} is on. Looking sharp.", want[0] + 1)
    def answer(self, q):
        """The answer, or None when the question is not about the running game."""
        q = q.lower()
        if re.search(r"\bloadouts?\b", q): return self.loadout(q)
        if re.search(r"\b(who|friends?|anyone|anybody)\b.*\b(online|playing|around|friends)\b", q):
            f = self.friends()
            return T("To see your friends I need you to sign in with Bungie, on my page.") if f is None else T("Nobody is online. Just you and me, Guardian.") if not f else T("1 friend is online: {0}." if len(f) == 1 else "{1} friends are online: {0}.", spoken_list(f[:6]), len(f))
        if re.search(r"\b(where am i|what am i (doing|playing))\b", q): return T("We're in orbit.") if self.name == "Orbit" else T("We're in {0}.", self.name) if self.name else T("I don't see you in the game right now.")
        if re.search(r"\b(last|latest|previous) (game|match|activity|mission|raid|strike|run)\b|\bhow did (it|we|i) (go|do)\b", q):
            g = self.games(self.last(self.profile("200")))
            if not g: return T("I find no game of yours.")
            h = g[0].get("activityDetails", {}).get("directorActivityHash") or g[0].get("activityDetails", {}).get("referenceId"); return self.api.title("Activity", h)[1].split(":")[0].strip(" .") + ". " + " ".join(self.report(g[0]) or [T("We left early that time.")])
        if re.search(r"\b(what|which)\b.*\b(weapons?|guns?)\b.*\b(carry\w*|using|have|wear\w*|equipped|holding)\b|\bmy (weapons|guns)\b", q): return self.weapons()
        return self.belongings(q)
