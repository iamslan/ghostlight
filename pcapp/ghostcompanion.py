"""GhostlightCompanion.exe: the Ghostlight PC program as a quiet background app, with no Python to install.

It is apps/server.py frozen together with Python and ffmpeg. It runs with no window; the control page in the browser
is its whole face. What it does:

  GhostlightCompanion.exe              start the program (this is what runs when Windows starts)
  GhostlightCompanion.exe --install    copy into the user's folder, start with Windows, add a Start-menu shortcut
  GhostlightCompanion.exe --open       open the page (starting the program first if it is not already running)
  GhostlightCompanion.exe --uninstall  stop starting with Windows and remove the shortcut
"""
import os, sys, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
for p in ("apps", "tools"):                                   # so it also runs straight from source, not only frozen
    d = os.path.join(HERE, "..", p)
    if os.path.isdir(d): sys.path.insert(0, d)

FROZEN = getattr(sys, "frozen", False)
if FROZEN:
    ff = os.path.join(sys._MEIPASS, "ffmpeg.exe")             # the voice uses the ffmpeg we carry, not one on the PATH
    if os.path.exists(ff): os.environ["GHOST_FFMPEG"] = ff

import onpc, server
if FROZEN and (sys.stdout is None or sys.stderr is None):     # a windowless app has nowhere to print: keep a small log instead
    try:
        _log = os.path.join(onpc.data_dir(), "log.txt")
        if os.path.exists(_log) and os.path.getsize(_log) > 1_000_000: open(_log, "w").close()   # don't let it grow forever
        sys.stdout = sys.stderr = open(_log, "a", encoding="utf-8", buffering=1)
    except OSError: pass

def page_url(c): return "http://localhost:%d/" % c["port"]   # the same PC is always trusted, so it needs no code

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
        if open_page: webbrowser.open(page_url(c))
        return
    exe = sys.executable if FROZEN else None
    try: s, app = server.serve(c, exe=exe)
    except OSError:                                            # lost the race, or the port is busy: another instance owns it
        if open_page: webbrowser.open(page_url(c))
        return
    if open_page: webbrowser.open(page_url(c))
    try: s.serve_forever()
    except KeyboardInterrupt: pass

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--install":
        exe = onpc.install(sys.executable)
        import subprocess; subprocess.Popen([exe, "--open"], close_fds=True)
        return
    if arg == "--uninstall": onpc.uninstall(sys.executable); return
    run(open_page=arg == "--open")

if __name__ == "__main__": main()
