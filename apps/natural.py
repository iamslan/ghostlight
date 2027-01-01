"""Natural voices, made on this PC by Supertonic 3 (Supertone Inc.; model: OpenRAIL-M). Nothing is sent anywhere.

The model (400 MB) is not part of Ghostlight: get() fetches it from its makers' page and checks every file.
speak() needs onnxruntime and numpy. Ten voices, five men and five women, in every language."""
import array, hashlib, json, os, re, shutil, sys, threading, time, unicodedata, urllib.request
PAGE, REVISION = "https://huggingface.co/Supertone/supertonic-3", "3cadd1ee6394adea1bd021217a0e650ede09a323"
FILES = {"LICENSE": (15007, "0d944a9110fed9a9602d60e0423a272903e7bd21ab060490774efc77c2275e9f"),
    "onnx/duration_predictor.onnx": (3700147, "c3eb91414d5ff8a7a239b7fe9e34e7e2bf8a8140d8375ffb14718b1c639325db"), "onnx/text_encoder.onnx": (36416150, "c7befd5ea8c3119769e8a6c1486c4edc6a3bc8365c67621c881bbb774b9902ff"),
    "onnx/tts.json": (8253, "42078d3aef1cd43ab43021f3c54f47d2d75ceb4e75f627f118890128b06a0d09"), "onnx/unicode_indexer.json": (277676, "9bf7346e43883a81f8645c81224f786d43c5b57f3641f6e7671a7d6c493cb24f"),
    "onnx/vector_estimator.onnx": (256534781, "883ac868ea0275ef0e991524dc64f16b3c0376efd7c320af6b53f5b780d7c61c"), "onnx/vocoder.onnx": (101424195, "085de76dd8e8d5836d6ca66826601f615939218f90e519f70ee8a36ed2a4c4ba"),
    **{"voice_styles/%s.json" % n: v for n, v in {"F1": (292046, "bbdec6ee00231c2c742ad05483df5334cab3b52fda3ba38e6a07059c4563dbc2"), "F2": (292423, "7c722c6a72707b1a77f035d67f0d1351ba187738e06f7683e8c72b1df3477fc6"),
    "F3": (290794, "12f6ef2573baa2defa1128069cb59f203e3ab67c92af77b42df8a0e3a2f7c6ab"), "F4": (291808, "c2fa764c1225a76dfc3e2c73e8aa4f70d9ee48793860eb34c295fff01c2e032b"), "F5": (291479, "45966e73316415626cf41a7d1c6f3b4c70dbc1ba2bee5c1978ef0ce33244fc8d"),
    "M1": (291748, "e35604687f5d23694b8e91593a93eec0e4eca6c0b02bb8ed69139ab2ea6b0a5b"), "M2": (292055, "b76cbf62bac707c710cf0ae5aba5e31eea1a6339a9734bfae33ab98499534a50"), "M3": (290198, "ea1ac35ccb91b0d7ecad533a2fbd0eec10c91513d8951e3b25fbba99954e159b"),
    "M4": (291522, "ca8eefad4fcd989c9379032ff3e50738adc547eeb5e221b82593a6d7b3bac303"), "M5": (291469, "dd22b92740314321f8ae11c5e87f8dd60d060f15dd3a632b5adf77f471f77af2")}.items()}}
SIZE = sum(v[0] for v in FILES.values())
VOICES = {"male": ("M1", "M2", "M3", "M4", "M5"), "female": ("F1", "F2", "F3", "F4", "F5")}

def folder():
    d = os.environ.get("GHOST_VOICES")
    if d: return d
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "supertonic-3")
    if not getattr(sys, "frozen", False) and os.path.isdir(here): return here
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share"), "Ghostlight", "voices", "supertonic-3")
def path(n): return os.path.join(folder(), *n.split("/"))
def have(): return all(os.path.exists(path(n)) and os.path.getsize(path(n)) == s for n, (s, _) in FILES.items())
def can():
    """Whether this program can use them at all."""
    from importlib.util import find_spec
    return bool(find_spec("onnxruntime") and find_spec("numpy"))

def get(tell=lambda part: None, stop=lambda: False, **k): collect(FILES, PAGE, REVISION, path, "The voices did not arrive in one piece. Try again.", tell, stop, **k)
def collect(FILES, PAGE, REVISION, path, broken, tell, stop, open_=lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Ghostlight"}), timeout=30)):
    """Fetches what is missing. Every file is checked before it takes its place."""
    SIZE = sum(v[0] for v in FILES.values())
    if shutil.disk_usage(os.path.dirname(os.path.abspath(__file__)) if not os.environ.get("LOCALAPPDATA") else os.environ["LOCALAPPDATA"]).free < 2 * SIZE: raise OSError("There is not enough free space on this PC.")
    done = 0
    for n, (size, digest) in FILES.items():
        p = path(n)
        if os.path.exists(p) and os.path.getsize(p) == size: done += size; tell(done / SIZE); continue
        os.makedirs(os.path.dirname(p), exist_ok=True); h = hashlib.sha256(); got = 0
        with open_("%s/resolve/%s/%s" % (PAGE, REVISION, n)) as r, open(p + ".part", "wb") as o:
            while got <= size:
                b = r.read(1 << 18)
                if not b: break
                if stop(): raise InterruptedError
                o.write(b); h.update(b); got += len(b); tell((done + got) / SIZE)
        if got != size or h.hexdigest() != digest: os.remove(p + ".part"); raise OSError(broken)
        os.replace(p + ".part", p); done += size

_lock, _model, _used = threading.Lock(), {}, [0.0]
def rest(after=600):
    """Gives the memory back when nobody has spoken for a while. The next sentence takes a second longer."""
    if _model and time.monotonic() - _used[0] > after and _lock.acquire(False):
        try: _model.clear()
        finally: _lock.release()
def _load():
    if _model: return _model
    import numpy, onnxruntime as ort
    o = ort.SessionOptions(); o.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 4) // 2)); o.log_severity_level = 3
    m = {n: ort.InferenceSession(path("onnx/%s.onnx" % n), o, providers=["CPUExecutionProvider"]) for n in ("duration_predictor", "text_encoder", "vector_estimator", "vocoder")}
    c = json.load(open(path("onnx/tts.json"), encoding="utf-8")); m.update(np=numpy, rate=c["ae"]["sample_rate"], chunk=c["ae"]["base_chunk_size"] * c["ttl"]["chunk_compress_factor"], dim=c["ttl"]["latent_dim"] * c["ttl"]["chunk_compress_factor"],
        index=json.load(open(path("onnx/unicode_indexer.json"), encoding="utf-8")), styles={}); _model.update(m); return _model
def _style(m, voice):
    if voice not in m["styles"]:
        d = json.load(open(path("voice_styles/%s.json" % voice), encoding="utf-8")); m["styles"][voice] = [m["np"].array(d[k]["data"], dtype="float32").reshape(1, *d[k]["dims"][1:]) for k in ("style_ttl", "style_dp")]
    return m["styles"][voice]
_SWAP = {**dict.fromkeys("–‑—", "-"), **dict.fromkeys("“”«»", '"'), **dict.fromkeys("‘’´`", "'"), **dict.fromkeys("_[]|/#→←", " "), **dict.fromkeys("♥☆♡©\\<>", ""), "@": " at "}
def clean(text):
    t = unicodedata.normalize("NFKD", text); t = re.sub("[\U0001F1E6-\U0001FAFF\u2600-\u27BF]+", "", t); t = "".join(_SWAP.get(c, c) for c in t)
    t = re.sub(r" ([,.!?;:'])", r"\1", re.sub(r"\s+", " ", t)).strip(' "'); return t if not t or t[-1] in ".!?;:,…)'" else t + "."
def pieces(text, most=280):
    """Whole sentences together, as long as they fit."""
    out = []
    for s in re.split(r"(?<=[.!?…])\s+", text):
        while len(s) > most: i = s.rfind(" ", 0, most); i = i if i > 0 else most; out.append(s[:i]); s = s[i:].strip()
        if out and len(out[-1]) + len(s) < most: out[-1] = (out[-1] + " " + s).strip()
        elif s: out.append(s)
    return out
def speak(text, lang, voice, speed=1.05, steps=8, seed=7):
    """(samples per second, sound as 16-bit samples)"""
    with _lock:
        _used[0] = time.monotonic(); m = _load(); np = m["np"]; ttl, dp = _style(m, voice); rng = np.random.default_rng(seed); out = []
        run = lambda n, **k: m[n].run(None, k)[0]
        for part in pieces(text):
            t = clean(part)
            if not t: continue
            t = "<%s>%s</%s>" % (lang, t, lang); ids = [m["index"][min(ord(c), 65535)] for c in t]; ids = np.array([[i for i in ids if i >= 0]], dtype="int64"); mask = np.ones((1, 1, ids.shape[1]), dtype="float32")
            n = int(run("duration_predictor", text_ids=ids, style_dp=dp, text_mask=mask)[0] / speed * m["rate"]); long = -(-n // m["chunk"])
            emb = run("text_encoder", text_ids=ids, style_ttl=ttl, text_mask=mask); x = rng.standard_normal((1, m["dim"], long)).astype("float32"); here = np.ones((1, 1, long), dtype="float32"); total = np.array([steps], dtype="float32")
            for i in range(steps): x = run("vector_estimator", noisy_latent=x, text_emb=emb, style_ttl=ttl, latent_mask=here, text_mask=mask, current_step=np.array([i], dtype="float32"), total_step=total)
            w = run("vocoder", latent=x).reshape(-1)[:n]; fade = min(400, len(w) // 4); w = w.copy(); w[-fade:] *= np.linspace(1, 0, fade, dtype="float32")
            if out: out.append(np.zeros(int(.22 * m["rate"]), dtype="float32"))
            out.append(w)
        if not out: raise ValueError("nothing to say")
        return m["rate"], (np.clip(np.concatenate(out), -1, 1) * 32767).astype("<i2").tobytes()
