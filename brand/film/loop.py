"""The moving pictures of the read me, with the drawing and movement of the film:

  python brand/film/loop.py destiny docs/pictures/destiny.gif      the banner at the top
  python brand/film/loop.py claude docs/pictures/ghost.gif         the one about AI assistants"""
import os, subprocess, sys, tempfile
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [H, os.path.join(R, "brand"), os.path.join(R, "apps")]
import film, make, shoot, voice
# what the Ghost says and when; the words on screen as (from, to, words, the question above them). The first words come back at the end, so the loop has no seam
SCENES = {
    "claude": dict(total=14.4, says=[(5.6, "Guardian, Claude needs your permission to go on."), (10.4, "Guardian, Claude is done. All tests pass.")], lights=dict(work=1.6, wait=5, allow=9.4, done=10, also=14),
                   words=[(0, 1.5, "A 2017 speaker, back from the dead.", ""), (1.6, 4.9, "Claude is working. Go and have a coffee.", ""), (5.5, 9.3, 0, ""), (10.3, 14.1, 1, "")]),
    "destiny": dict(total=15.6, says=[(4.1, "Xûr is here. He leaves Tuesday at 6 PM."), (10.5, "This week there is a challenge in Vault of Glass.")], lights={},
                    words=[(0, 2.3, "Your Ghost is back, Guardian.", ""), (4, 8.2, 0, "Is Xûr here?"), (10.4, 15.2, 1, "Which raids have a challenge?")])}
S = SCENES[sys.argv[1]]; OUT = sys.argv[2]; T = S["total"]
clips = [voice.speak(s, "ghost", None, "en", "female", "F1") for _, s in S["says"]]; v = [{"at": a, "levels": voice.levels(c), "text": s} for (a, s), c in zip(S["says"], clips)]
for x in v: print("%.1f to %.1f  %s" % (x["at"], x["at"] + len(x["levels"]) / 25, x["text"]))
m = {**dict(dies=-99, open=-90, three=-80, s1=-70, s2=-60, s3=-50, boot=-40, ready=-30, claude=-1, work=1e4, wait=1e4, allow=1e4, done=1e4, also=1e4, destiny=1e4, v4=1e4, story=1e4, end=1e4), **S["lights"]}
m["also"] = m["also"] if S["lights"] else 2e4
words = [[a, b, "“%s”" % S["says"][w][1] if isinstance(w, int) else w, q] for a, b, w, q in S["words"]]
LOOK = """body{width:1280px;height:460px}#bg,#cap,#end,#pcp,#php,#askp,#listp,#swp,#cntp,.name,#air{display:none!important}#bg2{background:#E9EDF2;opacity:1!important}#g{transform-origin:450px 398px}
#words{position:absolute;left:76px;top:0;bottom:0;width:560px;display:grid;align-content:start;padding-top:%dpx;gap:34px}#words svg{width:340px;height:auto}#line{font:600 46px/1.16 var(--head);height:165px;text-wrap:balance}#q{font:600 30px/1.2 var(--head);color:#5C636E;height:36px;margin-bottom:-20px}#q:empty{display:none}""" % (88 if any(w[3] for w in words) else 110)
MOVE = """const old=frame,T=D.total,say=(t,w)=>{const e=$("line");e.textContent=w;e.style.color=w[0]=="“"?"#3A55D8":"#26282C"};frame=t=>{old(Math.max(t,.2));const g=$("gp").style;g.opacity=1;g.visibility="visible";g.transform=`translate(950px,${228+Math.sin(t/T*Math.PI*4)*5}px) rotate(${Math.sin(t/T*Math.PI*2)*1.2}deg) scale(.51)`;
const L=D.words,ask=c=>c[3]?c[0]-1.5:c[0],c=L.find(l=>t>=ask(l)&&t<l[1]),e=$("line"),q=$("q");q.textContent=c?c[3]:"";if(c){say(t,c[2]);e.style.opacity=c[0]?IN(t,c[0],c[1]-.3,.3):1-E(t,c[1]-.3,.3);q.style.opacity=IN(t,ask(c),c[1]-.3,.3)}else e.style.opacity=0;if(t>T-.35){q.textContent="";say(t,L[0][2]);e.style.opacity=E(t,T-.35,.33)}}"""
data = {"m": m, "x": {**film.W["en"]["x"], "q": ["", ""], "pass": ""}, "v": v + [{"at": 1e5, "levels": [0], "text": ""}] * 3, "c": [], "total": T, "words": words}
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    f = film.page(data, d); t = open(f, encoding="utf-8").read(); word, _ = make.page_parts()
    t = t.replace("</style></head>", LOOK + "</style></head>").replace("</script></body>", MOVE + "</script></body>").replace('<div id="cap">', '<div id="words">%s<div id="q"></div><div id="line"></div></div><div id="cap">' % word); open(f, "w", encoding="utf-8").write(t)
    shoot.frames(f, range(int(T * 12)), 1280, 460, 12, d + "/f", 8, "png")
    small = "scale=960:-1:flags=lanczos"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", d + "/f/%05d.png", "-vf", small + ",palettegen=max_colors=216:reserve_transparent=0:stats_mode=full", "-update", "1", d + "/p.png"], check=True)
    p = Image.open(d + "/p.png").convert("RGB"); mix = lambda a, b, q: tuple(int(x + (y - x) * q) for x, y in zip(a, b))       # few dots are red, so keep their colours by hand
    for i in range(40): p.putpixel((i % 16, 13 + i // 16) if i < 32 else (8 + i - 32, 15), mix((240, 51, 47), ((52, 53, 57), (141, 147, 158), (110, 30, 32), (233, 237, 242))[i % 4], i // 4 / 10) if i < 32 else mix((91, 120, 255), (234, 240, 255), (i - 32) / 8))
    bg = (233, 237, 242); near = min(((x, y) for y in range(16) for x in range(16)), key=lambda q: sum((a - b) ** 2 for a, b in zip(p.getpixel(q), bg))); p.putpixel(near, bg)      # the background exactly, or it drifts to grey
    p.save(d + "/p.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "12", "-i", d + "/f/%05d.png", "-i", d + "/p.png", "-lavfi", small + "[a];[a][1:v]paletteuse=dither=none:diff_mode=rectangle", OUT], check=True)
print(os.path.getsize(OUT) // 1024, "KB")
