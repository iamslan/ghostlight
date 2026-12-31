import hashlib, hmac, os, random, socket, struct, subprocess, sys, time, zlib
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "..", "tools")); import ghostota as o
KEY = bytes(range(1, 17)); F = os.path.join(H, "t_flash.bin"); R = random.Random(5); base = bytearray(R.randbytes(0x400000)); PORT = 5711
def start():
    open(F, "wb").write(base); p = subprocess.Popen([os.path.join(H, "update_host.exe"), F, str(PORT)], stdout=subprocess.PIPE); time.sleep(0.4); return p
def staged():
    d = open(F, "rb").read(); assert d[:0x170000] == base[:0x170000] and d[0x263000:] == base[0x263000:], "wrote outside the update area"
    h = d[0x170000:0x170010]; n = struct.unpack_from("<I", h, 4)[0]
    if h[:4] != b"GHS1" or zlib.crc32(h[:12]) != struct.unpack_from("<I", h, 12)[0]: return None
    c = d[0x170200:0x170200 + n]; assert zlib.crc32(c) == struct.unpack_from("<I", h, 8)[0]; return c
for n in (16, 3584, 3600, 7680, 339140, o.MAX):                       # sizes around the sector edges, and the largest
    p = start(); code = R.randbytes(n); o.send("127.0.0.1", PORT, KEY, code); assert p.wait(5) == 42
    assert staged() == code + b"\xff" * (-n % 16); print("PASS update of", n, "bytes")
def refused(name, f, word=None):
    p = start()
    try: f(); raise SystemExit("FAIL " + name)
    except o.OtaError as e: assert word is None or word in str(e), e
    except OSError: assert word is None
    time.sleep(2.2); assert p.poll() is None and staged() is None; o.send("127.0.0.1", PORT, KEY, b"x" * 64); assert p.wait(5) == 42; print("PASS", name)
refused("wrong key refused", lambda: o.send("127.0.0.1", PORT, bytes(16), b"a" * 5000), "wrong key")
def raw(size, body, mac_of=None, nonce2=None, sha=None):
    s, _, _, nonce = o.hello("127.0.0.1", PORT); h = struct.pack("<I", size) + (sha or hashlib.sha256(body).digest())
    s.sendall(b"GHUP" + (mac_of or h) + hmac.new(KEY, b"ghost-update-1" + (nonce2 or nonce) + h, hashlib.sha256).digest()); r = o.readline(s)
    if r != "OK": raise o.OtaError(r)
    s.sendall(body); s.shutdown(socket.SHUT_WR); r = "+"
    while r == "+": r = o.readline(s)
    raise o.OtaError(r)
refused("replayed permission refused", lambda: raw(16, b"b" * 16, nonce2=bytes(16)), "wrong key")
refused("changed length refused", lambda: raw(16, b"b" * 16, mac_of=struct.pack("<I", 32) + hashlib.sha256(b"b" * 16).digest()), "wrong key")
refused("too large refused", lambda: raw(o.MAX + 16, b""), "wrong size")
refused("huge length refused", lambda: raw(0xFFFFFFF0, b""), "wrong size")
refused("empty refused", lambda: raw(0, b""), "wrong size")
refused("cut connection leaves nothing", lambda: raw(20000, b"c" * 9000), "stopped")
refused("damaged data refused", lambda: raw(8192, b"d" * 8192, sha=bytes(32)), "damaged")
def junk(): s = socket.create_connection(("127.0.0.1", PORT)); s.sendall(R.randbytes(500)); s.close(); raise o.OtaError("")
refused("junk ignored", junk)
W = F + ".wifi"
for name, pw in (("Home", "correct horse"), ("n" * 32, "p" * 63), ("Café ☕", "motdepassé"), ("open network", "")):
    p = start(); o.new_wifi("127.0.0.1", PORT, KEY, name, pw); assert p.wait(5) == 42
    assert open(W, "rb").read() == name.encode().ljust(33, b"\0") + pw.encode().ljust(65, b"\0") and staged() is None; os.remove(W); print("PASS new Wi-Fi details,", len(name), "and", len(pw), "characters")
refused("new Wi-Fi with a wrong key refused", lambda: o.new_wifi("127.0.0.1", PORT, bytes(16), "Home", "correct horse"), "wrong key"); assert not os.path.exists(W)
def replay():
    s, _, _, _ = o.hello("127.0.0.1", PORT); b = R.randbytes(98); s.sendall(b"GHWF" + b + hmac.new(KEY, b"ghost-wifi-1" + bytes(16) + b, hashlib.sha256).digest()); raise o.OtaError(o.readline(s))
refused("replayed Wi-Fi details refused", replay, "wrong key"); assert not os.path.exists(W)
s = o.setup_password(KEY); assert len(s) == 16 and s != o.setup_password(bytes(16)); os.remove(F)
p = start()
try: o.new_key("127.0.0.1", PORT); raise SystemExit("FAIL a new key without the switch")
except o.OtaError as e: assert "not offering" in str(e), e
p.kill(); p.wait(); print("PASS no new key without the switch")
p = subprocess.Popen([os.path.join(H, "update_host.exe"), F, str(PORT), "key"], stdout=subprocess.PIPE); time.sleep(0.4)
s, _, _, _ = o.hello("127.0.0.1", PORT); s.sendall(b"GHNK".ljust(72, b"\0")); lost = bytes.fromhex(o.readline(s)[4:]); s.close(); time.sleep(.3)      # the PC vanished before it stored the key
try: o.send("127.0.0.1", PORT, lost, b"x" * 64); raise SystemExit("FAIL an unconfirmed key counts")
except o.OtaError as e: assert "wrong key" in str(e), e
new = o.new_key("127.0.0.1", PORT); assert len(new) == 16 and new not in (KEY, lost)
for f, word in ((lambda: o.new_key("127.0.0.1", PORT), "not offering"), (lambda: o.send("127.0.0.1", PORT, KEY, b"x" * 64), "wrong key")):
    try: f(); raise SystemExit("FAIL " + word)
    except o.OtaError as e: assert word in str(e), e
o.send("127.0.0.1", PORT, new, b"x" * 64); assert p.wait(5) == 42; print("PASS a new key: once, only when stored, and the old one ends")
