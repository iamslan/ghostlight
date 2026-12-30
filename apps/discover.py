"""Find the Ghost on the home network, so nobody has to type an address.

The Ghost announces itself over mDNS like any ESPHome device (_esphomelib._tcp.local). We ask once and read the
answers for a moment, then pick the first private address that replied. No library: a small multicast question."""
import socket, struct, time, ipaddress

GROUP, PORT = "224.0.0.251", 5353

def _query(name):
    q = b"".join(struct.pack("B", len(p)) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack(">HHHHHH", 0, 0, 1, 0, 0, 0) + q + struct.pack(">HH", 12, 1)      # one PTR question

def _a_records(packet):
    """Every A record's IPv4 in a response, without fully parsing the names (we only need the 4-byte answers)."""
    out = []
    for i in range(len(packet) - 11):
        # type A (0x0001), class IN with cache-flush bit ignored (0x0001 or 0x8001), ttl, rdlength 4
        typ, cls = struct.unpack(">HH", packet[i:i + 4])
        if typ == 1 and (cls & 0x7fff) == 1:
            rdlen = struct.unpack(">H", packet[i + 8:i + 10])[0]
            if rdlen == 4:
                ip = ".".join(str(b) for b in packet[i + 10:i + 14])
                try:
                    if ipaddress.ip_address(ip).is_private: out.append(ip)
                except ValueError: pass
    return out

def find(seconds=2.0, service="_esphomelib._tcp.local"):
    """Returns the Ghost's address, or None. Best effort: a quiet network or a firewall simply gives None."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try: s.bind(("", PORT))
        except OSError: s.bind(("", 0))                       # another mDNS listener already has 5353; ask anyway
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.settimeout(0.5)
        s.sendto(_query(service), (GROUP, PORT))
        found, end = [], time.monotonic() + seconds
        while time.monotonic() < end:
            try: data, _ = s.recvfrom(4096)
            except socket.timeout: continue
            except OSError: break
            for ip in _a_records(data):
                if ip not in found: found.append(ip)
            if found: return found[0]
        return found[0] if found else None
    finally:
        s.close()

if __name__ == "__main__":
    print(find() or "no Ghost found")
