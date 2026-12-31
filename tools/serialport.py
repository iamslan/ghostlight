"""A tiny serial port using only the standard library: no pyserial.

Windows opens the COM port through the Win32 API (ctypes); elsewhere through termios. Just enough to
talk to the Ghost's console: open at 115200 8N1, write lines, read what comes back.

It opens with DTR and RTS held low (deasserted), the way a careful hand does it, so plugging the
companion into a running Ghost never pulses a reset line and reboots it.
"""
import os, sys, time

BAUD = 115200

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    GENERIC_READ, GENERIC_WRITE, OPEN_EXISTING = 0x80000000, 0x40000000, 3
    CLRDTR, CLRRTS = 6, 4
    INVALID = ctypes.c_void_p(-1).value

    class _DCB(ctypes.Structure):
        _fields_ = [("DCBlength", wintypes.DWORD), ("BaudRate", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("wReserved", wintypes.WORD), ("XonLim", wintypes.WORD), ("XoffLim", wintypes.WORD),
                    ("ByteSize", ctypes.c_byte), ("Parity", ctypes.c_byte), ("StopBits", ctypes.c_byte),
                    ("XonChar", ctypes.c_char), ("XoffChar", ctypes.c_char), ("ErrorChar", ctypes.c_char),
                    ("EofChar", ctypes.c_char), ("EvtChar", ctypes.c_char), ("wReserved1", wintypes.WORD)]

    class _TIMEOUTS(ctypes.Structure):
        _fields_ = [("ReadIntervalTimeout", wintypes.DWORD), ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
                    ("ReadTotalTimeoutConstant", wintypes.DWORD), ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
                    ("WriteTotalTimeoutConstant", wintypes.DWORD)]

    _k.CreateFileW.restype = wintypes.HANDLE
    _k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _k.ReadFile.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
    _k.WriteFile.argtypes = [wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
    _k.GetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(_DCB)]
    _k.SetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(_DCB)]
    _k.SetCommTimeouts.argtypes = [wintypes.HANDLE, ctypes.POINTER(_TIMEOUTS)]
    _k.EscapeCommFunction.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _k.CloseHandle.argtypes = [wintypes.HANDLE]

    class SerialPort:
        def __init__(self, port, baud=BAUD):
            name = port if port.startswith("\\\\") else "\\\\.\\" + port
            h = _k.CreateFileW(name, GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None)
            if not h or h == INVALID: raise OSError("cannot open %s (error %d)" % (port, ctypes.get_last_error()))
            self.h = h
            try:
                d = _DCB(); d.DCBlength = ctypes.sizeof(_DCB)
                if not _k.GetCommState(h, ctypes.byref(d)): raise OSError("not a serial port: %s" % port)
                d.BaudRate = baud; d.ByteSize = 8; d.Parity = 0; d.StopBits = 0
                d.flags = 0x0001                       # fBinary on; parity off; no flow control; DTR/RTS control disabled (lines stay low)
                if not _k.SetCommState(h, ctypes.byref(d)): raise OSError("cannot configure %s" % port)
                t = _TIMEOUTS(ReadIntervalTimeout=25, ReadTotalTimeoutMultiplier=0, ReadTotalTimeoutConstant=80,
                              WriteTotalTimeoutMultiplier=0, WriteTotalTimeoutConstant=2000)
                _k.SetCommTimeouts(h, ctypes.byref(t))
                _k.EscapeCommFunction(h, CLRDTR); _k.EscapeCommFunction(h, CLRRTS)   # make sure the Ghost is not reset
            except OSError:
                self.close(); raise

        def write(self, data):
            n = wintypes.DWORD(0)
            if not _k.WriteFile(self.h, data, len(data), ctypes.byref(n), None): raise OSError("serial write failed")

        def _chunk(self):
            buf = ctypes.create_string_buffer(4096); n = wintypes.DWORD(0)
            if not _k.ReadFile(self.h, buf, 4096, ctypes.byref(n), None): raise OSError("serial read failed")
            return buf.raw[:n.value]

        def read(self):
            """Everything waiting right now (best effort, non-blocking-ish)."""
            out = b""
            while True:
                c = self._chunk()
                if not c or len(out) > 65536: break
                out += c
            return out

        def readfor(self, seconds):
            """Collect for up to `seconds`, returning early once a reply has arrived and gone quiet."""
            end = time.monotonic() + seconds; out = b""
            while time.monotonic() < end:
                c = self._chunk()
                if c: out += c
                elif out: break
            return out

        def close(self):
            h = getattr(self, "h", None)
            if h: self.h = None; _k.CloseHandle(h)

else:
    import select, termios, tty

    class SerialPort:
        def __init__(self, port, baud=BAUD):
            self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            try:
                tty.setraw(self.fd)
                a = termios.tcgetattr(self.fd)
                sp = getattr(termios, "B%d" % baud, termios.B115200)
                a[4] = a[5] = sp                                  # ispeed, ospeed
                a[2] = (a[2] | termios.CLOCAL | termios.CREAD) & ~getattr(termios, "CRTSCTS", 0)
                a[2] = (a[2] & ~termios.CSIZE) | termios.CS8
                a[2] &= ~(termios.PARENB | termios.CSTOPB)
                termios.tcsetattr(self.fd, termios.TCSANOW, a)
                try:                                              # hold DTR/RTS low so opening never resets the Ghost
                    import fcntl, struct
                    TIOCMBIC, bits = 0x5417, struct.pack("I", 0x002 | 0x004)   # TIOCM_DTR | TIOCM_RTS
                    fcntl.ioctl(self.fd, TIOCMBIC, bits)
                except Exception: pass
            except Exception:
                self.close(); raise

        def write(self, data): os.write(self.fd, data)

        def _chunk(self):
            r, _, _ = select.select([self.fd], [], [], 0.05)
            if r:
                try: return os.read(self.fd, 4096)
                except OSError: return b""
            return b""

        def read(self):
            out = b""
            while True:
                c = self._chunk()
                if not c or len(out) > 65536: break
                out += c
            return out

        def readfor(self, seconds):
            end = time.monotonic() + seconds; out = b""
            while time.monotonic() < end:
                c = self._chunk()
                if c: out += c
                elif out: break
            return out

        def close(self):
            fd = getattr(self, "fd", None)
            if fd is not None:
                self.fd = None
                try: os.close(fd)
                except OSError: pass


def ports():
    """Best-effort list of serial port names, so a port can be offered without guessing. Never raises."""
    out = []
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
            i = 0
            while True:
                try: out.append(winreg.EnumValue(key, i)[1]); i += 1
                except OSError: break
        except OSError: pass
    else:
        import glob
        out = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*") + glob.glob("/dev/tty.usb*") + glob.glob("/dev/cu.usb*"))
    return out


if __name__ == "__main__":
    print("\n".join(ports()) or "no serial ports found")
