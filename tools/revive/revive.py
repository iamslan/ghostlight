"""Un-freezes the Ghost's Wi-Fi core over serial, without unplugging it. Changes nothing in its flash.
  python revive.py [--port COM7]            full reset, then start the Ghost again
  python revive.py --waiting                it already waits in the factory boot code (sends "CCCC")
Do not type anything on the serial port meanwhile: the factory code gives up on an unexpected
byte, and then only unplugging helps."""
import argparse, os, sys, time, serial
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c.to_bytes(2, "big")
def packet(n, d): d = d.ljust(128, b"\xff"); return bytes([1, n & 255, ~n & 255]) + d + crc(d)
def wait(s, wanted, t):
    end, seen = time.monotonic() + t, b""
    while time.monotonic() < end:
        c = s.read(1); seen += c
        if c and c in wanted: return c, seen
    return b"", seen
def send(s, data, patience=45):
    """True once the factory code has taken it all. Never sends a cancel: that would hang the factory code."""
    got, seen = b"", b""; end = time.monotonic() + patience
    while time.monotonic() < end and not seen.endswith(b"CCC"): seen += s.read(1)            # three in a row: not just a letter in a text
    print("factory code %s" % ("is waiting" if seen.endswith(b"CCC") else "does NOT answer: %r" % seen[:400]))
    if not seen.endswith(b"CCC"): return False
    time.sleep(0.2); s.reset_input_buffer(); n = 1
    for i in range(0, len(data), 128):
        for attempt in range(10):
            s.write(packet(n, data[i:i + 128])); c, seen = wait(s, b"\x06\x15", 3)
            if c == b"\x06": break
            time.sleep(0.2); s.reset_input_buffer()
        else: print("block %d was not accepted (%r)" % (n, seen[-20:])); return False
        n += 1
    for _ in range(5):
        s.write(b"\x04"); c, seen = wait(s, b"\x06\x15", 2)
        if c == b"\x06": print("program sent, %d bytes" % len(data)); return True
    return False
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--port", default="COM7"); p.add_argument("--waiting", action="store_true"); p.add_argument("--listen", type=float, default=25)
    a = p.parse_args(); data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "start.bin"), "rb").read()
    with serial.Serial(a.port, 115200, timeout=0.05) as s:
        if not a.waiting: s.write(b"\rfull-reset-for-revive\r")
        ok = send(s, data); end = time.monotonic() + (a.listen if ok else 5)
        while time.monotonic() < end: sys.stdout.write(s.read(max(1, s.in_waiting)).decode("ascii", "replace").replace("\r", "")); sys.stdout.flush()
    print(); sys.exit(not ok)
if __name__ == "__main__": main()
