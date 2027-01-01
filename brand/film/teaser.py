"""The teaser for posts, Destiny first: python brand/film/teaser.py docs/film/ghostlight-teaser.mp4

The real Ghost (docs/film/ghost-real.mp4) answers a question about Destiny and tells something about its life, in its own voice. Then the
drawn one answers once more: that answer is the PC program's sentence and voice, and is never laid over the real one."""
import os, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [H, os.path.join(R, "brand"), os.path.join(R, "apps")]
import film, shoot, voice
REAL = os.path.join(R, "docs", "film", "ghost-real.mp4"); OUT = sys.argv[1]; SR = film.SR
# the real answer (0 to 6.9), the quiet end of the clip forwards and backwards (to 10.7), its story (to 17), then the drawing
QUIET, TALK, DRAWN, END, TOTAL = 6.9, 10.7, 17.0, 23.2, 28.0; ASKED = "Which raids have a challenge this week?"
SAYS = [(18.9, "Xûr is here. He leaves Tuesday at 6 PM.")]
WORDS = [[1.3, 3.1, "“This week there is a challenge in", ASKED], [3.1, 6.8, "The Desert Perpetual, Deep Stone Crypt and Root of Nightmares.”", ASKED],
         [7.1, 9.0, "In 2017, Bungie sold a Ghost<br>that talked about your Destiny.", ""], [9.1, 10.6, "Then its service went away.", ""],
         [11.1, 12.3, "“I like it here.", ""], [12.35, 13.65, "The light is good,", ""], [13.7, 16.7, "and nobody has shot at us all day.”", ""],
         [18.8, 23.1, "“%s”" % SAYS[0][1], "Even in a game: Ctrl+Alt+G, “Is Xûr here?”"]]
clips = [voice.speak(s, "ghost", None, "en", "female", "F1") for _, s in SAYS]
for (a, s), c in zip(SAYS, clips): print("%.1f to %.1f  %s" % (a, a + (len(c) - 44) / 44100, s))
m = dict(dies=-99, open=-90, three=-80, s1=-70, s2=-60, s3=-50, boot=-40, ready=-30, claude=-20, work=-19, wait=-18, allow=-17, done=-16, also=-15, destiny=-10, v4=1e4, story=-5, end=END)
x = {**film.W["en"]["x"], "q": ["", ""], "pass": "", "tag": "Your Ghost is back, Guardian.", "fan": "A fan project. Not made or approved by Bungie. Destiny and its Ghost belong to Bungie."}
data = {"m": m, "x": x, "v": [{"at": a, "levels": voice.levels(c), "text": s} for (a, s), c in zip(SAYS, clips)] + [{"at": 1e5, "levels": [0], "text": ""}] * 3, "c": [], "total": TOTAL, "words": WORDS}
LOOK = """body{background:#000}#bg2,#cap,#pcp,#php,#askp,#listp,#swp,#cntp,.name,#air{display:none!important}#g{filter:brightness(1.22)}
#w{position:absolute;left:160px;right:160px;top:770px;height:250px;text-align:center;font:600 64px/1.18 var(--head);color:#fff;text-wrap:balance;text-shadow:0 2px 16px #000}#w small{display:block;font:600 40px/1.2 var(--head);color:#B4BCCB;margin-bottom:16px;height:48px}
#end{top:600px;color:#F1F3F6}#end svg g{stroke:#F1F3F6}#end p{font-size:66px;margin-top:30px}#end .more{display:block;font:600 36px/1.3 var(--head);color:#B4BCCB;margin-top:14px}#end small{font-size:32px;color:#8FA2FF}#end em{color:#8A92A0;margin-top:36px}"""
# the page is black while the clip plays, and is laid over it as light
MOVE = """const old=frame,S=%s;frame=t=>{old(t);const on=E(t,S-.1,.7),e=E(t,D.m.end,1.2);$("bg").style.opacity=on;const g=$("gp").style;g.opacity=on;g.visibility=on?"visible":"hidden";g.transform=`translate(960px,${400-110*e+Math.sin(t*.9)*7}px) rotate(${Math.sin(t*.55)*1.2}deg) scale(${.8-.17*e})`;
const c=D.words.find(l=>t>=l[0]-(l[3]?1.1:0)&&t<l[1]),w=$("w");if(!c){w.style.opacity=0;return}const q=c[3]?Math.max(c[0]-1.1,0):c[0],said=c[2][0]=="“";w.style.opacity=t<1?1:c[0]==3.1?IN(t,0,c[1]-.3,.3):c[1]==3.1?1:IN(t,q,c[1]-.3,.3);set(w,`<small>${c[3]}</small>`+`<span style="color:${said&&t>=S?"#A9B8FF":"#fff"};opacity:${E(t,c[0],.3)}">${c[2]}</span>`)}""" % DRAWN
def page(d):
    f = film.page(data, d); t = open(f, encoding="utf-8").read()
    t = t.replace("</style></head>", LOOK + "</style></head>").replace("</script></body>", MOVE + "</script></body>").replace('<div id="cap">', '<div id="w"></div><div id="cap">').replace("<p></p><small>", '<p></p><span class="more">It knows your Destiny. Ask it anything else, too.</span><small>')
    open(f, "w", encoding="utf-8").write(t); return f
def sound(d):
    mix = np.zeros(int(TOTAL * SR) + SR); add = lambda at, s: mix.__setitem__(slice(int(at * SR), int(at * SR) + len(s)), mix[int(at * SR):int(at * SR) + len(s)] + s)
    even = lambda s: s * .12 / np.sqrt((s[np.abs(s) > .01] ** 2).mean())                 # the same loudness for the real one and the drawn one
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", REAL, "-ac", "1", "-ar", str(SR), d + "/real.wav"], check=True); real = film.read(d + "/real.wav")
    for at, a, b in ((0, 0, 6.9), (TALK, 7.1, 13.4)):
        x = even(real[int(a * SR):int(b * SR)]); n = int(.15 * SR); x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n); add(at, x)
    for (a, _), c in zip(SAYS, clips): add(a, even(film.sound(c[44:], voice.RATE)))
    mix = film.under(mix, TOTAL, DRAWN - .5); mix *= .8 / np.abs(mix).max()      # one gain for all: evening out the loudness by itself lifts the music over the voices
    with wave.open(d + "/mix.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32000).astype("<i2").tobytes())
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    f = page(d); sound(d); shoot.frames(f, range(int(TOTAL * 30)), 1920, 1080, 30, d + "/f")
    cut = lambda a, b: "trim=%g:%g,setpts=PTS-STARTPTS" % (a, b)
    # dark at the bottom, where the words are; darker still while its service is gone
    v = ("[0:v]fps=30,split=4[a][b][c][e];[a]" + cut(0, 6.9) + "[a1];[b]" + cut(12.95, 14.85) + "[b1];[c]" + cut(12.95, 14.85) + ",reverse,setpts=PTS-STARTPTS[c1];[b1][c1]concat=n=2,trim=0:3.8,setpts=PTS-STARTPTS,lutyuv=y='16+(val-16)*.5',fade=out:st=2.3:d=0.7[q];"
         "[e]" + cut(7.1, 13.4) + ",fade=in:d=0.4,fade=out:st=5.9:d=0.4[t];[a1][q][t]concat=n=3,tpad=stop_duration=%g:color=black,format=gbrp[k];[2:v]format=gbrp[s];[k][s]blend=all_mode=multiply:shortest=1[c2];[1:v]format=gbrp[p];[c2][p]blend=all_mode=screen:shortest=1,format=yuv420p[v]" % (TOTAL - DRAWN + 1))
    y = np.clip((np.arange(1080) - 560) / 260, 0, 1); shade = np.repeat((255 * (1 - .72 * y * y * (3 - 2 * y)))[:, None, None], 1920, 1).repeat(3, 2).astype("u1"); Image.fromarray(shade).save(d + "/shade.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", REAL, "-framerate", "30", "-i", d + "/f/%05d.jpeg", "-loop", "1", "-framerate", "30", "-i", d + "/shade.png", "-i", d + "/mix.wav", "-filter_complex", v, "-map", "[v]", "-map", "3:a", "-af", "volume=4dB,alimiter=limit=0.84:level=false", "-ar", "48000", "-c:a", "aac", "-b:a", "160k",
                    "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-movflags", "+faststart", "-t", str(TOTAL), OUT], check=True)
print(os.path.getsize(OUT) // 1024, "KB")
