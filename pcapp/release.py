"""Packs one Windows zip to put on the Releases page: the installer and the PC program together.

  python pcapp/build.py                 # makes build/Ghostlight.exe
  python pcapp/companion_build.py       # makes build/GhostlightCompanion/
  python pcapp/release.py               # zips both into build/Ghostlight-<version>-windows.zip + manifest.json
  python pcapp/release.py --build       # run both builds first
  python pcapp/release.py --publish      # also create the GitHub release (a DRAFT) and upload the zip + manifest
  python pcapp/release.py --publish --live   # publish it for real: the self-update then offers it

manifest.json carries the version and the sha256 of the zip; the PC program reads it to check the download it
fetches (apps/updates.py). The self-update only ever offers a published, non-draft release, so nothing updates
until the release is live. The zip bundles third-party software (ffmpeg, WinDivert, ONNX Runtime, numpy,
WebView2) alongside their licences in a "Licenses" folder; the texts live in pcapp/notices/."""
import hashlib, json, os, re, shutil, subprocess, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
REPO = "iamslan/ghostlight"
O = os.path.join(H, "build")
EXE = os.path.join(O, "Ghostlight.exe")
COMPANION = os.path.join(O, "GhostlightCompanion")

READ_ME = """Ghostlight for Windows
======================

Two programs are in this folder.

1. Ghostlight.exe
   Put Ghostlight on your Ghost, over Wi-Fi, without opening it. Open this first and follow the pages.

2. GhostlightCompanion\\GhostlightCompanion.exe
   Runs the Ghost from this PC: ask it questions, make it talk, follow a game, sync the lights.
   Ghostlight.exe sets this up for you ("Open Ghostlight on this PC"), so you rarely start it by hand.

Windows has not seen these programs before, so at the first start it shows a blue box.
Click "More info", then "Run anyway". They are not harmful; they are simply new.

Ghostlight has no server of its own and no account. It asks Bungie for your Destiny 2 answers, and GitHub for
updates. Your voice never leaves your PC. Only if you enter a key for an AI, questions that the Ghost cannot
answer itself go to that AI.
"""

NOTICES_DIR = os.path.join(H, "notices")   # full third-party licence texts, shipped in the zip as a "Licenses" folder

def version():
    """The firmware version this release installs (build/version.txt, else firmware/src/ghost.h)."""
    vt = os.path.join(O, "version.txt")
    if os.path.exists(vt):
        v = open(vt, encoding="utf-8").read().strip()
        if v: return v
    m = re.search(r"\d+\.\d+\.\d+", open(os.path.join(R, "firmware", "src", "ghost.h"), encoding="utf-8").read())
    return m[0] if m else "dev"

def app_version():
    """The companion's own version (apps/journal.py). It can run ahead of the firmware for a companion-only release,
    so the release is tagged with this and the manifest records the (possibly older) firmware version separately."""
    m = re.search(r'VERSION\s*=\s*"([^"]+)"', open(os.path.join(R, "apps", "journal.py"), encoding="utf-8").read())
    return m[1] if m else version()

def tree_size(p):
    if os.path.isfile(p): return os.path.getsize(p)
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(p) for f in fs)

def main(build=False, publish=False, live=False):
    if build:
        subprocess.run([sys.executable, os.path.join(H, "build.py")], check=True)
        subprocess.run([sys.executable, os.path.join(H, "companion_build.py")], check=True)
    missing = [p for p in (EXE, COMPANION) if not os.path.exists(p)]
    if missing:
        sys.exit("not built yet: %s\nRun pcapp/build.py and pcapp/companion_build.py first, or pass --build."
                 % ", ".join(os.path.basename(m) for m in missing))

    v = app_version(); fw = version(); name = "Ghostlight-%s-windows" % v    # release tag = app version; firmware may trail it
    stage = os.path.join(O, "release", name)
    if os.path.exists(stage): shutil.rmtree(stage)
    os.makedirs(stage)
    shutil.copy2(EXE, os.path.join(stage, "Ghostlight.exe"))
    shutil.copytree(COMPANION, os.path.join(stage, "GhostlightCompanion"))
    for src, dst in ((os.path.join(R, "LICENSE.md"), "LICENSE.txt"), (os.path.join(R, "README.md"), "README.md")):
        if os.path.exists(src): shutil.copy2(src, os.path.join(stage, dst))
    shutil.copytree(NOTICES_DIR, os.path.join(stage, "Licenses"))                                          # ffmpeg GPLv3, WinDivert, onnxruntime, numpy
    shutil.copy2(os.path.join(NOTICES_DIR, "README.txt"), os.path.join(stage, "Third-party notices.txt"))  # same text, at the top for visibility
    open(os.path.join(stage, "Read me first.txt"), "w", encoding="utf-8").write(READ_ME)

    zip_path = os.path.join(O, name + ".zip")
    if os.path.exists(zip_path): os.remove(zip_path)
    base = os.path.join(O, "release")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(stage):
            for f in fs:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, base))      # keep the Ghostlight-<version>/ top folder
    print("%s  (%d MB, from %d MB of files)" % (zip_path, os.path.getsize(zip_path) // 1048576, tree_size(stage) // 1048576))

    # manifest.json sits next to the zip on the Releases page. The PC program reads it to check the download it fetches
    # (apps/updates.py), so the sha256 keys must be the asset file names exactly.
    bin_path = os.path.join(O, "ghost.bin")
    man = {"version": v, "fw_version": fw, "sha256": {os.path.basename(zip_path): digest(zip_path)}}
    if os.path.exists(bin_path): man["sha256"]["ghost.bin"] = digest(bin_path)
    man_path = os.path.join(O, "manifest.json")
    open(man_path, "w", encoding="utf-8").write(json.dumps(man, indent=1))
    print("%s  (app %s, firmware %s, sha256 of the zip for the self-update check)" % (man_path, v, fw))

    if publish:
        publish_release(v, zip_path, man_path, live)
    else:
        print("Zip and manifest ready, with the Licenses folder. To put it on GitHub: "
              "python pcapp/release.py --publish   (adds --live to make it the one the self-update offers).")

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()

def notes(v):
    f = os.path.join(H, "RELEASE_NOTES.md")
    if os.path.exists(f): return open(f, encoding="utf-8").read().strip()
    return "Ghostlight %s for Windows.\n\nDownload the zip, open Ghostlight.exe and follow the pages." % v

def publish_release(v, zip_path, man_path, live):
    """Create (or update) the GitHub release for this version and upload the zip and manifest. Needs the gh CLI, signed in.

    A draft by default: the self-update only ever offers a published, non-draft release, so nothing updates until you
    promote it in GitHub (or pass --live). The zip carries third-party software and their licences (Licenses folder)."""
    tag = "v" + v
    exists = subprocess.run(["gh", "release", "view", tag, "--repo", REPO], capture_output=True).returncode == 0
    if exists:
        subprocess.run(["gh", "release", "upload", tag, zip_path, man_path, "--repo", REPO, "--clobber"], check=True)
        print("Updated the assets on %s." % tag)
    else:
        cmd = ["gh", "release", "create", tag, zip_path, man_path, "--repo", REPO, "--title", "Ghostlight " + v, "--notes", notes(v)]
        if not live: cmd.append("--draft")
        subprocess.run(cmd, check=True)
        print("%s release %s on GitHub, with the zip and manifest." % ("Published" if live else "Drafted", tag))
    if not live: print("It is a draft: the self-update will not offer it until you publish it in GitHub.")

if __name__ == "__main__":
    args = sys.argv[1:]
    main(build="--build" in args, publish="--publish" in args, live="--live" in args)
