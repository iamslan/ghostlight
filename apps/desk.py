"""Focus timer, reminders and raid nights: everything that happens at a set time.

  "focus for 25 minutes", "stop focusing", "remind me in 10 minutes to check the oven",
  "remind me at 18:30 to call Ana", "what are my reminders", "forget my reminders"
"""
import re, threading
from datetime import datetime, timedelta
from tongue import T, cap, every, plural

WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "twenty five": 25, "thirty": 30, "forty five": 45, "fifty": 50}
NUMBER = r"(\d{1,4}(?:\.\d+)?|" + "|".join(sorted((w.replace(" ", "[ -]") for w in WORDS), key=len, reverse=True)) + r")"
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
def number(s): return float(s) if s.replace(".", "", 1).isdigit() else WORDS[s.replace("-", " ")]
def length(q):
    """'an hour', '25 minutes', '1 hour and 30 minutes' as minutes, or None"""
    if re.search(r"\bhalf an hour\b", q): return 30
    m = 0
    for n, u in re.findall(r"\b" + NUMBER + r"[ -]*(hours?|h|minutes?|mins?|m)\b", q): m += number(n) * (60 if u[0] == "h" else 1)
    return round(m) or None
def minutes(n): return plural(n, "minute")

class Desk:
    """`tick(now)` returns the lines to say. Reminders live in the settings, so they survive a restart."""
    def __init__(self, config, save=lambda: None): self.c, self.save, self.focus, self.lock = config, save, None, threading.RLock()
    def start_focus(self, now, length=25):
        length = max(1, min(240, int(length)))
        with self.lock: self.focus = {"start": now, "end": now + timedelta(minutes=length), "minutes": length, "rest": False}
        return T("{0} of focus. I'll keep watch, Guardian.", minutes(length))
    def stop_focus(self):
        with self.lock: was, self.focus = self.focus, None
        return T("Focus stopped." if was else "You were not focusing. I wasn't going to say anything.")
    def left(self, now):
        """How much of the focus time is left, 1 down to 0, or None without one."""
        with self.lock: f = self.focus
        return None if not f or f["rest"] else max(0.0, min(1.0, (f["end"] - now) / (f["end"] - f["start"])))
    def remind(self, now, when, what):
        what = re.sub(r"\s+", " ", what).strip(" .!?")[:200] or T("something, but you didn't say what")
        with self.lock:
            if len(self.c["reminders"]) >= 50: return T("That's fifty reminders. Finish one first.")
            self.c["reminders"].append({"at": when.isoformat(), "what": what}); self.save()
        return T("I'll remind you tomorrow at {0}." if when.date() > now.date() else "I'll remind you at {0}.", when.strftime("%H:%M"))
    def answer(self, text, now):
        """The answer, or None when the question is not about time keeping."""
        t = text.strip(); q = re.sub(r"[?!.,]+(\s|$)", " ", t.lower()).strip()
        m = re.match(r"(?i)\s*(?:please\s+)?(?:remind me|set a timer)\b(.*)$", t, re.S)   # the words after this are the reminder itself, so they are read before any command
        if not m:
            if re.search(r"\b(stop|end|cancel)\b.*\b(focus\w*|timer)\b", q): return self.stop_focus()
            if re.search(r"\b(focus|pomodoro)\b", q): return self.start_focus(now, length(q) or 25)
            if re.search(r"\b(forget|clear|cancel|delete)\b.*\breminders?\b", q):
                with self.lock: self.c["reminders"].clear(); self.save()
                return T("All reminders forgotten.")
            if re.search(r"\b(what|which|list|my)\b.*\breminders\b", q):
                with self.lock: r = sorted(self.c["reminders"], key=lambda x: x["at"])
                return T("You have no reminders.") if not r else T("You have {0}: {1}.", len(r), "; ".join(T("{0} at {1}", x["what"], datetime.fromisoformat(x["at"]).strftime("%H:%M")) for x in r[:5]))
            return None
        rest = m[1]; when = None
        a = re.search(r"(?i)\bat (\d{1,2})(?:[:h.](\d{2}))?\s*(am|pm)?\b", rest)
        b = re.search(r"(?i)\b(?:in|for) (half an hour|" + NUMBER + r"[ -]*(?:hours?|h|minutes?|mins?|m)\b(?: and " + NUMBER + r" (?:minutes?|mins?))?)", rest)
        if b:
            mins = length(b[1].lower())
            if not mins: return T("That's no time at all, Guardian. Try: remind me in ten minutes to stretch.")
            when, cut = now + timedelta(minutes=mins), b
        elif a:
            h, mi = int(a[1]), int(a[2] or 0)
            if a[3]: h = h % 12 + (12 if a[3].lower() == "pm" else 0)
            if h > 23 or mi > 59: return T("I don't know that time.")
            when, cut = now.replace(hour=h, minute=mi, second=0, microsecond=0), a
            if when <= now or re.search(r"(?i)\btomorrow\b", rest): when += timedelta(days=1)
        else: return T("When? Say for example: remind me in ten minutes to check the oven.")
        what = rest[:cut.start()] + " " + rest[cut.end():]; what = re.sub(r"(?i)\btomorrow\b", " ", what); what = re.sub(r"(?i)^\s*(to|that|about|of)\b", "", what.strip())
        return self.remind(now, when, what if what.strip() else T("your timer is done"))
    def tick(self, now, before=None):
        out = []
        with self.lock:
            f = self.focus
            if f and now >= f["end"]:
                if f["rest"]: self.focus = None; out.append(T("Break's over, Guardian. Ready when you are."))
                else:
                    rest = 5 if f["minutes"] <= 30 else 10; self.focus = {"start": now, "end": now + timedelta(minutes=rest), "minutes": rest, "rest": True}
                    out.append(T("{0} done. Good work. Take {1}, away from the screen.", minutes(f["minutes"]), minutes(rest)))
            due = [r for r in self.c["reminders"] if datetime.fromisoformat(r["at"]) <= now]
            if due: self.c["reminders"][:] = [r for r in self.c["reminders"] if r not in due]; self.save()
        for r in due: out.append(T("Guardian, {0}." if r["what"].startswith("your ") or r["what"] in every("your timer is done") else "Reminder, Guardian: {0}.", r["what"]))
        return out
    def raid(self, now, before):
        """'soon' half an hour before a raid night, 'now' when it starts. Raid nights: [{"day": "friday", "time": "21:00"}]"""
        for r in self.c["raid_nights"]:
            try: h, m = map(int, r["time"].split(":")); start = now.replace(hour=h, minute=m, second=0, microsecond=0); start += timedelta(days=(DAYS.index(r["day"].lower()) - now.weekday()) % 7)
            except (ValueError, KeyError, AttributeError): continue
            for t, word in ((start - timedelta(minutes=30), "soon"), (start, "now")):
                if before < t <= now: return word
        return None
