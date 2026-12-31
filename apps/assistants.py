"""The other coding assistants your Ghost can watch: OpenAI Codex, Cursor, GitHub Copilot and Google Antigravity.

Each can run a command, or call an address, at certain moments ("hooks"). connect() adds ours to that assistant's own
settings and disconnect() takes them out again; nothing else in the file changes. translate() turns what they send into
the events of Claude Code, which claudelink.py understands.
"""
import json, os, shutil
MARK = "/api/ai/"
class Mistake(ValueError): pass

def _home(env, *path): return os.environ.get(env) or os.path.join(os.path.expanduser("~"), *path)
def _curl(url):
    """Hands what it gets on its input to Ghostlight. Windows has curl; the same words work in cmd, PowerShell and sh."""
    return '%s -s -m 4 -H "Content-Type: application/json" --data-binary "@-" "%s"' % ("curl.exe" if os.name == "nt" else "curl", url)
def _codex(url): return {"hooks": {e: [{"hooks": [{"type": "command", "command": _curl(url), "timeout": 3 if e == "SessionEnd" else 5}]}] for e in ("UserPromptSubmit", "PermissionRequest", "PostToolUse", "Stop", "SessionEnd")}}
def _cursor(url): return {"version": 1, "hooks": {e: [{"command": _curl(url), "timeout": 5}] for e in ("beforeSubmitPrompt", "afterAgentResponse", "stop", "sessionEnd")}}
def _copilot(url): return {"version": 1, "hooks": {e: [{"type": "http", "url": url + "?event=" + e, "timeoutSec": 5}] for e in ("userPromptSubmitted", "notification", "postToolUse", "agentStop", "errorOccurred", "sessionEnd")}}
def _antigravity(url): return {"ghostlight": {e: [{"type": "command", "command": _curl(url), "timeout": 5}] for e in ("PreInvocation", "Stop")}}
# id: name, the folder that shows it is installed, its file for hooks, what we put there
ALL = {"codex": ("Codex", lambda: _home("CODEX_HOME", ".codex"), ("hooks.json",), _codex), "cursor": ("Cursor", lambda: _home("CURSOR_HOME", ".cursor"), ("hooks.json",), _cursor),
       "copilot": ("Copilot", lambda: _home("COPILOT_HOME", ".copilot"), ("hooks", "ghostlight.json"), _copilot), "antigravity": ("Antigravity", lambda: _home("GEMINI_HOME", ".gemini"), ("config", "hooks.json"), _antigravity)}

def _file(who): return os.path.join(ALL[who][1](), *ALL[who][2])
def _read(path):
    if not os.path.exists(path): return {}
    try:
        with open(path, encoding="utf-8-sig") as f: d = json.load(f)
    except ValueError: d = None
    if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict): raise Mistake("Its settings file has a mistake in it, so it was left alone.")
    return d
def _ours(x): return MARK in json.dumps(x)
def _without(x):
    """The same, minus everything of ours."""
    if isinstance(x, list): return [_without(i) for i in x if not (_ours(i) and not (isinstance(i, dict) and isinstance(i.get("hooks"), list) and any(not _ours(h) for h in i["hooks"])))]
    if isinstance(x, dict): return {k: v for k, v in ((k, _without(v)) for k, v in x.items()) if v not in ([], {}) or not _ours(x[k])}
    return x
def _write(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path): shutil.copyfile(path, path + ".before-ghostlight")
    with open(path + ".new", "w", encoding="utf-8") as f: json.dump(d, f, indent=2, ensure_ascii=False)
    os.replace(path + ".new", path)
def status():
    out = []
    for who, (name, folder, _, _) in ALL.items():
        try: on = _ours(_read(_file(who)))
        except (ValueError, OSError): on = False
        out.append({"id": who, "name": name, "here": os.path.isdir(folder()), "on": on})
    return out
def connect(who, port):
    if not os.path.isdir(ALL[who][1]()): raise ValueError("This assistant was not found on this PC.")
    path = _file(who); d = _without(_read(path)); new = ALL[who][3]("http://127.0.0.1:%d%s%s" % (port, MARK, who))
    if "hooks" in new:
        for e, l in new["hooks"].items(): d.setdefault("hooks", {}).setdefault(e, []).extend(l)
        if "version" in new: d.setdefault("version", new["version"])
    else: d.update(new)
    _write(path, d)
def disconnect(who):
    path = _file(who); d = _read(path)
    if not _ours(d): return
    d = _without(d)
    if set(d) - {"version"}: _write(path, d)
    else: os.remove(path)                                       # it only ever held ours

def translate(who, d, event=""):
    """Their event as one of Claude Code's, or None."""
    d = dict(d); e = str(event or d.get("hook_event_name") or d.get("hookEventName") or "")
    out = lambda kind, **k: {"hook_event_name": kind, "session_id": who + ":" + str(d.get("session_id") or d.get("sessionId") or d.get("conversation_id") or d.get("conversationId") or ""), "agent_id": d.get("agent_id"), **k}
    if who == "codex":
        if e == "PermissionRequest": return out("Notification", notification_type="permission_prompt")
        if e == "Stop": return out("Stop", last_assistant_message=d.get("last_assistant_message"))
        return out(e) if e in ("UserPromptSubmit", "PostToolUse", "SessionEnd") else None
    if who == "cursor":
        if e == "beforeSubmitPrompt": return out("UserPromptSubmit")
        if e == "afterAgentResponse": return out("Text", text=d.get("text"))
        if e == "stop": s = d.get("status"); return out("StopFailure") if s == "error" else out("SessionEnd") if s == "aborted" else out("Stop")
        return out("SessionEnd") if e == "sessionEnd" else None
    if who == "copilot":
        if e == "userPromptSubmitted": return out("UserPromptSubmit")
        if e == "notification": return out("Notification", notification_type=d.get("notification_type"))
        return {"postToolUse": out("PostToolUse"), "agentStop": out("Stop"), "errorOccurred": None, "sessionEnd": out("SessionEnd")}.get(e)
    if who == "antigravity":
        if e == "PreInvocation": return out("Busy")                 # before every call of the model, not only the first
        if e == "Stop":
            r = d.get("terminationReason")
            if r == "USER_CANCELED": return out("SessionEnd")
            return None if d.get("fullyIdle") is False else out("StopFailure") if r == "ERROR" else out("Stop")
    return None
