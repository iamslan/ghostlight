"""python test_destiny.py   (no network: Bungie is played by a small table)"""
import http.client, re, random, urllib.request
from datetime import datetime, timedelta
from destiny import *
D = lambda *a: datetime(*a, tzinfo=UTC); n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name)
wed = D(2026, 12, 30, 16, 0)
ok("weekly reset", weekly_reset(wed) == D(2027, 1, 5, 17) and weekly_reset(D(2027, 1, 5, 17)) == D(2027, 1, 12, 17) and weekly_reset(D(2027, 1, 5, 16, 59, 59)) == D(2027, 1, 5, 17))
ok("daily reset", daily_reset(wed) == D(2026, 12, 30, 17) and daily_reset(D(2026, 12, 30, 17)) == D(2026, 12, 31, 17))
ok("Xur", xur(wed) == (False, D(2027, 1, 1, 17)) and xur(D(2027, 1, 1, 17)) == (True, D(2027, 1, 5, 17)) and xur(D(2027, 1, 5, 16)) == (True, D(2027, 1, 5, 17)) and xur(D(2027, 1, 5, 17)) == (False, D(2027, 1, 8, 17)))
ok("spoken durations", [until(wed + timedelta(minutes=m), wed) for m in (0, 1, 61, 120, 1440, 1500, 3000)] == ["in 1 minute", "in 1 minute", "in 1 hour and 1 minute", "in 2 hours", "in 1 day", "in 1 day and 1 hour", "in 2 days and 2 hours"])
T = {"/Destiny2/Vendors/?components=402": {"sales": {"data": {str(XUR): {"saleItems": {"1": {"itemHash": 11}, "2": {"itemHash": 12}, "3": {"itemHash": 13}}}}}},
     "/Destiny2/Milestones/": {str(NIGHTFALL): {"activities": [{"activityHash": 21}]}}, "/Destiny2/Manifest/DestinyActivityDefinition/21/": {"displayProperties": {"name": "Nightfall", "description": "The Glass Gate"}},
     "/Destiny2/SearchDestinyPlayerByBungieName/-1/": [{"membershipType": 3, "membershipId": "99", "crossSaveOverride": 0}],
     "/Destiny2/3/Profile/99/?components=200": {"characters": {"data": {"a": {"classType": 1, "light": 450, "minutesPlayedTotal": "6000", "dateLastPlayed": "2026-12-01"}, "b": {"classType": 0, "light": 400, "minutesPlayedTotal": "600", "dateLastPlayed": "2026-11-01"}}}}}
for h, name, tier in ((11, "Test Cannon", 6), (12, "Test Coin", 5), (13, "Test Helm", 6)): T["/Destiny2/Manifest/DestinyInventoryItemDefinition/%d/" % h] = {"displayProperties": {"name": name}, "inventory": {"tierType": tier}, "itemType": 2}
calls = []
def fetch(path, body): calls.append(path); return {"ErrorCode": 1, "Response": T[path]}
fri = D(2027, 1, 2, 12); d = Destiny("k", "Someone#0042", fetch, lambda: fri)
ok("Xur's wares", d.answer("What is Xûr selling?").endswith("He is selling Test Cannon and Test Helm."))
ok("Nightfall", d.answer("what's the nightfall") == "This week's Nightfall is The Glass Gate.")
ok("power", d.answer("What's my power?") == "Your Hunter is at 450 power." and d.answer("power of my titan") == "Your Titan is at 400 power.")
ok("a home command is not captured by 'power'", d.answer("turn off the power strip").startswith(UNKNOWN))
ok("home commands are handed onward", all(d.answer(x).startswith(UNKNOWN) for x in
    ("turn off the power strip", "reset the router", "set the thermostat to 20", "lock the front door", "help me turn on the lights", "dim the bedroom lights", "restart the modem")))
ok("Destiny questions still answer", not any(d.answer(x).startswith(UNKNOWN) for x in
    ("when is the weekly reset", "what's my power", "is Xur here", "what's the nightfall", "how many hours have I played")))
ok("hours", "110 hours" in d.answer("how many hours have I played"))
c = len(calls); d.answer("what is xur selling"); ok("answers are kept", len(calls) == c)
no = Destiny(now=lambda: wed)
ok("without a key", "Bungie key" in no.answer("what's the nightfall?") and no.answer("when is the weekly reset?").startswith("The weekly reset is in 6 days and 1 hour") and "arrives in 2 days" in no.answer("is xur here"))
def broken(code): return lambda p, b: {"ErrorCode": code, "Message": "x"}
ok("Bungie trouble", Destiny("k", "", broken(5), lambda: wed).answer("nightfall") == "Bungie is doing maintenance." and "key" in Destiny("k", "", broken(2101), lambda: wed).answer("nightfall"))
def off(p, b): raise TimeoutError("slow")
ok("no network", Destiny("k", "", off, lambda: wed).answer("nightfall") == "I can't reach Bungie right now." and Destiny("k", "A#1", lambda p, b: {"ErrorCode": 1, "Response": {}}, lambda: wed).answer("my power") != "")
# a reply that drops mid-body (IncompleteRead) is a network error, not an uncaught crash
class CutResp:
    def read(self, n=0): raise http.client.IncompleteRead(b"half")
_save_open = urllib.request.urlopen; urllib.request.urlopen = lambda *a, **k: CutResp()
try:
    b = Bungie("k", "x")
    try: b._fetch("/x/", None); cut = "no error"
    except OSError: cut = "network"
    except Exception as e: cut = type(e).__name__
finally: urllib.request.urlopen = _save_open
ok("a cut-off reply is a network error, not a crash", cut == "network")
ok("news once", no.news(D(2027, 1, 5, 16, 59), D(2027, 1, 5, 17, 0, 1)) == ["The weekly reset is here, Guardian. New challenges are waiting."] and no.news(D(2027, 1, 5, 17, 0, 1), D(2027, 1, 5, 17, 5)) == [] and "Xûr" in no.news(D(2027, 1, 1, 16, 59), D(2027, 1, 1, 17))[0] and len(no.news(D(2027, 1, 5, 15, 59), D(2027, 1, 5, 16))) == 1)
# the week, the career and the legends
M = "/Destiny2/Manifest/Destiny%sDefinition/%s/"; named = lambda n: {"displayProperties": {"name": n}}
T["/Destiny2/Milestones/"].update({"31": {"activities": [{"activityHash": 1, "challengeObjectiveHashes": [5]}]}, "32": {"activities": [{"activityHash": 2, "challengeObjectiveHashes": []}]}, "33": {}})
T.update({M % ("Milestone", NIGHTFALL): named("Nightfall"), M % ("Milestone", 31): named("Test Raid"), M % ("Milestone", 32): named("Old Raid"), M % ("Milestone", 33): named("Trials of Osiris"), "/Settings/": {"destiny2CoreSettings": {"currentSeasonHash": 7}}, M % ("Season", 7): named("Season of Tests"), M % ("GuardianRank", 2): named("Explorer"),
    "/Destiny2/3/Profile/99/?components=100": {"profile": {"data": {"currentGuardianRank": 2, "lifetimeHighestGuardianRank": 6}}}, "/Destiny2/3/Profile/99/?components=900": {"profileRecords": {"data": {"activeScore": 10, "lifetimeScore": 50}}},
    "/GroupV2/User/3/99/0/1/": {"results": [{"group": {"groupId": "8", "name": "The Testers", "memberCount": 3}}]}, "/GroupV2/8/Members/": {"results": [{"isOnline": True}, {"isOnline": False}, {"isOnline": True}]},
    "/Destiny2/3/Account/99/Character/0/Stats/?modes=4,82": {"raid": {"allTime": {"activitiesCleared": {"basic": {"value": 12.0}}}}, "dungeon": {}},
    "/Destiny2/3/Account/99/Stats/": {"mergedAllCharacters": {"results": {"allPvE": {"allTime": {k: {"basic": {"value": v}} for k, v in {"kills": 100, "deaths": 4, "weaponKillsHandCannon": 60, "weaponKillsBow": 5}.items()}}, "allPvP": {"allTime": {k: {"basic": {"value": v}} for k, v in {"kills": 10, "deaths": 20, "activitiesEntered": 9, "activitiesWon": 3, "killsDeathsRatio": .5}.items()}}}}},
    "/Destiny2/Manifest/": {"jsonWorldComponentContentPaths": {"en": {"DestinyLoreDefinition": "/lore"}}}})
for q, a in (("what season is it", "We are in Season of Tests."), ("Which raids have a challenge this week?", "This week there is a challenge in Test Raid."), ("is Trials on?", "Yes, Trials of Osiris is on."), ("Is Iron Banner on?", "I don't see Iron Banner this week."), ("What is my Guardian rank?", "You are Guardian Rank 2, Explorer. Your best ever is rank 6."),
             ("my triumph score", "Your triumph score is 10, and 50 over your whole life."), ("How is my clan?", "Your clan is The Testers. 2 of its 3 members are online."), ("how many raids have I finished", "Raids finished: 12. Dungeons finished: 0."),
             ("What are my career stats?", "You have defeated 110 enemies and died 24 times. I brought you back every time. You do your best work with the hand cannon."), ("my crucible record", "In the Crucible you won 3 of 9 matches, with 0.5 kills for every death.")): got = d.answer(q); ok(q + " " + got, got == a)
loads = []; d.api.load = lambda p: loads.append(p) or {"1": {"displayProperties": {"name": "The Gjallarhorn", "description": "A long tale about wolves, rockets and a very loud Guardian. " * 30}}, "2": {"displayProperties": {"name": "Thorn", "description": "Once it was a rose, and a good man carried it into the dark."}}}
ok("a legend", d.answer("Tell me the legend of Thorn?") == "Thorn. Once it was a rose, and a good man carried it into the dark.")
ok("a name heard wrong, a long text cut at a sentence", (lambda s: s.startswith("The Gjallarhorn. A long") and s.endswith("loud Guardian. There is more to it, for another day.") and len(s) < 900)(d.answer("the story of gallarhorn")) and len(loads) == 1)
ok("no legend for what has none", d.answer("the lore of my toaster").startswith(UNKNOWN) and d.answer("tell me about quantum physics").startswith(UNKNOWN) and "Xûr" in d.answer("tell me about Xur"))
first, again_ = d.arrivals(), d.arrivals(); T["/Destiny2/Milestones/"]["34"] = {}; T[M % ("Milestone", 34)] = named("Iron Banner: Test"); ok("an event is announced once, and not at the start", (first, again_, d.arrivals(), d.arrivals()) == ([], [], ["Iron Banner: Test has begun, Guardian."], []))
T["/Destiny2/3/Profile/99/?components=100"] = {"profile": {}}; d.api.kept.clear(); ok("a hidden profile says so", "privacy" in d.answer("my guardian rank"))
T["/GroupV2/User/3/99/0/1/"] = {"results": []}; ok("no clan", "not in a clan" in d.answer("my clan"))
ok("home orders still go home", d.answer("turn off the vault light").startswith(UNKNOWN))
R = random.Random(1)
for i in range(500): assert d.answer("".join(chr(R.choice((R.randrange(32, 127), R.randrange(0x250), 0x1F47B))) for _ in range(R.randrange(60))))
ok("500 random questions", True); print("ALL %d PASS" % n)
