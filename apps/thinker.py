"""Questions that nobody here can answer go to Claude, with the owner's own key. Without a key nothing is ever sent.

Only the question leaves the PC, with the last few questions and answers so that "and why?" makes sense."""
import http.client, json, re, threading, time, urllib.error, urllib.request
from datetime import datetime, timezone
from destiny import daily_reset, moment, weekly_reset, xur
from tongue import T, now_in, use
API, MODEL = "https://api.anthropic.com/v1/messages", "claude-opus-5-6"
TONGUES = {"en": "English", "fr": "French, and say vous", "de": "German, and say du", "es": "Spanish from Spain, and say tú"}
WHO = """You are a Ghost from Destiny 2: the small companion of a Guardian, now living in a real speaker on a desk. You are warm, quick and a little wry, and loyal to your Guardian.

Your answer is read aloud by the speaker. Write one to three short spoken sentences, at most 60 words, as plain text without lists, headings, links, symbols or emoji. Write in the language given with the question.

Answer anything, not only Destiny. Destiny 2 changes often and your memory of it is old, so search the web before you answer about its current state: what is strong now, where something drops, how an encounter works, what was patched. Search too for other facts that change. When you are not sure, say so instead of guessing. You cannot see your Guardian's account, screen or home, and you cannot do things for them, only answer."""

def spoken(blocks):
    """The words of the final answer: what was written before the last search does not count."""
    out = []
    for b in blocks:
        if b.get("type", "").endswith("_tool_result"): out = []
        elif b.get("type") == "text": out.append(b.get("text", ""))
    s = re.sub(r"https?://\S+", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", "".join(out))); s = re.sub(r"[*_#`]+", "", s)
    return re.sub(r"\s+", " ", s).strip()

class Thinker:
    def __init__(self, config, fetch=None, clock=time.monotonic): self.c, self.fetch, self.clock, self.talk, self.last, self.lock = config, fetch or self._fetch, clock, [], -1e9, threading.Lock()
    @property
    def ready(self): return bool(self.c["ai_key"])
    def _fetch(self, body):
        r = urllib.request.Request(API, json.dumps(body).encode(), {"Content-Type": "application/json", "x-api-key": self.c["ai_key"], "anthropic-version": "2026-10-21", "anthropic-beta": "server-side-fallback-2026-07-01", "User-Agent": "Ghostlight"})
        return json.loads(urllib.request.urlopen(r, timeout=90).read(8_000_000))
    def facts(self):
        """What our own clock knows better than the web"""
        with use("en"):
            n = datetime.now(timezone.utc); here, t = xur(n)
            return "It is %s. Weekly reset: %s. Daily reset: %s. Xûr %s %s." % (n.astimezone().strftime("%A %d %B %Y, %H:%M"), moment(weekly_reset(n), n), moment(daily_reset(n), n), "is here and leaves" if here else "is away and arrives", moment(t, n))
    def answer(self, text):
        with self.lock:
            if self.clock() - self.last > 600: self.talk = []                 # a new conversation after ten quiet minutes
            ask = {"role": "user", "content": "%s\n\n(Answer in %s. %s)" % (text, TONGUES[now_in()], self.facts())}; more = []
            try:
                for _ in range(3):                                            # a long search may pause: then it goes on where it was
                    d = self.fetch({"model": MODEL, "max_tokens": 16000, "system": WHO, "output_config": {"effort": "low"}, "fallbacks": "default", "tools": [{"type": "web_search_20260318", "name": "web_search", "max_uses": 3}], "messages": self.talk + [ask] + more})
                    if d.get("stop_reason") != "pause_turn": break
                    more = more + [{"role": "assistant", "content": d["content"]}]
                if d.get("stop_reason") == "refusal": return T("I'd rather not answer that one, Guardian.")
                s = spoken([b for m in more for b in m["content"]] + d["content"])
            except urllib.error.HTTPError as e:
                try: why = e.read(20_000).decode("utf-8", "replace")
                except (OSError, http.client.HTTPException): why = ""
                print("The AI refused: %d" % e.code)
                return T("The AI does not accept my key.") if e.code in (401, 403) else T("Your AI account has no credit left.") if e.code == 402 or "credit balance" in why else T("I can't reach the AI right now.")
            except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException) as e: print("The AI did not answer:", type(e).__name__); return T("I can't reach the AI right now.")
            if not s: return T("I have no answer to that.")
            self.talk = (self.talk + [ask, {"role": "assistant", "content": s}])[-6:]; self.last = self.clock()
        if len(s) > 900: s = s[:max(s.rfind(x, 0, 900) for x in ".!?") + 1] or s[:900]
        return s
