"""The teaser for posts, Destiny first: python brand/film/teaser.py docs/film/ghostlight-teaser.mp4

The real Ghost (docs/film/ghost-real.mp4) tells its own story with its own voice. Then the drawn one answers two Destiny questions: those
answers are the PC program's sentences and voice, and are never laid over the real one."""
import os, subprocess, sys, tempfile, wave
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [H, os.path.join(R, "brand"), os.path.join(R, "apps")]
import film, shoot, voice
REAL = os.path.join(R, "docs", "film", "ghost-real.mp4"); OUT = sys.argv[1]; SR = film.SR
# the quiet end of the clip, forwards and backwards (0 to 4.4), then the part where it talks (4.4 to 11), then the drawing
TALK, DRAWN, END, TOTAL = 4.4, 11.0, 21.8, 26.5
SAYS = [(12.6, "Xûr is here. He leaves Tuesday at 6 PM."), (17.6, "This week there is a challenge in Vault of Glass.")]
WORDS = [[.15, 2.3, "In 2017, Bungie sold a Ghost<br>that talked about your Destiny.", ""], [2.6, 4.3, "Then its service went away.", ""],
         [5.85, 7.75, "“I looked for enemies nearby.”", ""], [7.85, 9.35, "“Only a pile of laundry.”", ""], [9.45, 10.8, "“It looked at me first.”", ""],
         [12.5, 16.6, "“%s”" % SAYS[0][1], "Is Xûr here?"], [17.5, 21.7, "“%s”" % SAYS[1][1], "Which raids have a challenge?"]]
clips = [voice.speak(s, "ghost", None, "en", "male", "M1") for _, s in SAYS]
for (a, s), c in zip(SAYS, clips): print("%.1f to %.1f  %s" % (a, a + (len(c) - 44) / 44100, s))
m = dict(dies=-99, open=-90, three=-80, s1=-70, s2=-60, s3=-50, boot=-40, ready=-30, claude=-20, work=-19, wait=-18, allow=-17, done=-16, also=-15, destiny=-10, v4=1e4, story=-5, end=END)
x = {**film.W["en"]["x"], "q": ["", ""], "pass": "", "tag": "Your Ghost is back, Guardian.", "fan": "A fan project. Not made or approved by Bungie. Destiny and its Ghost belong to Bungie."}
data = {"m": m, "x": x, "v": [{"at": a, "levels": voice.levels(c), "text": s} for (a, s), c in zip(SAYS, clips)] + [{"at": 1e5, "levels": [0], "text": ""}] * 2, "c": [], "total": TOTAL, "words": WORDS}
LOOK = """body{background:#000}#bg2,#cap,#pcp,#php,#askp,#listp,#swp,#cntp,.name,#air{display:none!important}#g{filter:brightness(1.22)}
#w{position:absolute;left:160px;right:160px;top:770px;height:250px;text-align:center;font:600 64px/1.18 var(--head);color:#fff;text-wrap:balance;text-shadow:0 2px 16px #000}#w small{display:block;font:600 40px/1.2 var(--head);color:#B4BCCB;margin-bottom:16px;height:48px}
#end{top:600px;color:#F1F3F6}#end svg g{stroke:#F1F3F6}#end p{font-size:66px;margin-top:30px}#end .more{display:block;font:600 36px/1.3 var(--head);color:#B4BCCB;margin-top:14px}#end small{font-size:32px;color:#8FA2FF}#end em{color:#8A92A0;margin-top:36px}"""
# the page is black while the clip plays, and is laid over it as light
MOVE = """const old=frame,S=%s;frame=t=>{old(t);const on=E(t,S-.1,.7),e=E(t,D.m.end,1.2);$("bg").style.opacity=on;const g=$("gp").style;g.opacity=on;g.visibility=on?"visible":"hidden";g.transform=`translate(960px,${400-110*e+Math.sin(t*.9)*7}px) rotate(${Math.sin(t*.55)*1.2}deg) scale(${.8-.17*e})`;
const c=D.words.find(l=>t>=l[0]-(l[3]?1:0)&&t<l[1]),w=$("w");if(!c){w.style.opacity=0;return}const q=c[3]?c[0]-1:c[0],said=c[2][0]=="“";w.style.opacity=IN(t,q,c[1]-.3,.3);set(w,(t>=S?`<small>${c[3]}</small>`:"")+`<span style="color:${said&&t>=S?"#A9B8FF":"#fff"};opacity:${E(t,c[0],.3)}">${c[2]}</span>`)}""" % DRAWN
def page(d):
    f = film.page(data, d); t = open(f, encoding="utf-8").read()
    t = t.replace("</style></head>", LOOK + "</style></head>").replace("</script></body>", MOVE + "</script></body>").replace('<div id="cap">', '<div id="w"></div><div id="cap">').replace("<p></p><small>", '<p></p><span class="more">It knows your Destiny. Ask it anything else, too.</span><small>')
    open(f, "w", encoding="utf-8").write(t); return f
def sound(d):
    mix = np.zeros(int(TOTAL * SR) + SR); add = lambda at, s: mix.__setitem__(slice(int(at * SR), int(at * SR) + len(s)), mix[int(at * SR):int(at * SR) + len(s)] + s)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-t", "6.5", "-i", REAL, "-af", "highpass=f=120,afftdn=nr=12:nf=-48,volume=21dB,alimiter=limit=0.8,afade=t=in:d=0.1,afade=t=out:st=6.2:d=0.3", "-ac", "1", "-ar", str(SR), d + "/real.wav"], check=True)
    add(TALK, film.read(d + "/real.wav"))
    for (a, _), c in zip(SAYS, clips): add(a, film.sound(c[44:], voice.RATE))
    mix = film.under(mix, TOTAL, DRAWN - .5); mix *= .8 / np.abs(mix).max()      # one gain for all: evening out the loudness by itself lifts the music over the voices
    with wave.open(d + "/mix.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32000).astype("<i2").tobytes())
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    f = page(d); sound(d); shoot.frames(f, range(int(TOTAL * 30)), 1920, 1080, 30, d + "/f")
    v = ("[0:v]trim=7.8:10,setpts=PTS-STARTPTS,fps=30,split[a][b];[b]reverse[r];[a][r]concat=n=2,trim=0:4.4,setpts=PTS-STARTPTS,fade=out:st=2.2:d=0.5[q];[0:v]trim=1.2:7.8,setpts=PTS-STARTPTS,fps=30,fade=in:d=0.5,fade=out:st=6.2:d=0.4[t];"
         "[q][t]concat=n=2,tpad=stop_duration=%g:color=black,format=gbrp[c];[1:v]format=gbrp[p];[c][p]blend=all_mode=screen:shortest=1,format=yuv420p[v]" % (TOTAL - DRAWN + 1))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", REAL, "-framerate", "30", "-i", d + "/f/%05d.jpeg", "-i", d + "/mix.wav", "-filter_complex", v, "-map", "[v]", "-map", "2:a", "-af", "volume=7dB,alimiter=limit=0.84:level=false", "-ar", "48000", "-c:a", "aac", "-b:a", "160k",
                    "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-movflags", "+faststart", "-t", str(TOTAL), OUT], check=True)
print(os.path.getsize(OUT) // 1024, "KB")
