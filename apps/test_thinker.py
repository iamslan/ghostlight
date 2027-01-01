"""python test_thinker.py   (no network: the AI is played by a small function)"""
import io, json, os, sys, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "tools")]
import journal
from assistant import Assistant
from server import ADVICE, Config, Ghostlight
from thinker import Thinker, spoken
from tongue import fold, use
import tempfile; n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name)
text = lambda s: {"type": "text", "text": s}; sent = []
def ai(body): sent.append(json.loads(json.dumps(body))); return {"stop_reason": "end_turn", "content": [{"type": "thinking", "thinking": ""}, text("The sky scatters blue.")]}
clock = [0]; t = Thinker({"ai_key": "k"}, ai, lambda: clock[0])
ok("an answer", t.answer("Why is the sky blue?") == "The sky scatters blue." and len(sent[0]["messages"]) == 1 and "English" in sent[0]["messages"][0]["content"])
with use("fr"): t.answer("Et la nuit ?")
ok("it remembers, in words only", len(sent[1]["messages"]) == 3 and sent[1]["messages"][:1] == sent[0]["messages"] and sent[1]["messages"][1] == {"role": "assistant", "content": "The sky scatters blue."} and "French" in sent[1]["messages"][2]["content"])
for i in range(5): t.answer("more")
ok("only the last few", len(sent[-1]["messages"]) == 7 and sent[-1]["messages"][0]["role"] == "user"); clock[0] = 700; t.answer("new"); ok("a new talk after a pause", len(sent[-1]["messages"]) == 1)
ok("what was said before a search is left out, and so are links", spoken([text("Let me look."), {"type": "web_search_tool_result"}, text("It is **strong**, "), text("see [this](https://x.y) https://a.b now.")]) == "It is strong, see this now.")
steps = [{"stop_reason": "pause_turn", "content": [{"type": "server_tool_use", "id": "1"}]}, {"stop_reason": "end_turn", "content": [{"type": "web_search_tool_result"}, text("Found.")]}]; got = []
ok("a paused search goes on", Thinker({"ai_key": "k"}, lambda b: got.append(b) or steps[len(got) - 1]).answer("x") == "Found." and got[1]["messages"][-1]["role"] == "assistant")
ok("a refusal", "rather not" in Thinker({"ai_key": "k"}, lambda b: {"stop_reason": "refusal", "content": []}).answer("x"))
def fails(code, why=b"{}"):
    def f(b): raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(why))
    return Thinker({"ai_key": "k"}, f).answer("x")
def off(b): raise TimeoutError()
ok("what can go wrong", "key" in fails(401) and "credit" in fails(400, b"Your credit balance is too low") and "can't reach" in fails(529) and "can't reach" in Thinker({"ai_key": "k"}, off).answer("x") and Thinker({"ai_key": "k"}, lambda b: {}).answer("x") and Thinker({"ai_key": "k"}, lambda b: {"content": []}).answer("x") == "I have no answer to that.")
long = Thinker({"ai_key": "k"}, lambda b: {"content": [text("A sentence here. " * 200)]}).answer("x"); ok("never a speech", len(long) <= 900 and long.endswith("."))
# who answers what
c = Config(os.path.join(tempfile.mkdtemp(), "c.json")); g = Ghostlight(c, connect=None); asked = []; g.thinker.fetch = lambda b: asked.append(b["messages"][-1]["content"]) or {"content": [text("From the AI.")]}; home = []
def house(kind): return lambda b: home.append(b["text"]) or {"response": {"response_type": kind, "speech": {"plain": {"speech": "From the house."}}}}
ok("without a key nothing is sent", "don't know that one" in g.answer("why is the sky blue") and not asked and not g.thinker.ready)
c["ai_key"] = "sk-test-secret"
ok("the AI answers the rest", g.answer("why is the sky blue") == "From the AI." and len(asked) == 1); ok("our own answers come first", "weekly reset" in g.answer("when is the weekly reset") and "remind" in g.answer("remind me in ten minutes to eat").lower() and len(asked) == 1)
ok("advice goes to the AI, whatever words are in it", all(g.answer(q) == "From the AI." for q in ("How do I beat the nightfall this week?", "What is the best loadout for my warlock?")))
with use("fr"): ok("and in French", g.answer("Comment battre le premier boss du Caveau de verre ?") == "From the AI." and "réinitialisation" in g.answer("Quand a lieu la réinitialisation ?"))
k = len(asked); ok("an order to the home is never sent to the AI", "don't know that one" in g.answer("turn off the kitchen lights") and len(asked) == k)
with use("fr"): g.answer("Éteins la lumière du salon"); ok("nor in French", len(asked) == k)
c.update(ha_url="http://h", ha_token="t"); g.assistant.fetch = house("action_done"); ok("the house first", g.answer("is the door locked") == "From the house." and len(asked) == k)
g.assistant.fetch = house("error"); ok("the AI when the house does not know", g.answer("who painted the Mona Lisa") == "From the AI." and g.answer("turn off the kitchen lights") == "From the house.")
ok("no advice in an ordinary question", not any(ADVICE.search(fold(q)) for q in ("when is the weekly reset", "how did my last game go", "Comment s'est passée ma dernière partie ?", "Wie lief mein letztes Spiel?", "¿Cómo fue mi última partida?", "How is my clan?", "Comment va mon clan ?", "How full is my vault?", "Wie geht es meinem Clan?", "Wie viel Glimmer habe ich?")))
journal.knows(c); ok("the key stays out of reports and of the page", "sk-test" not in journal.clean("key sk-test-secret") and "sk-test" not in json.dumps(g.state(True)) and "ai_key" in g.state()["set"])
print("ALL %d PASS" % n)
