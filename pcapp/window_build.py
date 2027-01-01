"""Builds the app window and tray icon into build/GhostlightCompanion/window/. companion_build.py calls this.

Needs what build.py needs, and Microsoft's WebView2 package in the NuGet folder of this PC (1.0.3179.45 or newer).
Windows 11 already has the browser part it uses; without it the page opens in the ordinary browser."""
import glob, os, re, shutil, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import build, make
def webview():
    found = glob.glob(os.path.join(os.environ.get("NUGET_PACKAGES") or os.path.join(os.path.expanduser("~"), ".nuget", "packages"), "microsoft.web.webview2", "*", "lib", "net462"))
    if not found: sys.exit("Microsoft.Web.WebView2 not found: add the NuGet package once with any .NET project")
    return max(found, key=lambda p: [int(n) for n in re.findall(r"\d+", p.split(os.sep)[-3])])
def main(folder=None):
    folder = folder or os.path.join(build.O, "GhostlightCompanion", "window"); os.makedirs(folder, exist_ok=True); build.texts(); build.pictures()
    for n, c in (("tray-day.png", make.INK), ("tray-night.png", make.PAPER)):
        if not os.path.exists(build.out(n)) or os.path.getmtime(build.out(n)) < os.path.getmtime(make.__file__): build.picture(n, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="205 1 590 590">%s</svg>' % make.tray(c), 128, 128)
    lib = webview(); F = r"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.7.2"; dll = [os.path.join(lib, "Microsoft.Web.WebView2.%s.dll" % n) for n in ("Core", "Wpf")]
    res = [(build.out(n), n) for n in ("icon.ico", "tray-day.png", "tray-night.png")] + [(os.path.join(H, "Panel.xaml"), "Panel.xaml"), (os.path.join(build.R, "lang", "texts.txt"), "texts.txt")]
    build.compile(os.path.join(folder, "GhostlightWindow.exe"), [os.path.join(H, "Lang.cs"), os.path.join(H, "Log.cs"), os.path.join(H, "Ear.cs"), os.path.join(H, "Window.cs")], "winexe",
        ["-r:" + os.path.join(F, n + ".dll") for n in ("System.Windows.Forms", "System.Drawing", "System.Web.Extensions", "System.Xml")] + ["-r:" + d for d in dll] + ["-res:%s,%s" % r for r in res] + ["-win32icon:" + build.out("icon.ico"), "-win32manifest:" + os.path.join(H, "app.manifest")])
    for d in dll + [os.path.join(lib, "..", "..", "runtimes", "win-x64", "native", "WebView2Loader.dll"), os.path.join(lib, "..", "..", "LICENSE.txt")]: shutil.copy(d, os.path.join(folder, "WebView2 licence.txt" if d.endswith(".txt") else os.path.basename(d)))
    print("window/GhostlightWindow.exe, %d KB" % (os.path.getsize(os.path.join(folder, "GhostlightWindow.exe")) // 1024))
if __name__ == "__main__": main(*sys.argv[1:])
