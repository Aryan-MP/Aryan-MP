"""Makes the moving banners for the project READMEs, and the link previews.

    python motion.py HostGrotesk.ttf <folder with renders> <output folder> <chrome>

Every loop starts and ends on the still picture. Chrome only draws the text.
"""
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

import banners
from build import BANNERS, OUT, RENDERS, WHITE, text, words

CHROME = sys.argv[4]
FPS, SECONDS = 20, 7
FRAMES = FPS * SECONDS


def ease(t, a, b):
    """0 before a, 1 after b, smooth between."""
    v = np.clip((t - a) / (b - a), 0, 1)
    return float(v * v * (3 - 2 * v))


def ninelives(t):
    """Twice a light goes out, and the one beside it takes over the work."""
    p = [0, 0] + [1.0] * 7
    for dead, heir, at in ((4, 5, 0.9), (7, 6, 2.9)):
        out = ease(t, at, at + 0.10) - 0.55 * ease(t, at + 0.14, at + 0.2) + 0.55 * ease(t, at + 0.24, at + 0.38)
        p[dead] = 1 - out + ease(t, 5.3, 6.5)
        p[heir] += 0.55 * (ease(t, at + 0.5, at + 0.95) - ease(t, at + 1.2, at + 2.2))
    return {"power": p}


def toolscore(t):
    """Back to the old descriptions, then the picks that the new ones made clean light up one by one."""
    def one(i):
        if not 18 <= i < 33:
            return 1
        at = 2.2 + (i - 18) * 0.18
        return 1 - ease(t, 0.8, 1.3) + ease(t, at, at + 0.25) + 0.5 * (ease(t, at, at + 0.2) - ease(t, at + 0.2, at + 0.7))
    return {"shown": [one(i) for i in range(42)]}


def relay(t):
    """The light walks around in its box."""
    a = 2 * np.pi * t / SECONDS
    return {"at": (56 * np.sin(a + 0.423), 36 * np.sin(2 * a + 0.430))}


def dot(t):
    """Two tools drift apart and come back to the same plan."""
    return {"gap": 58 + 46 * (ease(t, 1.0, 2.9) - ease(t, 3.5, 5.6))}


MOVES = {f.__name__: f for f in (ninelives, toolscore, relay, dot)}
SHAPES = {"wide": (846, 280, 614, 140, 0.98), "phone": (360, 400, 180, 236, 0.80)}


def draw(job):
    name, shape, i = job
    return getattr(banners, name)(*SHAPES[shape], **MOVES[name](i / FPS))


def overlay(svg, w, h):
    """Text as a transparent picture at two pixels per CSS pixel."""
    with tempfile.TemporaryDirectory() as tmp:
        page, shot = Path(tmp, "t.html"), Path(tmp, "t.png")
        page.write_text(f'<style>*{{margin:0}}svg{{display:block}}</style><svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">{svg}</svg>')
        subprocess.run([CHROME, "--headless", "--hide-scrollbars", "--force-device-scale-factor=2", "--default-background-color=00000000",
                        f"--user-data-dir={tmp}/u", f"--window-size={w},{h}", f"--screenshot={shot}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        return Image.open(shot).convert("RGBA").copy()


def social(name):
    """1280 x 640, for links to the repo."""
    title, lines, fact = BANNERS[name]
    t = (text(40, 98, 42, title, WHITE, 500, -0.028) + text(40, 138, 16.5, lines[0], "#c4c4c9") + text(40, 162, 16.5, lines[1], "#c4c4c9")
         + text(40, 268, 16.5, fact, WHITE, 450))
    im = Image.open(RENDERS / "ban" / f"{name}-social.png").convert("RGB")
    im.paste(top := overlay(t, 640, 320), (0, 0), top)
    im.save(OUT / f"{name}-social.jpg", quality=94, subsampling=0)  # GitHub takes up to 1 MB


def movie(pool, name, shape):
    w, h = SHAPES[shape][:2]
    top = overlay(words(name, shape == "phone", h), w, h)
    corners = Image.new("L", (w * 8, h * 8))
    ImageDraw.Draw(corners).rounded_rectangle((0, 0, w * 8 - 1, h * 8 - 1), 80, fill=255)
    corners = corners.resize((w * 2, h * 2), Image.LANCZOS)
    frames, times = [], []
    for im in pool.imap(draw, [(name, shape, i) for i in range(FRAMES)]):
        im.paste(top, (0, 0), top)
        if frames and ImageChops.difference(im, last).getbbox() is None:
            times[-1] += 1000 // FPS                     # nothing moved: hold the last frame
            continue
        last = im.copy()
        im.putalpha(corners)
        frames.append(im)
        times.append(1000 // FPS)
    p = "-phone" if shape == "phone" else ""
    frames[0].save(OUT / f"{name}{p}-still.webp", quality=90, method=6)
    # every frame stands alone: building on the frame before leaves trails behind slow light
    frames[0].save(OUT / f"{name}{p}.webp", save_all=True, append_images=frames[1:], duration=times, loop=0, quality=62, method=4, kmin=0, kmax=1)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    only = sys.argv[5:] or MOVES
    with Pool(4) as pool:
        for name in only:
            social(name)
            for shape in SHAPES:
                movie(pool, name, shape)
