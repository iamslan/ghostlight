"""Shows a returning player the way, step by step.

The steps are the game's own: the Guardian Ranks, as bungie.net counts them for this player, in the player's language.
"""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from tongue import T, now_in, use
# what a player who was away for years needs to know; checked in January 2027, after the game's last big update
CHANGED = ("Your power starts at 10 again. That is normal: new gear drops at 300 or more, and the highest power is 550.",
           "In the Tower, the Monument of Triumph in the middle starts a quest that shows you around.",
           "To find other players, use the Fireteam Finder on the roster screen.",
           "Your old weapons and armor still work. New ones are stronger.")
ASKS = re.compile(r"\bwhat (?:should|do|shall) (?:i|we) (?:do|play)\b|\bwhere (?:do|should) i (?:start|begin)\b|\bguide me\b|\bi(?: a|')?m (?:totally |completely )?lost\b|\bwhat(?:'s| is)? (?:next|now)\b|\bnext step\b")
NEWS = re.compile(r"\bwhat (?:has )?changed\b|\bwhat(?:'s| is) (?:new|different)\b|\bhow does the game work now\b")

def together(f, items):
    """f of every item, several at a time, in the language of the question"""
    l = now_in()
    def one(x):
        with use(l): return f(x)
    with ThreadPoolExecutor(8) as p: return list(p.map(one, items))

class Guide:
    def __init__(self, companion): self.c, self.api, self.left, self.looked, self.told = companion, companion.api, None, None, None
    def reset(self): self.left = self.looked = self.told = None
    def _records(self, node):
        n = self.api.define("PresentationNode", node); c = n.get("children") or {}; name = (n.get("displayProperties") or {}).get("name", "")
        below = together(self._records, [x["presentationNodeHash"] for x in c.get("presentationNodes") or []])
        return [(name, x["recordHash"]) for x in c.get("records") or []] + [r for l in below for r in l]
    def steps(self, fresh=False):
        """{"rank", "name", "next", "next_name", "steps": [{"id", "group", "name", "text", "done", "count"}]}; no steps at the highest rank"""
        p = self.c.profile("100,200,900", fresh=fresh); rank = ((p.get("profile") or {}).get("data") or {}).get("currentGuardianRank"); mine = ((p.get("profileRecords") or {}).get("data") or {}).get("records")
        if not rank or mine is None: raise LookupError("Your Guardians are hidden by your privacy settings on bungie dot net.")
        char = (((p.get("characterRecords") or {}).get("data") or {}).get(self.c.last(p)) or {}).get("records") or {}
        name = lambda n: (self.api.define("GuardianRank", n).get("displayProperties") or {}).get("name", "")
        out = {"rank": rank, "name": name(rank), "next": None, "next_name": "", "steps": []}
        if rank >= 11: return out
        found = self._records(self.api.define("GuardianRank", rank + 1)["presentationNodeHash"])
        for (group, h), d in zip(found, together(lambda r: self.api.define("Record", r[1]), found)):
            r = mine.get(str(h)) or char.get(str(h)); t = d.get("displayProperties") or {}
            if not r or not t.get("name"): continue
            o = [x for x in r.get("objectives") or [] if x.get("completionValue", 0) > 1]
            out["steps"].append({"id": h, "group": group, "name": t["name"], "text": re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", t.get("description", ""))).strip(), "done": not r.get("state", 4) & 4,
                                 "count": "%d/%d" % (min(o[0].get("progress", 0), o[0]["completionValue"]), o[0]["completionValue"]) if len(o) == 1 else ""})
        out["next"], out["next_name"] = rank + 1, name(rank + 1); return out
    def line(self, s):
        """The one thing to do now"""
        if not s["next"]: return T("You have the highest Guardian Rank. The raids and dungeons are open to you.")
        todo = [x for x in s["steps"] if not x["done"]]
        if not todo: return T("Every step to Guardian Rank {0} is done. Look at your Guardian Ranks in the game to claim it.", s["next"])
        x = todo[0]; text = x["name"].strip(" .") + ". " + x["text"]; more = len(todo) - 1
        return T("Your next step is {0}", text) + (" " + T("You are at {0} of {1}.", *x["count"].split("/")) if x["count"] and not x["count"].startswith("0/") else "") + (" " + T("After that, {0} more to Guardian Rank {1}.", more, s["next"]) if more else " " + T("It is the last one to Guardian Rank {0}.", s["next"]))
    def answer(self, q):
        q = q.lower()
        if NEWS.search(q): return " ".join(T(x) for x in CHANGED)
        return self.line(self.steps()) if ASKS.search(q) else None
    def watch(self, now):
        """In orbit: the next step, once per session, and a word when one is done. Bungie is asked every three minutes at most."""
        if self.c.show not in ("orbit", "calm") or self.looked and now - self.looked < timedelta(minutes=3): return []
        self.looked = now; s = self.steps(fresh=True); left = {x["id"]: x["name"] for x in s["steps"] if not x["done"]}; before = self.left; self.left = left
        done = [x["name"] for x in s["steps"] if x["done"] and before and x["id"] in before]
        if before is not None and not done and self.told == s["rank"]: return []
        new = before is not None and self.told not in (None, s["rank"]); self.told = s["rank"]
        return [" ".join(([T("You reached Guardian Rank {0}.", s["rank"])] if new else []) + [T("Done: {0}.", x.strip(" .")) for x in done[:2]] + [self.line(s)])]
