"""Tests the app's engine against the original bootloader's code and the Ghost's own update code, both compiled for the PC.
Needs GHOST_DUMP (your 4 MB dump from before), install/test/build.sh and firmware/test/all.sh run once."""
import base64, concurrent.futures as cf, hashlib, json, lzma, os, random, socket, struct, subprocess, sys, tempfile, time, zlib
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); B = os.path.join(H, "..", "build"); sys.path[:0] = [os.path.join(R, "install"), os.path.join(R, "tools")]
import package as P, ghostota
T = tempfile.mkdtemp(); rnd = random.Random(3); KEY = bytes(range(1, 17)); f = lambda n: os.path.join(T, n); hx = lambda s: s.encode().hex()
def app(*a): return subprocess.run([os.path.join(B, "test.exe"), *a], capture_output=True, encoding="utf-8", timeout=60).stdout.strip()
def ok(n, c, more=""):
    if not c: raise SystemExit("FAIL %s %s" % (n, more))
    print("PASS", n, flush=True)
dump = open(os.environ["GHOST_DUMP"], "rb").read(); loader = open(R + "/loader/loader.bin", "rb").read(); code = open(B + "/ghost.bin", "rb").read()
def boot(pk, stop=None):
    d = bytearray(dump); d[0x266000:0x3F0000] = b"\xff" * 0x18A000; d[0x266000:0x266000 + len(pk)] = pk; d[0x3EFE00:0x3EFE08] = struct.pack("<II", P.MAGIC, 1); n = tempfile.mktemp(dir=T); open(n, "wb").write(d)
    r = subprocess.run([R + "/install/test/build/boot_sim.exe", n] + ([str(stop)] if stop else []), capture_output=True, timeout=60)
    if stop and r.returncode == 42: r = subprocess.run([R + "/install/test/build/boot_sim.exe", n], capture_output=True, timeout=60)      # power back
    out = open(n, "rb").read(); os.remove(n); assert b"VIOLATION" not in r.stdout; return r.returncode, out
def lz(i):
    d = [b"", b"a", b"\xff" * 8192, rnd.randbytes(8192), b"\0" * 70000, bytes(rnd.choice(b"ab") for _ in range(5000))][i]; open(f("l%d" % i), "wb").write(d); app("lzma", f("l%d" % i), f("z%d" % i)); return lzma.decompress(open(f("z%d" % i), "rb").read(), lzma.FORMAT_ALONE) == d
def installs(i):
    name, pw = [("Test network", "correct horse"), ("n" * 32, "p" * 63), ("Café ☕", "motdepassé"), ("a", "12345678")][i]; key = rnd.randbytes(16); n = f("p%d" % i); app("package", n, B + "/firmware.part", hx(name), hx(pw), key.hex()); pk = open(n, "rb").read(); r, d = boot(pk)
    return r == 10 and d[:0x79000] == dump[:0x79000] and d[0x3F0000:] == dump[0x3F0000:] and d[0x79000:0x79000 + len(loader)] == loader and d[0x7D200:0x7D200 + len(code)] == code and d[0x264000:0x264200] == P.settings_block(name, pw, key) == d[0x265000:0x265200]
with cf.ThreadPoolExecutor(6) as ex:
    ok("our small LZMA packer: standard unpacker agrees", all(ex.map(lz, range(6))))
    ok("the original bootloader installs the app's package, 4 kinds of Wi-Fi details", all(ex.map(installs, range(4))))
    pk = open(f("p0"), "rb").read(); good = boot(pk)[1]
    ok("power cut at 24 moments: installed after the next start", all(r[1][:0x266000] == good[:0x266000] or r[1][:0x266000] == dump[:0x266000] for r in ex.map(lambda i: boot(pk, i), [rnd.randrange(1, 230) for _ in range(24)])))
def flip(i): b = bytearray(pk); b[rnd.randrange(len(b))] ^= 1 << rnd.randrange(8); return boot(bytes(b))
with cf.ThreadPoolExecutor(6) as ex: ok("30 damaged packages refused", all(r == 11 and d[:0x266000] == dump[:0x266000] for r, d in ex.map(flip, range(30))))
def get(port, path, host="d10u8i6su6clvi.cloudfront.net"):
    s = socket.create_connection(("127.0.0.1", port), 5); s.sendall(("GET %s HTTP/1.1\r\nHost: %s\r\n\r\n" % (path, host)).encode()); d = b""
    while x := s.recv(4096): d += x
    s.close(); h, b = d.split(b"\r\n\r\n", 1); return int(h.split()[1]), b, b"Content-Length: %d" % len(b) in h
p = subprocess.Popen([B + "/test.exe", "serve", "8791", f("p0")], stdout=subprocess.PIPE, text=True); p.stdout.readline()
ok("a stranger gets nothing", get(8791, "/latest/image.bin", "192.168.137.1")[0] == 404 and get(8791, "/other")[0] == 404)
c, v, full = get(8791, "/latest/version.txt"); ok("offers a newer version", c == 200 and full and float(v) > 1.101)
c, b, full = get(8791, "/latest/image.bin"); ok("sends the whole package", (c, b, full) == (200, pk, True) and p.stdout.readline().strip() == "all sent")
def ghost(port):
    n = f("g%d" % port); open(n, "wb").write(b"\x5a" * 0x400000); q = subprocess.Popen([R + "/firmware/test/update_host.exe", n, str(port)], stdout=subprocess.DEVNULL); time.sleep(0.5); return q, n
def upload(port, size):
    q, n = ghost(port); c = rnd.randbytes(size); open(n + "c", "wb").write(c); r = app("send", str(port), KEY.hex(), n + "c"); q.wait(5); d = open(n, "rb").read(); w = c + b"\xff" * (-len(c) % 16); h = struct.unpack_from("<4sII", d, 0x170000); return r == "sent 100" and h == (b"GHS1", len(w), zlib.crc32(w)) and d[0x170200:0x170200 + len(w)] == w
with cf.ThreadPoolExecutor(4) as ex: ok("the Ghost's update code accepts uploads of 16 to %d bytes" % ghostota.MAX, all(ex.map(upload, range(5731, 5736), (16, 3584, 3600, 366001, ghostota.MAX))))
q, n = ghost(5741); ok("a wrong key is refused", app("send", "5741", "00" * 16, f("p0")) == "wrong key"); ok("finds the Ghost", app("find", "5741") != "nobody"); r = app("wifi", "5741", KEY.hex(), hx("Café ☕"), hx("motdepassé")); q.wait(5)
ok("new Wi-Fi details arrive", r == "done" and open(n + ".wifi", "rb").read() == "Café ☕".encode().ljust(33, b"\0") + "motdepassé".encode().ljust(65, b"\0"))
q, n = ghost(5742); ok("no new key without the switch", app("newkey", "5742") == "none"); q.kill()
n = f("gk"); open(n, "wb").write(b"\x5a" * 0x400000); q = subprocess.Popen([R + "/firmware/test/update_host.exe", n, "5743", "key"], stdout=subprocess.DEVNULL); time.sleep(0.5); k = app("newkey", "5743")
r = app("wifi", "5743", k, hx("Home"), hx("correct horse")); q.wait(5); ok("a lost key is replaced, and the new one works", len(k) == 32 and k != KEY.hex() and r == "done", k + r)
ok("setup network password", app("setup", KEY.hex()) == ghostota.setup_password(KEY))
for name, data, want in (("our firmware", code, "fine"), ("a full dump", dump, "no"), ("a picture", b"\x89PNG" * 9000, "no"), ("the loader", loader, "no"), ("firmware without Wi-Fi updates", code.replace(b"GHOST2 ", b"NOTHING"), "risky")):
    open(f("t"), "wb").write(data); ok("file check: %s is %s" % (name, want), app("file", f("t"), B + "/ghost.bin") == want)
for t in (b"", b"127.0.0.1 localhost\r\n", b"# caf\xe9\r\n1.2.3.4 a\r\n\r\n", b"1.2.3.4 a\n"):
    e = lambda on, x: base64.b64decode(app("hosts", on, base64.b64encode(x).decode() or "")); on = e("on", t); assert on.count(b"ghostlight-app") == 1 and e("on", on) == on and e("off", on) == t, t
print("PASS the hosts file comes back byte for byte")
import stat
h = f("hosts"); open(h, "wb").write(b"127.0.0.1 localhost\r\n"); os.chmod(h, stat.S_IREAD)
r = app("hostsfile", h, "on"); mid = open(h, "rb").read(); r2 = app("hostsfile", h, "off"); ok("a read-only hosts file is written, stays read-only, and comes back", r == r2 == "written, read-only: True" and b"ghostlight-app" in mid and open(h, "rb").read() == b"127.0.0.1 localhost\r\n", r + r2); os.chmod(h, stat.S_IWRITE)
ok("a phone is told from a device", app("kind", "02:11:22:33:44:55", "DA-11-22-33-44-55", "00:0c:e7:33:44:55", "", "zz") == "phone phone device unknown unknown")
p = subprocess.Popen([B + "/test.exe", "reopen", "8794"], stdout=subprocess.PIPE, text=True); p.stdout.readline(); r = get(8794, "/latest/image.bin"); ok("answers again after the hotspot was closed", r[:2] == (200, b"\1\2\3") and p.stdout.readline().strip() == "all sent")
import ctypes
if not ctypes.windll.shell32.IsUserAnAdmin(): ok("the helper reports to the window, and changes nothing without rights", app("helper", f("ghostlight-t%d.stop" % os.getpid())).split("\n") == ["log Started, administrator: False", "2"], app("helper", f("ghostlight-u%d.stop" % os.getpid())))
json.dump({"key": KEY.hex(), "ip": "10.1.1.1"}, open(f("k.json"), "w")); ok("keys are kept, replaced and imported", app("keys", f("keys.txt"), f("k.json")) == "2@10.0.0.9 3@10.0.0.3 import 1", app("keys", f("keys9.txt"), f("k.json")))
print("ALL APP TESTS PASS")
