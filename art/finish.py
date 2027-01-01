"""Grade a render: soft glow around bright parts."""
import sys
import numpy as np
from PIL import Image, ImageFilter
src, out, width, q = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
im = Image.open(src).convert("RGB")
a = np.asarray(im, np.float32) / 255
hot = np.clip(a - 0.52, 0, 1) * 1.5
hi = Image.fromarray((np.clip(hot, 0, 1) * 255).astype(np.uint8))
g = sum(np.asarray(hi.filter(ImageFilter.GaussianBlur(im.width * r)), np.float32) / 255 * k for r, k in ((0.004, 0.35), (0.014, 0.40), (0.045, 0.45)))
a = 1 - (1 - a) * (1 - np.clip(g, 0, 1))
im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((width, round(im.height * width / im.width)), Image.LANCZOS)
b = np.asarray(im, np.float32)
b = np.clip(b - 5, 0, 255) * 255 / 250  # clean black: no noise for the compressor to turn into blocks
Image.fromarray(np.clip(b, 0, 255).astype(np.uint8)).save(out, quality=q, method=6)
