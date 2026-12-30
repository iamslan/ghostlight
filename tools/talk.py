"""Run console commands on the Ghost and print what it answers.
  python talk.py [--port COM7] SECONDS:COMMAND ...     (waits SECONDS after each command)"""
import sys, time, serial
a = sys.argv[1:]; port = "COM7"
if a[:1] == ["--port"]: port, a = a[1], a[2:]
s = serial.Serial(port, 115200, timeout=0.05)
def listen(t):
    end = time.monotonic() + t
    while time.monotonic() < end:
        d = s.read(max(1, s.in_waiting))
        if d: sys.stdout.write(d.decode("utf-8", "replace").replace("\r", "")); sys.stdout.flush()
for x in a:
    t, c = x.split(":", 1)
    s.write(c.encode() + b"\r"); listen(float(t))
print()
