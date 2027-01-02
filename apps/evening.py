"""Sums up an evening of Destiny 2: what was played, what got done, and what comes next."""
import re, urllib.parse
from datetime import timedelta
from companion import PVP, date, spoken_time
from tongue import T, cap, plural
value = lambda g, k: ((g.get("values", {}).get(k) or {}).get("basic") or {}).get("value", 0)
class Evening:
    def __init__(self, companion, guide): self.c, self.guide = companion, guide; self.reset()
    def reset(self): self.playing, self.off, self.left, self.tried, self.told = False, None, None, None, None
    def games(self):
        """The games of the last session, newest first. A break of an hour and a half ends a session."""
        t, i = self.c.me(); c = self.c.last(self.c.profile("200")); out = []
        for g in self.c.api.ask("/Destiny2/%d/Account/%s/Character/%s/Stats/Activities/?count=50&mode=0" % (t, urllib.parse.quote(i), c), fresh=True).get("activities") or []:
            if out and date(out[-1]["period"]) - self.end(g) > timedelta(minutes=90): break
            out.append(g)
        return out
    @staticmethod
    def end(g): return date(g["period"]) + timedelta(seconds=value(g, "activityDurationSeconds"))
    def todo(self, fresh=False):
        s = self.guide.steps(fresh=fresh); return s, {x["id"]: x["name"] for x in s["steps"] if not x["done"]}
    def line(self, games, before=None):
        k, d = (int(sum(value(g, x) for g in games)) for x in ("kills", "deaths")); fights = [g for g in games if PVP in (g.get("activityDetails", {}).get("modes") or [])]; won = sum("standing" in g.get("values", {}) and value(g, "standing") == 0 for g in fights)
        out = [T("Your session lasted {0}.", spoken_time((self.end(games[0]) - date(games[-1]["period"])).total_seconds())), T("Activities: {0}.", len(games)), cap(plural(k, "kill")) + ", " + plural(d, "death") + "."]
        if fights: out.insert(2, T("Crucible matches won: {0} of {1}.", won, len(fights)))
        try:
            s, left = self.todo(True); done = [n for i, n in (before[1] if before else {}).items() if i not in left and before[0] == s["rank"]]
            if before and s["rank"] > before[0]: out.append(T("You reached Guardian Rank {0}.", s["rank"]))
            out += [T("Done: {0}.", x.strip(" .")) for x in done[:3]]
            if left: out.append(T("Next time: {0}.", next(iter(left.values())).strip(" .")))
        except Exception: pass                                      # the games alone are worth telling
        return " ".join(out)
    def tick(self, now):
        """To be called after the companion looked. Speaks once, a few minutes after the game was left."""
        if self.c.where:
            self.playing, self.off = True, None
            if self.left is None and (not self.tried or now - self.tried > timedelta(minutes=5)):
                self.tried = now
                try: s, l = self.todo(); self.left = (s["rank"], l)
                except Exception: pass                              # no ranks to see: the games are still counted
            return []
        if not self.playing: return []
        self.off = self.off or now
        if now - self.off < timedelta(minutes=3) or self.c.owed and now - self.off < timedelta(minutes=9): return []
        if now - self.off > timedelta(minutes=30): self.playing, self.off, self.left, self.tried = False, None, None, None; return []      # too late to be of use
        games = [g for g in self.games() if not self.told or date(g["period"]) > self.told]; before = self.left; self.playing, self.off, self.left, self.tried = False, None, None, None
        if not games or now - self.end(games[0]) > timedelta(minutes=90) or len(games) < 2 and value(games[0], "activityDurationSeconds") < 1200: return []
        self.told = date(games[0]["period"]); return [self.line(games, before)]
    def answer(self, q):
        if not re.search(r"\b(?:how was|sum up|summary of|recap)\b.*\b(?:session|evening|night|day)\b|\b(?:my|our) session\b", q.lower()): return None
        g = self.games(); return self.line(g, self.left) if g else T("I find no game of yours.")
