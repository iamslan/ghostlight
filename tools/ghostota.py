"""ghostota: update the Ghost over Wi-Fi.

  python ghostota.py pair                read the update key and address over serial (once)
  python ghostota.py info                ask the Ghost what it runs
  python ghostota.py flash APP.bin       send new firmware, and wait until it really runs
  python ghostota.py wifi NAME           give it another Wi-Fi network (asks for the password)
"""
import argparse, hashlib, hmac, json, os, re, socket, struct, sys, time, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); KEYS = os.path.join(HERE, "ghost-key.json")
MAX = 0xF3000 - 512
class OtaError(Exception): pass

def connect(ip, port, timeout):
    """Small packets: over a weak link, 8 updates in full-size packets broke off, and the first in small ones arrived."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try: s.setsockopt(*((socket.IPPROTO_IP, 76, 576) if os.name == "nt" else (socket.IPPROTO_TCP, socket.TCP_MAXSEG, 536)))   # 76 = IP_USER_MTU; Windows ignores TCP_MAXSEG
        except OSError: pass                                  # not supported here: the pieces in send() still help
        s.settimeout(timeout); s.connect((ip, port)); return s
    except OSError: s.close(); raise

def hello(ip, port, timeout=5):
    s = connect(ip, port, timeout); s.settimeout(20)
    line = readline(s).split()
    if len(line) != 4 or line[0] != "GHOST2": raise OtaError("that is not a Ghost with this firmware" if line[:1] != ["GHOST1"] else "its firmware is older than 0.11: update it over serial once")
    return s, line[1], int(line[2], 16), bytes.fromhex(line[3])

def readline(s):
    b = b""
    while not b.endswith(b"\n") and len(b) < 200:
        c = s.recv(1)
        if not c: raise OtaError("the Ghost closed the connection")
        b += c
    return b.decode("ascii", "replace").strip()

def send(ip, port, key, code):
    code += b"\xff" * (-len(code) % 16)
    if not 16 <= len(code) <= MAX: raise OtaError("firmware size is out of range")
    s, ver, _, nonce = hello(ip, port)
    with s:
        h = struct.pack("<I", len(code)) + hashlib.sha256(code).digest()
        s.sendall(b"GHUP" + h + hmac.new(key, b"ghost-update-1" + nonce + h, hashlib.sha256).digest())
        r = readline(s)
        if r != "OK": raise OtaError("the Ghost refused: " + r)
        t = time.monotonic()
        i, n, r = 0, 4096 - 512, "+"                          # the first block shares its sector with a header
        while i < len(code) and r == "+":                     # one block at a time: the Ghost cannot listen while it writes
            for j in range(i, min(i + n, len(code)), 512): s.sendall(code[j:min(j + 512, i + n)])
            i += n; n = 4096
            print("\r  %d%%" % min(100, 100 * i // len(code)), end="", flush=True); r = readline(s)
        print()
        if r != "DONE": raise OtaError("the Ghost refused: " + r)
    print("Sent in %.0f s. The Ghost restarts and installs it." % (time.monotonic() - t))
    return ver, zlib.crc32(code)

def new_wifi(ip, port, key, ssid, password):
    """Gives the Ghost another Wi-Fi network. Encrypted: only this Ghost can read it."""
    n, p = ssid.encode(), password.encode()
    if not 1 <= len(n) <= 32 or p and not 8 <= len(p) <= 63 or b"\0" in n + p: raise OtaError("a Wi-Fi name has 1 to 32 characters, a password 8 to 63")
    s, _, _, nonce = hello(ip, port); mac = lambda m: hmac.new(key, m, hashlib.sha256).digest()
    with s:
        pad = b"".join(mac(b"ghost-wifi-x" + nonce + bytes([i])) for i in range(4))
        b = bytes(x ^ y for x, y in zip(n.ljust(33, b"\0") + p.ljust(65, b"\0"), pad))
        s.sendall(b"GHWF" + b + mac(b"ghost-wifi-1" + nonce + b)); r = readline(s)
        if r != "DONE": raise OtaError("the Ghost refused: " + r)

def new_key(ip, port):
    """For an owner who lost the key: works for 15 minutes after the Ghost's switch was slid off and on six times."""
    s, _, _, _ = hello(ip, port)
    with s:
        s.sendall(b"GHNK".ljust(72, b"\0")); r = readline(s)
        if not r.startswith("KEY "): raise OtaError("the Ghost refused: " + r)
        key = bytes.fromhex(r[4:]); s.sendall(b"KEPT"); r = readline(s)
        if r != "DONE": raise OtaError("the Ghost refused: " + r)
    return key

def setup_password(key):
    """of the network GHOSTLIGHT-SETUP, which the Ghost looks for when its own Wi-Fi stays away"""
    return hmac.new(key, b"ghost-setup-net", hashlib.sha256).hexdigest()[:16]

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["pair", "info", "flash", "wifi", "newkey"]); p.add_argument("file", nargs="?")
    p.add_argument("--ip"); p.add_argument("--tcp", type=int, default=4647); p.add_argument("--port", default="COM7"); p.add_argument("--wait", type=int, default=150)
    a = p.parse_args(); k = json.load(open(KEYS)) if os.path.exists(KEYS) else {}
    try:
        if a.command == "pair":
            import serial
            s = serial.Serial(a.port, 115200, timeout=0.2); out = b""
            s.write(b"\rkey\r"); time.sleep(0.5); s.write(b"info\r"); end = time.time() + 2
            while time.time() < end: out += s.read(4096)
            t = out.decode("ascii", "replace"); m = re.search(r"Update key: ([0-9a-f]{32})", t); i = re.search(r"address (\d+\.\d+\.\d+\.\d+)", t)
            if not m: raise OtaError("the Ghost did not show its key")
            k = {"key": m[1], "ip": i[1] if i else k.get("ip")}; json.dump(k, open(KEYS, "w")); print("Paired. Address: %s" % k["ip"]); return
        ip = a.ip or k.get("ip")
        if a.command == "newkey":
            if not ip: raise OtaError("give the Ghost's address with --ip")
            k = {"key": new_key(ip, a.tcp).hex(), "ip": ip}; json.dump(k, open(KEYS, "w")); print("The Ghost has a new key, kept in %s." % KEYS); return
        if not ip or "key" not in k: raise OtaError("run 'pair' first")
        if a.command == "info":
            s, v, c, _ = hello(ip, a.tcp); s.close(); print("Ghost at %s runs version %s (CRC %08x)" % (ip, v, c)); return
        if a.command == "wifi":
            import getpass
            new_wifi(ip, a.tcp, bytes.fromhex(k["key"]), a.file or "", getpass.getpass("Password of %s: " % a.file)); print("The Ghost has it, and restarts to use it."); return
        code = open(a.file, "rb").read()
        for attempt in range(4):                              # a weak Wi-Fi link may break; nothing is installed until all of it arrived
            try: old, crc = send(ip, a.tcp, bytes.fromhex(k["key"]), code); break
            except (OtaError, OSError) as e:
                if attempt == 3 or "stopped" not in str(e) and isinstance(e, OtaError) and "closed" not in str(e): raise
                print("The connection broke (%s). Trying again." % e); time.sleep(3)
        end = time.monotonic() + a.wait; time.sleep(5)
        while time.monotonic() < end:
            try: s, v, c, _ = hello(ip, a.tcp, 3); s.close()
            except (OSError, OtaError): time.sleep(2); continue
            if c != crc: raise OtaError("the Ghost came back with its old firmware (%s)" % v)
            print("VERIFIED. The Ghost now runs version %s (was %s)." % (v, old)); return
        raise OtaError("sent, but the Ghost has not come back on Wi-Fi")
    except (OtaError, OSError) as e: print("ERROR: %s" % e); sys.exit(1)
if __name__ == "__main__": main()
