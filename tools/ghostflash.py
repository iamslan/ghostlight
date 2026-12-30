"""ghostflash: talk to the Ghost recovery loader over the serial header.

  python ghostflash.py info              who is there
  python ghostflash.py test              check the link and one spare flash sector
  python ghostflash.py backup FILE       read the whole 4 MB flash to FILE
  python ghostflash.py flash APP.bin     install firmware linked at 0x1007D200
  python ghostflash.py restore FULL.bin  put back the app area of a 4 MB dump
  python ghostflash.py loader LOADER.bin replace the recovery loader itself
  python ghostflash.py boot              restart the Ghost
  python ghostflash.py console           talk to the running firmware (Ctrl+C to leave)

Start the command, then plug the Ghost in (or replug it).
"""
import argparse, hashlib, os, struct, sys, time, zlib
import serial

SECTOR, LOADER, APP, CODE, END, SIZE = 4096, 0x79000, 0x7D000, 0x7D200, 0x266000, 0x400000
SLOT, STAGE, SPARE = 0xF3000, 0x170000, 0x263000     # one firmware; an update waiting; tests
STATUS = {1: "unknown command", 2: "address not allowed", 3: "loader area is locked", 4: "flash chip not recognised",
          5: "erase failed", 6: "programming failed", 7: "read-back did not match", 8: "wrong length"}

class GhostError(Exception): pass

class Ghost:
    def __init__(self, port):
        self.s = serial.serial_for_url(port, 115200, timeout=0.05)
        self.seq = 0

    def _recv(self, cmd, seq, timeout):
        end, b = time.monotonic() + timeout, b""
        while time.monotonic() < end:
            b += self.s.read(max(1, self.s.in_waiting if hasattr(self.s, "in_waiting") else 1))
            i = b.find(b"gl")
            while i >= 0:
                if len(b) < i + 8: break
                c, q, st, _, n = struct.unpack_from("<BBBBH", b, i + 2)
                if n <= SECTOR and c == cmd and q == seq:
                    if len(b) < i + 12 + n: break
                    if zlib.crc32(b[i + 2:i + 8 + n]) == struct.unpack_from("<I", b, i + 8 + n)[0]:
                        return st, b[i + 8:i + 8 + n]
                i = b.find(b"gl", i + 1)
        return None

    def ask(self, cmd, addr=0, data=b"", timeout=2.0, tries=4):
        for _ in range(tries):
            self.seq = (self.seq + 1) & 255
            body = struct.pack("<BBIH", ord(cmd), self.seq, addr, len(data)) + data
            self.s.reset_input_buffer() if self.s.port and not str(self.s.port).startswith("socket") else None
            self.s.write(b"GL" + body + struct.pack("<I", zlib.crc32(body)))
            r = self._recv(ord(cmd), self.seq, timeout + len(data) / 11000)
            if r:
                if r[0]: raise GhostError("the Ghost refused: %s (at 0x%06X)" % (STATUS.get(r[0], r[0]), addr))
                return r[1]
        raise GhostError("no answer from the Ghost")

    def connect(self, wait=60):
        print("Waiting for the Ghost: plug it in now (or replug it)...", flush=True)
        end = time.monotonic() + wait
        while time.monotonic() < end:
            try: d = self.ask("I", timeout=0.15, tries=1)
            except GhostError: continue
            diag = struct.unpack_from("<6I", d, 8)
            print("Connected: loader v%d, %s serial, flash ID %06X, firmware %s" % (
                d[0], "software" if d[1] else "hardware", int.from_bytes(d[4:7], "big"), "installed" if d[2] else "none"))
            print("  start-up state: " + " ".join("%08x" % x for x in diag))
            return d
        raise GhostError("no Ghost found. Check GND, RX/TX, the NRST jumper (off) and that the inner light blinks")

    def read(self, addr, n):
        out = b""
        while len(out) < n:
            k = min(1024, n - len(out))
            r = self.ask("R", addr + len(out), struct.pack("<H", k))
            if len(r) != k: raise GhostError("short read")
            out += r
        return out

    def crc(self, addr, n):
        return struct.unpack("<I", self.ask("C", addr, struct.pack("<I", n), timeout=30))[0]

    def unlock(self): self.ask("U", 0, struct.pack("<I", 0x45564F4C))

    def write(self, addr, data):
        """Write whole sectors in the order given, skipping those already right."""
        self.sectors([(addr + i, data[i:i + SECTOR]) for i in range(0, len(data), SECTOR)])

    def sectors(self, todo):
        wrote = 0
        for i, (a, d) in enumerate(todo):
            assert len(d) == SECTOR and a % SECTOR == 0 and LOADER <= a < END
            if self.crc(a, SECTOR) != zlib.crc32(d):
                self.ask("S", a, d, timeout=5)
                wrote += 1
            print("\r  %d/%d sectors checked, %d written " % (i + 1, len(todo), wrote), end="", flush=True)
        print()

def pad(b): return b + b"\xff" * (-len(b) % SECTOR)

def cmd_info(g, a): pass

def cmd_test(g, a):
    t = time.monotonic()
    for i in range(20):
        d = os.urandom(SECTOR)
        if g.ask("E", 0, d, tries=1) != d: raise GhostError("the link corrupted data")
    print("Link: 160 KB sent and returned without an error (%.0f s)" % (time.monotonic() - t))
    at = SPARE
    old = g.read(at, SECTOR)
    if old != b"\xff" * SECTOR: raise GhostError("the spare sector is not blank; flash test skipped")
    d = os.urandom(SECTOR)
    g.ask("S", at, d, timeout=5)
    ok = g.read(at, SECTOR) == d
    g.ask("S", at, old, timeout=5)
    if not ok or g.read(at, SECTOR) != old: raise GhostError("flash test FAILED")
    print("Flash: spare sector written, read back and blanked again\nPASS")

def cmd_backup(g, a):
    if os.path.exists(a.file): raise GhostError("%s already exists" % a.file)
    out = bytearray()
    while len(out) < SIZE:
        out += g.read(len(out), 16384)
        print("\r  %d%%" % (100 * len(out) // SIZE), end="", flush=True)
    print()
    for at in range(0, SIZE, 0x40000):
        if g.crc(at, 0x40000) != zlib.crc32(out[at:at + 0x40000]): raise GhostError("backup does not match the chip")
    with open(a.file, "wb") as f: f.write(out)
    print("Saved and checked. SHA-256 " + hashlib.sha256(out).hexdigest())

def cmd_flash(g, a):
    code = open(a.file, "rb").read()
    code += b"\xff" * (-len(code) % 16)
    if not 16 <= len(code) <= SLOT - 512: raise GhostError("firmware size is out of range")
    h = struct.pack("<4sII", b"GHO1", len(code), zlib.crc32(code))
    img = pad((h + struct.pack("<I", zlib.crc32(h))).ljust(512, b"\xff") + code)
    todo = [(APP + i, img[i:i + SECTOR]) for i in range(0, len(img), SECTOR)]
    if g.read(STAGE, 4) == b"GHS1":
        g.ask("S", STAGE, b"\xff" * SECTOR, timeout=5)   # a waiting Wi-Fi update would replace this one
    if g.crc(APP, SECTOR) != zlib.crc32(todo[0][1]):
        g.ask("S", APP, b"\xff" * SECTOR, timeout=5)     # a half-written firmware must not look valid
    g.sectors(todo[1:] + todo[:1])                        # header goes last
    if g.crc(APP, len(img)) != zlib.crc32(img): raise GhostError("final check FAILED")
    print("VERIFIED. Restarting the Ghost.")
    g.ask("B")

def cmd_restore(g, a):
    d = open(a.file, "rb").read()
    if len(d) != SIZE: raise GhostError("this is not a full 4 MB dump")
    same = [(0, 0x10000, "bootloader"), (0x10000, 0x69000, "Wi-Fi firmware")]
    for at, n, name in same:
        if g.crc(at, n) != zlib.crc32(d[at:at + n]): raise GhostError("the dump's %s differs from this Ghost's; nothing written" % name)
    todo = [(at, d[at:at + SECTOR]) for at in range(APP, END, SECTOR)]
    g.sectors(todo)
    own = [(at, d[at:at + SECTOR]) for at in range(LOADER, APP, SECTOR)]
    if any(g.crc(at, SECTOR) != zlib.crc32(x) for at, x in own):
        print("Now replacing the loader itself. Do NOT unplug for a few seconds.")
        g.unlock()
        g.sectors(own[1:] + own[:1])
    if g.crc(LOADER, END - LOADER) != zlib.crc32(d[LOADER:END]):
        raise GhostError("final check FAILED. Leave the Ghost plugged in and run restore again now")
    print("VERIFIED. Restarting the Ghost.")
    g.ask("B")

def cmd_loader(g, a):
    d = open(a.file, "rb").read()
    if not 512 < len(d) <= SECTOR or d[:2] != b"\x72\xb6" or b"GHOST LOADER" not in d: raise GhostError("this is not a Ghost loader")
    new = d.ljust(APP - LOADER, b"\xff")                  # the code fits one sector: about 0.1 s of risk
    print("Replacing the loader. Do NOT unplug.")
    g.unlock()
    g.write(LOADER, new)
    if g.crc(LOADER, len(new)) != zlib.crc32(new): raise GhostError("final check FAILED. Leave the Ghost plugged in and run this again now")
    print("VERIFIED. Restarting the Ghost.")
    g.ask("B")

def cmd_boot(g, a): g.ask("B"); print("Restarting.")

def cmd_console(g, a):
    """Plain terminal. Sends only what you type, so it never disturbs the firmware."""
    import msvcrt
    print("Console open. Press Enter if it is quiet, Ctrl+C to leave.", flush=True)
    try:
        while True:
            d = g.s.read(max(1, g.s.in_waiting))
            if d: sys.stdout.write(d.decode("utf-8", "replace")); sys.stdout.flush()
            while msvcrt.kbhit():
                c = msvcrt.getwch()
                if c in "\x00\xe0": msvcrt.getwch(); continue        # arrow and function keys
                if c == "\x03": raise KeyboardInterrupt
                g.s.write(c.encode("utf-8"))
    except KeyboardInterrupt: print("\nConsole closed.")

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", default="COM7")
    p.add_argument("command", choices=["info", "test", "backup", "flash", "restore", "loader", "boot", "console"])
    p.add_argument("file", nargs="?")
    p.add_argument("--wait", type=int, default=60, help="seconds to wait for the Ghost")
    p.add_argument("--console", action="store_true", help="open the console afterwards")
    a = p.parse_args()
    if a.command in ("backup", "flash", "restore", "loader") and not a.file: p.error(a.command + " needs a file")
    try:
        g = Ghost(a.port)
        if a.command != "console": g.connect(a.wait)
        globals()["cmd_" + a.command](g, a)
        if a.console and a.command != "console": cmd_console(g, a)
    except (GhostError, OSError, serial.SerialException) as e:
        print("\nERROR: %s" % e); sys.exit(1)

if __name__ == "__main__": main()
