"""The Ghostlight voice: turns text into speech the Ghost can play, with its own character.

It is an original effect on top of an ordinary computer voice: a small metal body, and faint copies of the
voice beside it. It imitates no actor.

  python voice.py "Eyes up." hello.wav            (needs ffmpeg; Windows voices, or espeak-ng / piper elsewhere)
"""
import functools, array, hashlib, math, os, re, shutil, struct, subprocess, sys, tempfile, threading, time, wave
import natural, tongue
from tongue import language
def quiet_run(*a, **k):
    """Runs a helper program without a window flashing up on Windows."""
    return subprocess.run(*a, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **k)
RATE = 22050                                                    # what the Ghost asks for: exact light effects

# The robot in the Ghost. Small metal echoes and copies of the voice moved by a few hertz, which no throat can do; then a narrow
# speaker and a level hand. "machine" also holds part of the voice on one note, with a slow sweep through it.
_END = "acompressor=threshold=0.08:ratio=5:attack=3:release=90:makeup={loud},alimiter=limit=0.89:level=0,aresample=" + str(RATE)
_METAL = ("aresample=44100,highpass=f={low},rubberband=pitch={pitch}:formant=shifted,asplit=3[a][b][c];[b]afreqshift=shift=-70,highpass=f=350,volume=0.5[d];"
          "[c]afreqshift=shift=95,highpass=f=900,volume=0.3[e];[a][d][e]amix=inputs=3:normalize=0,aecho=1:0.8:3.4|6.8:0.6|0.36,tremolo=f=70:d=0.3,lowpass=f=7500,"
          "equalizer=f=2400:t=q:w=1:g=5,equalizer=f=450:t=q:w=1:g=-4," + _END.format(loud=3.2))
STYLES = {"ghost": _METAL.format(low=200, pitch=1.05),
          "machine": "aresample=44100,highpass=f=180,rubberband=pitch=1.06:formant=shifted,asplit=3[a][b][c];[a]volume=0.75[x];"
                     "[b]afftfilt=real='hypot(re,im)':imag='0':win_size=1024:overlap=0.75,highpass=f=250,volume=0.42[y];[c]afreqshift=shift=-58,highpass=f=500,volume=0.35[z];"
                     "[x][y][z]amix=inputs=3:normalize=0,aecho=1:0.8:3.1:0.5,flanger=delay=1.5:depth=1.5:regen=25:width=60:speed=0.25,lowpass=f=7800,"
                     "equalizer=f=2500:t=q:w=1:g=5,equalizer=f=420:t=q:w=1:g=-4," + _END.format(loud=4.6),
          "deep": _METAL.format(low=90, pitch=0.86),
          "plain": "highpass=f=70,acompressor=threshold=0.06:ratio=3:attack=6:release=140:makeup=3,alimiter=limit=0.89:level=0,aresample=" + str(RATE)}

# Windows has too few voices to always find both. A woman's voice becomes a man's by lowering the pitch a lot and the
# throat (the formants) a little, and the other way round. It keeps its pace.
def _turn(throat, pitch): return "aresample=44100,asetrate=%d,aresample=44100,rubberband=tempo=%.4f:pitch=%.4f:formant=preserved," % (44100 * throat, 1 / throat, pitch)
TURN = {"male": _turn(.86, .70), "female": _turn(1.14, 1.42)}

# Windows keeps its voices in two places: the old ones, and those added in Settings, Time and language, Speech.
_FIND = r"""$ErrorActionPreference='Stop';Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
$v=@($s.GetInstalledVoices()|?{$_.Enabled}|%{$i=$_.VoiceInfo;[pscustomobject]@{k='old';n=$i.Name;l=$i.Culture.TwoLetterISOLanguageName;g="$($i.Gender)";v=$null}})
try{Add-Type -AssemblyName System.Runtime.WindowsRuntime;$null=[Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$v+=@([Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices|%{[pscustomobject]@{k='new';n=$_.DisplayName;l=$_.Language.Substring(0,2);g="$($_.Gender)";v=$_}})}catch{}
"""
_LIST = _FIND + "$v|%{\"$($_.l)|$($_.g)\"}"
_SAY = _FIND + r"""$b=$v|Sort-Object @{e={if($env:WL_NAME -and $_.n -eq $env:WL_NAME){0}else{1}}},@{e={if($_.l -eq $env:WL_LANG){0}else{1}}},@{e={if($_.g -eq $env:WL_GENDER){0}else{1}}}|Select-Object -First 1
if(-not $b){throw 'no voice'};$text=[IO.File]::ReadAllText($env:WL_TEXT,[Text.Encoding]::UTF8)
if($b.k -eq 'old'){$s.SelectVoice($b.n);$s.SetOutputToWaveFile($env:WL_OUT);$s.Speak($text)}else{
$w=New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer;$w.Voice=$b.v
$m=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0].MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
$t=$m.Invoke($null,@($w.SynthesizeTextToStreamAsync($text)));$t.Wait();$i=[IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($t.Result);$f=[IO.File]::Create($env:WL_OUT);$i.CopyTo($f);$f.Close()}
$s.Dispose();"voice:$($b.g):$($b.l)"
"""
def _powershell(script, **env):
    # the text goes in through a file, never through the command line; Windows' own PowerShell, because newer ones cannot reach the voices
    return quiet_run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], env=dict(os.environ, **env), check=True, capture_output=True, timeout=60).stdout.decode("ascii", "replace")
def _windows(text, lang, out, name, gender):
    """Speaks into the file, and returns whether the voice was a man's or a woman's."""
    open(out + ".txt", "w", encoding="utf-8").write(text)
    got = _powershell(_SAY, WL_NAME=name or "", WL_LANG=lang, WL_GENDER=gender.capitalize(), WL_OUT=out, WL_TEXT=out + ".txt")
    return "female" if "voice:Female" in got else "male" if "voice:Male" in got else gender
def installed():
    """The languages for which this PC has a voice. None: no idea."""
    if os.name != "nt": return None
    try: return sorted({l.split("|")[0] for l in _powershell(_LIST).split() if "|" in l})
    except (OSError, subprocess.SubprocessError): return None

def _other(text, lang, out, name, gender):
    if name and name.endswith(".onnx") and shutil.which("piper"): cmd = ["piper", "--model", name, "--output_file", out]
    elif shutil.which("espeak-ng"): cmd = ["espeak-ng", "-v", name or lang + ("+f3" if gender == "female" else ""), "-w", out, "--stdin"]
    else: raise RuntimeError("no voice found: install espeak-ng, or piper with a voice file")
    quiet_run(cmd, input=text.encode(), check=True, capture_output=True, timeout=60); return gender

def speak(text, style="ghost", name=None, lang=None, gender="female", person=None):
    """Returns a WAV file as bytes: 22 kHz, mono, 16 bit."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()[:1200]
    if not text: raise ValueError("nothing to say")
    if style not in STYLES: raise ValueError("unknown style")
    lang = lang or language(text)
    with tempfile.TemporaryDirectory() as t:
        raw, out = os.path.join(t, "raw.wav"), os.path.join(t, "out.wav")
        fx = None
        if person:
            try:
                rate, pcm = natural.speak(text, lang, person); fx = STYLES[style]
                with wave.open(raw, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
            except Exception as e: print("The natural voice did not work, so an ordinary one speaks:", repr(e)[:200])
        if not fx: got = (_windows if os.name == "nt" else _other)(text, lang, raw, name, gender)
        fx = fx or (TURN[gender] if got != gender and not name else "") + STYLES[style]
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

def listening():
    """A short rising blip, made here too: 'I am listening.' Brief, because somebody is about to speak."""
    s = array.array("h")
    for i in range(int(RATE * 0.26)):
        t = i / RATE; v = 0
        for start, f in ((0, 784.0), (0.08, 1174.7)):
            if t >= start: u = t - start; v += math.exp(-14 * u) * min(1, u * 250) * (math.sin(6.2832 * f * u) + 0.25 * math.sin(6.2832 * 2 * f * u))
        s.append(int(max(-1, min(1, v * 0.4 * min(1, (0.26 - t) * 60))) * 32767))
    return wav(s.tobytes())

def wav(pcm): return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(pcm), b"WAVE", b"fmt ", 16, 1, 1, RATE, RATE * 2, 2, 16, b"data", len(pcm)) + pcm

@functools.lru_cache(8)
def package(wav_bytes):
    """Prepare a spoken clip for sending to the Ghost, smaller over Wi-Fi.

    The Ghost's firmware decodes MP3, so we hand it MP3 instead of raw WAV: a seventh of the bytes, which
    is gentler on a weak signal. The sample rate and single channel are kept exactly (RATE, mono), so the
    sound-to-light envelope the firmware draws during speech is unchanged. On any trouble (no ffmpeg, no
    MP3 encoder) it returns the original WAV, so an announcement is never lost.

    Returns (bytes, extension, content_type)."""
    try:
        out = quiet_run([os.environ.get("GHOST_FFMPEG", "ffmpeg"), "-v", "error", "-f", "wav", "-i", "pipe:0",
                              "-ac", "1", "-ar", str(RATE), "-c:a", "libmp3lame", "-b:a", "48k", "-f", "mp3", "pipe:1"],
                             input=wav_bytes, capture_output=True, timeout=30)
        if out.returncode == 0 and (out.stdout[:3] == b"ID3" or out.stdout[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xfa")):
            return out.stdout, "mp3", "audio/mpeg"
    except Exception: pass
    return wav_bytes, "wav", "audio/wav"

def levels(w, rate=25):
    """How loud a WAV of 16-bit samples is, `rate` times a second: 0 to 99, for a picture that speaks along."""
    if w[:4] != b"RIFF": return None
    ch, hz = struct.unpack("<HI", w[22:28]); a = array.array("h"); d = w[44:]; a.frombytes(d[:len(d) // 2 * 2]); n = max(1, hz * ch // rate)
    r = [max(map(abs, a[i:i + n:4])) for i in range(0, len(a), n)]; top = max(r, default=0) or 1
    return [v * 99 // top for v in r]
class Voice:
    """Speaks, and remembers the last sentences so that repeating one is instant."""
    def __init__(self, style="ghost", names=None, gender="female", people=None): self.people = {"male": "M1", "female": "F1", **(people or {})}; self.style, self.names, self.gender, self.kept, self.lock, self.have, self.asked = style, names or {}, gender, {}, threading.Lock(), None, -1e9
    def person(self):
        """The natural voice in use, or None while this PC has none."""
        return self.people[self.gender] if natural.can() and natural.have() else None
    def speaks(self):
        """Languages this PC has a voice for, looked up in the background and again now and then: somebody may be adding one."""
        if self.person(): return list(tongue.LANGS)
        if time.monotonic() - self.asked > 20 and (self.have is None or tongue.now_in() not in self.have):
            self.asked = time.monotonic(); threading.Thread(target=lambda: setattr(self, "have", installed()), daemon=True).start()
        return self.have
    def say(self, text, with_chime=False, lang=None):
        lang = lang or language(text); k = hashlib.sha256(repr((text, self.style, self.names, with_chime, lang, self.gender, self.person())).encode()).hexdigest()
        with self.lock:
            if k not in self.kept:
                w = speak(text, self.style, self.names.get(lang), lang, self.gender, self.person())
                self.kept[k] = wav(chime() + w[44:]) if with_chime else w
                while len(self.kept) > 40: self.kept.pop(next(iter(self.kept)))
            return self.kept[k]

if __name__ == "__main__":
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    open(sys.argv[2], "wb").write(speak(sys.argv[1], *sys.argv[3:4]))
