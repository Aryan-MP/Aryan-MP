"""Paints the project banners: light, glass and grain, computed per pixel.

    python banners.py <output folder>

Each banner function also takes the state of its lights, which motion.py changes over time.

Everything behind the glass is a sum of soft lights with a formula, so the glass can
bend it exactly instead of smearing a picture.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

S = 2  # pixels per CSS pixel


def light(x, y, blobs, soft=0.0):
    """blobs: (x, y, radius x, radius y, rgb, strength). soft widens them, like frosted glass."""
    out = np.zeros((*x.shape, 3), np.float32)
    for bx, by, rx, ry, rgb, k in blobs:
        ax, ay = np.hypot(rx, soft), np.hypot(ry, soft)
        fade = (rx * ry) / (ax * ay)
        g = np.exp(-(((x - bx) / ax) ** 2 + ((y - by) / ay) ** 2)) * k * fade ** 0.5
        out += g[..., None] * np.array(rgb, np.float32)
    return out


def rounded(x, y, cx, cy, hw, hh, r):
    """Signed distance to a rounded rectangle and its outward direction."""
    px, py = x - cx, y - cy
    qx, qy = np.abs(px) - hw + r, np.abs(py) - hh + r
    ox, oy = np.maximum(qx, 0), np.maximum(qy, 0)
    l = np.hypot(ox, oy)
    d = l + np.minimum(np.maximum(qx, qy), 0) - r
    corner = l > 1e-6
    nx = np.where(corner, ox / np.maximum(l, 1e-6), (qx > qy).astype(np.float32)) * np.sign(px)
    ny = np.where(corner, oy / np.maximum(l, 1e-6), (qx <= qy).astype(np.float32)) * np.sign(py)
    return d, nx, ny


def glass(img, x, y, blobs, shape, **look):
    """Lays one piece of glass on the picture; only the part around it is computed."""
    cx, cy, hw, hh, _ = shape
    x0, x1 = (int(np.clip((cx + s * (hw + 90)) * S, 0, x.shape[1])) for s in (-1, 1))
    y0, y1 = (int(np.clip((cy + s * (hh + 90)) * S, 0, x.shape[0])) for s in (-1, 1))
    part = np.s_[y0:y1, x0:x1]
    img = img.copy()
    img[part] = pane(img[part], x[part], y[part], blobs, shape, **look)
    return img


def pane(img, x, y, blobs, shape, edge=16, bend=26, frost=14, tint=(1, 1, 1), gain=1.0, body=0.012, rim=0.9, shadow=0.35):
    d, nx, ny = rounded(x, y, *shape)
    # a soft shadow under the glass
    ds, _, _ = rounded(x, y - 10, *shape)
    img = img * (1 - shadow * np.exp(-np.maximum(ds, 0) / 16) * (d > -1))[..., None]
    t = np.clip(1 + d / edge, 0, 1)                       # 0 in the middle, 1 at the edge
    curve = t ** 2.2
    inside = light(x - nx * curve * bend * 1.9, y - ny * curve * bend * 1.9, blobs, frost) * gain * np.array(tint, np.float32)
    inside += body * (1.0 + 1.2 * (shape[1] - y)[..., None] / max(shape[3], 1)) * np.array((1, 1, 1.05), np.float32)
    # the edge catches light from the upper left, and a little from the lower right
    facing = -(nx * 0.55 + ny * 0.83)
    line = np.exp(-((d + 0.9) / 0.75) ** 2)
    wide = np.exp(-((d + 3.5) / 4.5) ** 2)
    glow = light(x, y, blobs, 60).mean(-1)
    hi = line * (0.10 + 0.85 * np.clip(facing, 0, 1) ** 2 + 0.40 * np.clip(-facing, 0, 1) ** 2) + wide * 0.10 * np.clip(facing, 0, 1) ** 2
    inside += (hi * rim * (0.35 + 1.6 * np.minimum(glow, 1)))[..., None]
    a = np.clip(0.5 - d * S, 0, 1)[..., None]
    return img * (1 - a) + inside * a


def finish(img, seed, grain=0.021):
    img = np.maximum(img, 0)
    img = 1 - np.exp(-img * 1.25)                          # like film: bright parts roll off
    img = np.where(img <= 0.0031308, img * 12.92, 1.055 * np.maximum(img, 1e-9) ** (1 / 2.4) - 0.055)
    lum = img.mean(-1, keepdims=True)
    n = np.random.default_rng(seed).normal(0, 1, img.shape[:2])[..., None]
    img = img + n * grain * (0.10 + 1.2 * np.sqrt(np.clip(lum, 0, 1)) * (1 - 0.55 * lum))
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))


def grid(w, h):
    y, x = np.mgrid[0:h * S, 0:w * S].astype(np.float32)
    return (x + 0.5) / S, (y + 0.5) / S


BASE = np.array((0.0008, 0.0008, 0.0010), np.float32)


def place(blobs, cx, cy, k):
    return [(cx + a * k, cy + b * k, c * k, d * k, rgb, s) for a, b, c, d, rgb, s in blobs]


def ninelives(w, h, cx, cy, k, power=(0, 0, 1, 1, 1, 1, 1, 1, 1)):
    """Nine lights behind nine glass tubes. Two are out, the rest carry on."""
    x, y = grid(w, h)
    gold, orange, ember = (1.0, 0.66, 0.22), (1.0, 0.27, 0.045), (0.42, 0.030, 0.012)
    back = place([(40, 60, 250, 120, ember, 0.34), (60, 150, 250, 62, orange, 0.34), (190, -90, 150, 90, ember, 0.14)], cx, cy, k)
    img = BASE + light(x, y, back)
    for i in range(9):
        p = power[i]
        on = min(p, 1)
        tx = (i - 4) * 43
        rise = 46 - 9 * abs(i - 5)
        own = place([(tx, 62 - rise, 17, 66, orange, 2.1 * p), (tx, 84 - rise * 0.6, 11, 34, gold, 2.5 * p)] if p > 0 else [], cx, cy, k)
        img = glass(img, x, y, back + own, (cx + tx * k, cy, 17.5 * k, 92 * k, 17.5 * k), edge=15 * k, bend=9 * k, frost=7 * k,
                    gain=0.55 + 0.45 * on, body=0.006 + 0.004 * on, rim=1.3 - 0.3 * on)
        if p > 0:
            img += light(x, y, place([(tx, 96, 24, 14, orange, 0.30 * p)], cx, cy, k))
    return finish(img, 1)


def toolscore(w, h, cx, cy, k, shown=(1,) * 42):
    """Forty-two tasks: 18 clean picks before the fix, 33 after it, 9 still not clean."""
    x, y = grid(w, h)
    lime, green, deep = (0.74, 1.0, 0.16), (0.20, 0.62, 0.06), (0.010, 0.15, 0.065)
    back = place([(10, 50, 250, 130, deep, 0.42), (-60, 150, 230, 60, green, 0.22), (190, -80, 150, 90, (0.01, 0.20, 0.14), 0.22)], cx, cy, k)
    img = BASE + light(x, y, back)
    for i in range(42):
        bx, by = (i % 7 - 3) * 41, (i // 7 - 2.5) * 41
        p = shown[i]
        on = min(p, 1) if i < 33 else 0
        red = (0.60, 0.03, 0.015)
        own = place([(bx, by + 7, 12, 9.5, green, 1.5 * p), (bx, by + 10, 8, 5.2, lime, 1.9 * p), (bx, by + 8, 10, 6.5, red, 0.30 * (1 - on))]
                    if i < 33 else [(bx, by + 8, 10, 6.5, red, 0.30)], cx, cy, k)
        if on:
            img += light(x, y, place([(bx, by + 8, 20, 16, green, 0.055 * p)], cx, cy, k))
        r = 15 * k
        img = glass(img, x, y, back + own, (cx + bx * k, cy + by * k, r, r, r), edge=13.5 * k, bend=4 * k, frost=2.4 * k,
                    gain=0.6 + 0.4 * on, rim=1.5 - 0.5 * on, body=0.006 + 0.006 * on, shadow=0.3)
    return finish(img, 2)


def relay(w, h, cx, cy, k, at=(23, 15)):
    """A bright thing in a glass box. It lights the walls and doesn't get out."""
    x, y = grid(w, h)
    ice, blue, navy = (0.66, 0.90, 1.0), (0.06, 0.30, 1.0), (0.008, 0.045, 0.24)
    back = place([(20, 40, 260, 130, navy, 0.50), (-20, 150, 250, 60, (0.01, 0.13, 0.46), 0.42), (200, -90, 150, 90, (0.02, 0.06, 0.30), 0.25)], cx, cy, k)
    img = BASE + light(x, y, back)
    lx, ly = at
    own = place([(lx * 0.8, ly * 0.8, 88, 74, blue, 0.50), (lx * 0.96, ly * 0.94, 40, 40, (0.16, 0.50, 1.0), 1.0), (lx, ly, 19, 19, ice, 4.2)], cx, cy, k)
    img = glass(img, x, y, back, (cx, cy, 128 * k, 104 * k, 34 * k), edge=30 * k, bend=18 * k, frost=26 * k, body=0.010, rim=0.8)
    img = glass(img, x, y, back + own, (cx, cy, 104 * k, 82 * k, 24 * k), edge=26 * k, bend=20 * k, frost=3 * k, body=0.006, rim=1.1, shadow=0.15)
    return finish(img, 3)


def dot(w, h, cx, cy, k, gap=58):
    """Two tools, and the one plan they share where they overlap."""
    x, y = grid(w, h)
    rose, coral, wine = (1.0, 0.72, 0.56), (1.0, 0.16, 0.075), (0.24, 0.012, 0.030)
    back = place([(0, 40, 250, 130, wine, 0.42), (30, 150, 250, 60, (0.62, 0.060, 0.035), 0.40), (190, -90, 150, 90, (0.22, 0.02, 0.06), 0.22)], cx, cy, k)
    img = BASE + light(x, y, back)
    share = np.clip((92 - gap) / (92 - 58), 0, 1)          # how much of the plan they share
    core = place([(0, 22, 34, 62, coral, 1.7 * share), (0, 36, 20, 34, rose, 2.3 * share)], cx, cy, k)
    spill = place([(0, 24, 92, 74, coral, 0.20 * share)], cx, cy, k)
    r = 92 * k
    for side in (-1, 1):
        img = glass(img, x, y, back + spill, (cx + side * gap * k, cy, r, r, r), edge=40 * k, bend=26 * k, frost=18 * k, body=0.012, rim=1.0, shadow=0.25)
    # the lens where both discs overlap
    d = np.maximum(*(np.hypot(x - cx - s * gap * k, y - cy) - r for s in (-1, 1)))
    a = np.clip(0.5 - d * S, 0, 1)[..., None]
    t = np.clip(1 + d / (26 * k), 0, 1) ** 2.2
    px = x - np.sign(x - cx) * t * 22 * k
    lens = light(px, y, back + core, 2) + 0.01
    lens += (np.exp(-((d + 0.9) / 0.8) ** 2) * 0.55 * np.clip(1.1 - (y - cy + r) / (2 * r), 0.15, 1))[..., None]
    img = img * (1 - a) + lens * a + light(x, y, place([(0, 6, 70, 90, coral, 0.10 * share)], cx, cy, k)) * (1 - a)
    return finish(img, 4)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    for f in (ninelives, toolscore, relay, dot):
        f(846, 280, 614, 140, 0.98).save(out / f"{f.__name__}-wide.png")
        f(360, 400, 180, 236, 0.80).save(out / f"{f.__name__}-phone.png")
        f(640, 320, 472, 160, 0.74).save(out / f"{f.__name__}-social.png")
