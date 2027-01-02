"""python test_gear.py   (no Bungie: a table plays the game)"""
import json, os, re
from datetime import datetime, timedelta, timezone
from companion import LOST_ITEMS, ORBIT, SLOTS, VAULT, Companion
from destiny import Bungie
from evening import Evening
from gear import ARMOR, Gear
from tongue import LANGS, understand, use
n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name, flush=True)
K, E, P = SLOTS
# hash: names, slot, class, exotic
WORLD = {1: ("Rusty Rifle", K, 3, 0), 2: ("Fine Rifle", K, 3, 0), 3: ("Thorn", K, 3, 1), 4: ("Plain Pistol", E, 3, 0), 5: ("Bright Bow", E, 3, 0), 6: ("Old Rocket", P, 3, 0), 7: ("Gjallarhorn", P, 3, 1),
         10: ("Hunter Hood", ARMOR[0], 1, 0), 11: ("Titan Helm", ARMOR[0], 0, 0), 12: ("Better Hood", ARMOR[0], 1, 0)}
FR = {3: "Chardon", 2: "Beau fusil"}
class World:
    """a is the Hunter in play, b a Titan"""
    def __init__(self, *things): self.things = {str(i): {"id": str(i), "hash": h, "power": p, "at": at, "worn": w, **(x[0] if x else {})} for i, (h, p, at, w, *x) in enumerate(things, 1)}; self.sent, self.h, self.refuse = [], ORBIT, None
    def __call__(self, path, body):
        good = lambda r: {"ErrorCode": 1, "Response": r}
        if "SearchDestinyPlayer" in path: return good([{"membershipType": 3, "membershipId": "99", "crossSaveOverride": 0}])
        if path.endswith("/Manifest/"): return good({"jsonWorldComponentContentPaths": {l: {"DestinyInventoryItemLiteDefinition": "/" + l} for l in LANGS}})
        if "ActivityDefinition/" in path: return good({"activityModeTypes": [40] if "/3/" in path else [4]})
        if "TransferItem" in path:
            if self.refuse == "move": return {"ErrorCode": 1642, "Message": "full"}
            t = self.things[body["itemId"]]; assert not t["worn"] and t["hash"] == body["itemReferenceHash"] and body["membershipType"] == 3
            assert t["at"] == (body["characterId"] if body["transferToVault"] else "vault"); self.sent.append(("vault" if body["transferToVault"] else body["characterId"], body["itemId"]))
            t["at"] = "vault" if body["transferToVault"] else body["characterId"]
            assert sum(x["at"] == "a" and not x["worn"] and WORLD[x["hash"]][1] == WORLD[t["hash"]][1] for x in self.things.values()) <= 9; return good(0)
        if "EquipItems" in path:
            out = []
            for i in body["itemIds"]:
                t = self.things[i]; slot, ex = WORLD[t["hash"]][1], WORLD[t["hash"]][3]; mine = [x for x in self.things.values() if x["at"] == body["characterId"] and x["worn"]]
                good_ = t["at"] == body["characterId"] and not (ex and any(WORLD[x["hash"]][3] and WORLD[x["hash"]][1] != slot and (WORLD[x["hash"]][1] in SLOTS) == (slot in SLOTS) for x in mine))
                if good_:
                    for x in mine:
                        if WORLD[x["hash"]][1] == slot: x["worn"] = False
                    t["worn"] = True
                out.append({"itemInstanceId": i, "equipStatus": 1 if good_ else 1641})
            self.sent.append(("equip", *body["itemIds"])); return good({"equipResults": out})
        item = lambda t: {"itemInstanceId": t["id"], "itemHash": t["hash"], "bucketHash": VAULT if t["at"] == "vault" else LOST_ITEMS if t.get("lost") else WORLD[t["hash"]][1], "transferStatus": 2 if t.get("fixed") else int(t["worn"])}
        on = lambda at, worn: [item(t) for t in self.things.values() if t["at"] == at and t["worn"] == worn]
        return good({"characters": {"data": {"a": {"classType": 1, "dateLastPlayed": "2"}, "b": {"classType": 0, "dateLastPlayed": "1"}}}, "characterActivities": {"data": {"a": {"dateActivityStarted": "2", "currentActivityHash": self.h}, "b": {"dateActivityStarted": "1"}}},
                     "profileInventory": {"data": {"items": on("vault", False) + [{"itemHash": 1, "bucketHash": 5}]}}, "characterInventories": {"data": {c: {"items": on(c, False)} for c in "ab"}}, "characterEquipment": {"data": {c: {"items": on(c, True)} for c in "ab"}},
                     "itemComponents": {"instances": {"data": {t["id"]: {"primaryStat": {"value": t["power"]}, "cannotEquipReason": 8 if t.get("barred") else 0} for t in self.things.values()}}}})
class In: signed_in = True
def make(w, signed=True):
    api = Bungie("k", "Me#0001", w); api.load = lambda path: {str(h): {"itemType": 3 if s in SLOTS else 2, "classType": c, "displayProperties": {"name": FR.get(h, nm) if path == "/fr" else nm}, "inventory": {"bucketTypeHash": s, "tierType": 6 if x else 5}} for h, (nm, s, c, x) in WORLD.items()}
    now = [0]; g = Gear(Companion(api, In() if signed else type("Out", (), {"signed_in": False})()), lambda: now[0], 0); g.now = now; return g
worn = lambda w: {t["hash"] for t in w.things.values() if t["at"] == "a" and t["worn"]}
BASE = [(1, 100, "a", True), (4, 100, "a", True), (6, 100, "a", True), (10, 100, "a", True), (11, 500, "b", True)]

w = World(*BASE, (2, 300, "vault", False), (5, 200, "b", False), (12, 250, "a", False), (11, 400, "vault", False)); g = make(w); a = g.answer("equip my strongest gear")
ok("the strongest from the vault, another Guardian and the pocket", worn(w) == {2, 5, 6, 12} and "Fine Rifle" in a and "from 100 to 212 power" in a); ok("another class's armour stays", ("a", "9") not in w.sent)
ok("nothing left to do", g.answer("equip my strongest gear") == "You already wear the strongest you have.")
w = World(*BASE, (2, 300, "vault", False), (12, 250, "a", False)); make(w).answer("equip my strongest weapons"); ok("weapons only", worn(w) == {2, 4, 6, 10})
w = World(*BASE, (2, 300, "vault", False), (12, 250, "a", False)); make(w).answer("equip my strongest armor"); ok("armour only", worn(w) == {1, 4, 6, 12})
w = World((3, 100, "a", True), (4, 100, "a", True), (6, 100, "a", True), (2, 110, "a", False), (7, 300, "vault", False)); g = make(w); a = g.answer("equip my strongest weapons"); ok("one exotic only, the old one makes room", worn(w) == {2, 4, 7})
w = World((3, 100, "a", True), (4, 100, "a", True), (6, 100, "a", True), (2, 110, "a", False), (7, 300, "vault", False), (5, 200, "a", False)); make(w).answer("equip my strongest gear but keep my exotic"); ok("keeps the exotic", worn(w) == {3, 5, 6})
w = World((3, 100, "a", True), (4, 100, "a", True), (7, 300, "vault", False)); make(w).answer("equip my strongest weapons"); ok("no gap when a slot holds only exotics", worn(w) == {3, 4})
w = World(*BASE, (2, 900, "a", False, {"barred": True}), (5, 900, "a", False, {"lost": True})); ok("not what is barred or at the postmaster", make(w).answer("equip my strongest weapons").startswith("You already"))
w = World(*BASE, *[(1, 10 + i, "a", False) for i in range(9)], (2, 300, "vault", False)); make(w).answer("equip my strongest weapons"); ok("a full pocket: the weakest goes to the vault", worn(w) == {2, 4, 6, 10} and w.sent[0] == ("vault", "6"))
w = World(*BASE, (2, 300, "vault", False)); w.h = 9; ok("not in a fight", "orbit" in make(w).answer("equip my strongest gear") and not w.sent); w.h = 3; make(w).answer("equip my strongest gear"); ok("in the Tower", 2 in worn(w))
w = World(*BASE, (2, 300, "vault", False)); w.refuse = "move"; ok("Bungie refuses", "no room" in make(w).answer("equip my strongest gear") and worn(w) == {1, 4, 6, 10})
# finding
w = World(*BASE, (3, 200, "vault", False)); g = make(w); ok("in the vault", g.answer("where is my Thorn?") == "Thorn is in your vault, at 200 power. Shall I bring it?" and not w.sent); ok("yes", g.answer("yes please") == "Thorn is with you now." and w.sent == [("a", "6")])
ok("a yes counts once", g.answer("yes") is None); ok("with you", g.answer("where is the thorn") == "You have Thorn with you.")
w = World(*BASE, (3, 200, "b", False)); g = make(w); ok("another Guardian", "Titan" in g.answer("where's my thorn")); ok("another question is no yes", g.answer("ok what is my power") is None and g.answer("yes") is None and not w.sent)
g.answer("where is my thorn"); ok("no", "stays" in g.answer("no thanks") and g.answer("yes") is None); g.answer("where is my thorn"); g.now[0] = 200; ok("too late for a yes", g.answer("yes") is None and not w.sent)
ok("bring it at once", g.answer("bring me my thorn please") == "Thorn is with you now." and w.sent == [("vault", "6"), ("a", "6")])
w = World(*BASE, (3, 200, "b", True)); g = make(w); ok("worn by another", "can't take it" in g.answer("bring me my thorn") and not w.sent)
w = World(*BASE, (3, 200, "b", False, {"lost": True})); ok("at the postmaster", "postmaster" in make(w).answer("where is my thorn")); g = make(World(*BASE))
ok("not owned", g.answer("where is my gjallarhorn") == "You don't have Gjallarhorn." and g.answer("where is my gjalarhorn") == "You don't have Gjallarhorn."); ok("other questions pass", all(g.answer(q) is None for q in ("where is xur", "where am i", "where is my clan", "give me my stats", "what is my power", "equip loadout 2")))
g = make(World(*BASE), False); ok("signed out", "sign in" in g.answer("where is my thorn") and "sign in" in g.answer("equip my strongest gear") and g.answer("where is my umbrella") is None)
with use("fr"):
    w = World(*BASE, (3, 200, "vault", False)); g = make(w); q = "Où est mon Chardon ?"; a = g.answer(understand("fr", q), q); ok("in French", "Chardon est dans votre coffre" in a); ok("the English name too", "Chardon" in g.answer("where is my thorn")); ok("oui", "sur vous" in g.answer(understand("fr", "Oui, vas-y"), "Oui, vas-y"))
for l, q, e in (("fr", "Équipe ce que j'ai de plus puissant", "equip my strongest gear"), ("fr", "Équipe mes meilleures armes", "equip my strongest weapons"), ("fr", "Mets ma meilleure armure mais garde mon exotique", "equip my strongest armor but keep my exotic"), ("de", "Leg meine stärkste Ausrüstung an", "equip my strongest gear"), ("es", "Equipa lo más potente que tengo", "equip my strongest gear"),
                ("fr", "Apporte-moi mon Chardon", "bring me my Chardon"), ("de", "Wo ist mein Gjallarhorn?", "where is my Gjallarhorn"), ("de", "Bring mir meine Dorn", "bring me my Dorn"), ("es", "¿Dónde está mi Gjallarhorn?", "where is my Gjallarhorn"), ("es", "Tráeme mi Espino", "bring me my Espino"),
                ("fr", "Comment était ma session ?", "how was my session"), ("de", "Wie war meine Sitzung?", "how was my session"), ("es", "¿Cómo fue mi sesión?", "how was my session")): r = understand(l, q); ok("%s: %s" % (l, q), r == e or print(r))
class Shut(World):
    def __call__(self, path, body): r = super().__call__(path, body); isinstance(r["Response"], dict) and "profileInventory" in r["Response"] and r["Response"].update(profileInventory={"privacy": 2}); return r
try: make(Shut(*BASE)).answer("where is my thorn"); ok("Bungie hides the vault", False)
except LookupError as e: ok("Bungie hides the vault", "sign in" in str(e))
for q in ("Comment s'est passée ma dernière partie ?", "Quelles armes je porte ?", "Où est Xûr ?", "Où suis-je ?"): ok("fr, another question: " + q, not understand("fr", q).startswith(("bring me", "equip my strongest", "where is my")))
# the evening
T0 = datetime(2027, 1, 5, 20, 0, tzinfo=timezone.utc); at = lambda m: T0 + timedelta(minutes=m); iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
game = lambda m, long=600, modes=(5,), **v: {"period": iso(at(m)), "activityDetails": {"modes": list(modes)}, "values": {k: {"basic": {"value": x}} for k, x in {"activityDurationSeconds": long, **v}.items()}}
class Played:
    where, owed = None, None
    def __init__(self): self.h = []; self.api = self
    def me(self): return 3, "99"
    def profile(self, *_, **k): return {}
    def last(self, p): return "a"
    def ask(self, path, body=None, fresh=False): return {"activities": self.h}
class Steps:
    rank, done = 2, ()
    def steps(self, fresh=False): return {"rank": self.rank, "steps": [{"id": i, "name": x, "done": i in self.done} for i, x in enumerate(("Meet Ikora", "Win a match", "Open a chest"))]}
c, s = Played(), Steps(); e = Evening(c, s); ok("nothing played, nothing said", e.tick(at(0)) == [] and e.tick(at(10)) == [])
c.where = "orbit"; e.tick(at(0)); c.h = [game(30, kills=10, deaths=2, standing=0), game(10, kills=5, deaths=1, standing=1), game(-300, kills=99)]; s.done = (0,); c.where = None
ok("waits a little", e.tick(at(41)) == [] and e.tick(at(43)) == []); r = e.tick(at(45)); ok("the summary", r == ["Your session lasted 30 minutes. Activities: 2. Crucible matches won: 1 of 2. 15 kills, 3 deaths. Done: Meet Ikora. Next time: Win a match."] or print(r)); ok("said once", e.tick(at(46)) == [] and e.tick(at(60)) == [])
c.where = "orbit"; e.tick(at(61)); c.where = None; e.tick(at(62)); ok("no new game, no new summary", e.tick(at(66)) == [])
c.where = "orbit"; e.tick(at(70)); c.h.insert(0, game(72, 300)); c.where = None; e.tick(at(78)); ok("one short game is no evening", e.tick(at(82)) == [])
ok("on request", e.answer("how was my session").startswith("Your session lasted") and e.answer("what is my power") is None); c.h = []; ok("no games", "no game" in e.answer("how was my session"))
c.h = [game(200, 3000)]; c.where = "orbit"; e.tick(at(200)); c.where = None; s.rank = 3; e.tick(at(251)); r = e.tick(at(255)); ok("a new rank", "You reached Guardian Rank 3." in r[0] or print(r))
print("ALL %d GEAR TESTS PASS" % n)
