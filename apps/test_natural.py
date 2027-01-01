"""python test_natural.py   (fetches pretend files from this PC; if the real voices are here, tries them too. Makes no sound)"""
import hashlib, io, os, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import natural as N, voice as V
n = 0
def ok(what, x):
    global n
    print("PASS" if x else "FAIL", what); n += 1
    if not x: sys.exit(1)
ok("clean text", N.clean('Hello — “Guardian” 🙂 : it is <b>5/6</b>') == 'Hello - "Guardian": it is b5 6 b.' and N.clean("Fini !") == "Fini!" and N.clean(" 🙂 ") == "")
l = N.pieces("One. Two! " + "word " * 200 + "end."); ok("long text in pieces, nothing lost", all(len(x) <= 280 for x in l) and " ".join(l).split() == ("One. Two! " + "word " * 200 + "end.").split())
real, T = (N.FILES, N.SIZE, N.folder()), tempfile.mkdtemp(); os.environ["GHOST_VOICES"] = T; data = {"a.bin": b"a" * 600000, "d/b.bin": b"b" * 10}
N.FILES = {k: (len(v), hashlib.sha256(v).hexdigest()) for k, v in data.items()}; N.SIZE = sum(map(len, data.values())); asked, part = [], []
def web(change=lambda b: b): return lambda u: (asked.append(u), io.BytesIO(change(data[u.split(N.REVISION + "/")[1]])))[1]
def fails(f):
    try: f(); return False
    except (OSError, InterruptedError): return True
ok("a damaged file is refused", fails(lambda: N.get(open_=web(lambda b: b[:-1] + b"x"))) and not N.have() and not os.listdir(T))
ok("so is one that never ends", fails(lambda: N.get(open_=web(lambda b: b + b"x"))) and not N.have())
ok("can be stopped", fails(lambda: N.get(stop=lambda: True, open_=web())) and not N.have())
asked.clear(); N.get(part.append, open_=web()); ok("fetches all, with progress", N.have() and len(asked) == 2 and part == sorted(part) and part[-1] == 1)
os.remove(N.path("d/b.bin")); asked.clear(); N.get(open_=web()); ok("fetches only what is missing", N.have() and len(asked) == 1 and all(a.startswith("https://huggingface.co/Supertone/") for a in asked))
N.FILES, N.SIZE = real[:2]; os.environ["GHOST_VOICES"] = real[2]
if N.can() and N.have():
    for lang, t in (("en", "Eyes up, Guardian."), ("fr", "Bonjour, Gardien."), ("de", "Hallo, Hüter."), ("es", "Hola, Guardián.")):
        w = V.Voice("ghost").say(t, lang=lang); s = V.levels(w); ok("speaks " + lang, w[24:28] == (22050).to_bytes(4, "little") and .7 < (len(w) - 44) / 44100 < 4 and sum(x > 20 for x in s) > 8)
    ok("another voice, another sound", V.Voice("ghost", people={"female": "F2"}).say("Hi.", lang="en") != V.Voice("ghost").say("Hi.", lang="en")); N._used[0] = -1e9; N.rest(); ok("gives the memory back", not N._model)
os.environ["GHOST_VOICES"] = T; ok("without them, Windows speaks", V.Voice("ghost").person() is None)
print("ALL %d PASS" % n)
