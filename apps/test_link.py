"""The companion on a bad link: it waits out a short drop, notices a dead one, and says honestly how it is connected."""
import os, socket, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import ghostclient, server as S
bad = 0
def ok(what, x):
    global bad; print(("PASS " if x else "FAIL ") + what); bad += not x
class G:
    closed = False; info = {"version": "9"}; lights = {}; player = {}
class V:
    style = "ghost"
def dead(port): raise OSError("no cable")
c = S.Config(os.path.join(tempfile.mkdtemp(), "c.json")); c["serial"] = "COM99"
app = S.Ghostlight(c, connect=lambda t: G(), voice=V(), sconnect=dead)
ok("never seen: not connected, as a plain false", app.state()["connected"] is False)
t = time.monotonic()
try: app.need(); r = False
except ConnectionError: r = time.monotonic() - t < 1
ok("never seen: says so at once", r)
app._try("COM99", app.sconnect) or app._try("1.2.3.4")
ok("a cable is chosen but Wi-Fi is used: not called USB", app.state()["connected"] and not app.state()["usb"])
app.ghost.closed = True; new = G(); threading.Timer(1, lambda: setattr(app, "ghost", new)).start()
ok("a request waits out a short drop", app.need() is new)
app.sconnect = lambda p: G(); app._try("COM99", app.sconnect)
ok("over the cable: called USB", app.state()["usb"])
# a Ghost that answers the greeting and then goes silent
ls = socket.create_server(("127.0.0.1", 0)); kept = []
def silent():
    s, _ = ls.accept(); kept.append(s); s.sendall(b"\0" + bytes([2, 64]) + b"\x10\x01")
threading.Thread(target=silent, daemon=True).start()
g = ghostclient.Ghost("127.0.0.1", ls.getsockname()[1]); g.s.settimeout(.5); t = time.monotonic()
ok("a silent link is noticed", g.wait(lambda: g.closed, 45)); print("     after %.0f s" % (time.monotonic() - t))
# sounds go out in small packets, whole
import http.client, socketserver
sizes = []
class Spy(S.handler(app)):
    def reply(self, *a, **k): super().reply(*a, **k); sizes.append(self.connection.getsockopt(socket.IPPROTO_TCP, getattr(socket, "TCP_MAXSEG", 4)))
clip = os.urandom(200000); app.sounds["abc"] = (clip, "audio/wav"); web = S.Server(("127.0.0.1", 0), Spy); threading.Thread(target=web.serve_forever, daemon=True).start()
h = http.client.HTTPConnection("127.0.0.1", web.server_address[1], timeout=10); h.request("GET", "/sound/abc.wav"); ok("a sound arrives whole", h.getresponse().read() == clip)
g.wait(lambda: sizes, 3); ok("in small packets", bool(sizes) and sizes[0] <= 536); print("     size", sizes)
sys.exit(bad)
