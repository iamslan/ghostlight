"""Hands a question to Home Assistant, and so to whichever AI you chose there. Its answer comes back as text."""
import json, re, threading, urllib.error, urllib.request
from tongue import T, now_in

class Assistant:
    def __init__(self, config, fetch=None): self.c, self.fetch, self.talk, self.lock = config, fetch or self._fetch, None, threading.Lock()
    @property
    def ready(self): return bool(self.c["ha_url"] and self.c["ha_token"])
    def _fetch(self, body):
        r = urllib.request.Request(self.c["ha_url"].rstrip("/") + "/api/conversation/process", json.dumps(body).encode(), {"Authorization": "Bearer " + self.c["ha_token"], "Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(r, timeout=45).read(1_000_000))
    def answer(self, text, otherwise=None):
        """otherwise: who to ask when Home Assistant has no answer"""
        body = {"text": text}
        if self.c["ha_agent"]: body["agent_id"] = self.c["ha_agent"]
        if now_in() != "en": body["language"] = now_in()
        with self.lock:
            if self.talk: body["conversation_id"] = self.talk             # so that "and tomorrow?" makes sense
            try: d = self.fetch(body)
            except urllib.error.HTTPError as e: return T("Home Assistant does not accept my key." if e.code == 401 else "Home Assistant did not understand me.")
            except (OSError, ValueError): return otherwise(text) if otherwise else T("I can't reach Home Assistant right now.")
            self.talk = d.get("conversation_id") if isinstance(d, dict) else None
        try:
            if otherwise and d["response"].get("response_type") == "error": return otherwise(text)
            s = d["response"]["speech"]["plain"]["speech"]
        except (KeyError, TypeError): s = ""
        s = re.sub(r"https?://\S+", T("a link"), re.sub(r"[*_#`]+", "", s)); return re.sub(r"\s+", " ", s).strip()[:900] or T("I have no answer to that.")
