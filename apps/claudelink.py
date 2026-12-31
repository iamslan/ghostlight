"""Claude tells the Ghost how its work is going: which step it is on, when it is done, and when it needs you.

Claude Code can send its events to an address on this PC ("hooks"). connect() adds ours to Claude's settings file and
disconnect() takes them out again; nothing else in that file changes. ClaudeLink turns the events into a line to say and lights.
"""
import json, os, re, shutil, threading, time
from tongue import language, now_in
MARK = "/api/claude"
PLAN = ("TodoWrite", "mcp__ccd_turn__update_plan"); WRAP = "mcp__ccd_turn__wrap_up"; ASK = "AskUserQuestion"
EVENTS = {"UserPromptSubmit": None, "PreToolUse": ASK, "PostToolUse": "|".join(PLAN + (WRAP, ASK)), "Notification": None, "Stop": None, "StopFailure": None, "SessionEnd": None}
SHORT = 20            # seconds: after a shorter task you are still sitting there
WORDS = {"en": {"done": "Guardian, Claude is done.", "ask": "Guardian, Claude needs you.", "step": "Claude is on step %d of %d. %s", "allow": "Guardian, Claude needs your permission to go on.",
                "still": "Guardian, Claude is still waiting for you.", "stopped": "Guardian, Claude had to stop. Have a look.", "limit": "Guardian, Claude has reached its usage limit."},
         "fr": {"done": "Gardien, Claude a terminé.", "ask": "Gardien, Claude a besoin de vous.", "step": "Claude est à l'étape %d sur %d. %s", "allow": "Gardien, Claude a besoin de votre accord pour continuer.",
                "still": "Gardien, Claude vous attend toujours.", "stopped": "Gardien, Claude a dû s'arrêter. Allez voir.", "limit": "Gardien, Claude a atteint sa limite d'utilisation."},
         "de": {"done": "Hüter, Claude ist fertig.", "ask": "Hüter, Claude braucht dich.", "step": "Claude ist bei Schritt %d von %d. %s", "allow": "Hüter, Claude braucht deine Erlaubnis, um weiterzumachen.",
                "still": "Hüter, Claude wartet noch immer auf dich.", "stopped": "Hüter, Claude musste anhalten. Sieh mal nach.", "limit": "Hüter, Claude hat sein Nutzungslimit erreicht."},
         "es": {"done": "Guardián, Claude ha terminado.", "ask": "Guardián, Claude te necesita.", "step": "Claude va por el paso %d de %d. %s", "allow": "Guardián, Claude necesita tu permiso para continuar.",
                "still": "Guardián, Claude sigue esperándote.", "stopped": "Guardián, Claude ha tenido que parar. Échale un vistazo.", "limit": "Guardián, Claude ha llegado a su límite de uso."}}

def folder(): return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
def _ours(h): return isinstance(h, dict) and h.get("type") == "http" and str(h.get("url", "")).endswith(MARK)
def _read(path):
    if not os.path.exists(path): return {}
    try:
        with open(path, encoding="utf-8-sig") as f: d = json.load(f)
    except ValueError: d = None
    if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict): raise ValueError("Claude's settings file has a mistake in it, so it was left alone.")
    return d
def _without(d):
    out = {}
    for event, groups in d.get("hooks", {}).items():
        if not isinstance(groups, list): out[event] = groups; continue
        keep = []
        for g in groups:
            if isinstance(g, dict) and isinstance(g.get("hooks"), list) and any(map(_ours, g["hooks"])):
                g = {**g, "hooks": [h for h in g["hooks"] if not _ours(h)]}
                if not g["hooks"]: continue
            keep.append(g)
        if keep or not groups: out[event] = keep
    return out
def _write(path, d):
    if os.path.exists(path): shutil.copyfile(path, path + ".before-ghostlight")
    with open(path + ".new", "w", encoding="utf-8") as f: json.dump(d, f, indent=2, ensure_ascii=False)
    os.replace(path + ".new", path)
def status(where=None):
    where = where or folder()
    try: d = _read(os.path.join(where, "settings.json"))
    except (ValueError, OSError): d = {}
    return {"here": os.path.isdir(where), "on": any(_ours(h) for gs in d.get("hooks", {}).values() if isinstance(gs, list) for g in gs if isinstance(g, dict) for h in g.get("hooks") or [])}
def connect(port, where=None):
    where = where or folder()
    if not os.path.isdir(where): raise ValueError("Claude Code was not found on this PC.")
    path = os.path.join(where, "settings.json"); d = _read(path); hooks = _without(d)
    for event, match in EVENTS.items():
        g = {"hooks": [{"type": "http", "url": "http://127.0.0.1:%d%s" % (port, MARK), "timeout": 5}]}
        hooks.setdefault(event, []).append({"matcher": match, **g} if match else g)
    _write(path, {**d, "hooks": hooks})
def disconnect(where=None):
    path = os.path.join(where or folder(), "settings.json"); d = _read(path)
    if not status(where)["on"]: return
    hooks = _without(d); d.pop("hooks"); _write(path, {**d, "hooks": hooks} if hooks else d)

def plain(s):
    """Markdown as somebody would read it aloud."""
    s = re.sub(r"```.*?(```|$)", " ", s or "", flags=re.S); s = re.sub(r"^\s*\|.*$", " ", s, flags=re.M); s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"https?://\S+", "a link", s); s = re.sub(r"^\s*(#+|[-*+]|\d+[.)])\s+", "", s, flags=re.M); return re.sub(r"[*`#]+|(?<!\w)_|_(?!\w)", "", s)
def sentences(s): return [x.strip() for x in re.split(r"(?<=[.!?…])\s+|\n+", plain(s)) if x.strip()]
def brief(s, most=240):
    """Whole sentences from the start, as many as fit."""
    out = ""
    for x in sentences(s):
        if x[-1] == ":": break                             # the list it announces is not read
        if out and len(out) + len(x) + 1 > most: break
        out = (out + " " + x).strip()
    return out if len(out) <= most else out[:most].rsplit(" ", 1)[0] + "…"
def question(s):
    last = sentences(s)[-1:]; return last[0] if last and last[0].endswith("?") else ""

class ClaudeLink:
    """event(d) returns a line to say, or None. One entry per conversation, so several can run at once."""
    def __init__(self, clock=time.monotonic): self.clock, self.s, self.lock = clock, {}, threading.RLock()
    def _say(self, x, kind, text="", *a):
        w = WORDS[language(text, now_in()) if text else now_in()][kind].replace("Claude", x["who"])
        return w % (*a, text) if a else (w + " " + text).strip()
    def event(self, d, who="Claude"):
        if not isinstance(d, dict) or d.get("agent_id"): return None                       # helpers report to Claude, not to you
        kind, sid, now = d.get("hook_event_name"), str(d.get("session_id", ""))[:80], self.clock()
        with self.lock:
            if kind == "SessionEnd": self.s.pop(sid, None); return None
            if sid not in self.s and len(self.s) >= 30: self.s.pop(min(self.s, key=lambda k: self.s[k]["at"]))
            x = self.s.setdefault(sid, {"state": "working", "start": now, "at": now, "plan": [], "spoke": now, "recap": "", "ask": "", "nagged": False, "who": who, "text": ""}); x["at"] = now
            tool = d.get("tool_name"); inp = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
            def wait(line, always=False):
                x.update(state="waiting", nagged=False); quick = now - x["start"] < SHORT; x["at"] = now; return None if quick and not always else line
            if kind == "Text": x["text"] = str(d.get("text") or ""); return None              # the answer comes before the end
            if kind == "Busy" and x["state"] == "working" and (x["start"] != now or x["spoke"] != now): return None
            if kind in ("UserPromptSubmit", "Busy"):
                x.update(state="working", start=now, spoke=now, recap="", ask="", text="", plan=[], nagged=False); return None
            if kind == "PreToolUse" and tool == ASK:
                q = inp.get("questions"); q = q[0].get("question", "") if isinstance(q, list) and q and isinstance(q[0], dict) else ""
                return wait(self._say(x, "ask", brief(str(q))), True)
            if kind == "Notification":
                return wait(self._say(x, "allow"), True) if d.get("notification_type") in ("permission_prompt", "elicitation_dialog", "agent_needs_input") and x["state"] != "waiting" else None
            if kind == "PostToolUse":
                if x["state"] == "waiting": x["state"] = "working"
                if tool == WRAP: x["recap"], x["ask"] = str(inp.get("recap") or ""), str(inp.get("ask") or "")
                return self._step(x, inp, now) if tool in PLAN else None
            if kind == "StopFailure": return wait(self._say(x, "limit" if d.get("error") == "rate_limit" else "stopped"), True)
            if kind == "Stop":
                if any(isinstance(t, dict) and t.get("status") in ("running", "pending") for t in d.get("background_tasks") or []): return None   # it goes on by itself
                text = str(d.get("last_assistant_message") or x["text"] or ""); ask = x["ask"] or question(text); told = brief(x["recap"] or text, 280)
                if ask: return wait(self._say(x, "ask", (told if ask in told else told + " " + ask).strip()))
                quick = now - x["start"] < SHORT; x.update(state="done", nagged=False); return None if quick else self._say(x, "done", told)
            return None
    def _step(self, x, inp, now):
        items = inp.get("todos") or inp.get("items"); old = next((i for i, p in enumerate(x["plan"]) if p[1] == "in_progress"), None)
        if isinstance(items, list): x["plan"] = [[str(i.get("content", "")), i.get("status")] for i in items if isinstance(i, dict)][:50]
        p = x["plan"]
        for n in inp.get("done") or []:
            if isinstance(n, (int, float)) and 1 <= n <= len(p): p[int(n) - 1][1] = "completed"
        if inp.get("advance") and old is not None:
            p[old][1] = "completed"; after = next((i for i, q in enumerate(p) if q[1] == "pending"), None)
            if after is not None: p[after][1] = "in_progress"
        n = inp.get("start")
        if isinstance(n, (int, float)) and 1 <= n <= len(p): p[int(n) - 1][1] = "in_progress"
        cur = next((i for i, q in enumerate(p) if q[1] == "in_progress"), None)
        if cur in (None, old, 0) or now - x["spoke"] < 60: return None                     # news, but not a running commentary
        x["spoke"] = now; return self._say(x, "step", brief(p[cur][0], 120).rstrip(".") + ".", cur + 1, len(p))
    def tick(self):
        """One reminder, ten minutes after it asked for you."""
        now = self.clock()
        with self.lock:
            for x in self.s.values():
                if x["state"] == "waiting" and not x["nagged"] and now - x["at"] >= 600: x["nagged"] = True; return self._say(x, "still")
    def show(self):
        """What the lights should say: waiting, done, working or None."""
        now = self.clock()
        with self.lock: a = {x["state"] for x in self.s.values() if now - x["at"] < {"waiting": 1800, "done": 20, "working": 3600}[x["state"]]}
        return next((k for k in ("waiting", "done", "working") if k in a), None)
    def who(self):
        """The assistant the lights speak of."""
        k = self.show()
        with self.lock: x = max((x for x in self.s.values() if x["state"] == k), key=lambda x: x["at"], default=None); return x and x["who"]
    def progress(self):
        with self.lock:
            x = max((x for x in self.s.values() if x["state"] == "working"), key=lambda x: x["at"], default=None)
            if not x or not x["plan"]: return None
            i = next((i for i, q in enumerate(x["plan"]) if q[1] == "in_progress"), None); return i is not None and {"step": i + 1, "of": len(x["plan"]), "what": x["plan"][i][0][:120]} or None
    def forget(self):
        with self.lock: self.s.clear()
# outer lights, inner light, red light: brightness and effect
LIGHTS = {"waiting": ((1, "None"), (1, "Pulse"), (1, "Blink")), "done": ((1, "None"), (1, "None"), (0, "None")), "working": ((.35, "Pulse"), (.5, "None"), (0, "None"))}
