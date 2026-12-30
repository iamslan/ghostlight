"""Lets the original bootloader's own code install our package on a copy of a Ghost's flash.  GHOST_DUMP=your 4 MB dump, from before."""
import concurrent.futures as cf, hashlib, os, random, struct, subprocess, sys, tempfile, zlib
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..")); import package as P
EXE = os.path.join(H, "build", "boot_sim.exe"); dump = open(os.environ["GHOST_DUMP"], "rb").read(); T = tempfile.mkdtemp(); R = random.Random(2)
loader = open(os.path.join(H, "..", "..", "loader", "loader.bin"), "rb").read(); code = open(os.path.join(H, "..", "..", "firmware", "build", "ghost.bin"), "rb").read()
def ok(name, c):
    if not c: raise SystemExit("FAIL " + name)
    print("PASS", name, flush=True)
def staged(package, base=dump):
    """what the original app leaves behind after a download"""
    d = bytearray(base); d[0x266000:0x3F0000] = b"\xff" * 0x18A000; d[0x266000:0x266000 + len(package)] = package; d[0x3EFE00:0x3EFE08] = struct.pack("<II", P.MAGIC, 1); return bytes(d)
def boot(d, name="a", stop=None):
    f = os.path.join(T, name); open(f, "wb").write(d); r = subprocess.run([EXE, f] + ([str(stop)] if stop is not None else []), capture_output=True, timeout=60); out = open(f, "rb").read(); os.remove(f)
    if b"VIOLATION" in r.stdout: raise SystemExit(r.stdout.decode())
    return r.returncode, out
ok("nothing waiting: nothing changes", boot(dump) == (0, dump))
old = dump[0x266000:0x3EF000].rstrip(b"\xff"); r, d = boot(staged(old))
ok("the genuine last update installs like on the real Ghost", r == 10 and d[0x10000:0x79000].rstrip(b"\xff") == dump[0x10000:0x79000].rstrip(b"\xff"))
key = bytes(range(16)); pk = P.build(loader, code, P.settings_block("Test network", "correct horse", key)); r, d = boot(staged(pk))
def right(d):
    c = code + b"\xff" * (-len(code) % 16); m, n, crc, hc = struct.unpack_from("<4sIII", d, 0x7D000); s = d[0x264000:0x264200]
    return d[:0x79000] == dump[:0x79000] and d[0x3F0000:] == dump[0x3F0000:] and d[0x79000:0x79000 + len(loader)] == loader and m == b"GHO1" and n == len(c) and crc == zlib.crc32(c) == zlib.crc32(d[0x7D200:0x7D200 + n]) and hc == zlib.crc32(d[0x7D000:0x7D00C]) \
        and s[:4] == b"GHC1" and s[8:21] == b"Test network\0" and s[41:54] == b"correct horse" and s[106:122] == key and s[122] == 50 and struct.unpack("<I", s[508:])[0] == zlib.crc32(s[:508]) and d[0x265000:0x265200] == s and d[0x170000:0x170004] != b"GHS1"
ok("our package installs: loader, firmware, settings; bootloader, Wi-Fi firmware and original settings untouched (%d bytes)" % len(pk), r == 10 and right(d))
ok("it installs once", boot(d) == (0, d))
def damaged(i):
    b = bytearray(pk); at = R.randrange(156 if i < 40 else len(pk)); b[at] ^= 1 << R.randrange(8); r, d = boot(staged(bytes(b)), "d%d" % i); return r == 11 and d[:0x266000] == dump[:0x266000]
def cut(i):
    r, d = boot(staged(pk), "c%d" % i, i); n = 0
    while r == 42 and n < 3: r, d = boot(d, "c%d" % i, None if n else R.randrange(1, 200)); n += 1       # a second cut, then power for good
    if r in (0, 10) and right(d): return "installed"
    return "still the old firmware" if r == 0 and d[:0x266000] == dump[:0x266000] else "BROKEN"      # cut before the first change: just try again
with cf.ThreadPoolExecutor(8) as ex:
    ok("120 damaged packages: refused, nothing changed", all(ex.map(damaged, range(120))))
    res = list(ex.map(cut, list(range(0, 12)) + sorted(R.sample(range(12, 230), 60)))); print("  " + ", ".join("%d %s" % (res.count(x), x) for x in sorted(set(res)))); ok("power cuts never leave a broken Ghost", "BROKEN" not in res)
ok("half a download: refused", boot(staged(pk[:len(pk) // 2]))[0] == 11)
for bad in (lambda: P.settings_block("", "x" * 8, key), lambda: P.settings_block("n", "short", key), lambda: P.build(b"x" * 900, code, b""), lambda: P.build(loader, b"\0" * 0x100000, b"")):
    try: bad(); raise SystemExit("FAIL accepted nonsense")
    except ValueError: pass
print("PASS wrong input refused\nALL PASS")
