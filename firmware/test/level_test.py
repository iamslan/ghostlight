"""Compares the Ghost's idea of loudness with the real loudness of the decoded sound."""
import array, math, os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); exe = os.path.join(H, "level_host.exe"); bad = 0
def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b); s = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return s / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b) + 1e-9)
def ghost(f): return [tuple(map(int, l.split())) for l in subprocess.check_output([exe, f], text=True).split("\n") if l]
def check(name, src, args, kbps, ext="mp3", need=.35):      # MP3: a rough guide only, see level.h
    global bad
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "x." + ext); subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", src] + args + [out])
        pcm = array.array("h", subprocess.check_output(["ffmpeg", "-v", "error", "-i", out, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"])); g = ghost(out)
    best = None
    for lag in ((0,) if ext == "wav" else range(0, 1300, 160)):        # ffmpeg cuts the MP3 start-up delay off, the chip does not
        real, got = [], []
        for at, lv in g:
            s = int((at - 2048) * 8 / kbps * 16) - lag; w = pcm[max(0, s - 200):s + 200]
            if len(w) < 400: continue
            real.append(max(0, 20 * math.log10(math.sqrt(sum(x * x for x in w) / len(w)) + 1) - 40)); got.append(lv)
        if best is None or corr(real, got) > best[0]: best = corr(real, got), real, got
    c, real, got = best; loud = [l for r, l in zip(real, got) if r > max(real) - 6]; quiet = [l for r, l in zip(real, got) if r < max(real) - 35]
    ok = c > need and (not quiet or sum(quiet) / len(quiet) < 60) and sum(loud) / len(loud) > 130; bad += not ok
    print("%s %-28s match %.2f, loud parts %d, silent parts %s" % ("PASS" if ok else "FAIL", name, c, sum(loud) / len(loud), sum(quiet) // len(quiet) if quiet else "-"))
v = sys.argv[1]
check("speech 44.1 kHz mono 96k", v, ["-ar", "44100", "-ac", "1", "-b:a", "96k"], 96)
check("speech 44.1 kHz stereo 160k", v, ["-ar", "44100", "-ac", "2", "-b:a", "160k"], 160)
check("speech 22 kHz mono 48k", v, ["-ar", "22050", "-ac", "1", "-b:a", "48k"], 48)
check("speech with title tags", v, ["-ar", "44100", "-ac", "1", "-b:a", "96k", "-metadata", "title=" + "x" * 400], 96)
check("speech WAV", v, ["-ar", "22050", "-ac", "1"], 352.8, "wav", .8)
R = random.Random(3)
with tempfile.TemporaryDirectory() as t:
    for i in range(60):
        f = os.path.join(t, "r"); open(f, "wb").write((b"RIFF" if i % 3 == 0 else b"\xff\xfb") + R.randbytes(R.randrange(20000))); ghost(f)
print("PASS 60 files of noise"); sys.exit(bad > 0)
