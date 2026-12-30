"""Find the Ghost on the home network, so nobody has to type an address.

The Ghost announces itself over mDNS like an ESPHome device (_esphomelib._tcp.local). It does not answer questions;
it just calls out to the multicast group 224.0.0.251:5353 every 20 seconds (every 2 seconds for the first few after it
starts). So we join that group and listen, collecting every address we hear. No library: a small multicast listener.

A long-lived Scanner keeps listening in the background, which suits a program that is already waiting to connect.
find() is a one-shot wrapper for the command line."""
import socket, struct, time, ipaddress

GROUP, PORT = "224.0.0.251", 5353

def _query(name):
    q = b"".join(struct.pack("B", len(p)) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack(">HHHHHH", 0, 0, 1, 0, 0, 0) + q + struct.pack(">HH", 12, 0x8001)   # one PTR question, unicast reply welcome

def _a_records(packet):
    """Every A record's IPv4 in a packet, without fully parsing the names (we only need the 4-byte answers)."""
    out = []
    for i in range(len(packet) - 13):
        typ, cls = struct.unpack(">HH", packet[i:i + 4])
        if typ == 1 and (cls & 0x7fff) == 1:                      # type A, class IN (cache-flush bit ignored)
            if struct.unpack(">H", packet[i + 8:i + 10])[0] == 4:  # rdlength 4
                ip = ".".join(str(b) for b in packet[i + 10:i + 14])
                try:
                    if ipaddress.ip_address(ip).is_private and ip not in out: out.append(ip)
                except ValueError: pass
    return out

def _local_ips():
    out = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in out: out.append(ip)
    except OSError: pass
    return out

def _open(service):
    """A non-blocking socket joined to the mDNS group, or None if the network will not allow it."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try: s.bind(("", PORT)); joined = True
        except OSError: s.bind(("", 0)); joined = False          # another listener holds 5353 alone: we can still send
        if joined:
            for nic in ["0.0.0.0"] + _local_ips():               # every interface, so the Ghost's Wi-Fi is covered
                try: s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(GROUP) + socket.inet_aton(nic))
                except OSError: pass
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        try: s.sendto(_query(service), (GROUP, PORT))            # harmless nudge for anything that does answer questions
        except OSError: pass
        s.setblocking(False)
        return s
    except OSError:
        return None

class Scanner:
    """Listens for Ghost announcements. poll() returns every address heard so far; it never raises."""
    def __init__(self, service="_esphomelib._tcp.local"):
        self.service = service; self.seen = []; self.s = None; self.ips = []; self.last = 0.0; self._reopen()
    def _reopen(self):
        self.close(); self.s = _open(self.service); self.ips = _local_ips(); self.last = time.monotonic()
    def poll(self):
        if self.s is None or _local_ips() != self.ips or time.monotonic() - self.last > 60:   # first try, the network changed, or it has gone quiet: (re)join the group
            self._reopen()
        s = self.s
        if s is None: return list(self.seen)
        heard = False
        while True:
            try: data = s.recvfrom(65535)[0]                     # a full datagram: Windows errors on an under-sized buffer instead of truncating
            except (BlockingIOError, socket.timeout): break
            except OSError: self.close(); break
            heard = True
            for ip in _a_records(data):
                if ip not in self.seen: self.seen.append(ip)
        if heard: self.last = time.monotonic()
        return list(self.seen)
    def close(self):
        if self.s:
            try: self.s.close()
            except OSError: pass
        self.s = None

def find(seconds=22.0, service="_esphomelib._tcp.local"):
    """Listen for a while and return every Ghost address heard (a list, newest network first). Best effort."""
    sc = Scanner(service)
    try:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            sc.poll(); time.sleep(0.3)
        return sc.poll()
    finally:
        sc.close()

if __name__ == "__main__":
    print("\n".join(find()) or "no Ghost found")
