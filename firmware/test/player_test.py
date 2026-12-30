"""Plays real files on a real Ghost from this PC.  python player_test.py GHOST_IP MY_IP [MEDIA_DIR]"""
import http.server, os, subprocess, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools")); from ghostclient import *
ip, me = sys.argv[1:3]; D = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "media"); PORT = 8017; seen = []
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        seen.append(self.path); _, how, f = (self.path.split("/", 2) + [""])[:3]; t = time.monotonic()
        if how == "moved": self.send_response(302); self.send_header("Location", "http://%s:%d/length/%s" % (me, PORT, f)); self.send_header("Content-Length", "0"); self.end_headers(); return
        if how == "missing": self.send_error(404); return
        d = open(os.path.join(D, os.path.basename(f)), "rb").read(); self.send_response(200)
        if how == "length": self.send_header("Content-Length", str(len(d)))
        if how == "chunked": self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        try:
            for i in range(0, len(d), 2048):
                c = d[i:i + 2048]; self.wfile.write(b"%X\r\n%s\r\n" % (len(c), c) if how == "chunked" else c)
            if how == "chunked": self.wfile.write(b"0\r\n\r\n")
        except OSError: seen.append("cut")
srv = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def dur(f):
    if f == "piped.wav": return (os.path.getsize(os.path.join(D, f)) - 78) / 44100
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(D, f)]))
url = lambda p: "http://%s:%d/%s" % (me, PORT, p); bad = 0
def ok(n, c, note=""):
    global bad; bad += not c; print("PASS" if c else "FAIL", n, note, flush=True)
g = Ghost(ip); g.volume(0.45); print("Ghost", g.info["version"])
def timed(name, path, say):
    want = dur(path.split("/")[-1]); (g.say if say else g.play)(url(path))
    if not g.wait(lambda: g.player["state"] in (PLAYING, ANNOUNCING), 5): return ok(name, False, "never started")
    st, t = g.player["state"], time.monotonic(); g.wait(lambda: g.player["state"] == IDLE, want + 10); t = time.monotonic() - t
    ok(name, st == (ANNOUNCING if say else PLAYING) and want - .8 < t < want + 1.5, "%.1f s for a %.1f s file" % (t, want))
for a in (("speech, known length", "length/hello.mp3", True), ("speech, chunked as Home Assistant sends it", "chunked/hello.mp3", True), ("speech WAV as Home Assistant sends it", "chunked/piped.wav", True), ("speech, until the end", "close/hello.mp3", True), ("speech, redirected", "moved/hello.mp3", True),
          ("music MP3 160 kbit/s", "chunked/tone.mp3", False), ("WAV, 1.4 Mbit/s", "length/tone.wav", False)): timed(*a)
g.play(url("missing/x.mp3")); time.sleep(1.5); ok("missing file: back to idle", g.player["state"] == IDLE)
g.play("https://%s/x" % me); time.sleep(1); ok("https refused", g.player["state"] == IDLE)
want = dur("tone.mp3") + dur("hello.mp3"); g.play(url("length/tone.mp3")); g.wait(lambda: g.player["state"] == PLAYING); t = time.monotonic(); time.sleep(2)
g.say(url("chunked/hello.mp3")); a = g.wait(lambda: g.player["state"] == ANNOUNCING, 4); b = g.wait(lambda: g.player["state"] == PLAYING, 8); c = g.wait(lambda: g.player["state"] == IDLE, 12); t = time.monotonic() - t
ok("music pauses for speech, then goes on", a and b and c and abs(t - want) < 2, "%.1f s, expected %.1f" % (t, want))
g.play(url("length/tone.mp3")); g.wait(lambda: g.player["state"] == PLAYING); time.sleep(1); g.command("pause"); ok("pause", g.wait(lambda: g.player["state"] == PAUSED, 2)); time.sleep(1)
g.command("play"); ok("resume", g.wait(lambda: g.player["state"] == PLAYING, 2)); g.command("stop"); ok("stop", g.wait(lambda: g.player["state"] == IDLE, 2))
g.volume(0.5); g.close(); print("FAILED %d" % bad if bad else "ALL PASS"); sys.exit(bad > 0)
