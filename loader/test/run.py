import concurrent.futures as cf, os, random, struct, subprocess, sys, time, traceback
H = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(H, "..", "..", "tools"); T = os.path.join(TOOLS, "ghostflash.py"); sys.path.insert(0, TOOLS)
import ghostflash as gf
# your own Ghost's dump: GHOST_DUMP=... (dumps contain MediaTek's and Bungie's code and Wi-Fi names, so there is none in this project)
orig = open(os.environ["GHOST_DUMP"], "rb").read()
ldr = open(os.path.join(H, "..", "loader.bin"), "rb").read().ljust(0x4000, b"\xff")
base = orig[:0x79000] + ldr + orig[0x7D000:]
app = random.Random(1).randbytes(60001)

class Sim:
    def __init__(s, name, port, image=base, *opts):
        s.f, s.port, s.opts = os.path.join(H, "t_%s.bin" % name), port, opts
        open(s.f, "wb").write(image); s.start()
    def start(s): s.p = subprocess.Popen([os.path.join(H, "sim.exe"), s.f, str(s.port), *s.opts], stderr=subprocess.PIPE); time.sleep(0 if any(o.startswith("cut") for o in s.opts) else 0.5)
    def tool(s, *a, t=100): return subprocess.run([sys.executable, T, "--port", "socket://127.0.0.1:%d" % s.port, *a], capture_output=True, text=True, timeout=t)
    def code(s, t=20): return s.p.wait(t)
    def data(s): return open(s.f, "rb").read()
    def end(s):
        s.p.kill(); s.p.wait(); e = s.p.stderr.read().decode(); s.p.stderr.close(); os.remove(s.f); assert "VIOLATION" not in e, e

af = os.path.join(H, "t_app.bin"); open(af, "wb").write(app)
of = os.path.join(H, "t_orig.bin"); open(of, "wb").write(orig)
def ok(r): assert r.returncode == 0, r.stdout[-400:] + r.stderr[-800:]
def bad(r, word): assert r.returncode == 1 and word in r.stdout, r.stdout[-400:] + r.stderr[-800:]
def unchanged(d): assert d[:0x79000] == orig[:0x79000] and d[0x266000:] == orig[0x266000:], "touched a protected area"

def link(s): ok(s.tool("test")); assert s.data() == base
def fallback(s): r = s.tool("test"); ok(r); assert "software serial" in r.stdout and s.data() == base
def flash_and_start(s):
    ok(s.tool("flash", af)); assert s.code() == 42; d = s.data(); unchanged(d)
    assert d[0x7D200:0x7D200 + len(app)] == app and d[0x79000:0x7D000] == ldr
    s.start(); assert s.code() == 43, "firmware did not start"
def corrupt_not_started(s):
    ok(s.tool("flash", af)); s.code(); d = bytearray(s.data()); d[0x7E000] ^= 1; open(s.f, "wb").write(d)
    s.start(); time.sleep(6); assert s.p.poll() is None, "started a corrupt firmware"
    assert "firmware none" in s.tool("info").stdout
def restore(s): ok(s.tool("restore", of)); assert s.code() == 42 and s.data() == orig
def power_loss(s):
    p = subprocess.Popen([sys.executable, T, "--port", "socket://127.0.0.1:%d" % s.port, "flash", af], stdout=subprocess.DEVNULL)
    time.sleep(5); s.p.kill(); s.p.wait(); p.kill(); d = s.data(); unchanged(d)
    assert d[0x7D200:0x7D200 + len(app)] != app and d[0x79000:0x7D000] == ldr, "cut came too late or hit the loader"
    s.start(); assert "firmware none" in s.tool("info").stdout
    ok(s.tool("flash", af)); assert s.code() == 42; s.start(); assert s.code() == 43
def bad_chip(s): bad(s.tool("flash", af), "did not match")
def limits(s):
    g = gf.Ghost("socket://127.0.0.1:%d" % s.port); g.connect(); z = b"\0" * 4096
    for a, w in ((0, "not allowed"), (0x10000, "not allowed"), (0x78000, "not allowed"), (0x266000, "not allowed"), (0x3F0000, "not allowed"), (0x7D001, "not allowed"), (0xFFFFF000, "not allowed"), (0x79000, "locked"), (0x7C000, "locked")):
        try: g.ask("S", a, z)
        except gf.GhostError as e: assert w in str(e), (hex(a), e)
        else: raise AssertionError("accepted write at " + hex(a))
    for a in (0x3FFFFF, 0xFFFFFFFF):
        try: g.ask("R", a, struct.pack("<H", 1024))
        except gf.GhostError: pass
        else: raise AssertionError("read past the end")
    assert s.data() == base
def noise(s):
    g = gf.Ghost("socket://127.0.0.1:%d" % s.port); g.connect(); r = random.Random(2)
    for i in range(25):
        g.s.write(r.randbytes(r.randrange(1, 300)) + b"GLS" + r.randbytes(9)); time.sleep(0.12)
        assert g.ask("E", 0, b"hello") == b"hello"
    assert s.data() == base
def wrong_dump(s):
    f = os.path.join(H, "t_wrong.bin"); open(f, "wb").write(b"\0" + orig[1:]); bad(s.tool("restore", f), "nothing written"); os.remove(f); assert s.data() == base

def staged(code, magic=b"GHS1"):
    h = struct.pack("<4sII", magic, len(code), __import__("zlib").crc32(code)); return (h + struct.pack("<I", __import__("zlib").crc32(h))).ljust(512, b"\xff") + code
new = random.Random(3).randbytes(9008); old = random.Random(4).randbytes(9008)
def put(img, at, x): return img[:at] + x + img[at + len(x):]
both = put(put(base, 0x7D000, staged(old, b"GHO1")), 0x170000, staged(new))
def installed(d, tidy=True):
    unchanged(d); d = d if tidy else d[:0x170000] + b"\xff" * 4096 + d[0x171000:]
    assert d[0x7D000:0x7D000 + 512 + len(new)] == staged(new, b"GHO1"), "new firmware is not in place"
    assert d[0x170000:0x171000] == b"\xff" * 4096 and d[0x79000:0x7D000] == ldr
def install_update(s): assert s.code() == 42; installed(s.data()); s.start(); assert s.code() == 43
def cut_everywhere(s):
    """Power fails during every single flash command of an install, once and twice."""
    s.p.kill(); s.p.wait(); n = 0
    def go(*o):
        s.opts = o; s.start(); c = s.code(); e = s.p.stderr.read().decode(); assert "VIOLATION" not in e, e; return c
    while True:
        n += 1; open(s.f, "wb").write(both); c = go("cut%d" % n)
        if c == 42: break
        assert c == 44, c
        if n % 3 == 0: assert go("cut%d" % (1 + n % 40)) in (42, 44)
        d = s.data()
        c = go(); assert c in (42, 43), (n, c)
        installed(s.data(), tidy=c == 42)      # 43: power died while tidying up, after the install
    assert n == 77, n; s.start()                 # 72 programs + 4 erases, then one clean run
def bad_update_ignored(s):
    s.p.kill(); s.p.wait(); d = bytearray(both); d[0x170000 + 700] ^= 1; open(s.f, "wb").write(d); s.start()
    assert s.code() == 43 and s.data() == bytes(d), "a corrupt update was used"
def serial_beats_update(s):
    s.p.kill(); s.p.wait(); d = bytearray(both); d[0x170000 + 700] ^= 1; open(s.f, "wb").write(d); s.start()
    ok(s.tool("flash", af)); assert s.code() == 42; d = s.data(); unchanged(d)
    assert d[0x170000:0x171000] == b"\xff" * 4096 and d[0x7D200:0x7D200 + len(app)] == app
def swap_loader(s):
    ok(s.tool("loader", os.path.join(H, "..", "loader.bin"))); assert s.code() == 42 and s.data() == base

tests = [(install_update, [], both), (cut_everywhere, []), (bad_update_ignored, []), (serial_beats_update, []), (swap_loader, [], put(base, 0x79000, bytes(ldr[:64]) + bytes(x ^ 0x5A for x in ldr[64:3000]) + ldr[3000:])), (link, []), (fallback, ["nohw"]), (flash_and_start, []), (corrupt_not_started, []), (restore, []), (power_loss, []), (bad_chip, ["badflash"]), (limits, []), (noise, ["lossy"]), (wrong_dump, [])]
def run(i):
    fn, o, *im = tests[i]; t = time.time(); s = Sim(fn.__name__, 5600 + i, *(im or [base]), *o)
    try: fn(s); s.end(); return "PASS %-20s %3.0fs" % (fn.__name__, time.time() - t)
    except Exception as e:
        x = traceback.format_exc()[-900:]
        try: s.end()
        except Exception as e2: x += "\n" + str(e2)
        return "FAIL %s\n%s" % (fn.__name__, x)
with cf.ThreadPoolExecutor(8) as ex: res = list(ex.map(run, range(len(tests))))
print("\n".join(res)); os.remove(af); os.remove(of); sys.exit(any(r.startswith("FAIL") for r in res))
