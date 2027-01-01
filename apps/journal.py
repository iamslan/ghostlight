"""The log, and the report file somebody can post on GitHub when something does not work.

Nothing private goes in: no keys, codes, passwords, addresses or names, and never what the Ghost was asked or told to say.
Everything is cleaned when it is written and once more when the report is made.
"""
import datetime, os, platform, re, socket, sys, threading
VERSION = "0.21.0"
ISSUES = "https://github.com/iamslan/ghostlight/issues/new"
PRIVATE = ("code", "bungie_key", "bungie_name", "bungie_client", "bungie_secret", "ha_url", "ha_token", "ha_agent", "ai_key", "twitch")
_config = {}; _seen = {}
# When Windows is too busy to say its version, Python runs "ver" in a shell, and a black window flashes up. Without an answer
# from here it asks Windows directly instead (sys.getwindowsversion). onnxruntime asks too, so this must come before it loads.
if os.name == "nt": platform._syscmd_ver = lambda system="", release="", version="", *a, **k: (system, release, version)
IP4 = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])")

def _address(m):
    a = m[0]
    if a.startswith("127.") or a == "0.0.0.0": return a
    return "[address %d]" % _seen.setdefault(a, len(_seen) + 1)              # the same one keeps its number, so a report still makes sense
def clean(s):
    hide = [str(_config.get(k) or "") for k in PRIVATE] + [str(v) for v in (_config.get("bungie_pass") or {}).values() if isinstance(v, str)]
    for x in sorted(hide, key=len, reverse=True):
        if len(x) >= 4: s = re.sub(re.escape(x), "[hidden]", s, flags=re.I)
    s = re.sub(r"(?i)\b(code|token|key|secret|password|state)=[^\s&\"']+", r"\1=[hidden]", s)
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[e-mail]", s)
    s = re.sub(r"(?i)([a-z]:[\\/]+users[\\/]+|/home/|/Users/)[^\\/\"'\r\n]+", r"\1[me]", s)
    for x in (os.path.basename(os.path.expanduser("~")), socket.gethostname()):
        if len(x) >= 3: s = re.sub(r"(?<!\w)" + re.escape(x) + r"(?!\w)", "[me]", s, flags=re.I)
    s = re.sub(r"(?i)\b[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}\b", "[device]", s)
    s = re.sub(r"(?i)(?<![\w:])(?=[0-9a-f:]*[0-9a-f])(?:[0-9a-f]{0,4}:){3,7}[0-9a-f]{0,4}(?![\w:])", "[address]", s)
    return IP4.sub(_address, s)

class Log:
    """Looks like a file. Every line gets the time and is cleaned; at 1 MB a new file starts and the last one is kept."""
    encoding = "utf-8"
    def __init__(self, path): self.path, self.part, self.lock = path, "", threading.Lock()
    def write(self, s):
        with self.lock:
            *lines, self.part = (self.part + s).split("\n")
            if not lines: return len(s)
            try:
                if os.path.exists(self.path) and os.path.getsize(self.path) > 1_000_000: os.replace(self.path, self.path + ".old")
                with open(self.path, "a", encoding="utf-8") as f: f.writelines("%s  %s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), clean(l)) for l in lines if l.strip())
            except OSError: pass
        return len(s)
    def flush(self): pass
    def isatty(self): return False
def start(path):
    sys.stdout = sys.stderr = Log(path); print("---- Ghostlight %s starts, %s, Python %s" % (VERSION, platform.platform(), platform.python_version()))
def knows(config):
    """From now on, what is in these settings is hidden."""
    global _config; _config = config
def tail(path, lines=400):
    try:
        with open(path, encoding="utf-8", errors="replace") as f: return clean("".join(f.readlines()[-lines:])).strip() or "(empty)"
    except OSError: return "(none)"

def report(app, folder):
    """The text of the report"""
    c, g = app.c, app.ghost; s = app.state(); yes = lambda x: "yes" if x else "no"
    facts = [("Ghostlight", VERSION), ("Ghost connected", yes(s["connected"])), ("Ghost firmware", s["version"] or "unknown"), ("Windows", platform.platform()), ("Language", c["lang"]),
             ("Voice", "%s, %s; voices on this PC: %s" % (c["style"], c["gender"], ", ".join(app.voice.speaks() or []) or "unknown")), ("Ghost address", "set" if c["ghost"] else "finds it by itself"),
             ("Player", ", ".join("%s %s" % x for x in s["player"].items()) or "unknown"), ("Lights", "; ".join("%s: %s, %s" % (n, "on" if l.get("on") else "off", l.get("effect") or "None") for n, l in s["lights"].items()) or "unknown"),
             ("Switched on", ", ".join(k for k in ("speak_up", "follow_game", "game_lights", "pc_sound", "twitch_chat", "light_sound", "claude_lights") if c.get(k)) or "nothing") , ("Tells about its life", c["chatter"]),
             ("Filled in", ", ".join(k for k in PRIVATE[1:] if c.get(k)) or "nothing"), ("Game problem", app.problem or "none"), ("PC sound problem", app.sound.problem or "none"), ("Claude connected", yes(s["claude"]["on"]))]
    text = "# Ghostlight report\n\n**What did you do, and what happened instead?**\n\n(write it here)\n\n" + "\n".join("- %s: %s" % (k, clean(str(v))) for k, v in facts) + "\n"
    for title, name in (("Program", "log.txt"), ("Window", "window-log.txt"), ("Installer", "install-log.txt")): text += "\n## %s\n\n```\n%s\n```\n" % (title, tail(os.path.join(folder, name)).replace("```", "'''"))
    return text
def save(text):
    """Puts it into Downloads and returns the path."""
    home = os.path.expanduser("~"); d = next((p for p in (os.path.join(home, "Downloads"), os.path.join(home, "Desktop"), home) if os.path.isdir(p)))
    p = os.path.join(d, "Ghostlight report %s.txt" % datetime.datetime.now().strftime("%Y-%m-%d %H.%M.%S"))
    with open(p, "w", encoding="utf-8") as f: f.write(text)
    return p
