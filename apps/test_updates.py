"""Finding and checking a newer release, without touching the network."""
import hashlib, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import updates

ok = 0
def t(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name); ok += 1

# --- version parsing and comparison ---
t("parse strips the v", updates.parse("v0.20.1") == (0, 20, 1))
t("parse a bare version", updates.parse("0.19.1") == (0, 19, 1))
t("parse of junk is empty", updates.parse("") == () and updates.parse(None) == ())
t("newer is true when ahead", updates.newer("0.20.0", "0.19.1"))
t("newer is false when equal", not updates.newer("0.19.1", "0.19.1"))
t("newer is false when behind", not updates.newer("0.19.0", "0.19.1"))
t("unknown is never newer", not updates.newer("", "0.19.1"))
t("0.20 and 0.20.0 are the same", not updates.newer("0.20", "0.20.0") and not updates.newer("0.20.0", "0.20"))
t("0.20.1 is newer than 0.20", updates.newer("0.20.1", "0.20"))

# --- a fake release ---
ZIP = b"PK\x03\x04 pretend this is the windows zip " * 50
SHA = hashlib.sha256(ZIP).hexdigest()
REL = {"tag_name": "v0.20.0", "draft": False, "html_url": "https://github.com/iamslan/ghostlight/releases/tag/v0.20.0",
       "body": "Faster boot. A calmer voice.",
       "assets": [{"name": "Ghostlight-0.20.0-windows.zip", "browser_download_url": "https://x/zip", "size": len(ZIP)},
                  {"name": "manifest.json", "browser_download_url": "https://x/manifest"}]}
def fake_json(url, timeout=6):
    if url == updates.API: return REL
    if url == "https://x/manifest": return {"sha256": {"Ghostlight-0.20.0-windows.zip": SHA}, "fw_version": "0.20.0"}
    raise AssertionError("unexpected url " + url)

info = updates.latest(get_json=fake_json)
t("latest reads the version", info["version"] == "0.20.0")
t("latest keeps the notes", info["notes"] == "Faster boot. A calmer voice.")
t("latest finds the zip", info["zip"]["url"] == "https://x/zip")
t("latest reads the sha from the manifest", info["sha"]["Ghostlight-0.20.0-windows.zip"] == SHA)
t("latest reads the firmware version", info["fw"] == "0.20.0")

# --- the notes on the card: this version only, in plain words
LONG = """**All about it.**

### New in 0.20.1
- **Stuck?** See the [questions](https://github.com/iamslan/ghostlight/blob/main/docs/faq.md#a-very-long-address-without-any-space).
* `Faster`, see https://example.com/more

### New in 0.20.0
- Old news.
## Install
Get the zip."""
b = updates.brief(LONG, "0.20.1")
t("notes: only this version", b == "Stuck? See the questions.\nFaster, see")
t("notes: no markdown, no address", not any(x in b for x in ("**", "](", "http", "#", "`")))
t("notes: 0.20.1 is not 0.20.10", updates.brief(LONG.replace("0.20.1", "0.20.10"), "0.20.1") == "All about it.")
t("notes: never long", len(updates.brief("# 1.0\n" + "- word %s\n" % ("word " * 200) * 40, "1.0")) < 1300)
t("notes: none", updates.brief(None, "1.0") == "" == updates.brief("", "1.0"))

asked = []; updates.count(lambda u, t: asked.append(u))
t("counting fetches the counter file once, and nothing else", asked == ["https://github.com/iamslan/ghostlight/releases/download/counter/counted.txt"])

# a draft, or trouble, means no update
t("a draft release is ignored", updates.latest(get_json=lambda u, timeout=6: dict(REL, draft=True)) is None)
def boom(url, timeout=6): raise OSError("offline")
t("offline is simply no update", updates.latest(get_json=boom) is None)
t("still private is no update", updates.latest(get_json=lambda u, timeout=6: {"message": "Not Found"}) is None)

# --- the state the PC program shows ---
s = updates.state("0.19.1", "0.19.1", info)
t("state: a newer app is offered", s["app"]["have"] and s["app"]["version"] == "0.20.0")
t("state: its sha rides along", s["app"]["sha"] == SHA)
t("state: the Ghost can move up too", s["ghost"]["have"] and s["ghost"]["version"] == "0.20.0")
s2 = updates.state("0.20.0", "0.20.0", info)
t("state: nothing to do when current", not s2["app"]["have"] and not s2["ghost"]["have"])
s3 = updates.state("0.20.0", "0.19.1", info)
t("state: app current, Ghost behind -> only the Ghost", not s3["app"]["have"] and s3["ghost"]["have"])
s4 = updates.state("0.19.1", "0.19.1", None)
t("state: not checked yet is quiet", not s4["checked"] and not s4["app"]["have"] and not s4["ghost"]["have"])
s5 = updates.state("0.20.0", "0.19.1", None)
t("state: offline offers no Ghost update it cannot install", not s5["ghost"]["have"])

# a companion-only release: the app runs ahead of the firmware, so offer the app but not a needless reflash
split = {"version": "0.19.2", "fw": "0.19.1", "notes": "n", "page": "p", "zip": None, "sha": {}}
sp = updates.state("0.19.1", "0.19.1", split)
t("split: the newer app is offered", sp["app"]["have"] and sp["app"]["version"] == "0.19.2")
t("split: no reflash when the firmware is unchanged", not sp["ghost"]["have"])
sp2 = updates.state("0.19.1", "0.18.0", split)
t("split: a genuinely older Ghost still gets the firmware", sp2["ghost"]["have"] and sp2["ghost"]["version"] == "0.19.1")
old = {"version": "0.20.0", "fw": "", "notes": "", "page": "", "zip": None, "sha": {}}
t("split: no fw_version falls back to the release version", updates.state("0.20.0", "0.19.1", old)["ghost"]["have"])

# --- download verifies the sha ---
d = tempfile.mkdtemp()
dest = os.path.join(d, "x.zip")
updates.download("https://x/zip", dest, sha=SHA, get_bytes=lambda u, timeout=180: ZIP)
t("download writes the file", os.path.getsize(dest) == len(ZIP))
t("no leftover .part", not os.path.exists(dest + ".part"))
try:
    updates.download("https://x/zip", dest + "2", sha="deadbeef", get_bytes=lambda u, timeout=180: ZIP)
    t("a wrong sha is refused", False)
except ValueError:
    t("a wrong sha is refused", True)
t("the bad download is not kept", not os.path.exists(dest + "2"))

# --- stage: unpack the release and find the two programs ---
import io, zipfile
def make_zip(names):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n in names: z.writestr(n, b"x" * 20)
    return b.getvalue()

good = make_zip(["Ghostlight.exe", "GhostlightCompanion/GhostlightCompanion.exe", "GhostlightCompanion/ffmpeg.exe", "Read me.txt"])
SHA2 = hashlib.sha256(good).hexdigest()
info2 = {"version": "0.20.0", "zip": {"name": "rel.zip", "url": "https://x/rel"}, "sha": {"rel.zip": SHA2}}
d2 = tempfile.mkdtemp()
paths = updates.stage(info2, d2, get_bytes=lambda u, timeout=180: good)
t("stage finds the installer", paths["updater"] and paths["updater"].endswith("Ghostlight.exe"))
t("stage finds the companion", paths["companion"] and paths["companion"].endswith("GhostlightCompanion.exe"))
t("stage leaves no zip behind", not os.path.exists(os.path.join(paths["dir"], "release.zip")))
t("stage writes the files", os.path.exists(paths["updater"]) and os.path.getsize(paths["updater"]) == 20)

# a zip that tries to escape its folder is refused, and nothing is written outside
evil = make_zip(["Ghostlight.exe", "../escaped.exe"])
EVIL_SHA = hashlib.sha256(evil).hexdigest()
d3 = tempfile.mkdtemp()
try:
    updates.stage({"version": "0.20.0", "zip": {"name": "e.zip", "url": "https://x/e"}, "sha": {"e.zip": EVIL_SHA}}, d3, get_bytes=lambda u, timeout=180: evil)
    t("a zip-slip is refused", False)
except ValueError:
    t("a zip-slip is refused", True)
t("nothing escaped the staging folder", not os.path.exists(os.path.join(os.path.dirname(d3), "escaped.exe")))

# a release with no checksum for its zip is refused before anything is downloaded or run
d4 = tempfile.mkdtemp()
pulled = []
def should_not_pull(u, timeout=180): pulled.append(u); return good
try:
    updates.stage({"version": "0.20.0", "zip": {"name": "rel.zip", "url": "https://x/rel"}}, d4, get_bytes=should_not_pull)
    t("no checksum means no install", False)
except ValueError:
    t("no checksum means no install", True)
t("a release with no checksum is never even downloaded", not pulled)

print("\nALL %d UPDATE TESTS PASS" % ok)
