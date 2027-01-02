"""python test_guide.py   (no network: Bungie is played by a small table)"""
import os, tempfile
from datetime import datetime, timedelta, timezone
import server, tongue
from companion import Account, Companion
from destiny import Bungie
from guide import ASKS, CHANGED, NEWS, Guide
n = 0
def ok(name, c, more=""):
    global n
    if not c: raise SystemExit("FAIL %s %s" % (name, more))
    n += 1; print("PASS", name)
def name(x, d=""): return {"displayProperties": {"name": x, "description": d}}
M = "/Destiny2/Manifest/Destiny%sDefinition/%d/"
rank, done = 2, {51: False, 52: False, 53: True}
def records(): return {str(h): {"state": 0 if v else 4, "objectives": [{"progress": 1, "completionValue": 3}] if h == 51 else []} for h, v in done.items()}
def fetch(path, body):
    path = path.split("?lc=")[0]
    if "SearchDestinyPlayer" in path: r = [{"membershipType": 3, "membershipId": "99", "crossSaveOverride": 0}]
    elif "/Profile/" in path:
        both = records(); mine = {k: v for k, v in both.items() if k != "52"}
        r = {"profile": {"data": {"currentGuardianRank": rank}}, "profileRecords": {"data": {"records": mine}}, "characters": {"data": {"c": {"classType": 1, "light": 10, "minutesPlayedTotal": "60", "dateLastPlayed": "2027-01-01"}}}, "characterRecords": {"data": {"c": {"records": {"52": both["52"]}}}}}
    else: r = {M % ("GuardianRank", 2): name("Explorer"), M % ("GuardianRank", 3): {**name("Initiate"), "presentationNodeHash": 30}, M % ("GuardianRank", 4): {**name("Scout"), "presentationNodeHash": 30}, M % ("GuardianRank", 11): name("Paragon"),
               M % ("PresentationNode", 30): {**name("3"), "children": {"presentationNodes": [{"presentationNodeHash": 31}], "records": []}}, M % ("PresentationNode", 31): {**name("Ops"), "children": {"presentationNodes": [], "records": [{"recordHash": h} for h in (51, 52, 53, 54)]}},
               M % ("Record", 51): name("Ops Introduction", "Complete three\nactivities [Solo] now."), M % ("Record", 52): name("Second", "Do it."), M % ("Record", 53): name("Old", "Was done."), M % ("Record", 54): name("Hidden", "Not for this player.")}[path]
    return {"ErrorCode": 1, "Response": r}
api = Bungie("k", "Someone#0042", fetch); c = Companion(api, Account({"bungie_pass": {}})); g = Guide(c); s = g.steps()
ok("the steps of the next rank, in the game's order", (s["rank"], s["next"], s["next_name"]) == (2, 3, "Initiate") and [(x["name"], x["done"]) for x in s["steps"]] == [("Ops Introduction", False), ("Second", False), ("Old", True)], s)
ok("a clean text and the count", s["steps"][0]["text"] == "Complete three activities now." and s["steps"][0]["count"] == "1/3", s["steps"][0])
ok("the next step is said", g.answer("What should I do next?") == "Your next step is Ops Introduction. Complete three activities now. You are at 1 of 3. After that, 1 more to Guardian Rank 3.", g.answer("what should i do next"))
ok("what changed", g.answer("what changed") == " ".join(CHANGED)); ok("anything else is not for the guide", all(g.answer(q) is None for q in ("what can you do", "is xur here", "what is the nightfall", "what's my power", "what time is it", "what weapons do i carry", "how did my last game go")))
t = datetime(2027, 1, 2, 20, tzinfo=timezone.utc); c.show = "raid"
ok("silent during an activity", g.watch(t) == []); c.show = "orbit"
ok("in orbit, the next step once", len(g.watch(t)) == 1 and g.watch(t + timedelta(minutes=1)) == [] and g.watch(t + timedelta(minutes=5)) == [])
done[51] = True; l = g.watch(t + timedelta(minutes=10)); ok("a finished step is noticed", l == ["Done: Ops Introduction. Your next step is Second. Do it. It is the last one to Guardian Rank 3."], l)
done[52] = True; l = g.watch(t + timedelta(minutes=20)); ok("all done: claim it in the game", l == ["Done: Second. Every step to Guardian Rank 3 is done. Look at your Guardian Ranks in the game to claim it."], l)
rank = 3; done[52] = False; l = g.watch(t + timedelta(minutes=30)); ok("a new rank", l and l[0].startswith("You reached Guardian Rank 3. Your next step is Second"), l)
rank = 11; ok("the highest rank", g.line(g.steps(fresh=True)).startswith("You have the highest"))
for lang, asks, news in (("en", ("What should I do next?", "what do I do now", "I'm totally lost", "where do I start", "guide me"), "what changed"), ("fr", ("Que dois-je faire maintenant ?", "Je suis perdu", "je suis complètement perdue", "Par où commencer ?", "On fait quoi ce soir ?", "guide-moi"), "Qu'est-ce qui a changé ?"),
                         ("de", ("Was soll ich als Nächstes tun?", "Ich bin verloren", "Wo fange ich an?"), "Was hat sich geändert?"), ("es", ("¿Qué debo hacer ahora?", "Estoy perdido", "¿Por dónde empiezo?"), "¿Qué ha cambiado?")):
    bad = [q for q in asks if not ASKS.search(tongue.understand(lang, q).lower())]; ok("asked in " + lang, not bad and NEWS.search(tongue.understand(lang, news).lower()), bad)
# the page: two things to type, and it says whom it found
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
cfg = server.Config(os.path.join(tempfile.mkdtemp(), "c.json")); app = server.Ghostlight(cfg); app.destiny.api.fetch = fetch
app.do("setup", {"bungie_name": "Someone#0042"})
try: app.do("who", {"lang": "en"}); ok("without a key it says so", False)
except ValueError as e: ok("without a key it says so", "Bungie key" in str(e))
app.do("setup", {"bungie_name": "Someone#0042", "bungie_key": "k"}); ok("the page learns whom it found", app.do("who", {"lang": "fr"}) == {"who": "Chasseur", "power": 10})
ok("and the way ahead", app.do("guide", {"lang": "en"})["next"] is None and len(app.do("guide", {"lang": "en"})["changed"]) == len(CHANGED)); ok("the key stays on the PC", "bungie_key" not in app.state() and app.state()["set"] == ["bungie_key", "bungie_name"])
print("ALL %d PASS" % n)
