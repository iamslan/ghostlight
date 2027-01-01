"""Writes down what was said, on this PC, with Whisper small (OpenAI; Apache-2.0). Nothing is sent anywhere or kept.

The model (250 MB) is not part of Ghostlight: get() fetches it once and checks every file, like the natural voices.
hear() takes 16-bit sound, 16000 samples per second, one channel. It needs onnxruntime and numpy."""
import json, os, re, sys, threading, time
import natural
PAGE, REVISION = "https://huggingface.co/onnx-community/whisper-small", "36050c46d777d46dc4b5f43f6d90574fc38f8732"
FILES = {"vocab.json": (1036584, "50d6a919f0a0601d56a04eb583c780d18553aa388254ba3158eb6a00f13e2c1a"), "generation_config.json": (3893, "f538b28220c6a6d6f1af1458d4141cacb4ef4963df3de98a19490440c412ddf0"),
         "onnx/encoder_model_quantized.onnx": (92326160, "a43a83f3c5361cd591cfa7c36f14b43cf7cb22f47a415cc14a8d557be800fa92"), "onnx/decoder_model_merged_quantized.onnx": (156750845, "ec07c3cbb64172c39791e26ee870a65ac22b458c36722bfe2776b3dbf741e0c9")}
SIZE = sum(v[0] for v in FILES.values()); RATE, LONGEST = 16000, 20
END, START, WRITE, BEFORE, SILENCE, PLAIN = 50257, 50258, 50359, 50361, 50362, 50363; LANG = {"en": 50259, "de": 50261, "es": 50262, "fr": 50265}
# words of the game that the ear should expect
HINT = {"en": " Ghost, when does Xûr arrive? What is my Guardian rank? The raids this week, the Nightfall, Trials of Osiris, Iron Banner, Gjallarhorn, glimmer, my vault, the Crucible.", "fr": " Spectre, quand arrive Xûr ? Quel est mon rang de Gardien ? Quels raids ont un défi ? La Nuit noire, le Jugement d'Osiris, la Bannière de Fer, Gjallarhorn, mon coffre, l'Épreuve.",
        "de": " Geist, wann kommt Xûr? Was ist mein Hüterrang? Welche Raids haben eine Herausforderung? Die Dämmerung, Prüfungen von Osiris, Eisenbanner, Gjallarhorn, mein Tresor, der Schmelztiegel.", "es": " Espectro, ¿cuándo llega Xûr? ¿Cuál es mi rango de Guardián? Las incursiones, el Ocaso, Pruebas de Osiris, Estandarte de Hierro, Gjallarhorn, mi depósito, el Crisol."}

def folder():
    d = os.environ.get("GHOST_HEARING")
    if d: return d
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "whisper-small")
    if not getattr(sys, "frozen", False) and os.path.isdir(here): return here
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share"), "Ghostlight", "voices", "whisper-small")
def path(n): return os.path.join(folder(), *n.split("/"))
def have(): return all(os.path.exists(path(n)) and os.path.getsize(path(n)) == s for n, (s, _) in FILES.items())
can = natural.can
def get(tell=lambda part: None, stop=lambda: False, **k): natural.collect(FILES, PAGE, REVISION, path, "It did not arrive in one piece. Try again.", tell, stop, **k)

SURE = 1.0
_lock, _model, _used = threading.Lock(), {}, [0.0]
def rest(after=600):
    """Gives the memory back when nobody has asked for a while."""
    if _model and time.monotonic() - _used[0] > after and _lock.acquire(False):
        try: _model.clear()
        finally: _lock.release()
def _letters():
    """Whisper writes bytes as printable letters; this is the way back."""
    keep = [*range(33, 127), *range(161, 173), *range(174, 256)]; other = [b for b in range(256) if b not in keep]
    return {**{chr(b): b for b in keep}, **{chr(256 + i): b for i, b in enumerate(other)}}
def _filters(np):
    """80 mel bands over the 201 tones of a 25 ms window"""
    def hz(m): return np.where(m < 15, m * 200 / 3, 1000 * np.exp((m - 15) * np.log(6.4) / 27))
    top = 15 + np.log(8) / np.log(6.4) * 27; p = hz(np.linspace(0, top, 82)); f = np.linspace(0, RATE / 2, 201); up = (f - p[:-2, None]) / (p[1:-1] - p[:-2])[:, None]; down = (p[2:, None] - f) / (p[2:] - p[1:-1])[:, None]
    return (np.maximum(0, np.minimum(up, down)) * (2 / (p[2:] - p[:-2]))[:, None]).astype("float32")
def _load():
    if _model: return _model
    import numpy as np, onnxruntime as ort
    o = ort.SessionOptions(); o.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 4) // 2)); o.add_session_config_entry("session.intra_op.allow_spinning", "0");      # as quick as with all cores, for an eighth of the work: a game may be running
    o.log_severity_level = 3; o.enable_cpu_mem_arena = False;      # keeps 0.4 GB instead of 1.3 to 2.1, for a third of a second more
    l = _letters()
    vocab = json.load(open(path("vocab.json"), encoding="utf-8")); g = json.load(open(path("generation_config.json"), encoding="utf-8"))
    m = {k: ort.InferenceSession(path("onnx/%s_quantized.onnx" % n), o, providers=["CPUExecutionProvider"]) for k, n in (("ear", "encoder_model"), ("hand", "decoder_model_merged"))}
    past = [i for i in m["hand"].get_inputs() if i.name.startswith("past")]
    m.update(np=np, bytes={i: bytes(l[c] for c in t) for t, i in vocab.items() if all(c in l for c in t)}, vocab=vocab, filters=_filters(np), never=[t for t in g["suppress_tokens"] if t != SILENCE], first=g["begin_suppress_tokens"], past=[(i.name, i.shape[1], i.shape[3]) for i in past], out=[x.name for x in m["hand"].get_outputs()])
    _model.update(m); return _model
def _pieces(m, text):
    """The text as Whisper's numbers. The longest known piece first: good enough for a hint."""
    l = {b: c for c, b in _letters().items()}; s = "".join(l[b] for b in text.encode()); out = []
    while s: n = next(n for n in range(min(len(s), 24), 0, -1) if s[:n] in m["vocab"]); out.append(m["vocab"][s[:n]]); s = s[n:]
    return out
def _picture(m, x):
    """The sound as Whisper sees it: loudness of 80 bands, every 10 ms, for 30 seconds"""
    np = m["np"]; x = np.pad(np.concatenate([x, np.zeros(RATE * 30 - len(x), "float32")]), 200, mode="reflect"); w = np.hanning(401)[:-1].astype("float32")
    frames = np.lib.stride_tricks.sliding_window_view(x, 400)[::160][:3000] * w; p = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    s = np.log10(np.maximum(m["filters"] @ p.T, 1e-10)); return ((np.maximum(s, s.max() - 8) + 4) / 4).astype("float32")[None]
# its name in the four languages, each understood in all of them, with what people say before a name
CALL = re.compile(r"\W*(?:(?:(?:hey|hé|he|eh|ey|hei|ok|okay|hi|hello|hallo|hola|salut|bonjour|oye|hoy es|dis)\b\W*)?(?:my |mon |mein |mi )?(?:ghost|gost|goast|spectre|specter|geist|e?spectro)|dis ?pect(?:re|or)|(?:hey|hé|hola)\W+g[oó]s{1,2})\b\W*(.*)", re.I | re.S)
def called(text):
    """What follows its name, "" when that is all, or None when somebody else was meant."""
    m = CALL.match(text); return m and m[1]
def hear(sound, lang="en"): return listen(sound, lang, ())[0]
def listen(sound, lang="en", among=tuple(LANG), call=False):
    """What was said, or "" when nobody spoke, and in which of our languages. lang is the one to expect, among the ones to choose from.
    With call, it stops early when the sentence does not begin with the Ghost's name."""
    with _lock:
        _used[0] = time.monotonic(); m = _load(); np = m["np"]; x = np.frombuffer(sound[:len(sound) // 2 * 2], "<i2").astype("float32")[:RATE * LONGEST] / 32768
        if len(x) < RATE // 4: return "", lang
        x = x - x.mean(); loud = np.sqrt(np.convolve(x ** 2, np.ones(1600, "float32") / 1600, "valid").max())
        if loud < .0015: return "", lang                                       # a muted or wrong microphone
        x = x * min(20, .9 / max(np.abs(x).max(), 1e-6)); seen = m["ear"].run(None, {"input_features": _picture(m, x)})[0]; none = {n: np.zeros((1, h, 0, d), "float32") for n, h, d in m["past"]}
        if among:                                                       # which language? Another than the usual one only when it is clear
            l = m["hand"].run(["logits"], {"input_ids": np.array([[START]], "int64"), "encoder_hidden_states": seen, "use_cache_branch": np.array([False]), **none})[0][0, -1]; best = max((k for k in LANG if k in among or k == lang), key=lambda k: l[LANG[k]])
            if l[LANG[best]] - l[LANG.get(lang, LANG["en"])] > SURE: lang = best
        start = [BEFORE] + _pieces(m, HINT.get(lang, HINT["en"])) + [START, LANG.get(lang, LANG["en"]), WRITE, PLAIN]; at = start.index(START); past = none; ids, said = start, []
        def words(): return re.sub(r"\s+", " ", b"".join(m["bytes"].get(t, b"") for t in said).decode("utf-8", "ignore")).strip()
        for step in range(120):
            r = dict(zip(m["out"], m["hand"].run(None, {"input_ids": np.array([ids], "int64"), "encoder_hidden_states": seen, "use_cache_branch": np.array([step > 0]), **past}))); l = r["logits"][0]
            if step == 0:
                q = l[at] - l[at].max()
                if np.exp(q[SILENCE]) / np.exp(q).sum() > .8: return "", lang
            l = l[-1].copy(); l[m["never"]] = -np.inf; l[PLAIN:] = -np.inf; l[SILENCE] = -np.inf
            if step == 0: l[m["first"]] = -np.inf
            t = int(l.argmax())
            if t == END: break
            said.append(t); ids = [t]
            if call and len(said) == 12 and called(words()) is None: break             # meant for somebody else: no need to know the rest
            past = {n: (past[n] if step and ".encoder." in n else r[n.replace("past_key_values", "present")]) for n in past}      # the sound itself is seen only once
            if len(said) > 24 and said[-8:] == said[-16:-8]: said = said[:-16]; break      # it stutters: stop there
        return words(), lang
