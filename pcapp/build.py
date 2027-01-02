"""Builds build/Ghostlight.exe: the Windows app that owners download. Needs the .NET SDK, its 4.7.2 reference assemblies and
Microsoft Edge (for the pictures); the firmware must be built first. The app itself needs only Windows 10 or 11.

The exe contains the compiled firmware, and with it parts of MediaTek's SDK in compiled form. It also bundles
WinDivert (LGPL, pcapp/windivert/), which the elevated helper uses to answer the Ghost's hardcoded resolver."""
import glob, io, os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H); sys.path[:0] = [os.path.join(R, "install"), os.path.join(R, "brand")]
import package, make
from PIL import Image
O = os.path.join(H, "build"); os.makedirs(O, exist_ok=True); out = lambda n: os.path.join(O, n)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
def picture(name, svg, w, h):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        open(t + "/p.html", "w", encoding="utf-8").write('<!DOCTYPE html><style>body{margin:0;background:transparent}svg{display:block;width:%dpx;height:%dpx}</style>%s' % (w, h, svg))
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--user-data-dir=" + t + "/e", "--default-background-color=00000000", "--window-size=%d,%d" % (w, h + 200), "--screenshot=" + out(name), "file:///" + t.replace("\\", "/") + "/p.html"], capture_output=True, timeout=60)
    i = Image.open(out(name)).convert("RGBA").crop((0, 0, w, h)); i.save(out(name), optimize=True); return i
def pictures():
    stamp = os.path.getmtime(os.path.join(R, "brand", "make.py"))
    if all(os.path.exists(out(n)) and os.path.getmtime(out(n)) > stamp for n in ("ghost.png", "lamp0.png", "lamp1.png", "lamp2.png", "word.png", "icon.ico")): return
    S = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">%s</svg>'; parts = [("lamp0.png", make.OUTER, make.BLUE, make.WHITE), ("lamp1.png", make.EYE, make.BLUE, make.WHITE), ("lamp2.png", make.DOT, make.RED, make.RED)]
    picture("ghost.png", S % (make.VIEW, make.ghost(False).replace("<style>", "<style>.lit,.halo{opacity:0}", 1)), 1180, 1044)
    for n, shape, glow, lit in parts: picture(n, S % (make.VIEW, make.DEFS + '<g fill="%s" filter="url(#g-glow)">%s</g><g fill="%s">%s</g>' % (glow, shape, lit, shape)), 1180, 1044)
    w, x = make.word(make.INK); picture("word.png", S % ("-1 -1 %g 12" % (x + 2), w), int((x + 2) * 8), 96)
    i = picture("icon.png", S % ("205 0 590 590", make.mark(make.INK)), 256, 256); i.save(out("icon.ico"), sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
def texts():
    """Every text of the code must be in lang/texts.txt, in every language, with the same *bold* and {0} marks."""
    T, bad = make.texts(), []; langs = list(T["English"])
    for k, t in T.items():
        for l in langs:
            v = t.get(l, ""); same = lambda s: sorted(re.findall(r"\{\d\}", s)) + [s.count("*"), s.count("\\n")]
            if not v or same(v) != same(k): bad.append("%s: %s" % (l, k))
    code = "".join(open(os.path.join(H, f), encoding="utf-8").read() for f in ("App.cs", "Core.cs", "Pc.cs", "Window.cs", "Ear.cs", "Log.cs")); code = re.sub(r"(?m)^\s*Log\.Write\(.*$", "", code);      # a line of its own that only writes to the log needs no translation
    fine = ("not a", "# Ghostlight report", "Ghostlight report", "Step 4 is slow", "Window ends", "New key", "log ", "On the hotspot", ", hotspot closed", ", answers not sent", "Names asked", "SELECT displayName", "wlan show", "something for another", "cable or other", "it closed with", "Clean-up after", "Hosts file", "Opened again", "Answering again", "Cannot answer", "Asked over", "Sent ", " of ", "An unused hotspot", "This Windows cannot", "The hotspot does not answer", "The helper works", "Helper not started", "No window", "CurrentVersion", "---- ", "New Wi-Fi", "Keys on this PC", "Installer: ", "yyyy-", "HKEY", ", Windows", "the Ghost closed", "wrong key", "The Ghost stopped", "no answer", "Not Found", "Ghostlight (demo", "Ghostlight keys", "Ghostlight app", "delete rule", "add rule", "advfirewall", "interface ipv4", "udp.DstPort", "\\\" dir=in", "Bahnschrift", "Segoe", "Cascadia", "<Style", " dir=in", "Upload done", "Cannot wait")
    for s in re.findall(r'"((?:[^"\\]|\\.)*)"', code):
        if re.search(r"[A-Za-z]{2,} [a-zA-Z]+", s) and not s.startswith(fine) and s.lstrip("-") not in T: bad.append("not in texts.txt: " + s)
    if bad: sys.exit("\n".join(bad))
def compile(target, sources, kind, extra=()):
    sdk = [l.split(" [") for l in subprocess.run(["dotnet", "--list-sdks"], capture_output=True, text=True).stdout.splitlines()]; v, d = max(sdk, key=lambda x: [int(n) for n in re.findall(r"\d+", x[0])[:3]]); csc = os.path.join(d.rstrip("]"), v, "Roslyn", "bincore", "csc.dll")
    F = r"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.7.2"; W = r"C:\Windows\System32\WinMetadata"
    refs = [os.path.join(F, n + ".dll") for n in "mscorlib System System.Core System.Management System.Security System.Xaml WindowsBase PresentationCore PresentationFramework UIAutomationTypes".split()] + glob.glob(F + r"\Facades\*.dll") + [os.path.join(W, "Windows.%s.winmd" % n) for n in ("Foundation", "Networking")]
    r = subprocess.run(["dotnet", csc, "-nologo", "-noconfig", "-nostdlib", "-langversion:latest", "-optimize", "-deterministic", "-pathmap:%s=." % H, "-nowarn:1701,1702,1685", "-target:" + kind, "-out:" + target] + ["-r:" + x for x in refs] + list(extra) + sources, capture_output=True, text=True); print(r.stdout[-4000:], end="")
    if r.returncode: sys.exit("the compiler refused")
def main():
    texts()
    loader, code = (open(os.path.join(R, *p), "rb").read() for p in (("loader", "loader.bin"), ("firmware", "build", "ghost.bin")))
    package.build(loader, code, package.settings_block("n", "x" * 8, bytes(16)))                       # its checks: sizes, right loader
    open(out("firmware.part"), "wb").write(package.pack(loader.ljust(package.APP - package.LOADER, b"\xff") + package.app_image(code))); open(out("ghost.bin"), "wb").write(code)
    v = re.search(rb"Ghost firmware (\d+\.\d+\.\d+)", code)[1].decode(); open(out("version.txt"), "w").write(v); pictures()
    app = re.search(r'VERSION = "([^"]+)"', open(os.path.join(R, "apps", "journal.py"), encoding="utf-8").read())[1]
    open(out("Info.cs"), "w").write('using System.Reflection;[assembly:System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.7.2")][assembly:AssemblyTitle("Ghostlight")][assembly:AssemblyProduct("Ghostlight")][assembly:AssemblyDescription("New firmware for the 2017 Destiny 2 Ghost speaker")][assembly:AssemblyCopyright("Copyright iamslan. PolyForm Noncommercial 1.0.0")][assembly:AssemblyVersion("%s.0")]static class Build { public const string App = "%s"; }' % (v, app))
    wd = os.path.join(H, "windivert"); miss = [n for n in ("WinDivert64.dll", "WinDivert64.sys") if not os.path.exists(os.path.join(wd, n))]
    if miss: sys.exit("missing WinDivert binaries in pcapp/windivert/: " + ", ".join(miss))
    core = [os.path.join(H, "Lang.cs"), os.path.join(H, "Log.cs"), os.path.join(H, "Core.cs"), os.path.join(H, "Pc.cs")]; res = ["-res:%s,%s" % (out(n), n) for n in ("firmware.part", "ghost.bin", "version.txt", "ghost.png", "lamp0.png", "lamp1.png", "lamp2.png", "word.png", "icon.png")] + ["-res:%s,texts.txt" % os.path.join(R, "lang", "texts.txt")] + ["-res:%s,%s" % (os.path.join(wd, n), n) for n in ("WinDivert64.dll", "WinDivert64.sys")]
    compile(out("Ghostlight.exe"), core + [os.path.join(H, "App.cs"), os.path.join(H, "Demo.cs"), out("Info.cs")], "winexe", res + ["-win32icon:" + out("icon.ico"), "-win32manifest:" + os.path.join(H, "app.manifest")])
    if os.path.exists(os.path.join(H, "test", "Test.cs")): compile(out("test.exe"), core + [os.path.join(H, "test", "Test.cs")], "exe")
    print("build/Ghostlight.exe, %d KB, firmware %s" % (os.path.getsize(out("Ghostlight.exe")) // 1024, v))
if __name__ == "__main__": main()
