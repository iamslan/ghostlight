"""Draws the Ghost speaker, and the Ghostlight logo, as SVG. Our own drawing, made from simple shapes.

ghost() has its lights where the real ones are: four outer lights, the eye, and the small red light above it."""
import os
H = os.path.dirname(os.path.abspath(__file__))
INK, PAPER, BLUE, WHITE, RED = "#26282C", "#F1F3F6", "#5B78FF", "#EAF0FF", "#F0332F"
HALF = """<path fill="url(#g-back)" d="M506 94 L540 68 H596 Q600 68 601 72 L622 160 L560 150Z"/><path d="M536 72 L598 104" class="g-seam"/>
<path fill="url(#g-cone)" d="M612 153 L775 259 Q778 261 778 265 V274 L771 279 V292 H600Z"/><path d="M640 182 L764 268 M770 279 H640" class="g-seam"/>
<path fill="#26272A" d="M396 62 L383 214 L402 226 L412 180Z"/>
<path fill="url(#g-fin)" d="M396 62 Q398 53 407 52 L441 51 Q445 51 449 54 L622 158 L606 184 L494 238 L468 222 L399 186Z"/>
<path d="M409 162 L516 95 M447 187 L562 128 M402 84 L449 57 M412 79 L441 63 M548 196 L596 152" class="g-seam"/>
<path fill="url(#g-mid)" d="M494 238 L606 180 L640 178 L646 296 H508 L503 252Z"/><path d="M520 262 L586 232 M600 262 H646" class="g-seam"/>
<path fill="url(#g-wing)" d="M345 187 L397 215 L392 296 H235 V286 H222 V264 H234 L240 240Z"/><path d="M262 262 L356 214 M372 206 L366 284" class="g-seam"/>
<path fill="#1B1C1F" d="M235 287 H396 V296 H235Z M508 285 H650 V296 H508Z"/><path fill="#55575C" d="M238 292 H396 V296 H238Z M508 291 H640 V296 H508Z"/>
<path fill="url(#g-pod)" d="M232 249 L245 230 L298 199 L336 188 L348 195 L351 212 L313 240 L268 254Z"/>
<path fill="url(#g-pod)" d="M583 208 L594 193 L640 178 L668 188 L678 212 L672 238 L650 250 L600 249 L582 232Z"/><path d="M646 184 L654 248 M664 196 L648 204 M672 222 L652 226" class="g-seam"/>"""
DEFS = """<defs>%s<style>.g-seam{fill:none;stroke:#232427;stroke-width:2}.g-off{fill:#4C5057}</style><filter id="g-glow" x="-150%%" y="-150%%" width="400%%" height="400%%"><feGaussianBlur stdDeviation="13"/></filter></defs>""" % "".join(
    '<linearGradient id="g-%s" x1="%s" y1="%s" x2="%s" y2="%s"><stop stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % x for x in
    (("fin", 0, 0, .5, 1, "#5E6065", "#3E4044"), ("cone", 0, 0, 1, 1, "#55575C", "#37393D"), ("mid", 0, 0, 0, 1, "#4B4D52", "#3A3C40"), ("wing", 0, 0, 0, 1, "#54565B", "#3B3D41"), ("back", 0, 0, 1, 1, "#47494D", "#2C2E31"), ("pod", 0, 0, 1, 1, "#3C3E42", "#26282B")))
CORE = '<path fill="#1A1B1E" d="M384 190 L470 200 L530 236 V356 L470 392 L384 402Z"/><path fill="url(#g-cone)" d="M612 250 H764 V342 H612Z"/>'
PILL = '<rect x="272" y="218" width="52" height="13" rx="6.5" transform="rotate(-27 298 224.5)"/>'; ROUND = '<path d="M594 203 h15 l7 8 v11 l-7 9 h-15 l-6 -9 v-11z"/>'
OUTER = PILL + ROUND + '<g transform="matrix(1 0 0 -1 0 592)">' + PILL + ROUND + "</g>"
EYE = '<path fill-rule="evenodd" d="M443 250 L409 288 Q404 296 409 304 L443 342 V314.5 A19 19 0 0 1 443 277.5Z M451 250 L485 288 Q490 296 485 304 L451 342 V314.5 A19 19 0 0 0 451 277.5Z"/><circle cx="447" cy="296" r="12"/>'
DOT = '<circle cx="442" cy="210" r="6.5"/>'
def lamp(name, label, shape, color, extra=""): return '<g class="lamp" data-n="%s" aria-label="%s" style="--c:%s"%s><g class="halo" filter="url(#g-glow)">%s</g><g class="g-off">%s</g><g class="lit">%s</g></g>' % (name, label, color, extra, shape, shape, shape)
def ghost(on=True, extra=""):
    lights = lamp("Outer lights", "Outer lights", OUTER, BLUE, extra) + lamp("Inner light", "Inner light, the eye", EYE, BLUE, extra) + lamp("Red light", "Red light, above the eye", DOT, RED, extra)
    look = "<style>.lit{fill:%s}.halo{fill:var(--c)}.lamp:last-of-type .lit{fill:%s}</style>" % (WHITE, RED) if on else ""
    return DEFS + look + CORE + HALF + '<g transform="matrix(1 0 0 -1 0 592)">' + HALF + '</g><path fill="#000" opacity=".16" d="M383 378 L399 406 L396 530 Q398 539 407 540 L441 541 L449 538 L622 434 L606 408 L494 354 L468 370Z"/><path fill="#111214" d="M418 219 H478 L502 252 V340 L478 373 H418 L394 340 V252Z"/><path fill="none" stroke="#3B3D42" stroke-width="2.5" d="M418 219 H478 L502 252"/><circle cx="447" cy="296" r="50" fill="#08090A" stroke="#33353A" stroke-width="3"/>' + lights
VIEW = "205 35 590 522"
# the logo: the same outline seen small, only its lights left on
SMALL = "M396 58 L449 53 L540 106 L598 68 L620 158 L778 262 V330 L620 434 L598 524 L540 486 L449 539 L396 534 L372 392 L345 405 L235 345 V247 L345 187 L372 200Z"
def mark(shell, light=WHITE): return '<path d="%s" fill="%s" stroke="%s" stroke-width="14" stroke-linejoin="round"/><g fill="%s"><path d="M447 226 L502 296 L447 366 L392 296Z"/>%s</g><circle cx="447" cy="296" r="17" fill="%s"/>' % (SMALL, shell, shell, light, OUTER, shell)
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
def page_parts(): b, w = word(INK); return '<svg class="word" viewBox="-1 -1 %g 12" role="img" aria-label="Ghostlight">%s</svg>' % (w + 2, b), '<svg viewBox="%s" id="ghost">%s</svg>' % (VIEW, ghost(False, ' role="button" tabindex="0"').replace("\n", ""))
if __name__ == "__main__":
    for n, t in {"ghost": svg(VIEW, ghost(), "The Ghost speaker with its lights on"), "icon": svg("205 20 590 552", mark(INK), "Ghostlight"), "logo-on-light": lockup(INK, INK, WHITE), "logo-on-dark": lockup(PAPER, PAPER, BLUE)}.items():
        open(os.path.join(H, n + ".svg"), "w", newline="\n").write(t)
    p = os.path.join(H, "..", "apps", "page"); w, g = page_parts(); t = open(p + ".src.html", encoding="utf-8").read()
    open(p + ".html", "w", encoding="utf-8", newline="\n").write(t.replace("<!--WORD-->", w).replace("<!--GHOST-->", g))
