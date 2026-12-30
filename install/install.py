"""Installs Ghostlight on a Ghost that still runs its original firmware, without opening it.   NOT PROVEN ON A REAL GHOST YET.

  python install.py            install, step by step          (Windows, on the Wi-Fi network the Ghost will live on)
  python install.py rescue     a Ghost with Ghostlight that cannot reach its Wi-Fi: give it other Wi-Fi details
  python install.py cleanup    put this PC's settings back, if a run was cut off

How it works: Bungie's update address no longer answers. This PC opens a hotspot, answers in its place, and offers our
package as an update. The Ghost downloads it and installs it with the updater it was built with."""
import argparse, getpass, http.server, json, os, secrets, socket, socketserver, struct, subprocess, sys, threading, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "tools")]
import ghostota, package
PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"; GATE = "192.168.137.1"; UPDATE_HOST = "d10u8i6su6clvi.cloudfront.net"
class Stop(Exception): pass

class Server(socketserver.ThreadingTCPServer):
    """Stands in for the old update server. Only for the hotspot: the package holds a Wi-Fi password."""
    allow_reuse_address = os.name != "nt"; daemon_threads = True
    def __init__(self, address, image):
        self.image, self.asked, self.sent, self.done = image, threading.Event(), 0, threading.Event(); super().__init__(address, Handler)
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; timeout = 60
    def answer(self, code, data=b"", kind="application/octet-stream"):
        self.send_response_only(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        for i in range(0, len(data), 4096): self.wfile.write(data[i:i + 4096]); yield i + len(data[i:i + 4096])
    def do_GET(self):
        s = self.server; path = self.path.split("?")[0]
        if self.headers.get("Host", "").split(":")[0] != UPDATE_HOST: any(self.answer(404)); return
        if path == "/latest/version.txt": s.asked.set(); all(self.answer(200, b"9.999", "text/plain")); return      # newer than any original
        if path in ("/latest/image.bin", "/requested/image.bin"):
            for s.sent in self.answer(200, s.image): pass
            self.wfile.flush(); s.done.set(); return
        any(self.answer(404))
    def log_message(self, *a): pass

def hotspot(mode, name="", password=""):
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(H, "hotspot.ps1"), mode] + ([name] if name else []), input=password + "\n", capture_output=True, text=True, timeout=120)
    if r.returncode: raise Stop("The hotspot: " + (r.stderr.strip().splitlines() or ["unknown problem"])[0])
def redirect(mode):
    q = lambda t: "'" + t.replace("'", "''") + "'"; args = '-NoProfile -ExecutionPolicy Bypass -File "%s" %s -Program "%s"' % (os.path.join(H, "redirect.ps1"), mode, sys.executable)
    r = subprocess.run([PS, "-NoProfile", "-Command", "$p=Start-Process %s -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList %s; exit $p.ExitCode" % (q(PS), q(args))], capture_output=True, text=True)
    if r.returncode: raise Stop("Windows did not allow the change (administrator rights are needed for the update address and the firewall).")
MARK = os.path.join(H, "redirect-is-on")
def cleanup():
    bad = []
    if os.path.exists(MARK):
        try: redirect("off"); os.remove(MARK)
        except Exception as e: bad.append(str(e))
    if os.path.exists(os.path.join(H, "original-hotspot.xml")):
        try: hotspot("restore")
        except Exception as e: bad.append(str(e))
    print("This PC's settings are back as they were." if not bad else "NOT everything is back yet: %s\nRun 'python install.py cleanup' to try again." % " ".join(bad))

def ask_wifi():
    print("\nWhich Wi-Fi will the Ghost use? It needs a 2.4 GHz network with a WPA2 password.")
    while True:
        name = input("  Name (capitals count): ").strip(); a = getpass.getpass("  Password (stays invisible): "); b = getpass.getpass("  Password again: ")
        if a != b: print("  The two passwords differ. Once more:"); continue
        try: package.settings_block(name, a, bytes(16)); return name, a
        except ValueError as e: print("  %s. Once more:" % str(e).capitalize())
def find(seconds, near=None):
    """Looks for a Ghost with our firmware: on the hotspot, or by its mDNS name on the home network."""
    end = time.monotonic() + seconds; q = struct.pack(">6H", 0, 0, 1, 0, 0, 0) + b"\x0c_esphomelib\x04_tcp\x05local\0" + struct.pack(">2H", 12, 0x8001)
    while time.monotonic() < end:
        seen = set()
        if near: seen = {"%s.%d" % (near, i) for i in range(2, 255)}
        else:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.5); s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
                try:
                    s.sendto(q, ("224.0.0.251", 5353)); stop = time.monotonic() + 3
                    while time.monotonic() < stop:
                        try: seen.add(s.recvfrom(2000)[1][0])
                        except socket.timeout: pass
                except OSError: time.sleep(2)
        found = []
        def look(ip):
            try: s, v, _, _ = ghostota.hello(ip, 4647, 2); s.close(); found.append((ip, v))
            except Exception: pass
        t = [threading.Thread(target=look, args=(ip,), daemon=True) for ip in seen]; [x.start() for x in t]; [x.join(6) for x in t]
        if found: return found[0]
        time.sleep(1)
def serve(image, address=(GATE, 80)):
    for i in range(20):                                       # the hotspot's address needs a moment
        try: s = Server(address, image); break
        except OSError as e:
            if i == 19: raise Stop("Another program uses port 80 on this PC (%s). Close it and try again." % e)
            time.sleep(1)
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s

def install(a):
    if os.path.exists(ghostota.KEYS): raise Stop("%s belongs to another Ghost. Move it to a safe place first: it is the only key to that Ghost." % os.path.abspath(ghostota.KEYS))
    loader, code = open(a.loader, "rb").read(), open(a.firmware, "rb").read()
    print("""Ghostlight installer

This replaces the Ghost's original firmware FOR GOOD: without a copy of its memory there is no way back.
It has worked in a simulation with the Ghost's own updater. It has NOT been proven on a real Ghost yet.
If it goes wrong, the Ghost must be opened to repair it. Only do this with a Ghost that is yours.""")
    if input("\nType INSTALL to go on: ").strip() != "INSTALL": raise Stop("Nothing was changed.")
    name, password = ask_wifi(); key = secrets.token_bytes(16); image = package.build(loader, code, package.settings_block(name, password, key)); lab = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10))
    print("\nPreparing this PC. Windows asks for permission once now, and once at the end.")
    try:
        hotspot("start", "GHOSTLIGHT-INSTALL", lab); open(MARK, "w").close(); redirect("on"); s = serve(image)
        # kept before the Ghost can have it: without this key nobody could update that Ghost
        json.dump({"key": key.hex()}, open(ghostota.KEYS, "w"))
        print("""
1. Plug the Ghost in, and put it in Wi-Fi setup mode as its leaflet says.
2. With a phone, join the Ghost's own Wi-Fi network and open http://192.168.0.1
3. There, choose the network GHOSTLIGHT-INSTALL with the password  %s
""" % lab)
        try:
            if not s.asked.wait(1800): raise Stop("The Ghost did not ask for an update within 30 minutes. Nothing was changed on it.")
            print("The Ghost asked for its update. DO NOT UNPLUG IT from here on.")
            end = time.monotonic() + 1800
            while not s.done.wait(1):
                print("\r  sent %d%%   " % (100 * s.sent // len(image)), end="", flush=True)
                if time.monotonic() > end: raise Stop("The download did not finish. Unplug the Ghost, plug it in again and restart this installer.")
            print("\r  sent 100%   \nThe Ghost now installs it by itself. Leave it plugged in.")
        except BaseException:
            if not s.sent: os.remove(ghostota.KEYS)           # the Ghost never got anything: the key opens nothing
            raise
        time.sleep(20); s.shutdown()                          # a second request would only repeat the same install
    finally: cleanup()
    print("Waiting for the Ghost on %s, up to 5 minutes..." % name); f = find(300)
    if f: remember(key, f[0]); print("\nDONE. The Ghost runs Ghostlight %s at %s.\nHome Assistant finds it by itself (ESPHome)." % (f[1], f[0]))
    else: print("\nThe Ghost was not found. Look in Home Assistant or in your router's list first. If it is not there, the Wi-Fi\nname or password may be wrong: run  python install.py rescue")
    print("Keep %s safe and private: it is the key to update this Ghost." % os.path.abspath(ghostota.KEYS))
def remember(key, ip): json.dump({"key": key.hex(), "ip": ip}, open(ghostota.KEYS, "w"))

def rescue(a):
    if not os.path.exists(ghostota.KEYS): raise Stop("%s is missing: without the Ghost's key this cannot work." % os.path.abspath(ghostota.KEYS))
    key = bytes.fromhex(json.load(open(ghostota.KEYS))["key"]); name, password = ask_wifi()
    try:
        hotspot("start", "GHOSTLIGHT-SETUP", ghostota.setup_password(key)); print("Unplug the Ghost, plug it in again, and wait. It looks for this PC every 3 minutes.")
        f = find(900, near=GATE.rsplit(".", 1)[0])
        if not f: raise Stop("The Ghost did not come within 15 minutes.")
        ghostota.new_wifi(f[0], 4647, key, name, password); print("The Ghost has the new Wi-Fi details, and restarts to use them.")
    finally: cleanup()
    f = find(180)
    if f: remember(key, f[0]); print("DONE. The Ghost is at %s." % f[0])
    else: print("Not found yet. If it stays away, check the name and password and run this again.")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("command", nargs="?", default="install", choices=["install", "rescue", "cleanup"])
    p.add_argument("--loader", default=os.path.join(H, "..", "loader", "loader.bin")); p.add_argument("--firmware", default=os.path.join(H, "..", "firmware", "build", "ghost.bin")); a = p.parse_args()
    try: {"install": install, "rescue": rescue, "cleanup": lambda a: cleanup()}[a.command](a)
    except (Stop, OSError, ghostota.OtaError) as e: print("\nSTOPPED. %s" % e); sys.exit(1)
    except KeyboardInterrupt: print("\nSTOPPED."); sys.exit(1)
