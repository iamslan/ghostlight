"""Looking for a newer Ghostlight on GitHub.

Once the repository is public, each release is tagged with a version (like 0.20.0) and carries the Windows
zip (the installer and this PC program together). This module reads the newest release, says whether it is
newer than what is running, and downloads and checks the zip. It never flashes anything itself: the PC program
replaces itself, and the Ghost is updated by the installer, which holds the matching firmware and your key.

Nothing private leaves the PC: a plain GET to GitHub's public API, a generic User-Agent, no name or address.
While the repository is still private the API answers "not found", which here simply means "no update".
"""
import hashlib, json, os, re, urllib.request

REPO = os.environ.get("GHOST_REPO", "iamslan/ghostlight")
API = "https://api.github.com/repos/%s/releases/latest" % REPO
COUNTER = "https://github.com/%s/releases/download/counter/counted.txt" % REPO      # one fetch = one Ghost: GitHub counts how often this tiny file was downloaded
AGENT = "Ghostlight"                                           # never the user's name: see the privacy rule

def _open(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"}), timeout=timeout)
def _get_json(url, timeout=6):
    with _open(url, timeout) as r: return json.load(r)
def _get_bytes(url, timeout=120, limit=300 * 1024 * 1024):
    with _open(url, timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit: raise ValueError("the download is larger than expected")
    return data

def parse(v):
    """'v0.20.1' or '0.20.1' -> (0, 20, 1); unknown -> ()."""
    nums = "".join(c if c.isdigit() or c == "." else " " for c in (v or "")).split()
    return tuple(int(n) for n in (nums[0].split(".") if nums else []) if n != "")
def newer(a, b):
    """Is version a newer than version b? Unknown versions are never newer; 0.20 and 0.20.0 count as the same."""
    pa, pb = parse(a), parse(b)
    if not pa: return False
    n = max(len(pa), len(pb))                                   # pad to the same width so 0.20 is not read as older than 0.20.0
    return pa + (0,) * (n - len(pa)) > pb + (0,) * (n - len(pb))

def brief(notes, version, most=5):
    """The release page in a few plain lines for the card: only what is new in this version, without markdown or addresses."""
    lines, on, found = [], False, False
    for l in (notes or "").splitlines():
        head = re.match(r"\s*#+\s*(.*)", l)
        if head: on = bool(re.search(r"(?<![\d.])%s(?![\d.])" % re.escape(version), head[1])); found |= on
        elif on: lines.append(l)
    if not found:                                                # no heading names the version: the lines before the first heading
        for l in (notes or "").splitlines():
            if l.lstrip().startswith("#"): break
            lines.append(l)
    plain = []
    for l in lines:
        l = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", l))
        l = re.sub(r"\s+", " ", re.sub(r"https?://\S+|\*\*|`", "", l)).strip()
        if l: plain.append(l if len(l) <= 240 else l[:239].rsplit(" ", 1)[0] + "…")
    return "\n".join(plain[:most])

def latest(get_json=_get_json, timeout=6):
    """The newest release as {version, notes, page, zip:{name,url,size}, sha} or None when there is none.

    Any trouble (offline, still private, nothing published) returns None, so the caller simply shows no update."""
    try:
        rel = get_json(API, timeout)
    except Exception:
        return None
    if not isinstance(rel, dict) or rel.get("draft"): return None
    version = ".".join(str(n) for n in parse(rel.get("tag_name") or rel.get("name") or ""))
    if not version: return None
    assets = {a.get("name", ""): a for a in rel.get("assets", []) if isinstance(a, dict)}
    zip_a = next((a for n, a in assets.items() if n.lower().endswith("windows.zip")), None)
    sha, fw = {}, ""
    if "manifest.json" in assets:                             # tiny file next to the zip: names -> sha256, plus the firmware version this release installs
        try:
            man = get_json(assets["manifest.json"]["browser_download_url"], timeout)
            sha, fw = man.get("sha256", {}) or {}, man.get("fw_version", "") or ""
        except Exception: sha, fw = {}, ""
    return {"version": version, "notes": brief(rel.get("body"), version), "page": rel.get("html_url") or "",
            "zip": zip_a and {"name": zip_a.get("name"), "url": zip_a.get("browser_download_url"), "size": zip_a.get("size")},
            "sha": sha, "fw": fw}

def count(get_bytes=_get_bytes):
    """Adds this Ghost to the public number of Ghosts that are back. Only after the owner's click; nothing about them is sent."""
    get_bytes(COUNTER, 15)

def download(url, dest, sha=None, get_bytes=_get_bytes, timeout=180):
    """Fetch the zip to dest and, when a SHA-256 is known, refuse a file that does not match. Returns dest."""
    data = get_bytes(url, timeout)
    if sha and hashlib.sha256(data).hexdigest() != sha.lower():
        raise ValueError("the downloaded file is not the one the release lists; it was thrown away")
    tmp = dest + ".part"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, dest)
    return dest

def _find(root, name):
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.lower() == name.lower(): return os.path.join(dp, f)
    return None

def stage(info, into, get_bytes=_get_bytes):
    """Download the release zip and unpack it, safely, into `into`/update. Returns the installer and companion paths.

    The PC program never replaces itself or flashes the Ghost from here: it hands the unpacked Ghostlight.exe the job,
    because only that installer holds the matching firmware and the owner's key."""
    import shutil, zipfile
    z = info.get("zip")
    if not z or not z.get("url"): raise ValueError("this release has no Windows download")
    work = os.path.join(into, "update")
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work, exist_ok=True)
    zp = os.path.join(work, "release.zip")
    sha = (info.get("sha") or {}).get(z.get("name"))
    if not sha: raise ValueError("this release lists no checksum for its download, so nothing is installed")  # never run an unverified .exe
    download(z["url"], zp, sha, get_bytes)
    root = os.path.realpath(work)
    with zipfile.ZipFile(zp) as arc:
        for m in arc.namelist():                                  # refuse any path that would escape the folder (zip slip)
            p = os.path.realpath(os.path.join(work, m))
            if p != root and not p.startswith(root + os.sep): raise ValueError("the zip tries to write outside its folder")
        arc.extractall(work)
    os.remove(zp)
    return {"updater": _find(work, "Ghostlight.exe"), "companion": _find(work, "GhostlightCompanion.exe"), "dir": work}

def state(app_version, ghost_version, info):
    """What the PC program shows: is a newer app out, and can the Ghost move up? `info` is latest() or None."""
    app_have = bool(info) and newer(info["version"], app_version)
    fw = (info.get("fw") or info["version"]) if info else None  # the firmware this release's installer flashes; may trail the app, so a companion-only release offers no reflash
    ghost_have = bool(info) and bool(ghost_version) and newer(fw, ghost_version)  # offline, the download path can't flash, so offer nothing
    return {"checked": info is not None,
            "app": {"have": app_have, "version": info["version"] if app_have else None,
                    "notes": info["notes"] if app_have else "", "page": info["page"] if info else "",
                    "zip": info["zip"] if app_have else None, "sha": (info["sha"].get(info["zip"]["name"]) if app_have and info["zip"] else None)},
            "ghost": {"have": ghost_have, "version": fw if ghost_have else None, "from": ghost_version}}
