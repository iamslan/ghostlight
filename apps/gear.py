"""Looks after the player's weapons and armour: finds one by name, brings it, and puts on the strongest.

It only moves and wears things, through Bungie's own service. Nothing is ever taken apart or thrown away.
"""
import difflib, re, time
from companion import LOST_ITEMS, ORBIT, SLOTS, SOCIAL, VAULT
from destiny import CLASSES, bare
from tongue import T, cap, fold, now_in, spoken_list
ARMOR = (3448274439, 3551918588, 14239492, 20886954, 1585787867)   # head, arms, chest, legs, class item
BAG, NOT_MOVABLE, LEVEL = 9, 2, 8                                  # places beside the one in use; Bungie's marks on an item
STRONGEST = re.compile(r"\b(?:equip|wear|put on)\b.*\b(?:strongest|most powerful|highest[- ]power|best)\b|\bmaximi[sz]e my power\b")
WHERE = re.compile(r"\bwhere(?:'s| is| are| did i (?:put|leave)) (?P<my>my )?(?:the )?(?P<x>.+)")
BRING = re.compile(r"\b(?:bring|get|fetch|give|send|hand)(?: me)? my (?P<x>.+)")
TAIL = re.compile(r"(?:[ ,]+(?:please|to me|here|from (?:my|the) vault|s'il (?:te|vous) plait|du coffre|bitte|aus dem tresor|por favor|del deposito))+$")
_yes = r"(?:yes|yeah|yep|sure|ok(?:ay)?|please|do it|bring it|go ahead|oui|ouais|vas[- ]y|d'accord|volontiers|apporte|ja|gerne?|klar|bitte|mach|bring|si|claro|vale|dale|traelo|traela)"
_more = r"(?:%s|it|to|me|here|now|le|la|les|moi|je|veux|bien|merci|thanks?|thank|you|s'il|te|vous|plait|es|ihn|sie|mir|das|danke|por|favor|gracias)" % _yes   # a yes and nothing else: "ok, what is my power" is a new question
YES = re.compile(r"^\W*%s\b(?:\W+%s\b)*\W*$" % (_yes, _more)); NO = re.compile(r"^\W*(?:no|nope|non|nein|nee)\b(?:\W+(?:thanks?|thank|you|merci|danke|gracias|leave|it|laisse|lass|es|dejalo))*\W*$")

def name_in(x): x = x.strip(" ?!.,¿¡«»“”\"'"); return x[:len(TAIL.sub("", fold(x)))].strip(" ?!.,")

class Gear:
    def __init__(self, companion, clock=time.monotonic, pause=.15): self.c, self.api, self.account, self.clock, self.pause = companion, companion.api, companion.account, clock, pause; self.tables, self.offer = {}, None
    def table(self, l=None):
        """{hash: (name, slot, class or 3, is it exotic)} of every weapon and armour in the game"""
        l = l or now_in()
        if l not in self.tables:
            d = self.api.load(self.api.ask("/Destiny2/Manifest/")["jsonWorldComponentContentPaths"][l]["DestinyInventoryItemLiteDefinition"])
            self.tables[l] = {int(h): (x["displayProperties"]["name"], x["inventory"]["bucketTypeHash"], x.get("classType", 3), x["inventory"].get("tierType") == 6) for h, x in d.items()
                              if x.get("itemType") in (2, 3) and (x.get("displayProperties") or {}).get("name") and (x.get("inventory") or {}).get("bucketTypeHash") in SLOTS + ARMOR}
        return self.tables[l]
    def look(self):
        """(the Guardian in play, where that one is, every Guardian's class, every weapon and armour owned)"""
        p = self.c.profile("102,200,201,204,205,300"); chars = (p.get("characters") or {}).get("data") or {}; acts = (p.get("characterActivities") or {}).get("data") or {}
        if not chars: raise LookupError("I can't see your Guardians.")
        if "data" not in (p.get("profileInventory") or {}) or "data" not in (p.get("characterInventories") or {}): raise LookupError("For that I need you to sign in with Bungie, on my page.")   # a pass that Bungie no longer takes: say so, rather than "you don't have it"
        me = max(chars, key=lambda c: (acts.get(c, {}).get("dateActivityStarted", ""), chars[c].get("dateLastPlayed", ""))); stats = ((p.get("itemComponents") or {}).get("instances") or {}).get("data") or {}; t = self.table(); out = []
        def add(items, place, worn):
            for i in items or []:
                k, s = i.get("itemInstanceId"), t.get(i.get("itemHash"))
                if not k or not s or place == "vault" and i.get("bucketHash") != VAULT: continue
                v = stats.get(k) or {}; lost = i.get("bucketHash") == LOST_ITEMS
                out.append({"id": k, "hash": i["itemHash"], "name": s[0], "slot": s[1], "class": s[2], "exotic": s[3], "power": (v.get("primaryStat") or {}).get("value") or 0, "at": "post" if lost else place, "of": place, "worn": worn,
                            "fixed": bool((i.get("transferStatus") or 0) & NOT_MOVABLE), "barred": bool((v.get("cannotEquipReason") or 0) & LEVEL)})
        add(((p.get("profileInventory") or {}).get("data") or {}).get("items"), "vault", False)
        for c in chars:
            add((((p.get("characterInventories") or {}).get("data") or {}).get(c) or {}).get("items"), c, False); add((((p.get("characterEquipment") or {}).get("data") or {}).get(c) or {}).get("items"), c, True)
        return me, acts.get(me) or {}, {c: x.get("classType") for c, x in chars.items()}, out
    # ---- moving and wearing
    def act(self, what, **body):
        time.sleep(self.pause); return self.api.ask("/Destiny2/Actions/Items/%s/" % what, {**body, "membershipType": self.c.me()[0]}, fresh=True)
    def carry(self, x, to_vault, char): self.act("TransferItem", itemReferenceHash=x["hash"], stackSize=1, transferToVault=to_vault, itemId=x["id"], characterId=char); x["at"] = x["of"] = "vault" if to_vault else char
    def bring(self, x, me, have, keep=()):
        """Into the hands of this Guardian. Another Guardian's things go through the vault; a full pocket is relieved of its weakest thing."""
        if x["at"] == me: return
        if x["at"] != "vault": self.carry(x, True, x["at"])
        bag = [i for i in have if i["at"] == me and not i["worn"] and i["slot"] == x["slot"]]
        if len(bag) >= BAG:
            spare = [i for i in bag if not i["fixed"] and i["id"] not in keep]
            if spare: self.carry(min(spare, key=lambda i: (i["exotic"], i["power"])), True, me)
        self.carry(x, False, me)
    @staticmethod
    def choose(have, me, cls, slots, keep=False):
        """The strongest set for these slots, with one exotic at most. What is worn already wins a tie."""
        best, exotic = {}, {}; rank = lambda i: (i["power"], i["worn"], i["at"] == me)
        for i in have:
            if i["slot"] not in slots or i["class"] not in (3, cls) or i["barred"] or i["at"] == "post" or i["worn"] and i["at"] != me or i["fixed"] and i["at"] != me: continue
            d = exotic if i["exotic"] else best
            if i["slot"] not in d or rank(i) > rank(d[i["slot"]]): d[i["slot"]] = i
        now = next((i for i in have if i["worn"] and i["at"] == me and i["exotic"] and i["slot"] in slots), None)
        if keep and now: return list({**best, now["slot"]: now}.values())
        sets = [s for s in [dict(best)] + [{**best, k: x} for k, x in exotic.items()] if len(s) == len({*best, *exotic})]
        if not sets:                                                # two slots hold nothing but exotics: leave the one that is worn
            sets = [{**best, k: x} for k, x in exotic.items()]
        return list(max(sets, key=lambda s: (sum(x["power"] for x in s.values()), sum(x["worn"] for x in s.values()))).values()) if sets else []
    def strongest(self, q):
        if not self.account.signed_in: return T("For that I need you to sign in with Bungie, on my page.")
        me, act, classes, have = self.look(); h = act.get("currentActivityHash") or 0
        if h not in (0, ORBIT) and SOCIAL not in (act.get("currentActivityModeTypes") or self.api.define("Activity", h).get("activityModeTypes") or []): return T("Bungie won't let me do that here. It works in orbit, in the Tower, or before you start the game.")
        guns, armor = re.search(r"\b(?:weapons?|guns?)\b", q), re.search(r"\barmou?r\b", q); keep = bool(re.search(r"\bkeep\b.*\bexotics?\b", q))
        groups = ([SLOTS] if guns or not armor else []) + ([ARMOR] if armor or not guns else []); want = [i for g in groups for i in self.choose(have, me, classes[me], g, keep)]
        old = {i["slot"]: i for i in have if i["worn"] and i["at"] == me}; new = [i for i in want if not i["worn"]]
        if not want: return T("I can't see what you carry.")
        if not new: return T("You already wear the strongest you have.")
        ready, problem = [], None; keep_ids = {i["id"] for i in want}
        for i in new:
            try: self.bring(i, me, have, keep_ids); ready.append(i)
            except OSError as e: problem = e
        on = []
        for part in ([i for i in ready if not i["exotic"]], [i for i in ready if i["exotic"]]):   # the old exotic makes room first
            if not part: continue
            try: r = {str(x.get("itemInstanceId")): x.get("equipStatus") for x in self.act("EquipItems", itemIds=[i["id"] for i in part], characterId=me).get("equipResults") or []}; on += [i for i in part if r.get(str(i["id"])) == 1]
            except OSError as e: problem = e
        if not on: return T("That did not work.") + " " + T((str(problem) if str(problem).startswith("Bungie") else "Bungie did not answer") + ".")
        slots = [s for g in groups for s in g]; mean = lambda d: sum(d[s]["power"] for s in slots if s in d) // max(1, sum(s in d for s in slots)); s = T("You now wear {0}.", spoken_list([i["name"] for i in on]))
        a, b = mean(old), mean({**old, **{i["slot"]: i for i in on}})
        if b > a: s += " " + T("Your average goes from {0} to {1} power.", a, b)
        return s + (" " + T("I could not change the rest.") if len(on) < len(new) else "")
    # ---- finding
    def find(self, name):
        """(how the thing is called, the ones that are owned), or None when the game has no such thing"""
        k = bare(name)
        if len(k) < 3: return None
        words = {}
        for l in dict.fromkeys((now_in(), "en")):                   # many say the English name in every language
            for h, x in self.table(l).items(): words.setdefault(bare(x[0]), set()).add(h)
        near = [k] if k in words else difflib.get_close_matches(k, words, 6, .8 if len(k) > 7 else .87)
        if not near: return None
        me, _, classes, have = self.look()
        for n in near:
            mine = [i for i in have if i["hash"] in words[n]]
            if mine: return mine[0]["name"], mine, me, classes
        if near[0] != k and difflib.SequenceMatcher(None, near[0], k).ratio() < .88: return None
        return next(self.table()[h][0] for h in words[near[0]] if h in self.table()), [], me, classes
    def where(self, name, fetch):
        if not self.account.signed_in: return T("For that I need you to sign in with Bungie, on my page.") if any(bare(name) == bare(x[0]) for x in self.table().values()) else None
        f = self.find(name)
        if not f: return None
        name, mine, me, classes = f
        if not mine: return T("You don't have {0}.", name)
        hers = lambda i: T(CLASSES.get(classes.get(i["of"]), "Guardian")); movable = [i for i in mine if i["at"] not in (me, "post") and not i["worn"] and not i["fixed"]]
        best = max(mine, key=lambda i: (i["at"] == me, i in movable, i["power"])); more = " " + T("You have {0} of them.", len(mine)) if len(mine) > 1 else ""
        if best["at"] == me: return (T("You are wearing {0} right now.", name) if best["worn"] else T("You have {0} with you.", name)) + more
        if best not in movable: return (T("{0} is at the postmaster of your {1}.", name, hers(best)) if best["at"] == "post" else T("Your {1} is wearing {0}. I can't take it from there.", name, hers(best)) if best["worn"] else T("{0} cannot be moved.", name)) + more
        if fetch: return self.fetch(best["id"])
        self.offer = (self.clock() + 120, best["id"])
        return (T("{0} is in your vault, at {1} power.", name, best["power"]) if best["at"] == "vault" else T("Your {1} has {0}, at {2} power.", name, hers(best), best["power"])) + more + " " + T("Shall I bring it?")
    def fetch(self, k):
        me, _, _, have = self.look(); x = next((i for i in have if i["id"] == k), None)
        if not x: return T("I can't find it any more.")
        try: self.bring(x, me, have, {k})
        except OSError as e: return T("That did not work.") + " " + T((str(e) if str(e).startswith("Bungie") else "Bungie did not answer") + ".")
        return T("{0} is with you now.", x["name"])
    def answer(self, q, asked=None):
        """q is the question in English, asked is what was really said"""
        said = fold(asked or q); offer, self.offer = self.offer, None
        if offer and offer[0] > self.clock():
            if YES.match(said): return self.fetch(offer[1])
            if NO.match(said): return T("Then it stays where it is.")
        low = fold(q)
        if STRONGEST.search(low) and "loadout" not in low: return self.strongest(low)
        b = BRING.search(low); m = b or WHERE.search(low)
        if not m: return None
        x = name_in(q[m.start("x"):])
        return None if not x or re.match(r"(?i)(?:i|you|we|it|he|x[uû]r)\b", x) else self.where(x, bool(b))
