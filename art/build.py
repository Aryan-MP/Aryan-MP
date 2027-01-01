"""Draws every picture in the profile. Run: python art/build.py Jost.ttf JetBrainsMono.ttf

Text becomes outlines, because GitHub shows SVGs without web fonts.
Both fonts are under the SIL Open Font License.
"""

import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).parent
INK, FUR, CARD, SHADE, DEEP, BONE, EYE = (
    "#1a1510", "#0c0a07", "#cf9a55", "#a87638", "#6f4a20", "#efe6d2", "#dbe56a",
)


def load(path, weight=None):
    font = TTFont(path)
    if weight:
        font = instantiateVariableFont(font, {"wght": weight})
    return font, font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm


FONTS = {"bold": load(sys.argv[1], 600), "text": load(sys.argv[1], 400), "mono": load(sys.argv[2], 400)}


def text(x, y, size, words, fill=BONE, font="text", anchor="start"):
    """One line of text as a single path, with its baseline at y."""
    _, glyphs, cmap, upm = FONTS[font]
    scale, pen, at = size / upm, SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip(".")), 0
    names = [cmap[ord(c)] for c in words]
    width = sum(glyphs[n].width for n in names) * scale
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    for name in names:
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + at, y)))
        at += glyphs[name].width * scale
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def eye(x, state):
    alive = (
        f'<g class="a"><ellipse cx="{x}" cy="-10" rx="25" ry="22" fill="{EYE}"/>'
        f'<ellipse cx="{x}" cy="-10" rx="6.5" ry="18" fill="{FUR}"/></g>'
    )
    dead = (
        f'<path class="d" d="M{x-15} -25L{x+15} 5M{x+15} -25L{x-15} 5" '
        f'stroke="{BONE}" stroke-width="9" stroke-linecap="round"/>'
    )
    side = "l" if x < 0 else "r"
    return f'<g class="{side}">{ {"alive": alive, "dead": dead, "both": alive + dead}[state] }</g>'


def cat(x, y, scale, left, right, tilt=0):
    """The head, 200 units wide. Its neck hides behind whatever is drawn next."""
    return f"""<g transform="translate({x} {y}) scale({scale}) rotate({tilt})">
<path fill="{FUR}" d="M-98 150C-116 60-118-30-97-128Q-93-140-83-131L-42-88Q0-100 42-88L83-131Q93-140 97-128C118-30 116 60 98 150Z"/>
<path fill="{DEEP}" d="M-88-108L-56-77Q-76-66-85-50ZM88-108L56-77Q76-66 85-50Z"/>
{eye(-44, left)}{eye(44, right)}
<g fill="none" stroke="{BONE}" stroke-linecap="round"><g stroke-width="7"><circle cx="-44" cy="-10" r="37"/><circle cx="44" cy="-10" r="37"/><path d="M-8-16Q0-22 8-16M-81-14L-103-22M81-14L103-22"/></g>
<path stroke-width="3" d="M-52 46L-122 36M-52 56L-118 64M52 46L122 36M52 56L118 64M0 46V56Q-4 66-16 64M0 56Q4 66 16 64"/></g>
<path fill="{CARD}" d="M-9 36H9Q8 46 0 48Q-8 46-9 36Z"/></g>"""


def box(x, y, w, h, inside="", closed=False, label=""):
    """An open carton seen from the front. `inside` is drawn behind the front panel."""
    d, f = w * 0.14, h * 0.42
    if closed:
        top = (
            f'<path fill="{CARD}" d="M{x} {y}L{x+d} {y-d*.8}H{x+w+d}L{x+w} {y}Z"/>'
            f'<path stroke="{DEEP}" stroke-width="3" d="M{x+d/2} {y-d*.4}H{x+w+d/2}"/>'
        )
    else:
        top = (
            f'<path fill="{SHADE}" d="M{x+d} {y-d*.8}L{x+d*.6} {y-d*.8-f}H{x+w+d*1.2}L{x+w+d} {y-d*.8}Z"/>'
            f'<path fill="{DEEP}" d="M{x} {y}L{x+d} {y-d*.8}H{x+w+d}L{x+w} {y}Z"/>{inside}'
            f'<path fill="{SHADE}" d="M{x} {y}L{x+d} {y-d*.8}L{x-w*.17} {y-d*1.5}L{x-w*.27} {y-d*.5}Z"/>'
            f'<path fill="{CARD}" d="M{x+w} {y}L{x+w+d} {y-d*.8}L{x+w*1.37} {y-d*.3}L{x+w*1.26} {y+d*.6}Z"/>'
        )
    side = f'<path fill="{DEEP}" d="M{x+w} {y}L{x+w+d} {y-d*.8}V{y+h-d*.8}L{x+w} {y+h}Z"/>'
    front = f'<path fill="{CARD}" d="M{x} {y}H{x+w}V{y+h}H{x}Z"/><path fill="{SHADE}" d="M{x+w*.43} {y}H{x+w*.57}V{y+h*.3}H{x+w*.43}Z"/>'
    words = text(x + w / 2, y + h * 0.72, w * 0.098, label, DEEP, "bold", "middle") if label else ""
    return side + top + front + words if closed else top.replace(inside, side + inside, 1) + front + words if inside else side + top + front + words


# The one moving thing: each eye leaves the superposition in its own time.
MOTION = """<style>
.a{transform-box:fill-box;transform-origin:center;animation:a 11s infinite}.d{opacity:0;animation:d 11s infinite}
.r .a,.r .d{animation-delay:-2.6s}.t{transform-origin:var(--o);animation:t 5s ease-in-out infinite alternate}
@keyframes a{0%,22%{transform:none}23%{transform:scaleY(.05)}24%,56%{transform:none;opacity:1}58%{transform:scaleY(.05);opacity:1}58.1%,91.9%{transform:scaleY(.05);opacity:0}92%{transform:scaleY(.05);opacity:1}94%,to{transform:none;opacity:1}}
@keyframes d{0%,58%{opacity:0}58.1%,91.9%{opacity:1}92%,to{opacity:0}}
@keyframes t{from{transform:rotate(-5deg)}to{transform:rotate(7deg)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.r .a{opacity:0}.r .d{opacity:1}}
</style>"""


def tail(x, y, s):
    return (
        f'<g class="t" style="--o:{x}px {y}px"><path fill="none" stroke="{FUR}" stroke-width="{22*s}" stroke-linecap="round" '
        f'd="M{x} {y}c{70*s} {10*s} {110*s} {60*s} {92*s} {120*s}s{-58*s} {64*s} {-30*s} {104*s}"/></g>'
    )


def svg(name, w, h, body, title, field=INK, style=""):
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img"><title>{title}</title>{style}'
        f'<path fill="{field}" d="M0 0H{w}V{h}H0Z"/>{body}</svg>\n'
    )


def psi(x, y, size):
    return text(x, y, size, "|ψ⟩ = (|works⟩ + |fails⟩) / √2", CARD, "mono")


def hero():
    title = "I think inside the box. So did the cat. Aryan builds AI agent systems, and tests how they fail."
    hide = lambda x, y, s: cat(x, y, s, "both", "both", -4)
    svg("hero", 1280, 600, (
        text(64, 136, 78, "I think inside the box.", font="bold") + text(64, 228, 78, "So did the cat.", font="bold")
        + psi(66, 322, 28)
        + text(64, 486, 32, "I’m Aryan. I build AI agent systems,") + text(64, 530, 32, "and test how they fail.")
        + box(820, 390, 320, 210, hide(987, 302, 1), label="DO NOT OBSERVE") + tail(1152, 404, 1)
    ), title, style=MOTION)
    svg("hero-phone", 720, 1010, (
        text(44, 120, 64, "I think inside the box.", font="bold") + text(44, 196, 64, "So did the cat.", font="bold")
        + psi(46, 268, 27)
        + text(44, 356, 36, "I’m Aryan. I build AI agent systems,") + text(44, 404, 36, "and test how they fail.")
        + box(170, 740, 360, 270, hide(358, 644, 1.12), label="DO NOT OBSERVE") + tail(548, 760, 1)
    ), title, style=MOTION)


def states():
    said = {
        "alive": ("Alive.", "Every test on Dot, toolscore", "and relay passed at the last look."),
        "dead": ("Well, this is awkward.", "At the last look, a test failed", "on Dot, toolscore or relay."),
        "unknown": ("Still both.", "The last look at the test", "results didn’t work."),
    }
    for state, (head, one, two) in said.items():
        eyes = "dead" if state == "dead" else "alive"
        for suffix, w, h, tx, ty, size, (bx, by, bw, bh) in (
            ("", 1280, 400, 520, 172, 68, (120, 262, 250, 138)), ("-phone", 720, 760, 44, 110, 62, (190, 590, 290, 170)),
        ):
            lift = (80 if suffix == "" else 92) if state == "alive" else 34
            inside = cat(bx + bw / 2 + bw * 0.05, by - lift, bw / 300, eyes, eyes, 14 if eyes == "dead" else 0)
            sub = size * 0.52
            svg(f"cat-{state}{suffix}", w, h, (
                box(bx, by, bw, bh, inside, closed=state == "unknown")
                + text(tx, ty, size, head, INK, "bold") + text(tx, ty + size * 1.05, sub, one, INK)
                + text(tx, ty + size * 1.05 + sub * 1.32, sub, two, INK)
            ), f"{head} {one} {two}", field=BONE)


def dot():
    """One carton, two tools: the same plan goes in on one side and out on the other."""
    def sheet(x, y, s, ink):
        rows = "".join(
            f'<path d="M{x+18*s} {y+(34+i*30)*s}l{7*s} {7*s}l{11*s} {-14*s}M{x+50*s} {y+(34+i*30)*s}H{x+(132-i*16)*s}"/>' for i in range(4)
        )
        return f'<path fill="{BONE}" d="M{x} {y}h{150*s}v{160*s}h{-150*s}Z"/><g fill="none" stroke="{ink}" stroke-width="{5*s}" stroke-linecap="round">{rows}</g>'

    def art(x, y, s, label):
        w = 150 * s
        slot = f'<path fill="{FUR}" d="M{x+178*s} {y-20*s}h{16*s}v{196*s}h{-16*s}ZM{x+430*s} {y-20*s}h{16*s}v{196*s}h{-16*s}Z"/>'
        carton = f'<path fill="{DEEP}" d="M{x+186*s} {y-40*s}h{252*s}v{236*s}h{-252*s}Z"/>'
        names = text(x + 22 * s + w / 2, y + 206 * s, label, "planned here", FUR, "bold", "middle") + text(x + 452 * s + w / 2, y + 206 * s, label, "built there", FUR, "bold", "middle")
        return carton + slot + sheet(x + 22 * s, y, s, INK) + sheet(x + 452 * s, y, s, INK) + text(x + 312 * s, y + 92 * s, label * 1.15, "the plan", BONE, "bold", "middle") + names

    title = "Dot: plan in one AI tool, build in another"
    svg("dot", 1280, 340, text(64, 168, 128, "Dot", INK, "bold") + text(68, 226, 32, "Plan in one AI tool,", INK) + text(68, 268, 32, "build in another.", INK) + art(590, 76, 1, 24), title, CARD)
    svg("dot-phone", 720, 560, text(44, 140, 120, "Dot", INK, "bold") + text(46, 196, 36, "Plan in one AI tool, build in another.", INK) + art(44, 292, 1, 25), title, CARD)


def toolscore():
    """Real runs: results/ in the toolscore repo, 1 January 2027."""
    def run(x, y, step, label, size, right):
        marks = ""
        for i in range(28):
            cx, cy = x + (i % 14) * step, y + (i // 14) * step
            marks += (
                f'<circle cx="{cx}" cy="{cy}" r="{step*.33}" fill="{INK}"/>' if i < right else
                f'<path d="M{cx-step*.25} {cy-step*.25}l{step*.5} {step*.5}m0 {-step*.5}l{-step*.5} {step*.5}" stroke="#b3341f" stroke-width="{step*.16}" stroke-linecap="round"/>'
            )
        return text(x - step * 0.33, y - step * 0.95, size, label, INK) + marks

    title = "toolscore: does the model pick the right tool? Opus 5.6 got 28 of 28, Haiku 5.5 got 24 of 28"
    svg("toolscore", 1280, 340, text(64, 150, 104, "toolscore", INK, "bold") + text(68, 212, 32, "Does the model pick", INK) + text(68, 254, 32, "the right tool?", INK)
        + run(690, 92, 38, "Opus 5.6 picked 28 of 28", 28, 28) + run(690, 236, 38, "Haiku 5.5 picked 24 of 28", 28, 24), title, BONE)
    svg("toolscore-phone", 720, 620, text(44, 124, 100, "toolscore", INK, "bold") + text(46, 180, 36, "Does the model pick the right tool?", INK)
        + run(62, 312, 46, "Opus 5.6 picked 28 of 28", 34, 28) + run(62, 500, 46, "Haiku 5.5 picked 24 of 28", 34, 24), title, BONE)


def relay():
    """The refusal is what relay's path jail answers."""
    title = "relay: a coding agent that stays in its box. Reading link/hosts answers: path escapes project root"
    def art(x, y, w, h, size):
        wall = f'<path fill="none" stroke="{CARD}" stroke-width="14" d="M{x} {y}H{x+w}V{y+h}H{x}Z"/>'
        return wall + text(x + 36, y + h * 0.3, size, 'read_file("link/hosts")', BONE, "mono") + text(x + 36, y + h * 0.56, size, "error: path escapes", EYE, "mono") + text(x + 36, y + h * 0.56 + size * 1.45, size, "project root", EYE, "mono")
    svg("relay", 1280, 340, text(64, 158, 116, "relay", font="bold") + text(68, 218, 32, "A coding agent, from scratch,") + text(68, 260, 32, "that stays in its box.") + art(660, 62, 556, 216, 31), title)
    svg("relay-phone", 720, 560, text(44, 130, 112, "relay", font="bold") + text(46, 188, 36, "A coding agent, from scratch,") + text(46, 234, 36, "that stays in its box.") + art(51, 290, 618, 220, 35), title)


def avatar():
    """Alive and dead at once, which is the whole joke."""
    svg("avatar", 1000, 1000, (
        cat(500, 545, 2.7, "alive", "dead")
        + f'<path fill="{SHADE}" d="M0 770H1000V1000H0Z"/><path fill="{DEEP}" d="M0 770H1000V792H0Z"/>'
    ), "A black cat in round glasses, one eye open and one crossed out, looking out of a cardboard box", field=CARD)


for draw in (hero, states, dot, toolscore, relay, avatar):
    draw()
