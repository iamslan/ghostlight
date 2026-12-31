"""Freezes build/GhostlightCompanion/ : the PC program as a self-contained Windows app, Python and ffmpeg inside.

Needs PyInstaller and ffmpeg. The web page is rebuilt first so the one inside the app is current.

  python pcapp/companion_build.py

The result is a folder, not a single file, so Windows starts it quickly and the 100 MB of ffmpeg is written only once.
It carries a copy of ffmpeg (a third party), so like Ghostlight.exe it is kept out of git and flagged before any public release."""
import os, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
APPS, TOOLS, BRAND = (os.path.join(R, d) for d in ("apps", "tools", "brand"))
O = os.path.join(H, "build")

def ffmpeg():
    here = shutil.which("ffmpeg")
    for c in (r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffmpeg.exe", here):
        if c and os.path.exists(c) and os.path.getsize(c) > 5_000_000: return c      # a real binary, not a shim
    sys.exit("ffmpeg.exe not found: install it, or put it on the PATH")

def main():
    subprocess.run([sys.executable, os.path.join(BRAND, "make.py")], check=True)      # rebuild page.html with the latest texts
    ff = ffmpeg(); print("ffmpeg:", ff, "(%d MB)" % (os.path.getsize(ff) // 1048576))
    work = os.path.join(O, "_pyi"); sep = ";"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "GhostlightCompanion",
           "--distpath", O, "--workpath", work, "--specpath", work,
           "--paths", APPS, "--paths", TOOLS, "--hidden-import", "onnxruntime", "--hidden-import", "numpy",      # for the natural voices
           *[x for m in ("matplotlib", "scipy", "pandas", "PIL", "tkinter", "sympy", "onnx", "torch", "IPython", "pytest") for x in ("--exclude-module", m)],
           "--add-data", os.path.join(APPS, "page.html") + sep + ".",
           "--add-data", os.path.join(BRAND, "icon.svg") + sep + ".",
           "--add-binary", ff + sep + "."]
    ico = os.path.join(O, "icon.ico")
    if not os.path.exists(ico): ico = os.path.join(H, "build", "icon.ico")          # the app build makes this; reuse it
    if os.path.exists(ico): cmd += ["--icon", ico]
    cmd.append(os.path.join(H, "ghostcompanion.py"))
    r = subprocess.run(cmd)
    if r.returncode: sys.exit("PyInstaller refused")
    app = os.path.join(O, "GhostlightCompanion")
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(app) for f in fs)
    import window_build; window_build.main()
    print("build/GhostlightCompanion/, %d MB" % (size // 1048576))

if __name__ == "__main__": main()
