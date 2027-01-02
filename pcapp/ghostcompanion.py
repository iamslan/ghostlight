"""GhostlightCompanion.exe: the Ghostlight PC program as a quiet background app, with no Python to install.

It is apps/server.py frozen together with Python and ffmpeg. It runs with no window of its own.
window/GhostlightWindow.exe is its face: the icon next to the clock and the app window. Without it, the page opens in the browser. What it does:

  GhostlightCompanion.exe              start the program (this is what runs when Windows starts)
  GhostlightCompanion.exe --install    copy into the user's folder, start with Windows, add a Start-menu shortcut
  GhostlightCompanion.exe --open       open the page (starting the program first if it is not already running)
  GhostlightCompanion.exe --uninstall  stop starting with Windows and remove the shortcut
"""
import json, os, subprocess, sys, urllib.request, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
for p in ("apps", "tools"):                                   # so it also runs straight from source, not only frozen
    d = os.path.join(HERE, "..", p)
    if os.path.isdir(d): sys.path.insert(0, d)

FROZEN = getattr(sys, "frozen", False)
if FROZEN:
    ff = os.path.join(sys._MEIPASS, "ffmpeg.exe")             # the voice uses the ffmpeg we carry, not one on the PATH
    if os.path.exists(ff): os.environ["GHOST_FFMPEG"] = ff

import journal, onpc, server
if FROZEN and (sys.stdout is None or sys.stderr is None):     # a windowless app has nowhere to print: keep a small log instead
    journal.start(os.path.join(onpc.data_dir(), "log.txt"))

def page_url(c): return "http://localhost:%d/" % c["port"]   # the same PC is always trusted, so it needs no code

def owner(c):
    """The process that is already running the Ghost, or 0 if it does not say."""
    try: return int(json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/state" % c["port"], timeout=2))["on_pc"]["pid"])
    except (OSError, ValueError, KeyError, TypeError): return 0

def face(c, show, pid):
    """Starts the icon next to the clock, and its window if asked. A second start only brings the window forward."""
    win = os.path.join(os.path.dirname(sys.executable), "window", "GhostlightWindow.exe") if FROZEN else ""
    if os.path.exists(win):
        try: subprocess.Popen([win, "--port", str(c["port"])] + (["--parent", str(pid)] if pid else []) + ([] if show else ["--hidden"]), cwd=onpc.data_dir(), close_fds=True); return
        except OSError: pass
    if show: webbrowser.open(page_url(c))

def running(c):
    """True if a Ghostlight is already answering on this PC's port."""
    import socket
    s = socket.socket(); s.settimeout(0.4)
    try: s.connect(("127.0.0.1", c["port"])); return True
    except OSError: return False
    finally: s.close()

def run(open_page):
    c = server.Config(os.path.join(onpc.data_dir(), "config.json"))
    if running(c):                                            # one is enough; just show the page
        if open_page: face(c, True, owner(c))
        return
    exe = sys.executable if FROZEN else None
    try: s, app = server.serve(c, exe=exe)
    except OSError:                                            # lost the race, or the port is busy: another instance owns it
        if open_page: face(c, True, owner(c))
        return
    face(c, open_page, os.getpid())
    try: s.serve_forever()
    except KeyboardInterrupt: pass

SORRY = {"en": "Windows still uses the old files, so Ghostlight was not updated. Restart the PC and try again.",
         "fr": "Windows utilise encore les anciens fichiers : Ghostlight n'a pas été mis à jour. Redémarrez le PC et réessayez.",
         "de": "Windows benutzt noch die alten Dateien, deshalb wurde Ghostlight nicht aktualisiert. Starte den PC neu und versuche es noch einmal.",
         "es": "Windows sigue usando los archivos antiguos, así que Ghostlight no se ha actualizado. Reinicia el PC e inténtalo de nuevo."}
def sorry():
    import ctypes
    try: lang = json.load(open(os.path.join(onpc.data_dir(), "config.json"), encoding="utf-8")).get("lang")
    except (OSError, ValueError): lang = "en"
    ctypes.windll.user32.MessageBoxW(None, SORRY.get(lang, SORRY["en"]), "Ghostlight", 0x30 | 0x10000)

def main():
    if FROZEN: os.chdir(onpc.data_dir())                      # not in our own folder, which an update has to move
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--install":
        try: exe = onpc.install(sys.executable)
        except OSError as e:                                  # say it in plain words, and go on with the version that is there
            print("The update could not replace the old files: %s" % e); exe = os.path.join(onpc.data_dir(), "app", os.path.basename(sys.executable))
            sorry(); exe = exe if os.path.exists(exe) else None
        if exe: subprocess.Popen([exe, "--open"], cwd=onpc.data_dir(), close_fds=True)
        return
    if arg == "--uninstall": onpc.uninstall(sys.executable); return
    run(open_page=arg == "--open")

if __name__ == "__main__": main()
