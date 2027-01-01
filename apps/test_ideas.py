"""python test_ideas.py   (no Bungie, no Twitch, no Home Assistant, no sound: all are played by small stand-ins)"""
import json, os, tempfile, threading, time
from datetime import datetime, timedelta, timezone
from assistant import Assistant
from companion import *
from desk import Desk
from destiny import Bungie
from fakeghost import FakeGhost
from gamesound import Mixer
from ghostclient import Ghost
import server as S, twitch as TW
n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name, flush=True)
def until(f, t=10):
    end = time.monotonic() + t
    while time.monotonic() < end and not f(): time.sleep(0.03)
    return bool(f())
U = timezone.utc; T0 = datetime(2027, 1, 5, 20, 0, tzinfo=U); iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")

# --- the game, played by a table
class Game:
    def __init__(self): self.h, self.began, self.items, self.rewards, self.history, self.sent, self.refuse, self.friends = 0, T0, [], [], [], [], False, []
    def __call__(self, path, body):
        if "SearchDestinyPlayer" in path: r = [{"membershipType": 3, "membershipId": "99", "crossSaveOverride": 0}]
        elif "/Profile/" in path:
            r = {"responseMintedTimestamp": iso(T0), "characters": {"data": {"a": {"classType": 1, "dateLastPlayed": iso(T0)}, "b": {"classType": 0, "dateLastPlayed": "2026-01-01T00:00:00Z"}}},
                 "characterActivities": {"data": {"b": {"dateActivityStarted": "2026-01-01T00:00:00Z", "currentActivityHash": 0}, "a": {"dateActivityStarted": iso(self.began), "currentActivityHash": self.h}}},
                 "characterInventories": {"data": {"a": {"items": self.items}}}, "characterProgressions": {"data": {"a": {"milestones": {"1": {"rewards": [{"entries": self.rewards}]}}}}},
                 "characterLoadouts": {"data": {"a": {"loadouts": [{"nameHash": 71}, {"nameHash": 0xFFFFFFFF}, {"nameHash": 72}]}}}}
        elif "ActivityDefinition/1/" in path: r = {"displayProperties": {"name": "The Glass Vault: Normal"}, "activityModeTypes": [4, 7]}
        elif "ActivityDefinition/2/" in path: r = {"displayProperties": {"name": "Control"}, "activityModeTypes": [5]}
        elif "ActivityDefinition/3/" in path: r = {"displayProperties": {"name": "The Tower"}, "activityModeTypes": [40]}
        elif "LoadoutName" in path: r = {"name": {"71": "Raid", "72": "PvP"}[path.rstrip("/")[-2:]]}
        elif "Stats/Activities" in path: r = {"activities": self.history} if self.history else {}
        elif "EquipLoadout" in path:
            if self.refuse: return {"ErrorCode": 1663, "Message": "no"}
            self.sent.append(body); r = 0
        elif "Friends" in path: r = {"friends": self.friends}
        else: raise KeyError(path)
        return {"ErrorCode": 1, "Response": r}
    def report(self, began, modes=(4,), **v): self.history = [{"period": iso(began), "activityDetails": {"modes": list(modes)}, "values": {k: {"basic": {"value": x}} for k, x in v.items()}}]
conf = lambda **k: {"bungie_key": "k", "bungie_client": "1", "bungie_secret": "s", "bungie_pass": {}, "reminders": [], "raid_nights": [], **k}
g = Game(); cf = conf(); acc = Account(cf); co = Companion(Bungie("k", "Me#0001", g), acc); at = lambda m: T0 + timedelta(minutes=m)
ok("not playing: silent", co.look(at(0)) == [] and co.show is None and co.lag == 0)
g.h, g.began = ORBIT, at(1); ok("orbit", co.look(at(1)) == [] and co.show == "orbit")
g.h, g.began = 1, at(2); r = co.look(at(2)); ok("arrives in a raid", len(r) == 1 and r[0].startswith("The Glass Vault.") and co.show == "raid" and co.look(at(3)) == [])
g.report(at(-60), kills=1, completed=1); g.h, g.began = ORBIT, at(40); ok("waits for the right report", co.look(at(40)) == [])
g.report(at(2), kills=212, deaths=3, completed=1, activityDurationSeconds=1140); r = co.look(at(41)); ok("debrief", r == ["Done. 19 minutes, 212 kills, 3 deaths. We don't talk about the last one."] and co.look(at(42)) == [])
g.h, g.began = 2, at(50); co.look(at(50)); g.h, g.began = 3, at(60); g.report(at(50), (5, 10), kills=20, deaths=0, completed=1, standing=1, activityDurationSeconds=61); r = co.look(at(60)); ok("a lost match, then the Tower in silence", r == ["We'll get them next time. 1 minute and 1 second, 20 kills, and not a single death. Impressive."] and co.show == "calm")
g.h, g.began = 1, at(70); co.look(at(70)); g.h, g.began = 0, at(80); g.report(at(70), kills=4, completed=0); ok("left early", co.look(at(80)) == ["We left before the end. It will still be there tomorrow. 4 kills."] and co.show is None)
g.h, g.began, g.history = 1, at(90), []; co.look(at(90)); g.h, g.began = ORBIT, at(95); co.look(at(95)); co.look(at(120)); ok("gives up on a report that never comes", co.owed is None)
g.items = [{"bucketHash": LOST_ITEMS}] * 19; g.rewards = [{"earned": True, "redeemed": False}, {"earned": True, "redeemed": True}]; cf["bungie_pass"] = {"access": "A", "until": time.time() + 999, "refresh": "R"}
g.h, g.began = 3, at(130); co.look(at(130)); g.h, g.began = ORBIT, at(131); r = co.look(at(131)); ok("warnings", len(r) == 2 and "19 items" in r[0] and "1 weekly reward " in r[1])
g.h, g.began = 3, at(132); co.look(at(132)); g.h, g.began = ORBIT, at(133); ok("warnings are not repeated", co.look(at(133)) == [])
ok("loadout by name and number", "Raid" in co.answer("put on my raid loadout") and "3, PvP," in co.answer("equip loadout three") and g.sent == [{"loadoutIndex": i, "characterId": "a", "membershipType": 3} for i in (0, 2)])
ok("unknown loadout", co.answer("equip loadout 2") == "I know these loadouts: number 1, Raid and number 3, PvP."); g.refuse, g.h = True, 1; ok("loadout in a fight", "orbit" in co.answer("equip loadout 1"))
g.friends = [{"bungieGlobalDisplayName": "Ana", "onlineStatus": 1}, {"bungieGlobalDisplayName": "Zed", "onlineStatus": 0}]; ok("friends", co.answer("who is online?") == "1 friend is online: Ana." and co.answer("is xur here") is None)
# what the signed-in player owns
import urllib.parse
own = {"200,201,202": {"characters": {"data": {"c": {"dateLastPlayed": "2"}, "b": {"dateLastPlayed": "1"}}}, "characterInventories": {"data": {"c": {"items": [{"bucketHash": LOST_ITEMS}] * 3}}}, "characterProgressions": {"data": {"c": {"milestones": {"1": {"rewards": [{"entries": [{"earned": True, "redeemed": False}]}]}}}}}},
       "103": {"profileCurrencies": {"data": {"items": [{"itemHash": GLIMMER, "quantity": 70}, {"itemHash": DUST, "quantity": 5}]}}}, "102": {"profileInventory": {"data": {"items": [{"bucketHash": VAULT}] * 4 + [{"bucketHash": 1}]}}}, "1000": {"profileTransitoryData": {}},
       "200": {"characters": {"data": {"c": {"dateLastPlayed": "2"}}}}, "200,205": {"characters": {"data": {"c": {"dateLastPlayed": "2"}}}, "characterEquipment": {"data": {"c": {"items": [{"bucketHash": SLOTS[1], "itemHash": 2}, {"bucketHash": SLOTS[0], "itemHash": 1}, {"bucketHash": 5, "itemHash": 9}]}}}}}
def owns(p, b):
    if "Search" in p: r = [{"membershipType": 3, "membershipId": "9"}]
    elif "components=" in p: r = own[p.split("components=")[1]]
    elif "InventoryBucket" in p: r = {"itemCount": 700}
    elif "Activities" in p: r = {"activities": [{"period": "2026-12-01T00:00:00Z", "activityDetails": {"referenceId": 3, "modes": [4]}, "values": {k: {"basic": {"value": v}} for k, v in {"completed": 1, "kills": 30, "deaths": 1, "activityDurationSeconds": 3600}.items()}}]}
    else: r = {"displayProperties": {"name": {"1": "Alpha", "2": "Beta", "3": "Test Raid: Standard"}[p.split("/")[-2]]}}
    return {"ErrorCode": 1, "Response": r}
class In: signed_in = True
mine = Companion(Bungie("k", "Me#0001", owns), In()); out_ = Companion(Bungie("k", "Me#0001", owns), type("Out", (), {"signed_in": False})())
for q, a in (("what is at my postmaster", "Your postmaster holds 3 items. There is room for twenty-one."), ("any weekly rewards waiting for me", "You have 1 weekly reward waiting at the Tower."), ("how full is my vault", "Your vault holds 4 of 700 items."), ("how much glimmer do i have", "You have 70 glimmer and 5 bright dust."),
             ("who is in my fireteam", "It's just you and me, Guardian."), ("what weapons do i carry", "You carry Alpha and Beta."), ("how did my last game go", "Test Raid. Done. 1 hour, 30 kills, 1 death. You can't blame me for that one.")): got = mine.answer(q); ok("owns: " + q + " " + str(got), got == a)
ok("signing in is asked for", "sign in" in out_.answer("how full is my vault") and out_.answer("how do I beat Vault of Glass") is None and mine.answer("what is the weather") is None)
# news for the quiet moments
import tongue
fri = datetime(2027, 1, 1, 12, tzinfo=timezone.utc); ago = lambda **k: iso(fri - timedelta(**k)); full = {"characters": {"data": {"c": {"dateLastPlayed": ago(hours=1), "classType": 0}, "b": {"dateLastPlayed": ago(days=40), "classType": 2}}}, "characterInventories": {"data": {"c": {"items": [{"bucketHash": LOST_ITEMS}] * 19}}}, "characterProgressions": own["200,201,202"]["characterProgressions"]}
def busy(p, b): return {"ErrorCode": 1, "Response": full if "components=200,201,202" in p else {"activities": [{"period": ago(hours=h), "values": {"kills": {"basic": {"value": k}}}} for h, k in ((1, 12), (2, 9))]} if "mode=5" in p else [{"membershipType": 3, "membershipId": "9"}]}
nc = Companion(Bungie("k", "Me#0001", busy), In()); got = nc.notes(fri); print("     ", got)
ok("news from the game", sorted(got.values()) == sorted(["You haven't played your Warlock in 40 days.", "You have 1 weekly reward waiting at the Tower.", "Your postmaster only has room for 2 items.", "12 kills in your last Crucible match. Better than the one before."]))
for l in ("fr", "de", "es"):
    with tongue.use(l): x = nc.notes(fri); print("     ", list(x.values())); ok("news in " + l, len(x) == 4 and not set(x.values()) & set(got.values()))
def dead(p, b): raise OSError("no network")
off = Companion(Bungie("k", "Me#0001", dead), In()); ok("no network, no news", off.notes(fri) == {}); mon = datetime(2027, 1, 4, 20, tzinfo=timezone.utc); ok("Xur leaves soon", off.notes(mon) == {"xur": "Xûr leaves in 21 hours."}); off.since = fri - timedelta(hours=3, minutes=5)
ok("a break after three hours", off.notes(fri) == {"pause": "You've been playing for more than 3 hours, Guardian. Take a break."})
hidden = Companion(Bungie("k", "Me#0001", lambda p, b: {"ErrorCode": 1, "Response": [{"membershipType": 3, "membershipId": "9"}] if "Search" in p else {}}), acc)
try: hidden.look(T0); ok("hidden profile", False)
except LookupError as e: ok("hidden profile", "privacy" in str(e))
# a transient Bungie error must not lose an arrival or leave a debrief owed for ever
boom = [True]; g2 = Game()
def flaky(path, body):
    if "ActivityDefinition/1/" in path and boom[0]: boom[0] = False; raise OSError("Bungie hiccup")
    return g2(path, body)
co2 = Companion(Bungie("k", "Me#0001", flaky), Account(conf()))
g2.h, g2.began = ORBIT, at(1); co2.look(at(1)); g2.h, g2.began = 1, at(2)
try: co2.look(at(2)); landed = False
except OSError: landed = True
ok("a failed lookup keeps the old place", landed and co2.where[1] == ORBIT)
r = co2.look(at(3)); ok("the arrival still comes on the next look", r and r[0].startswith("The Glass Vault") and co2.show == "raid")
boom2 = [True]; g3 = Game()
def flaky2(path, body):
    if "Stats/Activities" in path and boom2[0]: raise OSError("Bungie hiccup")
    return g3(path, body)
co3 = Companion(Bungie("k", "Me#0001", flaky2), Account(conf()))
g3.h, g3.began = 1, at(0); co3.look(at(0)); g3.h, g3.began = ORBIT, at(5); co3.look(at(5))
ok("a failing debrief neither crashes nor forgets it is owed", isinstance(co3.look(at(10)), list) and co3.owed is not None)
ok("owing clears once its window passes", co3.look(at(20)) == [] and co3.owed is None)

# --- signing in
posts = []; acc = Account(conf(), post=lambda f: posts.append(f) or {"access_token": "A%d" % len(posts), "expires_in": 3600, "refresh_token": "R%d" % len(posts)}); link = acc.link()
def refused(address):
    try: acc.finish(address); return False
    except ValueError: return True
ok("only the real answer signs in", refused("https://x/?code=1&state=wrong") and refused("nonsense") and not posts); acc.finish("https://localhost/?code=abc&state=" + acc.state); ok("signed in", acc.token() == "A1" and posts[0]["code"] == "abc" and "secret" not in link)
acc.c["bungie_pass"]["until"] = 0; ok("the pass renews itself", acc.token() == "A2" and posts[1] == {"grant_type": "refresh_token", "refresh_token": "R1"}); acc.c["bungie_pass"]["until"] = 0; acc.post = lambda f: {}; ok("a refused pass is forgotten", acc.token() is None and not acc.signed_in)

# --- time keeping
c = conf(); d = Desk(c); L = datetime(2027, 1, 5, 16, 0).astimezone(); m = lambda x: L + timedelta(minutes=x)
d.answer("focus for half an hour", L); ok("focus", d.left(m(15)) == .5 and d.tick(m(29)) == [] and "30 minutes done" in d.tick(m(30))[0] and d.left(m(31)) is None and "Break's over" in d.tick(m(35))[0] and d.focus is None)
ok("reminders", d.answer("Remind me in 10 minutes to check the oven", L) == "I'll remind you at 16:10." and d.answer("remind me at 9 am to run", L) == "I'll remind you tomorrow at 09:00." and d.tick(m(9)) == [] and d.tick(m(10)) == ["Reminder, Guardian: check the oven."] and len(c["reminders"]) == 1)
ok("bad times", "know that time" in d.answer("remind me at 27:00 to x", L) and "When" in d.answer("remind me", L) and d.answer("turn on the kitchen lights", L) is None)
d2 = Desk(conf()); d2.answer("remind me at 18:00 to call Ana", L)
ok("a reminder's own words are not a command", "remind you" in d2.answer("remind me at 18:30 to delete the old reminder", L) and len(d2.c["reminders"]) == 2)
d2.start_focus(L, 25); d2.answer("remind me in 10 minutes to stop the oven timer", L)
ok("'stop the timer' inside a reminder leaves focus alone", d2.focus is not None and len(d2.c["reminders"]) == 3)
r0 = d2.answer("remind me in 0 minutes to stretch", L); ok("no-time reminder is refused, not a crash", isinstance(r0, str) and "remind you" not in r0 and len(d2.c["reminders"]) == 3)
ok("a decimal number of hours is read whole", d2.answer("remind me in 1.5 hours to log off", L) == "I'll remind you at 17:30.")
d2.answer("focus for 1.5 hours", L); ok("a decimal focus length too", d2.focus["minutes"] == 90)
from twitch import Twitch
ok("a channel URL with a trailing slash still works", Twitch("https://twitch.tv/MyStream/", lambda t: None).channel == "mystream")
c["raid_nights"] = [{"day": "tuesday", "time": "21:00"}, {"day": "?", "time": "x"}]; ok("raid night", [d.raid(m(a), m(a - 1)) for a in (269, 270, 271, 300, 301)] == [None, "soon", None, "now", None])

# --- Twitch
P = lambda s: (lambda r: r and r[0])(TW.react(*TW.parse(s)))
ok("Twitch events", P("@msg-id=raid;msg-param-displayName=Ana_B;msg-param-viewerCount=42 :tmi.twitch.tv USERNOTICE #x") == "Incoming! Ana B is raiding with 42 Guardians." and "month 7" in P("@msg-id=resub;display-name=Bo;msg-param-cumulative-months=7 :tmi.twitch.tv USERNOTICE #x :hi") and "100 bits" in P("@bits=100;display-name=Bo :bo!bo@bo PRIVMSG #x :cheer100"))
ok("chat only when asked, and cleaned", P(":bo!b@b PRIVMSG #x :hello") is None and P(":bo!b@b PRIVMSG #x :!ghost look at https://bad.example/x noooooooooo") == "bo says: look at a link nooo" and P(":bo!b@b PRIVMSG #x :!ghost http://a.com") == "bo says: a link")
heard = []; t = TW.Twitch("https://twitch.tv/Some_One", heard.append, pause=99); t.on = True; L1 = TW.parse(":bo!b@b PRIVMSG #x :!ghost hi")
for _ in range(5): t.on_line(*L1)
t.on = False; t.on_line(*L1)
ok("chat cannot flood, and stops when told", heard == ["bo says: hi"] and t.channel == "some_one"); R = __import__("random").Random(2)
for _ in range(3000): TW.react(*TW.parse("".join(R.choice("@:;= !#abPRIVMSGUSERNOTICE\\\n\x00é1") for _ in range(R.randrange(60)))))
ok("3000 broken lines", True)

# --- sound to lights
x = Mixer(); [x.step(.1) for _ in range(40)]; hum = x.step(.1); [x.step(.02) for _ in range(20)]; bang = x.step(1.0); [x.step(0) for _ in range(60)]; dark = x.step(0)
ok("sound to lights", hum["Red light"] == 0 and hum["Inner light"] > .9 and bang["Red light"] == 1 and all(v < .02 for v in dark.values()))

# --- Home Assistant
asked = []; a = Assistant({"ha_url": "http://x", "ha_token": "t", "ha_agent": "conversation.ai"}, lambda b: asked.append(b) or {"conversation_id": "c1", "response": {"speech": {"plain": {"speech": "It is **sunny**.\nSee https://x.y/z"}}}})
ok("the AI answers", a.answer("weather?") == "It is sunny. See a link" and a.answer("tomorrow?") and asked[1]["conversation_id"] == "c1" and asked[0]["agent_id"] == "conversation.ai")
def down(b): raise OSError()
ok("no Home Assistant", "can't reach" in Assistant({"ha_url": "h", "ha_token": "t", "ha_agent": ""}, down).answer("x"))
ok("a strange answer does not crash", Assistant({"ha_url": "h", "ha_token": "t", "ha_agent": ""}, lambda b: ["unexpected"]).answer("x") == "I have no answer to that.")

# --- everything together, on a pretend Ghost
fake = FakeGhost(6055); cfg = S.Config(os.path.join(tempfile.mkdtemp(), "c.json")); cfg.update(ghost="127.0.0.1", port=8753, style="plain", game_lights=True)
class Quick:
    style = "plain"
    gender = "male"; people = {"male": "M1", "female": "F4"}
    def speaks(self): return ["en"]
    def say(self, t, chime=False, lang=None): spoken.append(t); return b"RIFF" + bytes(3000)
spoken = []; app = S.Ghostlight(cfg, lambda h: Ghost(h, 6055), Quick()); srv = S.Server(("127.0.0.1", 8753), S.handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
threading.Thread(target=app.keep_connected, daemon=True).start(); until(lambda: app.ghost); game = Game(); app.destiny.api.fetch = game; app.do("setup", {"bungie_key": "k", "bungie_name": "Me#0001"})
for f in (app.tick, lambda: app.follow(.1)): threading.Thread(target=f, daemon=True).start()
lamps = lambda: {S_: tuple(v) for S_, v in fake.light.items()}; start = lamps()
app.do("settings", {"follow_game": True}); game.h = ORBIT; ok("orbit on the lights", until(lambda: fake.light[1][2] == "Pulse" and not fake.light[2][0]))
game.h, game.began = 1, at(1); ok("the raid: voice and lights", until(lambda: any("Glass Vault" in s for s in spoken)) and until(lambda: fake.light[3][0] and fake.light[3][2] == "Pulse"))
app.do("focus", {"minutes": 30}); ok("focus takes the lights", until(lambda: not fake.light[3][0] and abs(fake.light[2][1] - 1) < .06 and fake.light[2][2] == "None")); app.do("focus", {}); ok("and gives them back to the game", until(lambda: fake.light[3][2] == "Pulse" and fake.light[3][0]))
class Loud:
    def open(self): pass
    def read(self): return .5
app.sound.make = Loud; app.do("settings", {"pc_sound": True}); ok("the PC's sound takes over", until(lambda: app.sound.busy and fake.light[1][1] > .9 and fake.light[1][2] == "None"))
app.do("focus", {"minutes": 30}); ok("the sound waits for the focus timer", until(lambda: not app.sound.busy and abs(fake.light[1][1] - .3) < .01)); app.do("focus", {}); ok("then goes on", until(lambda: app.sound.busy and fake.light[1][1] > .9))
app.do("settings", {"pc_sound": False, "follow_game": False}); ok("everything off: the lights are as before", until(lambda: lamps() == start))
fake.heard.clear(); k = len(spoken); [app.tell("line %d" % i) for i in range(3)]; ok("lines wait for each other", until(lambda: len(fake.heard) == 3) and spoken[k:] == ["line 0", "line 1", "line 2"])
ok("one question box for all", "16" not in app.do("ask", {"text": "stop focusing"})["answer"] and "weekly reset" in app.do("ask", {"text": "when is the weekly reset"})["answer"] and app.do("ask", {"text": "what is a quasar"})["answer"].startswith("I don't know"))
app.assistant.fetch = lambda b: {"response": {"speech": {"plain": {"speech": "A very bright one."}}}}; app.do("setup", {"ha_url": "http://h", "ha_token": "secret-token"}); ok("the rest goes to the AI", app.do("ask", {"text": "what is a quasar"})["answer"] == "A very bright one.")
def far(w, a):
    try: app.do(w, a, False); return False
    except ValueError: return True
ok("keys only from this PC, and never shown", far("setup", {"ha_token": "x"}) and far("signin", {}) and "secret-token" not in json.dumps(app.state()) and "ha_token" in app.state()["set"])
app.stop = True; print("ALL %d PASS" % n)
