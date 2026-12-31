"""Packs one Windows zip to put on the Releases page: the installer and the PC program together.

  python pcapp/build.py                 # makes build/Ghostlight.exe
  python pcapp/companion_build.py       # makes build/GhostlightCompanion/
  python pcapp/release.py               # zips both into build/Ghostlight-<version>-windows.zip

Pass --build to run both builds first. The zip carries ffmpeg (a third party), so it is kept out of git and
stays a draft release until the ffmpeg licence question is settled (see "Third-party notices.txt" it writes)."""
import os, re, shutil, subprocess, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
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

Everything stays on your PC and your Ghost. Nothing is sent to anyone's servers.
"""

NOTICES = """Third-party notices
===================

GhostlightCompanion carries a copy of ffmpeg (https://ffmpeg.org) to make the Ghost's voice.
ffmpeg is not part of Ghostlight and keeps its own licence. Before sharing this zip in public,
include ffmpeg's licence and, where its licence requires it, a link to its source.

The window of GhostlightCompanion uses Microsoft WebView2 (https://aka.ms/webview2).
Its licence is in GhostlightCompanion\\window\\WebView2 licence.txt.

Everything else in this zip is Ghostlight's own code, under the licence in LICENSE.
"""

def version():
    vt = os.path.join(O, "version.txt")
    if os.path.exists(vt):
        v = open(vt, encoding="utf-8").read().strip()
        if v: return v
    m = re.search(r"\d+\.\d+\.\d+", open(os.path.join(R, "firmware", "src", "ghost.h"), encoding="utf-8").read())
    return m[0] if m else "dev"

def tree_size(p):
    if os.path.isfile(p): return os.path.getsize(p)
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(p) for f in fs)

def main(build=False):
    if build:
        subprocess.run([sys.executable, os.path.join(H, "build.py")], check=True)
        subprocess.run([sys.executable, os.path.join(H, "companion_build.py")], check=True)
    missing = [p for p in (EXE, COMPANION) if not os.path.exists(p)]
    if missing:
        sys.exit("not built yet: %s\nRun pcapp/build.py and pcapp/companion_build.py first, or pass --build."
                 % ", ".join(os.path.basename(m) for m in missing))

    v = version(); name = "Ghostlight-%s-windows" % v
    stage = os.path.join(O, "release", name)
    if os.path.exists(stage): shutil.rmtree(stage)
    os.makedirs(stage)
    shutil.copy2(EXE, os.path.join(stage, "Ghostlight.exe"))
    shutil.copytree(COMPANION, os.path.join(stage, "GhostlightCompanion"))
    for src, dst in ((os.path.join(R, "LICENSE"), "LICENSE.txt"), (os.path.join(R, "README.md"), "README.md")):
        if os.path.exists(src): shutil.copy2(src, os.path.join(stage, dst))
    open(os.path.join(stage, "Read me first.txt"), "w", encoding="utf-8").write(READ_ME)
    open(os.path.join(stage, "Third-party notices.txt"), "w", encoding="utf-8").write(NOTICES)

    zip_path = os.path.join(O, name + ".zip")
    if os.path.exists(zip_path): os.remove(zip_path)
    base = os.path.join(O, "release")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(stage):
            for f in fs:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, base))      # keep the Ghostlight-<version>/ top folder
    print("%s  (%d MB, from %d MB of files)" % (zip_path, os.path.getsize(zip_path) // 1048576, tree_size(stage) // 1048576))
    print("A draft release: it carries ffmpeg. Settle the licence before sharing it in public.")

if __name__ == "__main__":
    main(build="--build" in sys.argv[1:])
