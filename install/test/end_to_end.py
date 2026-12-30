"""The whole no-opening install without a Ghost: a stand-in for the original app downloads from our server exactly as
the original does (one GET, needs "200" and the full announced length), then the real bootloader code installs it."""
import os, socket, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, ".."))
sys.argv = sys.argv[:1]
import run, install, package      # run.py's own checks come first
def get(path, port, host=install.UPDATE_HOST):
    s = socket.create_connection(("127.0.0.1", port), 5); s.sendall(("GET %s HTTP/1.1\r\nHost: %s\r\n\r\n" % (path, host)).encode()); d = b""
    while b"\r\n\r\n" not in d: d += s.recv(1000)
    h, b = d.split(b"\r\n\r\n", 1); n = int([x.split(b":")[1] for x in h.split(b"\r\n") if x.lower().startswith(b"content-length")][0])
    while len(b) < n:
        x = s.recv(4096)
        if not x: break
        b += x
    s.close(); return int(h.split()[1]), b, len(b) == n
image = run.pk; s = install.serve(image, ("127.0.0.1", 8099))
run.ok("a stranger's request gets nothing", get("/latest/image.bin", 8099, "192.168.137.1")[0] == 404 and s.sent == 0 and not s.done.is_set())
code, v, full = get("/latest/version.txt", 8099); run.ok("the version offered is newer than the original's", code == 200 and full and float(v) > 1.101 and s.asked.is_set())
code, b, full = get("/latest/image.bin", 8099); run.ok("the download is complete", code == 200 and full and b == image and s.done.wait(2) and s.sent == len(image))
r, d = run.boot(run.staged(b)); run.ok("what was downloaded installs", r == 10 and run.right(d)); print("END TO END PASS")
