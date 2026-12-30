"""Restart the Ghost N times over serial and time how long it takes to be back on Wi-Fi.  python restarts.py [N] [PORT]"""
import re, serial, sys, time
n = int(sys.argv[1]) if len(sys.argv) > 1 else 4; s = serial.Serial(sys.argv[2] if len(sys.argv) > 2 else "COM7", 115200, timeout=0.1); times = []
for i in range(n):
    s.reset_input_buffer(); s.write(b"\rrestart\r"); b = b""; t = time.monotonic()
    while time.monotonic() - t < 60 and b"Connected in" not in b: b += s.read(500)
    m = re.search(rb"Connected in (\d+) s", b); times.append(int(m[1]) if m else None)
    print("restart %d: %s, %.0f s in all, %d crash(es)" % (i + 1, "joined in %s s" % times[-1] if m else "NOT joined", time.monotonic() - t, b.count(b"Fault")), flush=True); time.sleep(1.5)
sys.exit(None in times)
