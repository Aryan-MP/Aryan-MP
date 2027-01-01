"""Builds the pictures of the profile from the renders and the texts below.

    python build.py HostGrotesk.ttf <folder with renders> <output folder>

Text becomes outlines, because GitHub shows SVGs without web fonts. Host Grotesk is
under the SIL Open Font License.
"""
import base64
import io
import sys
from pathlib import Path

import uharfbuzz as hb
from PIL import Image

FONT, RENDERS, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
FACE = hb.Face(hb.Blob.from_file_path(FONT))


def shaped(words, size, weight, track):
    font = hb.Font(FACE)
    font.set_variations({"wght": weight})
    buf = hb.Buffer()
    buf.add_str(words)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    k, at, out = size / FACE.upem, 0.0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        out.append((info.codepoint, at + pos.x_offset * k))
        at += pos.x_advance * k + track * size
    return font, k, out, at - track * size


def text(x, y, size, words, fill, weight=400, track=0.0, anchor="start"):
    font, k, glyphs, width = shaped(words, size, weight, track)
    x -= {"start": 0, "end": width}[anchor]
    d = []
    n = lambda v: f"{v:.2f}".rstrip("0").rstrip(".")
    for gid, gx in glyphs:
        px = lambda a, b: f"{n(x + gx + a * k)} {n(y - b * k)}"
        f = hb.DrawFuncs()
        f.set_move_to_func(lambda a, b, _: d.append("M" + px(a, b)))
        f.set_line_to_func(lambda a, b, _: d.append("L" + px(a, b)))
        f.set_quadratic_to_func(lambda a, b, c, e, _: d.append("Q" + px(a, b) + " " + px(c, e)))
        f.set_cubic_to_func(lambda a, b, c, e, g, h, _: d.append("C" + px(a, b) + " " + px(c, e) + " " + px(g, h)))
        f.set_close_path_func(lambda _: d.append("Z"))
        font.draw_glyph(gid, f)
    return f'<path fill="{fill}" d="{"".join(d)}"/>'


def webp(im, q=93):
    b = io.BytesIO()
    im.save(b, "WEBP", quality=q, method=6)
    return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()


# ---------- the cover ----------
WHITE, GREY = "#ffffff", "#9a9a9f"


def cover(state, phone):
    tag = "hero-phone-" if phone else "hero-"
    alive, dead = (Image.open(RENDERS / f"{tag}{s}-f.png").convert("RGB") for s in ("alive", "dead"))
    w, h = alive.width / 2, alive.height / 2
    eyes = (290, 560, 720, 880) if phone else (1040, 190, 1360, 370)   # the glasses, in render pixels
    base, other = (dead, alive) if state == "dead" else (alive, dead)
    ex, ey, ex2, ey2 = eyes
    mid = (ex + ex2) // 2
    patch = other.crop((mid, ey, ex2, ey2))
    flick = (
        f'<image class="e" x="{mid/2}" y="{ey/2}" width="{(ex2-mid)/2}" height="{(ey2-ey)/2}" href="{webp(patch, 92)}"/>'
        if state != "dead" else ""
    )
    # alive: now and then one eye goes dark. unknown: it stays undecided.
    css = {
        "alive": ".e{opacity:0;animation:e 9s linear infinite}@keyframes e{0%,61%,63%,64.5%,74%,100%{opacity:0}62%{opacity:1}65%,73%{opacity:1}}",
        "unknown": "",
        "dead": "",
    }[state] + "@media (prefers-reduced-motion:reduce){.e{animation:none}}"
    if phone:
        t = (text(28, 62, 37, "I think inside the box.", WHITE, 500, -0.028) + text(28, 104, 37, "So did the cat.", WHITE, 500, -0.028)
             + text(28, 142, 18.5, "I build AI agent systems,", GREY, 400, -0.006) + text(28, 167, 18.5, "and test how they fail.", GREY, 400, -0.006))
    else:
        t = (text(44, 82, 36, "I think inside the box.", WHITE, 500, -0.028) + text(44, 123, 36, "So did the cat.", WHITE, 500, -0.028)
             + text(44, 318, 16.5, "I build AI agent systems,", GREY, 400, -0.004) + text(44, 341, 16.5, "and test how they fail.", GREY, 400, -0.004))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}"><style>{css}</style>'
            f'<clipPath id="c"><rect width="{w:g}" height="{h:g}" rx="10"/></clipPath><g clip-path="url(#c)">'
            f'<image width="{w:g}" height="{h:g}" href="{webp(base)}"/>{flick}{t}</g></svg>')


# ---------- the projects ----------
BANNERS = {
    "ninelives": ("Nine Lives", ("Runs AI agent jobs that", "survive the death of their worker."), "195 workers killed, 0 jobs lost"),
    "toolscore": ("toolscore", ("Finds the tools that AI models", "mix up, and what that costs."), "33 clean picks of 42, up from 18"),
    "relay": ("Relay", ("A coding agent from scratch, built", "to survive crashes and bad commands."), "Survives kill -9 in the middle of a command"),
    "dot": ("Dot", ("Plan in one AI coding tool,", "build in another."), "No account, no key, no cloud"),
}


def words(name, phone, h):
    """The text of a banner."""
    title, lines, fact = BANNERS[name]
    x = 28 if phone else 44
    soft = "#b9b9be"
    if phone:
        return (text(x, 56, 33, title, WHITE, 500, -0.028) + text(x, 87, 16.5, lines[0], soft) + text(x, 110, 16.5, lines[1], soft)
                + text(x, h - 26, 14.5, fact, WHITE, 450))
    return (text(x, 78, 36, title, WHITE, 500, -0.028) + text(x, 112, 16.5, lines[0], soft) + text(x, 135, 16.5, lines[1], soft)
            + text(x, h - 40, 15, fact, WHITE, 450))


def banner(name, phone):
    im = Image.open(RENDERS / "ban" / f"{name}-{'phone' if phone else 'wide'}.png")
    w, h = im.width / 2, im.height / 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}"><clipPath id="c"><rect width="{w:g}" height="{h:g}" rx="10"/></clipPath>'
            f'<g clip-path="url(#c)"><image width="{w:g}" height="{h:g}" href="{webp(im, 88)}"/>{words(name, phone, h)}</g></svg>')


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for phone in (False, True):
        p = "-phone" if phone else ""
        for state in ("alive", "unknown", "dead"):
            (OUT / f"cover-{state}{p}.svg").write_text(cover(state, phone))
        for name in BANNERS:
            (OUT / f"{name}{p}.svg").write_text(banner(name, phone))
