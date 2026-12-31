import os, random, socket, struct, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "..", "tools")); from ghostclient import *
p = subprocess.Popen([os.path.join(H, "esphome_host.exe")], stdout=subprocess.PIPE, text=True); mdns = bytes.fromhex(p.stdout.readline())
def ok(name, c): print("PASS" if c else "FAIL", name); c or (p.kill(), sys.exit(1))
def raw(b, wait=0.5):
    s = socket.create_connection(("127.0.0.1", 6053)); s.settimeout(wait); s.sendall(b); r = b""
    try:
        while True:
            d = s.recv(999)
            if not d: return r, True
            r += d
    except socket.timeout: return r, False
    except ConnectionError: return r, True
    finally: s.close()
# mDNS, decoded independently
def name(i):
    n = []
    while mdns[i]: n.append(mdns[i+1:i+1+mdns[i]].decode()); i += mdns[i] + 1
    return ".".join(n), i + 1
i, recs = 12, []
for _ in range(struct.unpack(">H", mdns[6:8])[0]):
    n, i = name(i); t, c, ttl, l = struct.unpack(">HHIH", mdns[i:i+10]); recs.append((n, t, c, ttl, i + 10, l)); i += 10 + l
ok("mDNS: 4 records, nothing left over", i == len(mdns) and [r[1] for r in recs] == [12, 33, 16, 1])
inst = "ghost-a1b2c3._esphomelib._tcp.local"
ok("mDNS: names agree", recs[0][0] == "_esphomelib._tcp.local" and name(recs[0][4])[0] == inst and recs[1][0] == recs[2][0] == inst and name(recs[1][4] + 6)[0] == recs[3][0] == "ghost-a1b2c3.local")
ok("mDNS: port and address", struct.unpack(">H", mdns[recs[1][4]+4:recs[1][4]+6])[0] == 6053 and mdns[recs[3][4]:recs[3][4]+4] == b"\x7f\0\0\1")
t, e, kv = recs[2][4], recs[2][4] + recs[2][5], {}
while t < e: k, v = mdns[t+1:t+1+mdns[t]].decode().split("=", 1); kv[k] = v; t += mdns[t] + 1
ok("mDNS: mac present", kv["mac"] == "020000a1b2c3" and t == e)
g = Ghost("127.0.0.1")
ok("identity", g.info["name"] == "ghost-a1b2c3" and g.info["mac"] == "02:00:00:A1:B2:C3" and g.info["version"] == "9.9.9" and text(g.info["raw"], 8).count(".") == 1)
ok("three lights with effects", sorted(g.lights) == ["Inner light", "Outer lights", "Red light"] and g.lights["Red light"]["effects"] == ["None", "Pulse", "Blink", "Flicker", "Sound", "Auto"] and g.lights["Red light"]["modes"] == [3])
f = [parse(x) for x in g.media[9]]
ok("sound formats", [(x[1][0], x[2][0], x[3][0], x.get(4), x.get(5), x.get(6)) for x in f] == [(b"mp3", 44100, 2, None, None, [160]), (b"wav", 22050, 1, [1], [2], None)])
ok("first states", g.lights["Inner light"]["on"] and abs(g.lights["Inner light"]["brightness"] - 120/255) < .001 and g.player == {"state": 1, "volume": 0.5, "muted": False})
g.light("Red light", True, 0.5, "Blink"); ok("light: on, dimmed, effect", g.wait(lambda: g.lights["Red light"].get("on") and abs(g.lights["Red light"]["brightness"] - .5) < .01 and g.lights["Red light"]["effect"] == "Blink"))
g.light("Red light", True, 0.0); ok("light: zero means off", g.wait(lambda: not g.lights["Red light"]["on"]))
u = "http://10.0.0.1:8123/api/esphome/ffmpeg_proxy/abc/" + "x" * 300 + ".mp3"
g.say(u); ok("announcement with a long address", p.stdout.readline().strip() == "PLAY 1 " + u and g.wait(lambda: g.player["state"] == ANNOUNCING))
g.command("stop"); ok("stop", g.wait(lambda: g.player["state"] == IDLE))
g.play("http://a/b"); ok("music", p.stdout.readline().strip() == "PLAY 0 http://a/b"); g.command("pause"); ok("pause", g.wait(lambda: g.player["state"] == PAUSED))
g.volume(0.73); ok("volume", g.wait(lambda: abs(g.player["volume"] - .73) < .001)); g.command("mute"); ok("mute", g.wait(lambda: g.player["muted"]))
g2 = Ghost("127.0.0.1"); g2.light("Outer lights", True); ok("a second controller, and both are told", g.wait(lambda: g.lights["Outer lights"]["on"]))
g.light("Red light", True, 1.0, "Auto"); g.wait(lambda: g.lights["Red light"]["effect"] == "Auto")
g2.light("Red light", True, .3, "Blink", borrow=True); ok("a borrowed light", g.wait(lambda: g.lights["Red light"]["effect"] == "Blink"))
g2.close(); ok("goes back to the owner's choice when its borrower leaves", g.wait(lambda: g.lights["Red light"]["effect"] == "Auto" and g.lights["Red light"]["brightness"] == 1))
g2 = Ghost("127.0.0.1"); g3 = Ghost("127.0.0.1")
try: Ghost("127.0.0.1", timeout=1); ok("a fourth is turned away", False)
except OSError: ok("a fourth is turned away", True)
g3.close(); time.sleep(.3)
r, closed = raw(b"\1\0\0"); ok("encrypted request: hangs up", closed and not r)
r, closed = raw(b"\0\xff\xff\xff\x7f\1"); ok("oversized message: hangs up", closed)
r, closed = raw(b"\0" + b"\x80" * 20); ok("endless number: hangs up", closed)
s = socket.create_connection(("127.0.0.1", 6053)); m = b"\0\0\7"
for b in m * 3: s.sendall(bytes([b])); time.sleep(.02)
s.settimeout(1); r = b""
while len(r) < 9: r += s.recv(9)
ok("messages arriving byte by byte", r == b"\0\0\x08" * 3); s.close(); time.sleep(.3)
R = random.Random(1)
for k in range(400):
    t = R.choice([1, 3, 9, 32, 32, 32, 65, 65, 99]); b = R.randbytes(R.randrange(60)); s = socket.create_connection(("127.0.0.1", 6053))
    try: s.sendall(b"\0" + varint(len(b)) + varint(t) + b); s.shutdown(1); s.settimeout(2); s.recv(99)
    except OSError: pass
    s.close()
    if p.poll() is not None: break
ok("400 random messages: still running", p.poll() is None and g.wait(lambda: not g.closed, 1))
g2._send(62, key(10)); ok("restart button", p.wait(5) == 42)
