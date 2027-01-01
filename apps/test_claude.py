"""python test_claude.py   (a pretend Claude, a pretend Ghost and a pretend settings file; makes no sound)"""
import http.client, json, os, tempfile, threading, time
from datetime import datetime
from claudelink import *
from claudelink import _read
from fakeghost import FakeGhost
from ghostclient import Ghost
import server as S
n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name, flush=True)
def until(f, t=15):
    end = time.monotonic() + t
    while time.monotonic() < end and not f(): time.sleep(0.05)
    return bool(f())
# --- the settings file
home = tempfile.mkdtemp(); path = os.path.join(home, "settings.json")
theirs = {"model": "é", "permissions": {"allow": ["x"]}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}], "Notification": [], "PreCompact": [{"matcher": "auto", "hooks": [{"type": "command", "command": "b"}]}]}}
json.dump(theirs, open(path, "w", encoding="utf-8")); connect(8750, home); a = json.load(open(path, encoding="utf-8"))
ok("connects and keeps what was there", status(home) == {"here": True, "on": True} and a["model"] == "é" and a["permissions"] == theirs["permissions"] and a["hooks"]["Stop"][0] == theirs["hooks"]["Stop"][0] and a["hooks"]["PreCompact"] == theirs["hooks"]["PreCompact"] and set(EVENTS) <= set(a["hooks"]))
ok("a copy of the old file", json.load(open(path + ".before-ghostlight", encoding="utf-8")) == theirs)
connect(8751, home); b = json.load(open(path, encoding="utf-8")); ok("connecting twice adds nothing", len(b["hooks"]["Stop"]) == 2 and "8751" in json.dumps(b) and "8750" not in json.dumps(b))
disconnect(home); c = json.load(open(path, encoding="utf-8")); ok("disconnects and leaves the rest", not status(home)["on"] and c["hooks"]["Stop"] == theirs["hooks"]["Stop"] and c["hooks"]["PreCompact"] == theirs["hooks"]["PreCompact"] and "/api/claude" not in json.dumps(c) and c["model"] == "é")
open(path, "w").write("{ oops"); 
try: connect(8750, home); bad = False
except ValueError: bad = True
ok("a broken file is left alone", bad and open(path).read() == "{ oops" and not status(home)["on"])
os.remove(path); connect(8750, home); ok("no file yet", status(home)["on"]); disconnect(home); ok("and clean again", json.load(open(path)) == {})
try: connect(1, os.path.join(home, "nothing")); bad = False
except ValueError: bad = True
ok("no Claude on this PC", bad and not status(os.path.join(home, "nothing"))["here"])
# --- what it says
now = [1000.0]; L = ClaudeLink(lambda: now[0]); ev = lambda kind, sid="a", **k: L.event({"hook_event_name": kind, "session_id": sid, **k}); PLANNER = "mcp__ccd_turn__update_plan"
def go(sec): now[0] += sec
ev("UserPromptSubmit", prompt="x"); ok("starts silently, lights say working", L.show() == "working"); go(5)
ok("a quick answer stays silent", ev("Stop", last_assistant_message="Yes.") is None and L.show() == "done"); go(30); ok("then the lights are free again", L.show() is None)
ev("UserPromptSubmit"); go(200); ok("done, read plainly", ev("Stop", last_assistant_message="**All tests pass.** See [the file](a/b.py).\n\n- one\n- two") == "Guardian, Claude is done. All tests pass. See the file. one two")
ev("UserPromptSubmit"); go(60); ev("PostToolUse", tool_name=PLANNER, tool_input={"items": [{"content": "Read", "status": "in_progress"}, {"content": "Build the page", "status": "pending"}, {"content": "Test", "status": "pending"}]}); go(61)
ok("the next step", ev("PostToolUse", tool_name=PLANNER, tool_input={"advance": True}) == "Claude is on step 2 of 3. Build the page." and L.progress() == {"step": 2, "of": 3, "what": "Build the page"}); go(10)
ok("not a running commentary", ev("PostToolUse", tool_name=PLANNER, tool_input={"done": [2], "start": 3}) is None and L.progress()["step"] == 3); go(100)
ok("helpers are ignored", ev("Stop", agent_id="h", last_assistant_message="x") is None and L.show() == "working")
ok("it goes on by itself: not done", ev("Stop", last_assistant_message="Waiting.", background_tasks=[{"status": "running"}]) is None and L.show() == "working")
ev("PostToolUse", tool_name=WRAP, tool_input={"recap": "The page is simpler. Nothing is pushed.", "ask": "Push it?"})
ok("the summary and the question", ev("Stop", last_assistant_message="Long text.") == "Guardian, Claude needs you. The page is simpler. Nothing is pushed. Push it?" and L.show() == "waiting")
go(500); ok("patient", L.tick() is None); go(101); ok("one reminder", L.tick() and L.tick() is None); go(2000); ok("the lights give up after a while", L.show() is None)
ev("UserPromptSubmit"); ok("your answer ends the waiting", L.show() == "working"); go(3)
ok("a question at once", ev("PreToolUse", tool_name=ASK, tool_input={"questions": [{"question": "Which colour?"}]}) == "Guardian, Claude needs you. Which colour?" and ev("Notification", notification_type="permission_prompt") is None)
ev("PostToolUse", tool_name=ASK, tool_input={}); ok("answered: working again", L.show() == "working")
ok("permission", "permission" in ev("Notification", notification_type="permission_prompt") and ev("Notification", notification_type="idle_prompt") is None)
ev("UserPromptSubmit"); go(60); ok("the limit", "limit" in ev("StopFailure", error="rate_limit"))
ev("UserPromptSubmit"); go(60); ok("French", ev("Stop", last_assistant_message="Les tests sont passés et la page est prête pour vous.").startswith("Gardien, Claude a terminé."))
ev("UserPromptSubmit"); go(60); ok("a question at the end counts", ev("Stop", last_assistant_message="It works. Shall I push it?") == "Guardian, Claude needs you. It works. Shall I push it?")
ev("UserPromptSubmit", "b"); ok("waiting wins over working", L.show() == "waiting"); ev("SessionEnd"); ok("a closed conversation is forgotten", L.show() == "working")
ok("a very long text is cut", len(brief("word " * 500)) < 245); ok("code and tables are not read", plain("a\n```\nx=1\n```\n| t | u |\nb").split() == ["a", "b"])
ok("nonsense", [L.event(x) for x in ([], None, {}, {"hook_event_name": "PostToolUse", "tool_name": PLANNER, "tool_input": {"items": ["x", 3], "done": ["a"], "start": 99, "advance": True}}, {"hook_event_name": "PreToolUse", "tool_name": ASK, "tool_input": {"questions": "x"}})][:4] == [None] * 4)
for i in range(100): ev("UserPromptSubmit", str(i))
ok("does not grow for ever", len(L.s) <= 30)
# --- through the server to the Ghost
os.environ["CLAUDE_CONFIG_DIR"] = home; fake = FakeGhost(6056); c = S.Config(os.path.join(tempfile.mkdtemp(), "c.json")); c.update(ghost="127.0.0.1", port=8756); c.save()
app = S.Ghostlight(c, lambda h: Ghost(h, 6056)); app.quiet_now = lambda now: False; H = S.handler(app); srv = S.Server(("127.0.0.1", 8756), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def ask(body, path="/api/claude"):
    k = http.client.HTTPConnection("127.0.0.1", 8756, timeout=30); k.request("POST", path, json.dumps(body), {"Content-Type": "application/json"}); r = k.getresponse(); t = r.read(); k.close(); return r.status, json.loads(t)
threading.Thread(target=app.keep_connected, daemon=True).start(); until(lambda: app.state()["connected"]); threading.Thread(target=app.tick, daemon=True).start()
ok("the button connects", ask({"on": True}) == (200, {}) and status()["on"] and app.state()["claude"]["on"] and until(lambda: fake.heard))
ask({"hook_event_name": "UserPromptSubmit", "session_id": "s"}); ok("lights: working", until(lambda: app.lights_wanted(datetime.now().astimezone()) and app.lights_wanted(datetime.now().astimezone())["Outer lights"][1] == "Pulse"))
until(lambda: (app.state()["own"] or {}).get("Outer lights") and app.state()["lights"]["Outer lights"]["effect"] == "Pulse"); st = app.state(); ok("while Claude borrows the lights, the page still knows the owner's choice", st["own"]["Outer lights"]["effect"] != "Pulse" and st["lights"]["Outer lights"]["effect"] == "Pulse")
app.do("auto", {"on": True}); ok("automatic lights stay on, also while borrowed", bool(app.state()["own"]) and all(l["on"] and l["effect"] == "Auto" for l in app.state()["own"].values()))
t = time.monotonic(); k = len(fake.heard); r = ask({"hook_event_name": "PreToolUse", "session_id": "s", "tool_name": ASK, "tool_input": {"questions": [{"question": "Red or blue?"}], "big": "x" * 200000}}); took = time.monotonic() - t
ok("Claude is not kept waiting (%.2f s)" % took, r == (200, {}) and took < 1.5); ok("the Ghost says it", until(lambda: len(fake.heard) > k)); ok("lights: red blinks", until(lambda: fake.light[3][0]))
ok("the button disconnects", ask({"on": False}) == (200, {}) and not status()["on"])
app.stop = True; print("ALL %d PASS" % n)
