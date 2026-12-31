"""The moving picture at the top of the read me: python brand/film/loop.py OUT.gif      (the same drawing and movement as the film)"""
import os, subprocess, sys, tempfile
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [H, os.path.join(R, "brand"), os.path.join(R, "apps")]
import film, make, shoot, voice
SAYS = ["Guardian, Claude needs your permission to go on.", "Guardian, Claude is done. All tests pass."]
clips = [voice.speak(s, "ghost", None, "en", "male", "M1") for s in SAYS]; v = [{"at": a, "levels": voice.levels(c), "text": s} for a, c, s in zip((5.6, 10.4), clips, SAYS)]
m = dict(dies=-99, open=-90, three=-80, s1=-70, s2=-60, s3=-50, boot=-40, ready=-30, claude=-1, work=1.6, wait=5, allow=9.4, done=10, also=14, destiny=1e4, v4=1e4, story=1e4, end=1e4)
LOOK = """body{width:1280px;height:460px}#bg,#cap,#end,#pcp,#php,#askp,#listp,#swp,#cntp,.name,#air{display:none!important}#bg2{background:#E9EDF2;opacity:1!important}#g{transform-origin:450px 398px}
#words{position:absolute;left:76px;top:0;bottom:0;width:560px;display:grid;align-content:center;gap:34px}#words svg{width:340px;height:auto}#line{font:600 46px/1.16 var(--head);height:165px;text-wrap:balance}"""
MOVE = """const old=frame,T=14.4;frame=t=>{old(t);$("gp").style.opacity=1;$("gp").style.transform=`translate(950px,${228+Math.sin(t/T*Math.PI*4)*5}px) rotate(${Math.sin(t/T*Math.PI*2)*1.2}deg) scale(.51)`;
const L=[[0,1.5,"A 2017 speaker, back from the dead."],[1.6,4.9,"Claude is working. Go and have a coffee."],[5.5,9.3,"“"+D.v[0].text+"”"],[10.3,14.1,"“"+D.v[1].text+"”"]],c=L.find(l=>t>=l[0]&&t<l[1]),e=$("line");if(c){e.textContent=c[2];e.style.color=c[2][0]=="“"?"#3A55D8":"#26282C";e.style.opacity=c[0]?IN(t,c[0],c[1]-.3,.3):1-E(t,c[1]-.3,.3)}else e.style.opacity=t>14.1?0:0;if(t>14.05){e.textContent=L[0][2];e.style.color="#26282C";e.style.opacity=E(t,14.05,.33)}}"""
data = {"m": m, "x": {**film.W["en"]["x"], "q": ["", ""], "pass": ""}, "v": v + [{"at": 1e5, "levels": [0], "text": ""}] * 3, "c": [], "total": 14.4}
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    f = film.page(data, d); t = open(f, encoding="utf-8").read(); word, _ = make.page_parts()
    t = t.replace("</style></head>", LOOK + "</style></head>").replace("</script></body>", MOVE + "</script></body>").replace('<div id="cap">', '<div id="words">%s<div id="line"></div></div><div id="cap">' % word); open(f, "w", encoding="utf-8").write(t)
    shoot.frames(f, range(int(14.4 * 12)), 1280, 460, 12, d + "/f", 8, "png")
    small = "scale=960:-1:flags=lanczos"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", d + "/f/%05d.png", "-vf", small + ",palettegen=max_colors=216:reserve_transparent=0:stats_mode=full", "-update", "1", d + "/p.png"], check=True)
    p = Image.open(d + "/p.png").convert("RGB"); mix = lambda a, b, q: tuple(int(x + (y - x) * q) for x, y in zip(a, b))       # few dots are red, so keep their colours by hand
    for i in range(40): p.putpixel((i % 16, 13 + i // 16) if i < 32 else (8 + i - 32, 15), mix((240, 51, 47), ((52, 53, 57), (141, 147, 158), (110, 30, 32), (233, 237, 242))[i % 4], i // 4 / 10) if i < 32 else mix((91, 120, 255), (234, 240, 255), (i - 32) / 8))
    p.save(d + "/p.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "12", "-i", d + "/f/%05d.png", "-i", d + "/p.png", "-lavfi", small + "[a];[a][1:v]paletteuse=dither=none:diff_mode=rectangle", sys.argv[1]], check=True)
print(os.path.getsize(sys.argv[1]) // 1024, "KB")
