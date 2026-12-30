"""Reacts to a Twitch channel: subscriptions, gifts, raids, cheers, and chat messages that start with !ghost.

It only reads the public chat, so it needs no account and no key.   python twitch.py CHANNEL   prints what it would say
"""
import re, socket, ssl, sys, threading, time

def unescape(v): return re.sub(r"\\(.)", lambda m: {"s": " ", ":": ";", "r": " ", "n": " "}.get(m[1], m[1]), v)
def parse(line):
    """(tags, who, command, parameters) of one chat line"""
    tags, who, line = {}, "", line.rstrip("\r\n")
    if line.startswith("@"): t, _, line = line[1:].partition(" "); tags = {k: unescape(v) for k, _, v in (x.partition("=") for x in t.split(";"))}
    if line.startswith(":"): who, _, line = line[1:].partition(" ")
    head, sep, tail = line.partition(" :"); p = head.split()
    return tags, who.split("!")[0], p[0] if p else "", p[1:] + ([tail] if sep else [])

def clean(s, n=160):
    """Strangers write this: no links, no wall of text, no letter repeated for ever."""
    s = re.sub(r"(?i)\b(?:https?://|www\.)\S+|\b\S+\.(?:com|net|org|gg|tv|io|ly)\b\S*", "a link", s); s = "".join(c if c.isprintable() else " " for c in s)
    return re.sub(r"\s+", " ", re.sub(r"(.)\1{4,}", r"\1\1\1", s)).strip()[:n]
def name(s): return clean(s.replace("_", " "), 30) or "Somebody"
def count(v): return int(v) if v.isdigit() else 0

def react(tags, who, command, p):
    """What the Ghost says about one line, or None. The second value is True for events that may interrupt."""
    if command == "USERNOTICE":
        k, n = tags.get("msg-id", ""), name(tags.get("display-name") or tags.get("login", ""))
        if k == "raid": v = count(tags.get("msg-param-viewerCount", "")); return "Incoming! %s is raiding with %d %s." % (name(tags.get("msg-param-displayName") or n), v, "Guardian" if v == 1 else "Guardians"), True
        if k == "sub": return "%s just joined the fireteam. Welcome, Guardian." % n, True
        if k == "resub": m = count(tags.get("msg-param-cumulative-months", "")); return "%s is back%s. The Light is strong with this one." % (n, " for month %d" % m if m > 1 else ""), True
        if k == "submysterygift": v = count(tags.get("msg-param-mass-gift-count", "")); return "%s brought %d %s for the fireteam!" % (n, v, "gift" if v == 1 else "gifts"), True
        if k == "subgift" and not tags.get("msg-param-community-gift-id"): return "%s gave %s a subscription. Generous." % (n, name(tags.get("msg-param-recipient-display-name", ""))), True
    if command == "PRIVMSG" and len(p) > 1:
        n = name(tags.get("display-name") or who)
        if count(tags.get("bits", "")): v = count(tags["bits"]); return "%s sent %d %s. Thank you, Guardian." % (n, v, "bit" if v == 1 else "bits"), True
        m = re.match(r"(?i)!ghost\s+(\S.*)", p[1])
        if m and clean(m[1]): return "%s says: %s" % (n, clean(m[1])), False
    return None

class Twitch:
    def __init__(self, channel, tell, chat=True, pause=15, connect=None):
        self.channel = re.sub(r"[^a-z0-9_]", "", channel.lower().rstrip("/").rsplit("/", 1)[-1])[:25]; self.tell, self.chat, self.pause = tell, chat, pause
        self.connect = connect or self._connect; self.on, self.joined, self.last, self.s = False, False, -1e9, None
    def _connect(self): return ssl.create_default_context().wrap_socket(socket.create_connection(("irc.chat.twitch.tv", 6697), 15), server_hostname="irc.chat.twitch.tv")
    def start(self): self.on = True; threading.Thread(target=self._run, daemon=True).start()
    def stop(self):
        self.on = self.joined = False; s = self.s
        try: s and s.shutdown(socket.SHUT_RDWR)      # wake the blocked read so the old channel is dropped at once
        except OSError: pass
        try: s and s.close()
        except OSError: pass
    def _run(self):
        wait = 2
        while self.on:
            try:
                self.s = self.connect(); self.s.settimeout(400)         # the service greets us about every five minutes
                self.s.sendall(("CAP REQ :twitch.tv/tags twitch.tv/commands\r\nNICK justinfan%d\r\nJOIN #%s\r\n" % (time.time_ns() % 89999 + 10000, self.channel)).encode()); f = self.s.makefile("rb")
                while self.on:
                    raw = f.readline(16384)
                    if not raw: break
                    line = raw.decode("utf-8", "replace"); tags, who, command, p = parse(line)
                    if command == "PING": self.s.sendall(b"PONG :" + (p[0] if p else "").encode() + b"\r\n")
                    elif command == "ROOMSTATE": self.joined, wait = True, 2
                    elif command == "RECONNECT": break
                    else: self.on_line(tags, who, command, p)
            except (OSError, ValueError): pass
            finally:
                self.joined = False
                try: self.s and self.s.close()
                except OSError: pass
            if self.on: time.sleep(wait); wait = min(120, wait * 2)
    def on_line(self, tags, who, command, p):
        if not self.on: return                        # a line that arrived as we were told to stop is not spoken
        r = react(tags, who, command, p)
        if not r: return
        text, event = r
        if not event and (not self.chat or time.monotonic() - self.last < self.pause): return
        if not event: self.last = time.monotonic()
        self.tell(text)

if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    t = Twitch(sys.argv[1], print); t.start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: pass
