"""Builds the package that the Ghost's ORIGINAL update system can install: our loader, our firmware, and the owner's settings.

  python package.py LOADER.bin FIRMWARE.bin OUT.bin --wifi NAME          (asks for the password)

The Wi-Fi name and password and a new private update key travel inside the package, so the Ghost comes back on
the owner's network by itself. That makes the package as private as the password: delete it after use.
Nothing of the original firmware is in it, and the Wi-Fi processor's firmware on the Ghost stays as it is."""
import argparse, getpass, hashlib, json, lzma, os, secrets, struct, zlib
LOADER, APP, SETTINGS, STAGE_END, SLOT = 0x79000, 0x7D000, 0x264000, 0x3EF000, 0xF3000
STAGE = 0x266000; MAGIC, BINS, HEAD = 0x004D4D4D, 4, 8 + 4 * 32

def settings_block(ssid, password, key, volume=50):
    s, p = ssid.encode(), password.encode()
    if not 1 <= len(s) <= 32: raise ValueError("a Wi-Fi name has 1 to 32 characters")
    if p and not 8 <= len(p) <= 63: raise ValueError("a Wi-Fi password has 8 to 63 characters")
    if b"\0" in s + p or len(key) != 16: raise ValueError("that cannot be stored")
    b = struct.pack("<II33s65s16sB385s", 0x31434847, 1, s, p, key, volume, b""); assert len(b) == 508
    return b + struct.pack("<I", zlib.crc32(b))
def app_image(code):
    code += b"\xff" * (-len(code) % 16)
    if not 16 <= len(code) <= SLOT - 512: raise ValueError("firmware size is out of range")
    h = struct.pack("<4sII", b"GHO1", len(code), zlib.crc32(code)); return (h + struct.pack("<I", zlib.crc32(h))).ljust(512, b"\xff") + code
def pack(data):
    """The bootloader has room for a 16 KB dictionary, exactly like the original packages."""
    z = lzma.compress(data, lzma.FORMAT_ALONE, filters=[{"id": lzma.FILTER_LZMA1, "dict_size": 0x4000, "lc": 3, "lp": 0, "pb": 2, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": 0x4000}])
    return z[:5] + struct.pack("<Q", len(data)) + z[13:]
def build(loader, code, settings):
    if not 512 < len(loader) <= 4096 or loader[:2] != b"\x72\xb6" or b"GHOST LOADER" not in loader: raise ValueError("that is not the recovery loader")
    sector = settings.ljust(4096, b"\xff")
    # settings first, the big part last: if the power fails, the bootloader starts all over by itself
    parts = [(SETTINGS, sector + sector, 0x2000), (LOADER, loader.ljust(APP - LOADER, b"\xff") + app_image(code), 0x170000 - LOADER)]
    head, body = struct.pack("<II", MAGIC, len(parts)), b""
    for start, data, room in parts:
        z = pack(data); at = HEAD + 20 + len(body); body += z + hashlib.sha1(z).digest()
        if len(data) > room: raise ValueError("a part is too large")
        head += struct.pack("<7I4x", at, start, len(z), room, at + len(z), 20, 1)
    head = head.ljust(HEAD, b"\0"); out = head + hashlib.sha1(head).digest() + body
    if len(out) > STAGE_END - STAGE: raise ValueError("the package is too large")
    return out

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("loader"); p.add_argument("firmware"); p.add_argument("out"); p.add_argument("--wifi", required=True); p.add_argument("--key", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "ghost-key.json"))
    a = p.parse_args(); key = secrets.token_bytes(16)
    if os.path.exists(a.key): p.error("%s exists already. It is the key to another Ghost: move it away first." % a.key)
    d = build(open(a.loader, "rb").read(), open(a.firmware, "rb").read(), settings_block(a.wifi, getpass.getpass("Password of %s: " % a.wifi), key))
    open(a.out, "wb").write(d); json.dump({"key": key.hex()}, open(a.key, "w")); print("%s: %d bytes. Private: it contains your Wi-Fi password." % (a.out, len(d)))
