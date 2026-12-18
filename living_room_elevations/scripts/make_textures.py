"""Generates the tileable pattern textures used by the 3D build (system Python with PIL and numpy).

    python3 scripts/make_textures.py      -> textures/*.png
"""

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(21)


def save(name, im):
    im.save(os.path.join(OUT, name))
    print("TEX", name, im.size)


def wallpaper(n=1024):
    """Beige damask-like leaf repeat; tiles seamlessly."""
    im = Image.new("RGB", (n, n), (226, 205, 176))
    d = ImageDraw.Draw(im)
    p = n // 8
    for j in range(-1, 9):
        for i in range(-1, 9):
            cx = i * p + (p // 2 if j % 2 else 0)
            cy = j * p
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                ex, ey = cx + math.cos(a) * p * 0.22, cy + math.sin(a) * p * 0.22
                d.ellipse([ex - p * 0.09, ey - p * 0.16, ex + p * 0.09, ey + p * 0.16], fill=(210, 186, 152))
            d.ellipse([cx - p * 0.05, cy - p * 0.05, cx + p * 0.05, cy + p * 0.05], fill=(196, 168, 128))
    save("wallpaper.png", im.filter(ImageFilter.GaussianBlur(1.2)))


def jali(n=512):
    """Lattice mask: white = solid timber lattice, black = open (lit) holes."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    p = n / 8
    a = np.abs(((xx + yy) % p) - p / 2) < p * 0.13
    b = np.abs(((xx - yy) % p) - p / 2) < p * 0.13
    ring = np.abs(np.hypot((xx % p) - p / 2, (yy % p) - p / 2) - p * 0.22) < p * 0.05
    solid = a | b | ring
    save("jali_mask.png", Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)))


def rattan(n=512):
    """Cane weave: honey strands with small octagonal holes; RGB colour plus a separate height map."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    p = n / 16
    h1 = np.abs(np.sin(xx / p * math.pi))
    h2 = np.abs(np.sin(yy / p * math.pi))
    d1 = np.abs(np.sin((xx + yy) / (p * 1.414) * math.pi))
    d2 = np.abs(np.sin((xx - yy) / (p * 1.414) * math.pi))
    height = np.maximum.reduce([h1 * 0.8, h2 * 0.8, d1, d2])
    hole = np.hypot(((xx + p) % (2 * p)) - p, ((yy + p) % (2 * p)) - p) < p * 0.42
    height = np.where(hole, 0.0, height)
    base = np.array([214, 168, 96], np.float32)
    col = base[None, None, :] * (0.72 + 0.32 * height[..., None])
    col = np.where(hole[..., None], np.array([70, 46, 24], np.float32), col)
    col *= 1 + 0.06 * rng.standard_normal((n, n, 1)).astype(np.float32)
    save("rattan.png", Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)))
    save("rattan_height.png", Image.fromarray((height * 255).astype(np.uint8)))


def acrylic(w=600, h=1000):
    """Backlit acrylic face: warm white with a laser-cut mandala (darker lines = cut pattern)."""
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    cx, cy = w / 2, h * 0.62
    for r in (60, 110, 160, 210):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=70, width=7)
    for k in range(24):
        a = k * math.pi / 12
        d.line([cx + 60 * math.cos(a), cy + 60 * math.sin(a), cx + 210 * math.cos(a), cy + 210 * math.sin(a)],
               fill=90, width=5)
    for k in range(12):
        a = k * math.pi / 6 + math.pi / 12
        px, py = cx + 185 * math.cos(a), cy + 185 * math.sin(a)
        d.ellipse([px - 18, py - 18, px + 18, py + 18], outline=70, width=5)
    for k in range(8):
        a = k * math.pi / 4
        px, py = cx + 135 * math.cos(a), cy + 135 * math.sin(a)
        d.polygon([(px + 26 * math.cos(a), py + 26 * math.sin(a)),
                   (px + 12 * math.cos(a + 1.6), py + 12 * math.sin(a + 1.6)),
                   (px - 26 * math.cos(a), py - 26 * math.sin(a)),
                   (px + 12 * math.cos(a - 1.6), py + 12 * math.sin(a - 1.6))], outline=80, width=4)
    d.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=120)
    for y in range(40, int(h * 0.3), 46):
        for x in range(40, w - 20, 46):
            d.ellipse([x - 6, y - 6, x + 6, y + 6], outline=120, width=3)
    save("acrylic_cut.png", im.filter(ImageFilter.GaussianBlur(1.5)))


def painting(name, seed, w=700, h=900, palette=None):
    r = np.random.default_rng(seed)
    palette = palette or [(198, 120, 84), (228, 190, 126), (110, 132, 118), (58, 68, 80), (214, 162, 140),
                          (240, 224, 196), (150, 96, 70)]
    im = Image.new("RGB", (w, h), (238, 230, 214))
    layer = Image.new("RGB", (w, h), (238, 230, 214))
    d = ImageDraw.Draw(layer)
    for _ in range(9):
        cx, cy = r.uniform(0, w), r.uniform(0, h)
        rr = r.uniform(w * 0.08, w * 0.34)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=palette[r.integers(len(palette))])
    for _ in range(3):
        y = r.uniform(0, h)
        d.line([(0, y), (w, y + r.uniform(-120, 120))], fill=palette[r.integers(len(palette))], width=int(r.uniform(6, 18)))
    im = Image.blend(im, layer.filter(ImageFilter.GaussianBlur(2)), 0.95)
    grain = (rng.standard_normal((h, w, 1)) * 5).astype(np.float32)
    arr = np.clip(np.asarray(im, np.float32) + grain, 0, 255).astype(np.uint8)
    save(name, Image.fromarray(arr))


wallpaper()
jali()
rattan()
acrylic()
painting("painting_main.png", 3, 700, 930)
for i in range(3):
    painting("painting_dining_%d.png" % (i + 1), 10 + i, 500, 920)
