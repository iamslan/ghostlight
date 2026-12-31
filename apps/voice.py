"""The Ghostlight voice: turns text into speech the Ghost can play, with its own character.

It is an original effect on top of an ordinary computer voice: a little higher and quicker, a small
metal body around it, a faint second voice underneath. It imitates no actor.

  python voice.py "Eyes up." hello.wav            (needs ffmpeg; Windows voices, or espeak-ng / piper elsewhere)
"""
import array, hashlib, math, os, re, shutil, struct, subprocess, sys, tempfile, threading, wave
def quiet_run(*a, **k):
    """Runs a helper program without a window flashing up on Windows."""
    return subprocess.run(*a, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **k)
RATE = 22050                                                    # what the Ghost asks for: exact light effects
FRENCH = re.compile(r"[àâçéèêëîïôùûœ]|\b(le|la|les|des|est|une|vous|dans|pour|avec|sur|je|bonjour|heure)\b", re.I)

# split the voice: the body, plus a quiet copy a few hertz lower, then a short metal resonance and a level hand
EFFECT = ("aresample=44100,highpass=f=140,rubberband=pitch={pitch}:tempo={tempo}:formant=shifted,asplit=2[a][b];"
          "[b]afreqshift=shift=-38,highpass=f=300,volume=0.38[c];[a][c]amix=inputs=2:normalize=0,"
          "aecho=1:0.75:7|13:0.34|0.2,equalizer=f=2700:t=q:w=1.1:g=4,equalizer=f=420:t=q:w=1:g=-3,"
          "acompressor=threshold=0.09:ratio=4:attack=4:release=90:makeup=2.6,aecho=1:0.9:46|71:0.09|0.05,"
          "alimiter=limit=0.89:level=0,aresample=" + str(RATE))
STYLES = {"ghost": {"pitch": 1.12, "tempo": 1.06}, "deep": {"pitch": 0.9, "tempo": 1.0}, "plain": None}

def language(text): return "fr" if len(FRENCH.findall(text)) >= 2 or re.search(r"[çœèê]", text) else "en"

def _windows(text, lang, out, name):
    # the text goes in through a file, never through the command line
    script = ("Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
              "$n=$env:WL_NAME;if(-not $n){$v=$s.GetInstalledVoices()|?{$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $env:WL_LANG};"
              "$m=$v|?{$_.VoiceInfo.Gender -eq 'Male'};if($m){$v=$m};if($v){$n=@($v)[0].VoiceInfo.Name}};if($n){$s.SelectVoice($n)};"
              "$s.SetOutputToWaveFile($env:WL_OUT);$s.Speak([IO.File]::ReadAllText($env:WL_TEXT,[Text.Encoding]::UTF8));$s.Dispose()")
    env = dict(os.environ, WL_NAME=name or "", WL_LANG=lang, WL_OUT=out, WL_TEXT=out + ".txt")
    open(out + ".txt", "w", encoding="utf-8").write(text)
    quiet_run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], env=env, check=True, capture_output=True, timeout=60)

def _other(text, lang, out, name):
    if name and name.endswith(".onnx") and shutil.which("piper"): cmd = ["piper", "--model", name, "--output_file", out]
    elif shutil.which("espeak-ng"): cmd = ["espeak-ng", "-v", name or lang, "-w", out, "--stdin"]
    else: raise RuntimeError("no voice found: install espeak-ng, or piper with a voice file")
    quiet_run(cmd, input=text.encode(), check=True, capture_output=True, timeout=60)

def speak(text, style="ghost", name=None, lang=None):
    """Returns a WAV file as bytes: 22 kHz, mono, 16 bit."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()[:1200]
    if not text: raise ValueError("nothing to say")
    if style not in STYLES: raise ValueError("unknown style")
    lang = lang or language(text)
    with tempfile.TemporaryDirectory() as t:
        raw, out = os.path.join(t, "raw.wav"), os.path.join(t, "out.wav")
        (_windows if os.name == "nt" else _other)(text, lang, raw, name)
        fx = EFFECT.format(**STYLES[style]) if STYLES[style] else "aresample=%d" % RATE
        # the short silence gives the sound chip time to open up, and the lights time to fall back
        quiet_run([os.environ.get("GHOST_FFMPEG", "ffmpeg"), "-v", "error", "-y", "-i", raw, "-filter_complex", fx + ",adelay=120:all=1,apad=pad_dur=0.25", "-ac", "1", "-ar", str(RATE),
                        "-c:a", "pcm_s16le", "-map_metadata", "-1", "-fflags", "+bitexact", out], check=True, capture_output=True, timeout=60)
        return open(out, "rb").read()

def chime():
    """Two soft notes, made here from sine waves: 'I have something to tell you.'"""
    s = array.array("h")
    for i in range(int(RATE * 0.75)):
        t = i / RATE; v = 0
        for start, f in ((0, 659.3), (0.13, 987.8)):
            if t >= start: u = t - start; v += math.exp(-6 * u) * min(1, u * 200) * (math.sin(6.2832 * f * u) + 0.3 * math.sin(6.2832 * 2.76 * f * u) * math.exp(-9 * u))
        s.append(int(max(-1, min(1, v * 0.34)) * 32767))
    return s.tobytes()

def wav(pcm): return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(pcm), b"WAVE", b"fmt ", 16, 1, 1, RATE, RATE * 2, 2, 16, b"data", len(pcm)) + pcm

def package(wav_bytes):
    """Prepare a spoken clip for sending to the Ghost, smaller over Wi-Fi.

    The Ghost's firmware decodes MP3, so we hand it MP3 instead of raw WAV: a quarter of the bytes, which
    is gentler on a weak signal. The sample rate and single channel are kept exactly (RATE, mono), so the
    sound-to-light envelope the firmware draws during speech is unchanged. On any trouble (no ffmpeg, no
    MP3 encoder) it returns the original WAV, so an announcement is never lost.

    Returns (bytes, extension, content_type)."""
    try:
        out = quiet_run([os.environ.get("GHOST_FFMPEG", "ffmpeg"), "-v", "error", "-f", "wav", "-i", "pipe:0",
                              "-ac", "1", "-ar", str(RATE), "-c:a", "libmp3lame", "-b:a", "96k", "-f", "mp3", "pipe:1"],
                             input=wav_bytes, capture_output=True, timeout=30)
        if out.returncode == 0 and (out.stdout[:3] == b"ID3" or out.stdout[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xfa")):
            return out.stdout, "mp3", "audio/mpeg"
    except Exception: pass
    return wav_bytes, "wav", "audio/wav"

class Voice:
    """Speaks, and remembers the last sentences so that repeating one is instant."""
    def __init__(self, style="ghost", names=None): self.style, self.names, self.kept, self.lock = style, names or {}, {}, threading.Lock()
    def say(self, text, with_chime=False):
        lang = language(text); k = hashlib.sha256(repr((text, self.style, self.names, with_chime)).encode()).hexdigest()
        with self.lock:
            if k not in self.kept:
                w = speak(text, self.style, self.names.get(lang), lang)
                self.kept[k] = wav(chime() + w[44:]) if with_chime else w
                while len(self.kept) > 40: self.kept.pop(next(iter(self.kept)))
            return self.kept[k]

if __name__ == "__main__":
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    open(sys.argv[2], "wb").write(speak(sys.argv[1], *sys.argv[3:4]))
