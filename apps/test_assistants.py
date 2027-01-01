"""python test_assistants.py   (pretend settings folders of the other assistants, and the Ghost's stories; makes no sound)"""
import json, os, random, subprocess, sys, tempfile
from datetime import datetime, timedelta
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); T = tempfile.mkdtemp()
for v, d in (("CODEX_HOME", "codex"), ("CURSOR_HOME", "cursor"), ("COPILOT_HOME", "copilot"), ("GEMINI_HOME", "gemini")): os.environ[v] = os.path.join(T, d); os.mkdir(os.environ[v])
import assistants as A, chatter, tongue
from claudelink import ClaudeLink
n = 0
def ok(what, x):
    global n
    print("PASS" if x else "FAIL", what); n += 1
    if not x: sys.exit(1)
theirs = {"codex": {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine é"}]}]}}, "cursor": {"version": 1, "hooks": {"stop": [{"command": "mine"}]}}, "antigravity": {"lint": {"PostToolUse": [{"matcher": "x", "hooks": [{"type": "command", "command": "mine"}]}]}}}
load = lambda w: json.load(open(A._file(w), encoding="utf-8"))
for who in A.ALL:
    if who in theirs: os.makedirs(os.path.dirname(A._file(who)), exist_ok=True); json.dump(theirs[who], open(A._file(who), "w", encoding="utf-8"), ensure_ascii=False)
    on = lambda: next(x for x in A.status() if x["id"] == who)["on"]
    was = on(); A.connect(who, 8750); A.connect(who, 8751); d = json.dumps(load(who)); mid = on()
    ok("%s: connects once, keeps the rest" % who, not was and mid and "8750" not in d and "8751" in d and (who not in theirs or "mine" in d))
    A.disconnect(who); ok("%s: disconnects, and all is as before" % who, not on() and (load(who) == theirs[who] if who in theirs else not os.path.exists(A._file(who))))
open(A._file("codex"), "w").write("{oops"); 
try: A.connect("codex", 1); x = False
except ValueError: x = open(A._file("codex")).read() == "{oops"
ok("a broken file is left alone", x)
clock = [1000.0]; L = ClaudeLink(lambda: clock[0])
def ev(who, d, event=""): e = A.translate(who, d, event); return e and L.event(e, A.ALL[who][0])
def run(who, first, *rest):
    ev(who, *first); clock[0] += 60; seen = (L.show(), L.who()); r = [ev(who, *x) for x in rest]; return seen, r, L.show()
r = run("codex", ({"hook_event_name": "UserPromptSubmit", "session_id": "1", "prompt": "secret"},), ({"hook_event_name": "PermissionRequest", "session_id": "1"},), ({"hook_event_name": "PostToolUse", "session_id": "1"},), ({"hook_event_name": "Stop", "session_id": "1", "last_assistant_message": "I fixed the login page."},))
print("    ", r); ok("Codex: works, asks, finishes", r[0] == ("working", "Codex") and r[1][0] == "Guardian, Codex needs your permission to go on." and r[1][2] == "Guardian, Codex is done. I fixed the login page." and r[2] == "done")
L.forget(); r = run("cursor", ({"hook_event_name": "beforeSubmitPrompt", "conversation_id": "c"},), ({"hook_event_name": "afterAgentResponse", "conversation_id": "c", "text": "Les tests passent. Voulez-vous que je publie ?"},), ({"hook_event_name": "stop", "conversation_id": "c", "status": "completed"},))
print("    ", r); ok("Cursor: its answer is read, a question waits", r[1][1].startswith("Gardien, Cursor a besoin de vous.") and r[2] == "waiting")
ok("Cursor: stopped by hand says nothing", ev("cursor", {"hook_event_name": "stop", "conversation_id": "c", "status": "aborted"}) is None and L.show() is None)
L.forget(); r = run("copilot", ({"sessionId": "s"}, "userPromptSubmitted"), ({"sessionId": "s", "notification_type": "permission_prompt"}, "notification"), ({"sessionId": "s"}, "postToolUse"), ({"sessionId": "s", "stopReason": "end_turn"}, "agentStop"))
ok("Copilot: works, asks, finishes", r[0][1] == "Copilot" and "permission" in r[1][0] and r[1][2] == "Guardian, Copilot is done.")
L.forget(); ev("antigravity", {"hookEventName": "PreInvocation", "conversationId": "a"}); clock[0] += 15; ev("antigravity", {"hookEventName": "PreInvocation", "conversationId": "a"}); clock[0] += 15
ok("Antigravity: many calls are one task", ev("antigravity", {"hookEventName": "Stop", "conversationId": "a", "terminationReason": "NO_TOOL_CALL", "fullyIdle": True}) == "Guardian, Antigravity is done.")
ev("antigravity", {"hookEventName": "PreInvocation", "conversationId": "a"}); ok("Antigravity: a second task starts", L.show() == "working")
# the command itself, against a pretend Ghostlight, through both Windows shells
if os.name == "nt":
    import http.server, threading
    got = []
    class S(http.server.BaseHTTPRequestHandler):
        def do_POST(self): got.append((self.path, self.headers["Content-Type"], json.loads(self.rfile.read(int(self.headers["Content-Length"]))))); self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
        def log_message(self, *a): pass
    s = http.server.HTTPServer(("127.0.0.1", 0), S); threading.Thread(target=s.serve_forever, daemon=True).start(); c = A._curl("http://127.0.0.1:%d/api/ai/codex" % s.server_port); body = json.dumps({"a": "é \" ' $x %y"}).encode()
    outs = [subprocess.run(x, input=body, capture_output=True, timeout=30).stdout.strip() for x in ('cmd.exe /d /s /c "%s"' % c, ["powershell.exe", "-NoProfile", "-Command", c])]
    ok("the command works in cmd and PowerShell", outs == [b"{}", b"{}"] and [g[1:] for g in got] == [("application/json", json.loads(body))] * 2)
# stories
ok("every story in four languages", all(len(d) == 4 and all(d.values()) for p in chatter.ALL.values() for d in p))
cfg = {"chatter": "some"}; c = chatter.Chatter(cfg, lambda: here[0], random.Random(1)); here = [True]; now = datetime(2027, 1, 5, 12).astimezone(); t = []
for i in range(60 * 24 * 7): 
    now += timedelta(minutes=1); l = c.tick(now, lambda: 9 <= now.hour < 22)
    if l: t.append((now, l))
gaps = [(b[0] - a[0]).total_seconds() / 60 for a, b in zip(t, t[1:])]; print("     %d stories in a week, at least %d minutes apart" % (len(t), min(gaps)))
ok("now and then: rarely, never at a bad moment, no quick repeats", 25 < len(t) < 60 and min(gaps) >= 90 and all(9 <= x[0].hour < 22 for x in t) and len({x[1] for x in t[:12]}) == 12)
here[0] = False; ok("silent while nobody is there", not any(c.tick(now + timedelta(minutes=m), lambda: True) for m in range(600)))
here[0] = True; cfg["chatter"] = "off"; ok("off is off", not any(c.tick(now + timedelta(minutes=m), lambda: True) for m in range(600, 1500)))
with tongue.use("fr"): ok("in the chosen language", c.line() in [d["fr"] for d in chatter.ALL["any"]])
news = {"post": "Full.", "match": "Two kills."}; c = chatter.Chatter({"chatter": "some"}, lambda: True, random.Random(1), lambda now: news); said = [c.line(now) for _ in range(3)]
ok("news first, each once", set(said[:2]) == set(news.values()) and said[2] not in news.values()); ok("news again a day later", c.line(now + timedelta(hours=21)) in news.values())
ok("short lines", all(len(s.split()) <= 15 for p in chatter.ALL.values() for d in p for s in d.values()))
ok("looks for somebody without trouble", chatter.somebody_here() in (True, False))
print("ALL %d PASS" % n)
