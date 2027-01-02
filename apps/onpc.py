"""Living on the PC: start with Windows, a Start-menu shortcut, and installing a copy that keeps running.

Nothing here needs a library or admin rights. Autostart is a single key under the current user; the shortcut is made
by Windows' own scripting host. All of it is for the frozen GhostlightCompanion.exe, and is skipped elsewhere."""
import os, shutil, socket, subprocess, sys

NAME = "Ghostlight"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"

def data_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, NAME); os.makedirs(d, exist_ok=True); return d

def counted(say=None):
    """Whether this owner was asked to be counted: "yes", "no" or "" (not yet). The installer writes the same file."""
    f = os.path.join(data_dir(), "counted.txt")
    if say: open(f, "w").write(say)
    try: return open(f).read().strip()
    except OSError: return ""

def _programs():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")

def set_autostart(on, exe):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        if on: winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, '"%s"' % exe)
        else:
            try: winreg.DeleteValue(k, NAME)
            except FileNotFoundError: pass

def autostart_on(exe):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return winreg.QueryValueEx(k, NAME)[0].strip('"').lower() == exe.lower()
    except FileNotFoundError:
        return False

def shortcut(exe, args="--open", name=NAME):
    """A Start-menu shortcut that opens the page (starting the companion first if it is not already running)."""
    link = os.path.join(_programs(), name + ".lnk")
    ps = ("$w=New-Object -ComObject WScript.Shell;$s=$w.CreateShortcut($env:GL_LINK);$s.TargetPath=$env:GL_EXE;"
          "$s.Arguments=$env:GL_ARGS;$s.WorkingDirectory=$env:GL_HOME;$s.IconLocation=$env:GL_EXE;$s.Save()")
    env = dict(os.environ, GL_LINK=link, GL_EXE=exe, GL_ARGS=args, GL_HOME=data_dir())       # never inside app/: Windows does not move a folder that a program works in
    try: subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], env=env, check=True, capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception: pass
    return link

def _stop_running():
    """Ask a copy that is already running to quit, so its files are free to replace. Best effort, nothing if none."""
    import http.client, json, time
    try:
        c = json.load(open(os.path.join(data_dir(), "config.json"), encoding="utf-8"))
        port, code = int(c["port"]), c.get("code", "")
    except (OSError, ValueError, KeyError): return
    try:
        k = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        k.request("POST", "/api/quit", b"{}", {"Content-Type": "application/json", "X-Ghostlight-Code": code}); k.getresponse().read(); k.close()
    except OSError: return
    end = time.time() + 6
    while time.time() < end:                                          # wait for the old one to let go of the port
        s = socket.socket(); s.settimeout(0.3)
        try: s.connect(("127.0.0.1", port)); s.close(); time.sleep(0.3)
        except OSError: s.close(); time.sleep(1.5); return            # its window closes with it

def _move(a, b, wait=20):
    """os.replace, but patient: the old program, its window or a virus scanner may hold a file for some seconds more."""
    import time
    end = time.monotonic() + wait
    while True:
        try: return os.replace(a, b)
        except PermissionError:
            if time.monotonic() > end: raise
            time.sleep(0.3)

def install(src_exe, wait=20):
    """Copy the companion into the user's own folder and make it start with Windows. Returns the installed exe."""
    folder = os.path.dirname(os.path.abspath(src_exe)); dst = os.path.join(data_dir(), "app")
    here = os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(dst))
    if not here:
        os.chdir(data_dir())                                         # an update is started by the old program and may still stand in its folder
        _stop_running()                                              # a copy already running must let go first
        tmp, old = dst + ".new", dst + ".old"
        shutil.rmtree(tmp, ignore_errors=True); shutil.copytree(folder, tmp)
        shutil.rmtree(old, ignore_errors=True)
        if os.path.exists(dst): _move(dst, old, wait)                 # move the old copy aside whole, never delete it piece by piece
        try: _move(tmp, dst, wait)
        except OSError:
            if os.path.exists(old) and not os.path.exists(dst): os.replace(old, dst)     # the old one works: put it back
            raise
        # a half-replaced folder is impossible: the new one goes in whole
        shutil.rmtree(old, ignore_errors=True)                      # tidy up; if the old exe is still running, its folder lingers harmlessly
    exe = os.path.join(dst, os.path.basename(src_exe))
    set_autostart(True, exe); shortcut(exe)
    return exe

def uninstall(exe):
    set_autostart(False, exe)
    try: os.remove(os.path.join(_programs(), NAME + ".lnk"))
    except OSError: pass
