"""Draws the Ghost speaker, and the Ghostlight logo, as SVG. Our own drawing, made from simple shapes.

ghost() has its lights where the real ones are: four outer lights, the eye, and the small red light above it."""
import hashlib, os, re
H = os.path.dirname(os.path.abspath(__file__))
INK, PAPER, BLUE, WHITE, RED = "#26282C", "#F1F3F6", "#5B78FF", "#EAF0FF", "#F0332F"
# name: direction of the light on that face, from, to
SHADES = {"wing": (0, 0, .6, 1, "#66676C", "#4C4D51"), "wing2": (.3, 0, .5, 1, "#46474B", "#5E5F64"), "cone": (0, 0, 1, .7, "#4A4B4F", "#606166"), "cone2": (0, 1, 1, 0, "#46474B", "#5E5F64"),
          "side": (0, 1, .5, 0, "#4C4D51", "#5F6065"), "side2": (0, 0, .6, 1, "#57585D", "#48494D"), "mid": (0, 1, .8, 0, "#343539", "#424347"), "mid2": (0, 0, .8, 1, "#414246", "#303135"),
          "back": (0, 0, .6, 1, "#55565A", "#3D3E42"), "back2": (0, 0, .3, 1, "#3C3D41", "#28292C"), "edge": (0, 0, 0, 1, "#8A8B90", "#5C5D62"), "pod": (0, 0, .4, 1, "#66676D", "#48494E"), "pod2": (0, 0, .3, 1, "#4B4C51", "#64656B"), "under": (0, 0, 0, 1, "#2B2C2F", "#232427"),
          "inner": (0, 0, 1, 0, "#3A3B3F", "#121315"), "hole": (0, 0, 0, 1, "#2A2B2F", "#0E0F11"), "rod": (0, 0, 0, 1, "#707177", "#2E2F33"), "ring": (0, 0, .9, 1, "#A6A8AE", "#2A2B2F"), "block": (0, 0, 1, 1, "#0B0C0D", "#3B3C40")}
# every face of the speaker: shade, outline. Back to front.
FACES = (
    ("edge", "582,66 590,69 594,76 622,162 608,158 578,70"), ("back", "508,90 541,70 545,69 581,67 609,158 560,130"),                       # upper back fin
    ("back2", "610,434 591,511 554,512 520,493 560,450"), ("back", "622,424 599,505 596,510 590,512 611,432"),                               # lower back fin
    ("edge", "612,152 774,255 778,260 778,277 768,277 768,264 616,168"), ("cone", "606,155 768,263 768,277 640,280 600,240"),               # rear point, upper
    ("cone2", "640,301 768,299 768,315 622,413 600,340"), ("back", "768,299 778,299 778,315 775,320 622,424 616,414 768,314"),              # rear point, lower
    ("mid", "636,277 766,277 766,300 636,301"),                                                                                               # the groove at the end
    ("inner", "312,284 396,230 396,362 312,312"), ("mid2", "234,287 313,287 313,311 234,311"),                                              # left groove
    ("side", "222,272 238,262 345,196 383,168 390,190 395,233 313,286 222,288"), ("side2", "223,311 313,311 397,359 394,396 389,421 340,398 238,338 223,329"),
    ("edge", "395,60 398,55 404,80 404,174 398,178 394,214 384,168 390,120"), ("back", "397,360 404,421 408,536 403,522 393,446 389,421 394,396"),
    ("hole", "398,176 412,178 500,228 509,284 509,310 502,361 415,421 404,421 396,358 394,232"),                                              # the socket around the eye
    ("wing", "396,62 399,55 405,53 440,51 446,52 608,155 500,228 411,178 401,174 400,90"),                                                  # upper front fin
    ("wing2", "502,360 624,424 522,494 459,540 453,541 416,540 408,535 404,422 415,420"),                                                    # lower front fin
    ("mid", "500,228 608,155 646,200 646,281 509,284 503,242"), ("mid2", "509,310 646,307 646,350 622,424 502,360 507,330"),                # beside the eye
    ("hole", "509,283 646,281 646,307 509,310"), ("rod", "518,287 607,286 607,295 518,295"), ("rod", "518,296 607,295 607,304 518,305"), ("mid", "607,283 646,282 646,306 607,305"),
    ("cone", "614,280 643,261 648,268 648,280"), ("mid2", "614,308 648,306 648,320 643,325"),
    ("rod", "234,289 312,289 312,297 234,297"), ("rod", "234,299 312,299 312,308 234,308"),
    ("under", "235,252 239,258 288,258 341,223 341,212 286,250"), ("under", "236,342 240,338 283,338 296,342 344,370 343,378 292,348"),               # shadows of the lamp housings
    ("pod", "231,246 251,232 270,227 291,215 295,205 314,193 331,189 338,193 341,208 339,218 286,254 239,255 234,252"),
    ("pod2", "232,350 237,341 281,341 293,345 338,369 343,378 344,394 333,403 319,400 297,388 271,369 242,361 233,355"),
    ("under", "581,212 599,188 620,178 600,247 581,247"), ("under", "581,342 585,335 645,335 678,342 677,350 600,396 582,375"), ("under", "581,238 587,248 646,249 678,238 672,232"),
    ("pod", "583,212 600,190 620,179 655,178 664,195 660,201 663,214 671,221 677,236 648,247 640,245 588,245 582,238"),
    ("pod2", "583,342 588,338 640,338 677,344 673,365 665,386 660,404 645,405 624,404 600,394 584,374"))
LINES = {"dark": "M405 152 L422 162 L518 101 M421 90 L446 75 M530 208 L570 182 M384 192 L388 214 M390 378 L389 400 M662 194.500 L768 263 M663 385.500 L768 315 M580 72 L607 154 M432 504 L457 517 M530 378 L577 403 M646 183 L650 190 M661 219 L667 226 M664 362 L672 360 M651 399 L656 395 M766 278 V299 M404 443 L417 441 L430 431 L458 446",
         "light": "M406 78 L443 53 M400 96 L457 60 M460 204 L568 133 M448 53 L606 154 M500 228 L606 156 M314 285 L394 233 M314 311 L396 358 M416 420 L501 361 L612 420 M462 387 L575 452 M407 497 L425 503 L470 526 M407 513 L458 539 M524 492 L622 425 M614 280 L643 261 M510 283 H640 M510 310 L640 307 M650 279 H764 M640 244 L676 235 M632 199 L660 199 M594 196 L620 180 H654 M590 339 H640 L676 345 M646 383 L664 386"}
# which plates move together when the page brings the Ghost to life: up, down, rear (right), left; the rest is the core
MOVES = {"up": "582,66 508,90 395,60 396,62", "down": "610,434 622,424 397,360 502,360", "rear": "612,152 606,155 640,301 768,299 636,277 581,212 581,342 581,238 583,212 583,342", "left": "312,284 234,287 222,272 223,311 234,289 234,299 235,252 236,342 231,246 232,350"}
MOVES = {p: n for n, l in MOVES.items() for p in l.split()}
LINE_MOVES = {"dark": "u u . l l r r u d d r r r r r d", "light": "u u u u u l l d d d d d . . . r r r r r r"}
def moving(name): return ' class="m-%s"' % name if name else ""
def poly(f, pts): return '<path%s fill="url(#g-%s)" d="M%sZ"/>' % (moving(MOVES.get(pts.split()[0])), f, pts.replace(" ", "L"))
def lines(kind):
    to = {"u": "up", "d": "down", "r": "rear", "l": "left", ".": "core"}; got = {}
    for m, l in zip(LINE_MOVES[kind].split(), LINES[kind].split(" M")): got.setdefault(m, []).append(l if l[0] == "M" else "M" + l)
    assert len(LINE_MOVES[kind].split()) == len(LINES[kind].split(" M"))
    return "".join('<path class="g-%s m-%s" d="%s"/>' % (kind, to[m], " ".join(l)) for m, l in got.items())
BASE = "M399 58 L442 54 L506 93 L543 72 L585 70 L616 156 L774 260 V276 H766 V300 H774 V314 L622 421 L596 508 L554 509 L522 491 L457 537 L410 535 L391 419 L340 396 L240 338 L225 328 V312 H236 V287 H224 V273 L340 200 L384 170Z"
BODY = '<path fill="#35363A" d="%s"/>' % BASE + "".join(poly(*f) for f in FACES) + lines("dark") + lines("light")
SOCKET = """<path fill="url(#g-block)" d="M400 250 Q420 230 446 230 Q480 230 498 246 L507 292 L503 350 Q502 358 494 358 H404 Q397 358 396 350 L394 268Z"/><ellipse cx="447" cy="380" rx="25" ry="8" fill="#0A0B0C"/><path class="g-light" d="M430 375 Q447 370 464 375"/>
<circle cx="445" cy="295" r="60" fill="#0C0D0E"/><circle cx="445" cy="295" r="58" fill="none" stroke="url(#g-ring)" stroke-width="3.5"/><circle cx="445" cy="295" r="53" fill="none" stroke="#3E4045" stroke-width="2"/><circle cx="445" cy="295" r="49" fill="#1B1C20"/>"""
DEFS = """<defs>%s<style>.g-dark,.g-light{fill:none;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}.g-dark{stroke:#1E1F22;opacity:.8}.g-light{stroke:#A9ABB1;opacity:.42}.g-off{fill:#8D939E}</style><filter id="g-glow" x="-150%%" y="-150%%" width="400%%" height="400%%"><feGaussianBlur stdDeviation="11"/></filter></defs>""" % "".join(
    '<linearGradient id="g-%s" x1="%s" y1="%s" x2="%s" y2="%s"><stop stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % ((n,) + v) for n, v in SHADES.items())
OUTER = '<path class="m-left" d="M276 230.500 L314 211.500 Q321 211 319 218 L281 239 Q272 241 276 230.500Z"/><path class="m-left" d="M280 356 L321 374 Q326 379 319 381 L277 363 Q273 356 280 356Z"/><path class="m-rear" d="M598 202 H608 L613 208 V221 L607 227 H598 L593 221 V208Z"/><path class="m-rear" d="M600 351 H614 L619 357 L615 378 L609 382 L598 377 L596 357Z"/>'
EYE = '<path fill-rule="evenodd" d="M439 249 H452 L486 281 V301 L452 341 H441 L410 303 V283Z M444 249 V272 H448 V249Z M444 316 V341 H448 V316Z M446 272 L466 294 L446 316 L426 294Z"/><circle cx="446" cy="294" r="11.5"/>'
DOT = '<circle cx="442" cy="212" r="5.5"/>'
def lamp(name, label, shape, color, extra=""): return '<g class="lamp" data-n="%s" aria-label="%s" style="--c:%s"%s><g class="halo" filter="url(#g-glow)">%s</g><g class="g-off">%s</g><g class="lit">%s</g></g>' % (name, label, color, extra, shape, shape, shape)
def ghost(on=True, extra=""):
    lights = lamp("Outer lights", "Outer lights", OUTER, BLUE, extra) + lamp("Inner light", "Inner light, the eye", EYE, BLUE, extra) + lamp("Red light", "Red light, above the eye", DOT, RED, extra)
    look = "<style>.lit{fill:%s}.halo{fill:var(--c)}.lamp:last-of-type .lit{fill:%s}</style>" % (WHITE, RED) if on else ""
    return DEFS + look + BODY + SOCKET + lights
VIEW = "205 35 590 522"
# the logo: the same outline seen small, only its lights left on
SMALL = "M399 57 L442 53 L506 92 L543 71 L585 69 L616 154 L776 258 V318 L622 422 L596 510 L554 510 L522 493 L457 539 L410 537 L391 421 L340 398 L224 329 V272 L340 193 L384 168Z"
def mark(shell, light=WHITE): return '<path d="%s" fill="%s" stroke="%s" stroke-width="14" stroke-linejoin="round"/><g fill="%s"><path d="M447 226 L502 296 L447 366 L392 296Z"/>%s</g><circle cx="447" cy="296" r="17" fill="%s"/>' % (SMALL, shell, shell, light, OUTER, shell)
# next to the clock, at 16 to 32 dots: the fins sharper, and a hole for the eye, which the program draws in its colour of the moment
def tray(shell): return '<mask id="m"><rect width="999" height="999" fill="#fff"/><circle cx="462" cy="296" r="136"/></mask><path mask="url(#m)" fill="%s" d="M392 24 L446 24 L560 118 L600 40 L640 156 L800 262 V330 L640 436 L600 552 L560 474 L446 568 L392 568 L372 410 L206 328 V264 L372 182Z"/>' % shell
LETTERS = {"G": (7.4, ["7.2,1.6 5.6,0 2,0 0,2.2 0,7.8 2,10 7.4,10 7.4,5.4 4.6,5.4"]), "H": (6.8, ["0,0 0,10", "6.8,0 6.8,10", "0,5 6.8,5"]), "O": (7.6, ["2,0 5.6,0 7.6,2.2 7.6,7.8 5.6,10 2,10 0,7.8 0,2.2 2,0 3,0"]),
           "S": (6.6, ["6.4,1.4 5,0 1.7,0 0,1.6 0,3.4 1.6,5 5,5 6.6,6.6 6.6,8.4 5,10 1.5,10 0,8.6"]), "T": (7, ["0,0 7,0", "3.5,0 3.5,10"]), "L": (5.2, ["0,0 0,10 5.2,10"]), "I": (0, ["0,0 0,10"])}
def word(color, gap=4):
    x, out = 0, []
    for i, c in enumerate("GHOSTLIGHT"):
        w, lines = LETTERS[c]; weight = 1.75 if i < 5 else 0.95                      # GHOST solid, LIGHT light
        out += ['<polyline stroke-width="%s" points="%s"/>' % (weight, " ".join("%.2f,%s" % (float(p.split(",")[0]) + x, p.split(",")[1]) for p in l.split())) for l in lines]; x += w + gap
    return '<g fill="none" stroke="%s" stroke-linejoin="miter" stroke-miterlimit="8">%s</g>' % (color, "".join(out)), x - gap
def svg(view, body, label): return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" role="img" aria-label="%s">%s</svg>\n' % (view, label, body)
def lockup(ink, shell, light): b, w = word(ink); return svg("0 0 %g 96" % (124 + w * 4.4), '<g transform="translate(0 2) scale(.178) translate(-222 -38)">%s</g><g transform="translate(118 26) scale(4.4)">%s</g>' % (mark(shell, light), b), "Ghostlight")
def banner():
    b, w = word(INK); return svg("0 0 1280 480", '<defs><linearGradient id="shell" x2="0" y2="1"><stop stop-color="#F7F8FA"/><stop offset="1" stop-color="#D3D8E0"/></linearGradient></defs><rect width="1280" height="480" rx="14" fill="url(#shell)"/><g transform="translate(72 210) scale(5.7)">%s</g><svg x="672" y="6" width="560" height="468" viewBox="%s">%s</svg>' % (b, VIEW, ghost()), "Ghostlight, and the Ghost speaker with its lights on")
def texts():
    """lang/texts.txt as {English: {language: text}}"""
    out, t = {}, None
    for l in open(os.path.join(H, "..", "lang", "texts.txt"), encoding="utf-8").read().splitlines():
        if l.startswith("= "): t = out[l[2:]] = {}
        elif l and l[0] != "#": t[l[:2]] = l[3:]
    return out
def web_i18n():
    """The shared and web-page texts from lang/texts.txt, as JS: const I18N and const LANGS."""
    import json
    section, cur, keep = None, None, {}
    for l in open(os.path.join(H, "..", "lang", "texts.txt"), encoding="utf-8").read().splitlines():
        if l.startswith("# --- the Windows app"): section = "app"
        elif l.startswith("# --- the web page"): section = "web"
        elif l.startswith("= "): cur = l[2:]; keep[cur] = {} if section in (None, "web") else None
        elif l and l[0] != "#" and len(l) > 3 and cur and keep.get(cur) is not None: keep[cur][l[:2]] = l[3:]
    names = keep.pop("English"); langs = [["en", "English"]] + [[c, n] for c, n in names.items()]
    return "const I18N=%s,LANGS=%s;" % (json.dumps(keep, ensure_ascii=False), json.dumps(langs, ensure_ascii=False))
def page_parts(): b, w = word(INK); return '<svg class="word" viewBox="-1 -1 %g 12" role="img" aria-label="Ghostlight">%s</svg>' % (w + 2, b), '<svg viewBox="%s" id="ghost">%s</svg>' % (VIEW, ghost(False).replace("\n", ""))
if __name__ == "__main__":
    for n, t in {"ghost": svg(VIEW, ghost(), "The Ghost speaker with its lights on"), "banner": banner(), "icon": svg("205 20 590 552", mark(INK), "Ghostlight"), "logo-on-light": lockup(INK, INK, WHITE), "logo-on-dark": lockup(PAPER, PAPER, BLUE)}.items():
        open(os.path.join(H, n + ".svg"), "w", newline="\n").write(t)
    w, g = page_parts()
    # an address that changes with the file, so that a browser never shows an old film
    def fresh(m): return m[0] + "?" + hashlib.sha256(open(os.path.join(H, "..", "docs", m[0]), "rb").read()).hexdigest()[:8]
    for src, to in (("../apps/page.src.html", "../apps/page.html"), ("site.src.html", "../docs/index.html")):
        t = open(os.path.join(H, src), encoding="utf-8").read()
        if src == "site.src.html": t = re.sub(r"\b(?:film|pictures)/[a-z-]+\.(?:mp4|jpg|png|gif)", fresh, t)
        open(os.path.join(H, to), "w", encoding="utf-8", newline="\n").write(t.replace("<!--WORD-->", w).replace("<!--GHOST-->", g).replace("/*I18N*/", web_i18n()))
