"""Reads the Ghost's two saved-settings copies through the loader and says whether they are sound. Prints no secrets."""
import os, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ghostflash as gf
g = gf.Ghost("COM7"); g.connect(20)
c = [g.read(0x264000 + i * 4096, 512) for i in (0, 1)]
for i, d in enumerate(c):
    good = d[:4] == b"GHC1" and zlib.crc32(d[:508]) == struct.unpack_from("<I", d, 508)[0]
    print("copy %d: %s, saved %d time(s), network %s, update key %s" % (i + 1, "good" if good else "NOT valid", struct.unpack_from("<I", d, 4)[0],
          "saved" if d[8] else "none", "present" if any(d[106:122]) and len(set(d[106:122])) > 4 else "MISSING"))
print("identical" if c[0] == c[1] else "copies differ"); g.ask("B")
