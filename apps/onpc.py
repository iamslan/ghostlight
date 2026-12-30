"""Living on the PC: start with Windows, a Start-menu shortcut, and installing a copy that keeps running.

Nothing here needs a library or admin rights. Autostart is a single key under the current user; the shortcut is made
by Windows' own scripting host. All of it is for the frozen GhostlightCompanion.exe, and is skipped elsewhere."""
import os, shutil, subprocess, sys

NAME = "Ghostlight"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"

def data_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, NAME); os.makedirs(d, exist_ok=True); return d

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
          "$s.Arguments=$env:GL_ARGS;$s.WorkingDirectory=Split-Path $env:GL_EXE;$s.IconLocation=$env:GL_EXE;$s.Save()")
    env = dict(os.environ, GL_LINK=link, GL_EXE=exe, GL_ARGS=args)
    try: subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], env=env, check=True, capture_output=True, timeout=30)
    except Exception: pass
    return link

def install(src_exe):
    """Copy the companion into the user's own folder and make it start with Windows. Returns the installed exe."""
    folder = os.path.dirname(os.path.abspath(src_exe)); dst = os.path.join(data_dir(), "app")
    here = os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(dst))
    if not here:
        tmp = dst + ".new"; shutil.rmtree(tmp, ignore_errors=True); shutil.copytree(folder, tmp)
        shutil.rmtree(dst, ignore_errors=True); os.replace(tmp, dst)
    exe = os.path.join(dst, os.path.basename(src_exe))
    set_autostart(True, exe); shortcut(exe)
    return exe

def uninstall(exe):
    set_autostart(False, exe)
    try: os.remove(os.path.join(_programs(), NAME + ".lnk"))
    except OSError: pass
