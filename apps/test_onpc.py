"""python test_onpc.py   (no network, no registry: finds the Ghost, reconnects, and sets its address)"""
import os, struct, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import discover, server

n = 0
def ok(name, c):
    global n
    if not c: raise SystemExit("FAIL " + name)
    n += 1; print("PASS", name, flush=True)
def until(f, t=5):
    end = time.monotonic() + t
    while time.monotonic() < end and not f(): time.sleep(0.02)
    return bool(f())

# --- the mDNS answer the Ghost sends is parsed for its address, and only private addresses are trusted
def a_record(ip, cls=0x8001):
    name = b"\x0bghost-abc123\x05local\x00"                               # the owner name is skipped; only the 4-byte answer matters
    return name + struct.pack(">HHIH", 1, cls, 120, 4) + bytes(int(x) for x in ip.split("."))
head = struct.pack(">HHHHHH", 0, 0x8400, 0, 1, 0, 0)
ok("mDNS finds the Ghost's address", discover._a_records(head + a_record("192.168.1.50")) == ["192.168.1.50"])
ok("mDNS trusts only private addresses", discover._a_records(head + a_record("8.8.8.8")) == [])
ok("mDNS reads a cache-flush answer too", discover._a_records(head + a_record("10.0.0.7", cls=0x0001)) == ["10.0.0.7"])

# the scanner rejoins the group when this PC's addresses change (moved network, or Wi-Fi came up after a late start)
_real_open, _real_ips = discover._open, discover._local_ips
class DummySock:
    def recvfrom(self, n): raise BlockingIOError()
    def close(self): pass
opens = [0]; addrs = ["1.1.1.1"]
discover._open = lambda svc: (opens.__setitem__(0, opens[0] + 1), DummySock())[1]; discover._local_ips = lambda: list(addrs)
sc = discover.Scanner(); sc.poll(); before = opens[0]; addrs[:] = ["2.2.2.2"]; sc.poll()
ok("the scanner rejoins when the network changes", opens[0] == before + 1)
discover._open, discover._local_ips = _real_open, _real_ips

class Link:
    def __init__(self): self.closed = False; self.info = {"version": "test"}
    def close(self): self.closed = True

class FakeScan:                              # stands in for discover.Scanner: hands back fixed addresses, never touches the network
    def __init__(self, ips=()): self.ips = list(ips)
    def poll(self): return list(self.ips)
    def close(self): pass
def heard(ips): discover.Scanner = lambda *a, **k: FakeScan(ips)

def world(reach):
    c = server.Config(os.path.join(tempfile.mkdtemp(), "c.json")); c["ghost"] = ""
    def connect(ip):
        if ip in reach: return Link()
        raise OSError("no Ghost there")
    return c, server.Ghostlight(c, connect=connect)

# --- an address that answers is adopted and remembered; one that does not is never stored
c, app = world({"192.168.1.50"}); heard(["192.168.1.50"])
threading.Thread(target=app.keep_connected, daemon=True).start()
ok("adopts the Ghost that answers", until(lambda: app.ghost and not app.ghost.closed))
ok("remembers its address", c["ghost"] == "192.168.1.50"); app.stop = True

c2, app2 = world({"192.168.1.50"}); heard(["10.0.0.9"])    # heard on the network, but nothing answers there
threading.Thread(target=app2.keep_connected, daemon=True).start()
ok("a dead address is never kept", not until(lambda: c2["ghost"], 1) and app2.ghost is None); app2.stop = True

# --- every announced address is tried, so another ESPHome device answering first does not block the Ghost
c4, app4 = world({"192.168.1.50"}); heard(["10.0.0.9", "192.168.1.50"])
threading.Thread(target=app4.keep_connected, daemon=True).start()
ok("tries every candidate", until(lambda: app4.ghost and c4["ghost"] == "192.168.1.50")); app4.stop = True

# --- a Ghost that moved to a new address is found again, replacing the stale one
c3, app3 = world({"192.168.1.88"}); c3["ghost"] = "192.168.1.50"; heard(["192.168.1.88"])
threading.Thread(target=app3.keep_connected, daemon=True).start()
ok("follows the Ghost to a new address", until(lambda: c3["ghost"] == "192.168.1.88" and app3.ghost, 20)); app3.stop = True

# a discovered device that says it is not a Ghost is never adopted or saved
class NotGhost(Link):
    def __init__(self): super().__init__(); self.info = {"model": "Thermostat", "project": "esphome.generic"}
c7 = server.Config(os.path.join(tempfile.mkdtemp(), "c.json")); c7["ghost"] = ""; app7 = server.Ghostlight(c7, connect=lambda ip: NotGhost()); heard(["10.0.0.5"])
threading.Thread(target=app7.keep_connected, daemon=True).start()
ok("a device that is not a Ghost is refused", not until(lambda: c7["ghost"] or (app7.ghost and not app7.ghost.closed), 1)); app7.stop = True

# --- the page can set or clear the address, only from this PC, and only a real address
c5, app5 = world(set()); g0 = app5._gen
ok("sets the address", app5.do("ghost", {"address": "192.168.1.77"}) == {} and c5["ghost"] == "192.168.1.77")
ok("the change is marked for the reconnect loop", app5._gen > g0)
ok("clears the address", app5.do("ghost", {"address": ""}) == {} and c5["ghost"] == "")
try: app5.do("ghost", {"address": "not an address"}); ok("rejects nonsense", False)
except ValueError: ok("rejects nonsense", True)
try: app5.do("ghost", {"address": "1.2.3.4"}, here=False); ok("refuses a foreign device", False)
except ValueError: ok("refuses a foreign device", True)

# --- being counted: only once, only after a click, and "no" is remembered too
import onpc, updates
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(); hits = []; updates.count = lambda: hits.append(1)
c6, app6 = world(set()); app6.exe = "x.exe"
ok("not asked yet", onpc.counted() == "" and not hits)
app6.do("count", {"yes": False}); ok("no means no, for good", onpc.counted() == "no" and not hits)
app6.do("count", {"yes": True}); ok("a click counts once", onpc.counted() == "yes" and len(hits) == 1)
try: app6.do("count", {"yes": True}, here=False); ok("a phone cannot count", False)
except ValueError: ok("a phone cannot count", len(hits) == 1)
def down(): raise OSError()
os.remove(os.path.join(onpc.data_dir(), "counted.txt")); updates.count = down
try: app6.do("count", {"yes": True}); ok("offline is not counted", False)
except ValueError: ok("offline is not counted, and may be tried again", onpc.counted() == "")

# --- installing copies the app and a re-install never corrupts it (no registry, no network: all stubbed)
import onpc
onpc.set_autostart = lambda *a, **k: None; onpc.shortcut = lambda *a, **k: ""; onpc._stop_running = lambda *a, **k: None
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()                         # send data_dir() somewhere throwaway
src = os.path.join(tempfile.mkdtemp(), "GhostlightCompanion"); os.makedirs(src)
open(os.path.join(src, "GhostlightCompanion.exe"), "w").write("exe"); open(os.path.join(src, "page.html"), "w").write("v1")
exe = onpc.install(os.path.join(src, "GhostlightCompanion.exe")); app_dir = os.path.dirname(exe)
ok("install copies the app", os.path.isfile(exe) and os.path.isfile(os.path.join(app_dir, "page.html")))
ok("install lands under the user's own folder", os.path.normcase(os.environ["LOCALAPPDATA"]) in os.path.normcase(exe))
open(os.path.join(src, "page.html"), "w").write("v2")                   # a newer build, installed over the old one
exe2 = onpc.install(os.path.join(src, "GhostlightCompanion.exe"))
ok("re-install replaces cleanly", exe2 == exe and open(os.path.join(app_dir, "page.html")).read() == "v2")
ok("no half-finished folders left", not os.path.exists(app_dir + ".new") and not os.path.exists(app_dir + ".old"))

# the update is started by the old program, which may have been standing in the very folder that must move
os.chdir(app_dir); open(os.path.join(src, "page.html"), "w").write("v3")
onpc.install(os.path.join(src, "GhostlightCompanion.exe"), wait=1)
ok("an update started inside the old folder works", open(os.path.join(app_dir, "page.html")).read() == "v3")
import subprocess
if os.name == "nt":
    hold = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"], cwd=app_dir); time.sleep(.4)
    open(os.path.join(src, "page.html"), "w").write("v4"); onpc.install(os.path.join(src, "GhostlightCompanion.exe"), wait=15)
    ok("it waits for a program that is still closing", open(os.path.join(app_dir, "page.html")).read() == "v4")
    hold = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], cwd=app_dir); time.sleep(.4); bad = None
    try: onpc.install(os.path.join(src, "GhostlightCompanion.exe"), wait=.5)
    except PermissionError as e: bad = e
    hold.kill(); hold.wait(); ok("a folder that stays busy leaves the old version whole", bad and os.path.isfile(exe))

print("ALL %d PASS" % n)
