"""Redraws drawing 04C "Living Room Elevations, Option 2C" as a coloured presentation sheet.

    python3 scripts/draw_elevations.py [out.png]

Every coordinate is in the source sheet's own units: the A3 PDF rasterised at 150 dpi (2482 x 1755 px), so the
layout, proportions and annotation positions match the drawing. The sheet is drawn at 4x and downsampled to 2x
(4964 x 3510 px, A3 at 300 dpi) for clean edges. Materials are procedural (no image assets).
"""

import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

K = 4                       # draw scale (source px -> canvas px)
OUT_SCALE = 2               # final scale
W, H = 2482, 1755
FONT_DIR = "/usr/share/fonts/opentype/inter/"
rng = np.random.default_rng(4)

INK = (38, 38, 40)
LINE = (70, 70, 74)
DIM = (176, 38, 110)
WALL = (244, 239, 230)
WALL_SHADE = (222, 214, 201)
FC = (250, 249, 246)
WALNUT = (112, 72, 50)
CURTAIN = (214, 200, 178)
SOFA = (214, 186, 178)
GOLD = (236, 176, 40)

img = Image.new("RGB", (W * K, H * K), (255, 255, 255))
d = ImageDraw.Draw(img)
glow = Image.new("RGB", img.size, (0, 0, 0))
gd = ImageDraw.Draw(glow)


def s(v):
    return int(round(v * K))


def box(b):
    return [s(b[0]), s(b[1]), s(b[2]), s(b[3])]


def font(size, weight="Regular"):
    return ImageFont.truetype(FONT_DIR + "Inter-%s.otf" % weight, s(size))


def rect(b, fill=None, outline=LINE, w=0.8, dr=d):
    dr.rectangle(box(b), fill=fill, outline=outline, width=max(1, s(w)) if outline else 0)


def line(pts, fill=LINE, w=0.8, dr=d):
    dr.line([(s(x), s(y)) for x, y in pts], fill=fill, width=max(1, s(w)))


def dashed(p0, p1, fill=INK, w=0.7, dash=9, gap=6):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    t = 0.0
    while t < L:
        t1 = min(t + dash, L)
        line([(x0 + (x1 - x0) * t / L, y0 + (y1 - y0) * t / L), (x0 + (x1 - x0) * t1 / L, y0 + (y1 - y0) * t1 / L)],
             fill, w)
        t += dash + gap


TEXTS = []


def text(*args, **kw):
    """Queued so labels are drawn after the light glow is composited and stay crisp."""
    TEXTS.append((args, kw))


def draw_text(x, y, msg, size=15, color=INK, weight="Regular", anchor="mm", rot=0, plate=None):
    f = font(size, weight)
    if rot == 0:
        if plate:
            bb = d.textbbox((s(x), s(y)), msg, font=f, anchor=anchor)
            pad = s(3)
            d.rounded_rectangle([bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad], radius=s(3), fill=plate)
        d.text((s(x), s(y)), msg, font=f, fill=color, anchor=anchor)
        return
    bb = d.textbbox((0, 0), msg, font=f, anchor="lt")
    tw, th = bb[2] - bb[0] + s(6), bb[3] - bb[1] + s(6)
    t = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    td = ImageDraw.Draw(t)
    if plate:
        td.rounded_rectangle([0, 0, tw - 1, th - 1], radius=s(3), fill=plate)
    td.text((s(3) - bb[0], s(3) - bb[1]), msg, font=f, fill=color)
    t = t.rotate(rot, expand=True)
    img.paste(t, (s(x) - t.width // 2, s(y) - t.height // 2), t)


def texture(b, kind, base):
    """Procedural fill for a box: 'walnut' (vertical grain), 'walnut_h', 'jali', 'rattan', 'wallpaper', 'curtain'."""
    x0, y0, x1, y1 = box(b)
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.array(base, np.float32)
    if kind in ("walnut", "walnut_h"):
        u, v = (xx, yy) if kind == "walnut" else (yy, xx)
        warp = np.sin(v / s(40) + np.sin(u / s(23)) * 1.3) * s(3)
        grain = np.sin((u + warp) / s(1.9)) * 0.5 + np.sin((u + warp * 1.7) / s(5.3)) * 0.5
        streak = np.interp(u, np.linspace(0, max(w, h), 64), rng.uniform(-1, 1, 64))
        f = 1 + 0.07 * grain + 0.06 * streak
        arr = base[None, None, :] * f[..., None]
    elif kind == "jali":
        p = s(9)
        a = np.abs(((xx + yy) % p) - p / 2) < s(1.1)
        c = np.abs(((xx - yy) % p) - p / 2) < s(1.1)
        dots = (((xx % p) - p / 2) ** 2 + ((yy % p) - p / 2) ** 2) < s(1.6) ** 2
        arr = np.where((a | c | dots)[..., None], np.array([150, 92, 52], np.float32),
                       np.array([250, 222, 170], np.float32)[None, None, :] * 1.0)
    elif kind == "rattan":
        p = s(5)
        r = (np.sin(xx / p * math.pi) * np.sin(yy / p * math.pi))
        hole = (((xx % (2 * p)) - p) ** 2 + ((yy % (2 * p)) - p) ** 2) < s(1.7) ** 2
        arr = base[None, None, :] * (0.9 + 0.12 * r[..., None])
        arr = np.where(hole[..., None], np.array([120, 80, 40], np.float32), arr)
    elif kind == "wallpaper":
        p = s(14)
        cx, cy = (xx % p) - p / 2, ((yy + (xx // p % 2) * p / 2) % p) - p / 2
        leaf = (np.abs(cx) / s(3.2)) ** 2 + (np.abs(cy) / s(5.5)) ** 2 < 1
        arr = np.where(leaf[..., None], base * 0.9, base)[..., :] * np.ones((h, w, 1), np.float32)
    elif kind == "curtain":
        folds = np.sin(xx / s(6.5) * math.pi) * 0.5 + np.sin(xx / s(2.7) + 1) * 0.15
        arr = base[None, None, :] * (0.93 + 0.08 * folds[..., None]) * (1 - 0.06 * (yy / h))[..., None]
    else:
        raise ValueError(kind)
    img.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), (x0, y0))


def moulding(b, inset=7, w=0.8):
    """Raised panel moulding: an outer and inner line with a soft shadow below-right."""
    x0, y0, x1, y1 = b
    rect((x0 + 1.2, y0 + 1.2, x1 + 1.2, y1 + 1.2), outline=WALL_SHADE, w=1.6)
    rect(b, outline=LINE, w=w)
    rect((x0 + inset, y0 + inset, x1 - inset, y1 - inset), outline=LINE, w=w)


def double(b, gap=4, w=0.8):
    rect(b, outline=LINE, w=w)
    rect((b[0] + gap, b[1] + gap, b[2] - gap, b[3] - gap), outline=LINE, w=w)


def vdim(x, y0, y1, label, tx=None):
    line([(x, y0), (x, y1)], DIM, 0.7)
    for y in (y0, y1):
        line([(x - 4, y + 4), (x + 4, y - 4)], DIM, 1.0)
        line([(x - 9, y), (x + 3, y)], DIM, 0.6)
    text(tx if tx is not None else x - 10, (y0 + y1) / 2, label, 15, DIM, rot=90)


def hdim(y, x0, x1, label, ty=None):
    line([(x0, y), (x1, y)], DIM, 0.7)
    for x in (x0, x1):
        line([(x - 4, y + 4), (x + 4, y - 4)], DIM, 1.0)
        line([(x, y - 3), (x, y + 9)], DIM, 0.6)
    text((x0 + x1) / 2, ty if ty is not None else y - 12, label, 15, DIM)


def glow_rect(b, color, blur, dr=gd):
    dr.rectangle(box(b), fill=color)


def wall_light(b):
    rect(b, fill=GOLD, outline=(150, 105, 20), w=0.6)
    x0, y0, x1, y1 = b
    glow_rect((x0 - 6, y0 - 14, x1 + 6, y1 + 14), (120, 84, 30), 0)
    glow_rect((x0 - 2, y0 - 4, x1 + 2, y1 + 4), (200, 150, 70), 0)


def cone(apex, left, right, strength=70):
    gd.polygon([(s(apex[0]), s(apex[1])), (s(left[0]), s(left[1])), (s(right[0]), s(right[1]))],
               fill=(strength, int(strength * 0.78), int(strength * 0.45)))
    line([apex, left], (232, 170, 30), 0.6)
    line([apex, right], (232, 170, 30), 0.6)


def floor_shadow(x0, x1, y):
    for i in range(8):
        a = 1 - i / 8
        c = tuple(int(255 - (255 - v) * a * 0.35) for v in (200, 194, 186))
        line([(x0, y + 0.5 + i * 0.6), (x1, y + 0.5 + i * 0.6)], c, 0.7)


def door(frame, leaf, up_panel, up_slot, lo_panel, lo_slot, handle):
    rect(frame, fill=(250, 248, 244), outline=LINE)
    rect(leaf, fill=(252, 251, 248), outline=LINE)
    moulding(up_panel)
    moulding(lo_panel)
    rect(up_slot, fill=(236, 230, 220), outline=LINE)
    rect(lo_slot, fill=(236, 230, 220), outline=LINE)
    rect(handle, fill=(160, 120, 70), outline=(110, 80, 40), w=0.6)


def painting(b, seed):
    r = np.random.default_rng(seed)
    x0, y0, x1, y1 = b
    rect(b, fill=(238, 232, 220), outline=(60, 50, 40), w=1.4)
    palette = [(196, 120, 82), (226, 186, 120), (112, 132, 120), (60, 70, 82), (214, 160, 140), (240, 220, 190)]
    for _ in range(6):
        cx, cy = r.uniform(x0 + 8, x1 - 8), r.uniform(y0 + 8, y1 - 8)
        rr = r.uniform(6, (x1 - x0) * 0.3)
        c = palette[r.integers(len(palette))]
        d.ellipse(box((max(x0 + 4, cx - rr), max(y0 + 4, cy - rr), min(x1 - 4, cx + rr), min(y1 - 4, cy + rr))),
                  fill=c)
    rect((x0 + 3, y0 + 3, x1 - 3, y1 - 3), outline=(90, 80, 70), w=0.6)


# ---------------------------------------------------------------- sheet frame and band lines
def sheet():
    rect((102, 90, 2380, 1723), outline=INK, w=1.6)
    line([(102, 721), (2380, 721)], INK, 1.0)
    line([(102, 828), (2380, 828)], INK, 1.0)
    line([(102, 1443), (2380, 1443)], INK, 1.0)
    line([(102, 1568), (2380, 1568)], INK, 2.2)


# ---------------------------------------------------------------- elevation 1: crockery console
def crockery():
    rect((248, 124, 443, 721), fill=WALL, outline=LINE)
    rect((248, 124, 443, 167), fill=FC, outline=LINE)
    text(345, 145, "FALSE CEILING", 15)
    moulding((278, 195, 414, 538), 4)
    rect((310, 230, 380, 510), outline=LINE)
    rect((314, 234, 376, 506), outline=LINE)
    rect((367, 510, 403, 528), fill=(250, 250, 250), outline=LINE)
    text(385, 519, "SB", 10.5)
    texture((248, 548, 443, 721), "walnut", WALNUT)
    rect((248, 548, 443, 721), outline=(60, 36, 22), w=1.0)
    for x in (252, 256, 260, 264, 427, 431, 435, 439):
        line([(x, 552), (x, 704)], (70, 44, 28), 0.6)
    line([(345.5, 550), (345.5, 704)], (60, 36, 22), 1.0)
    for p0, p1 in (((345, 550), (267, 630)), ((267, 630), (345, 710)), ((345, 550), (425, 630)),
                   ((425, 630), (345, 710))):
        dashed(p0, p1, (235, 220, 200), 0.6)
    rect((248, 705, 443, 721), fill=(70, 44, 28), outline=(50, 30, 18))
    text(333, 591, "GROOVE 1\"", 14, (250, 240, 225), rot=90)
    text(305, 713, "SKIRTING", 12, (250, 240, 225))
    hdim(483, 248, 443, "3'-5\"")
    vdim(500, 124, 167, "9\"", 488)
    vdim(500, 167, 721, "9'-8\"", 488)
    vdim(482, 548, 721, "3'", 470)
    vdim(232, 705, 721, "3\"", 220)
    floor_shadow(248, 443, 721)
    for i, t in enumerate(("CROCKERY", "CONSOLE", "VENEER FINISH")):
        text(350, 735 + i * 24, t, 15)


# ---------------------------------------------------------------- elevation 2: sofa and mandir wall
def sofa_mandir():
    rect((543, 124, 1931, 721), fill=WALL, outline=LINE)
    rect((543, 124, 1931, 167), fill=FC, outline=LINE)
    text(1237, 140, "FALSE CEILING", 15)
    line([(543, 707), (1893, 707)], LINE, 0.7)
    rect((543, 707, 795, 721), fill=(236, 230, 220), outline=LINE, w=0.6)
    rect((1081, 707, 1893, 721), fill=(236, 230, 220), outline=LINE, w=0.6)
    # left panels
    moulding((572, 195, 686, 538), 4)
    double((606, 230, 652, 510))
    moulding((572, 567, 686, 692), 4)
    double((607, 602, 652, 658))
    # fire pipe note
    for p0, p1 in (((543, 160), (732, 160)), ((732, 160), (732, 198))):
        dashed(p0, p1, (210, 30, 30), 1.4, 16, 8)
    for i, t in enumerate(("HANGING", "DOWN FIRE", "PIPE TO", "BE CUT", "TO INCREASE", "FC HT")):
        text(745, 211 + i * 24.4, t, 14.5, plate=(244, 239, 230, 230))
    wall_light((739, 365, 756, 488))
    text(725, 427, "WALL LIGHT", 14.5, rot=90)
    # mandir unit
    texture((795, 167, 1081, 721), "walnut", WALNUT)
    rect((795, 167, 1081, 721), outline=(60, 36, 22), w=1.0)
    texture((845, 175, 1031, 577), "wallpaper", (236, 214, 186))
    rect((845, 175, 1031, 577), outline=(60, 36, 22), w=0.8)
    for b in ((809, 175, 837, 577), (1039, 177, 1068, 577)):
        texture(b, "jali", (0, 0, 0))
        rect(b, outline=(60, 36, 22), w=0.8)
        glow_rect((b[0] - 2, b[1], b[2] + 2, b[3]), (120, 90, 45), 0)
    cx, r, spring = 937.5, 84.5, 324
    arch = [(853, 577), (853, spring)]
    arch += [(cx - r * math.cos(t), spring - r * math.sin(t)) for t in np.linspace(0, math.pi, 60)]
    arch += [(1022, spring), (1022, 577)]
    poly = [(s(x), s(y)) for x, y in arch]
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    lit = Image.new("RGB", img.size, (252, 236, 200))
    yy = np.linspace(0, 1, 64)
    img.paste(lit, (0, 0), mask)
    gd.polygon(poly, fill=(150, 112, 60))
    # laser-cut motif inside the arch: concentric rings and petals around a centre
    ox, oy = cx, 430
    for rr in (22, 34, 46):
        d.ellipse(box((ox - rr, oy - rr, ox + rr, oy + rr)), outline=(214, 160, 80), width=s(0.8))
    for k in range(16):
        a = k * math.pi / 8
        line([(ox + 22 * math.cos(a), oy + 22 * math.sin(a)), (ox + 46 * math.cos(a), oy + 46 * math.sin(a))],
             (214, 160, 80), 0.6)
    d.line(poly, fill=(60, 36, 22), width=s(1.0))
    dashed((860, 577), (860, 335), GOLD, 1.6, 12, 7)
    pts = [(cx - 77.5 * math.cos(t), spring + 11 - 77.5 * math.sin(t)) for t in np.linspace(0, math.pi, 40)]
    for i in range(0, len(pts) - 1, 2):
        line([pts[i], pts[i + 1]], GOLD, 1.6)
    dashed((1015, 335), (1015, 577), GOLD, 1.6, 12, 7)
    for x in (823, 1053):
        line([(x, 380), (x, 180)], GOLD, 1.4)
        for y in (300, 390):
            d.polygon([(s(x), s(y - 16)), (s(x - 6), s(y)), (s(x + 6), s(y))], fill=GOLD)
    for x0 in (884, 980):
        cone((x0, 182), (x0 - 18, 232), (x0 + 18, 228), 45)
        d.polygon([(s(x0), s(178)), (s(x0 - 4), s(186)), (s(x0 + 4), s(186))], fill=(190, 160, 130))
    text(940, 190, "SPOTLIGHT", 14.5, plate=(250, 240, 222, 220))
    text(938, 235, "WALLPAPER", 14.5, plate=(250, 240, 222, 220))
    for i, t in enumerate(("BACKLIT", "ACRYLIC", "WITH", "OM", "LASER CUT", "AS PER", "REFERENCE")):
        text(937, 390 + i * 24.2, t, 14.5, (90, 60, 30))
    # mandir drawers
    texture((795, 577, 1081, 721), "walnut_h", (104, 66, 46))
    for y in (577, 595, 633, 670, 707):
        line([(795, y), (1081, y)], (60, 36, 22), 0.9)
    line([(938, 595), (938, 707)], (60, 36, 22), 0.9)
    for x in (870, 1005):
        for y in (608, 646, 685):
            rect((x - 4, y - 4, x + 4, y + 4), fill=GOLD, outline=(140, 100, 20), w=0.5)
    vdim(773, 577, 721, "2'-6\"", 761)
    wall_light((1124, 365, 1140, 488))
    text(1112, 427, "WALL LIGHT", 14.5, rot=90)
    # upper panel over the door, guest bedroom door
    moulding((1190, 195, 1361, 263), 8)
    rect((1225, 227, 1325, 232), outline=LINE)
    door((1190, 291, 1361, 721), (1198, 299, 1353, 721), (1227, 329, 1323, 539), (1262, 364, 1290, 504),
         (1227, 567, 1323, 689), (1262, 601, 1290, 659), (1316, 546, 1342, 554))
    for i, t in enumerate(("GUEST", "BEDROOM", "DOOR")):
        text(1268, 440 + i * 24, t, 14.5, plate=(252, 251, 248, 220))
    # painting panel
    moulding((1391, 195, 1720, 539), 7)
    moulding((1424, 230, 1687, 505), 6)
    rect((1500, 255, 1609, 266), fill=(60, 60, 62), outline=INK, w=0.6)
    glow_rect((1505, 266, 1604, 270), (170, 130, 70), 0)
    text(1554, 245, "LIGHT", 14.5)
    cone((1554, 266), (1505, 380), (1603, 380), 55)
    painting((1495, 295, 1616, 456), 3)
    text(1555, 413, "PAINTING", 14.5, plate=(250, 248, 242, 225))
    # sofa
    sx0, sy0, sx1, sy1 = 1380, 575, 1736, 721
    sh = Image.new("L", img.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle(box((sx0 + 6, sy1 - 6, sx1 - 6, sy1 + 4)), radius=s(10), fill=120)
    sh = sh.filter(ImageFilter.GaussianBlur(s(4)))
    img.paste((150, 140, 130), (0, 0), sh)
    d.rounded_rectangle(box((sx0, sy0, sx1, sy1 - 4)), radius=s(28), fill=SOFA, outline=(120, 96, 90), width=s(1))
    d.rounded_rectangle(box((sx0 + 12, sy0 + 14, sx1 - 12, sy1 - 26)), radius=s(18), fill=(222, 196, 188))
    for y in (645, 673):
        line([(sx0 + 12, y), (sx1 - 12, y)], (150, 120, 112), 0.9)
    line([(1558, 676), (1558, 714)], (170, 140, 132), 0.6)
    rect((1400, 714, 1408, 721), fill=(70, 50, 40), outline=None)
    rect((1708, 714, 1716, 721), fill=(70, 50, 40), outline=None)
    # right panels and curtain
    moulding((1749, 195, 1865, 539), 4)
    double((1781, 230, 1831, 505))
    moulding((1749, 567, 1865, 692), 4)
    double((1783, 601, 1831, 659))
    texture((1893, 167, 1931, 721), "curtain", CURTAIN)
    rect((1893, 167, 1931, 721), outline=LINE)
    rect((1893, 167, 1898, 253), fill=(200, 186, 165), outline=LINE, w=0.5)
    text(1914, 440, "CURTAINS", 15, rot=90)
    floor_shadow(543, 1931, 721)
    hdim(124, 1935, 2017, "", 0)
    vdim(2017, 124, 167, "9\"", 2005)
    vdim(2017, 167, 721, "9'-8\"", 2005)
    text(1200, 772, "SOFA AND MANDIR WALL ELEVATION", 21)
    text(1371, 803, "OPTION 2C", 21)


# ---------------------------------------------------------------- elevation 3: TV unit
def tv_unit():
    rect((319, 861, 836, 1443), fill=WALL, outline=LINE)
    rect((319, 861, 836, 902), fill=FC, outline=LINE)
    text(671, 881, "FALSE CEILING", 15)
    texture((319, 902, 356, 1443), "curtain", CURTAIN)
    rect((319, 902, 356, 1443), outline=LINE)
    text(338, 1130, "CURTAINS", 15, rot=90)
    rect((352, 905, 357, 985), fill=(200, 186, 165), outline=LINE, w=0.5)
    rect((356, 905, 822, 938), fill=(235, 235, 235), outline=LINE)
    for i in range(1, 8):
        line([(358, 905 + i * 4.1), (820, 905 + i * 4.1)], (120, 120, 124), 0.7)
    text(625, 921, "AC GRILL", 13.5, plate=(235, 235, 235, 230))
    line([(426, 958), (836, 958)], LINE, 0.8)
    # glass-shutter shelves
    texture((356, 958, 426, 1360), "walnut", WALNUT)
    rect((356, 958, 426, 1360), outline=(60, 36, 22), w=1.0)
    rect((361, 963, 421, 1355), fill=None, outline=(60, 36, 22), w=0.6)
    glass = Image.new("RGBA", (s(60), s(392)), (205, 226, 232, 90))
    img.paste(glass, (s(361), s(963)), glass)
    for y in (1066, 1138, 1210, 1283):
        rect((361, y - 2, 421, y + 2), fill=(80, 50, 32), outline=None)
    for yy in range(975, 1350, 24):
        for xx in (368, 396):
            line([(xx, yy + 8), (xx + 7, yy)], (240, 245, 248), 0.6)
            line([(xx + 4, yy + 8), (xx + 11, yy)], (240, 245, 248), 0.6)
    dashed((421, 963), (390, 1160), (235, 220, 200), 0.6)
    dashed((390, 1160), (421, 1355), (235, 220, 200), 0.6)
    text(386, 1130, "SHELVES WITH", 13.5, (255, 248, 235), rot=90)
    text(405, 1130, "GLASS SHUTTER", 13.5, (255, 248, 235), rot=90)
    # TV wall panelling and TV
    moulding((455, 987, 807, 1331), 7)
    moulding((486, 1019, 776, 1301), 6)
    sh = Image.new("L", img.size, 0)
    ImageDraw.Draw(sh).rectangle(box((499, 1114, 772, 1274)), fill=140)
    img.paste((150, 140, 130), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(3))))
    tv = np.zeros((s(159), s(272), 3), np.float32)
    gy, gx = np.mgrid[0:tv.shape[0], 0:tv.shape[1]]
    tv[:] = 30
    tv += (18 * (1 - gy / tv.shape[0]))[..., None] + (10 * (gx / tv.shape[1]))[..., None]
    sheen = (gx / tv.shape[1] + gy / tv.shape[0] * 0.6) % 1.0
    tv += (np.exp(-((sheen - 0.35) / 0.08) ** 2) * 18)[..., None]
    img.paste(Image.fromarray(np.clip(tv, 0, 255).astype(np.uint8)), (s(496), s(1110)))
    rect((496, 1110, 768, 1269), outline=(20, 20, 20), w=1.2)
    text(629, 1095, "65\" TV", 15)
    # drawers
    texture((356, 1362, 836, 1416), "walnut_h", (104, 66, 46))
    rect((356, 1362, 836, 1416), outline=(60, 36, 22), w=1.0)
    for x in (516, 677):
        line([(x, 1362), (x, 1416)], (60, 36, 22), 0.9)
    text(596, 1376, "DRAWERS", 14.5, (255, 248, 235))
    text(596, 1399, "IN VENEER 15\" D", 14.5, (255, 248, 235))
    rect((356, 1416, 836, 1429), fill=(236, 230, 220), outline=LINE, w=0.6)
    vdim(284, 861, 902, "9\"", 272)
    vdim(284, 902, 1443, "9'-8\"", 272)
    vdim(885, 1360, 1416, "1'", 873)
    vdim(885, 1416, 1443, "6\"", 873)
    floor_shadow(319, 836, 1443)
    text(591, 1488, "TV UNIT ELEVATION", 21)


# ---------------------------------------------------------------- elevation 4: dining wall
def dining():
    rect((923, 870, 1817, 1443), fill=WALL, outline=LINE)
    rect((923, 870, 1817, 968), fill=FC, outline=LINE)
    text(1435, 934, "FALSE CEILING", 15)
    door((950, 1025, 1118, 1443), (958, 1033, 1110, 1443), (987, 1061, 1080, 1265), (1020, 1094, 1048, 1232),
         (987, 1293, 1080, 1417), (1020, 1326, 1048, 1383), (1073, 1272, 1101, 1280))
    for i, t in enumerate(("KIDS'", "BEDROOM", "DOOR")):
        text(1037, 1185 + i * 24, t, 14.5, plate=(252, 251, 248, 220))
    line([(1118, 1429), (1788, 1429)], LINE, 0.7)
    rect((1118, 1429, 1788, 1443), fill=(236, 230, 220), outline=LINE, w=0.6)
    for x0, x1 in ((1159, 1271), (1636, 1748)):
        moulding((x0, 1025, x1, 1265), 4)
        double((x0 + 32, 1057, x1 - 32, 1233))
        moulding((x0, 1293, x1, 1417), 4)
        double((x0 + 32, 1326, x1 - 32, 1383))
    moulding((1312, 1025, 1607, 1265), 4)
    moulding((1345, 1057, 1575, 1233), 4)
    moulding((1312, 1293, 1607, 1417), 4)
    moulding((1345, 1326, 1575, 1383), 4)
    for i, (lx, px) in enumerate(((1391, 1362), (1463, 1434), (1534, 1504))):
        rect((lx - 8, 1081, lx + 9, 1092), fill=(60, 60, 62), outline=INK, w=0.5)
        cone((lx, 1092), (px, 1196), (px + 59, 1196), 50)
        painting((px, 1108, px + 59, 1217), 10 + i)
    text(1460, 1070, "LIGHTS", 14.5)
    text(1460, 1164, "PAINTINGS", 14.5, plate=(250, 248, 242, 225))
    rect((1788, 968, 1817, 1443), fill=(246, 242, 236), outline=LINE)
    line([(1788, 968), (1817, 1443)], LINE, 0.6)
    line([(1817, 968), (1788, 1443)], LINE, 0.6)
    text(1805, 1215, "BOX FOR DB BOARD", 14, rot=90, plate=(246, 242, 236, 235))
    hdim(935, 1788, 1817, "6\"", 921)
    vdim(1847, 968, 1443, "8'-6\"", 1835)
    floor_shadow(923, 1817, 1443)
    text(1472, 1483, "DINING WALL ELEVATION", 21)


# ---------------------------------------------------------------- elevation 5: DB board wall
def db_wall():
    rect((1931, 870, 2285, 968), fill=FC, outline=LINE)
    text(2108, 934, "FALSE CEILING", 15)
    texture((1931, 968, 2285, 1443), "walnut", WALNUT)
    rect((1931, 968, 2285, 1443), outline=(60, 36, 22), w=1.0)
    rect((2105, 968, 2110, 1443), fill=(58, 34, 20), outline=None)
    for xo in (0, 187):
        for b in ((1959 + xo, 1023, 2071 + xo, 1265), (1959 + xo, 1293, 2071 + xo, 1415)):
            rect(b, outline=(62, 38, 24), w=1.2)
            rect((b[0] + 5, b[1] + 5, b[2] - 5, b[3] - 5), outline=(150, 104, 74), w=0.8)
        for b in ((1993 + xo, 1058, 2039 + xo, 1233), (1993 + xo, 1326, 2039 + xo, 1383)):
            texture(b, "rattan", (226, 186, 112))
            rect(b, outline=(62, 38, 24), w=1.4)
    for p0, p1 in (((2107, 968), (1931, 1205)), ((1931, 1205), (2107, 1443)),
                   ((2107, 968), (2285, 1205)), ((2285, 1205), (2107, 1443))):
        dashed(p0, p1, (235, 220, 200), 0.6)
    text(2207, 1140, "RATTAN MAT", 14, (60, 36, 22), rot=90, plate=(236, 200, 130, 230))
    for i, t in enumerate(("VENEER FINISH", "SHUTTERS WITH", "1\" THK MOULDING")):
        text(2197, 1260 + i * 24, t, 14, (255, 248, 235))
    text(2097, 1300, "GROOVE 1\" TO OPEN", 14, (255, 248, 235), rot=90)
    floor_shadow(1931, 2285, 1443)
    text(2130, 1482, "DB BOARD WALL", 21)


# ---------------------------------------------------------------- title block
def title_block():
    y0, y1 = 1568, 1723
    for x in (419, 625, 673, 836, 1610, 1798, 1985, 2175):
        top = y0 if x not in (1985, 2175) else y0
        bottom = y1 if x not in (1985, 2175) else 1646
        line([(x, top), (x, bottom)], INK, 1.0)
    for y in (1593, 1620, 1646, 1672, 1698):
        line([(625, y), (836, y)], INK, 0.8)
    for y in (1620, 1672):
        line([(836, y), (1610, y)], INK, 0.8)
    line([(1798, 1646), (2380, 1646)], INK, 0.8)
    text(122, 1630, "ROCK PAPER SCISSORS", 19, INK, "Bold", anchor="lm")
    text(122, 1660, "ADDRESS:", 10.5, anchor="lm")
    text(122, 1676, "1, Usha, Ram Bhau Barve Marg, Vile Parle East,", 10.5, anchor="lm")
    text(122, 1692, "Mumbai - 57", 10.5, anchor="lm")
    for i, t in enumerate(("THIS DRAWING IS THE", "PROPERTY OF  ROCK", "PAPER SCISSORS .", "IT SHOULD NOT BE USED,",
                           "COPIED OR REPRODUCED", "WITHOUT THEIR PRIOR", "PERMISSION. DO NOT",
                           "SCALE OFF THE DRAWING.")):
        text(426, 1593 + i * 16, t, 11, INK, "SemiBold", anchor="lm")
    text(648, 1583, "NO.", 11.5, INK, "SemiBold")
    text(712, 1583, "REVISIONS", 11.5, INK, "SemiBold", anchor="lm")
    text(649, 1607, "04", 17)
    text(677, 1607, "17.12.2026", 17, anchor="lm")
    text(845, 1578, "T I T L E:", 10.5, anchor="lm")
    text(872, 1603, "LIVING ROOM ELEVATIONS", 17, anchor="lm")
    text(845, 1629, "P R O J E C T:", 10.5, anchor="lm")
    text(872, 1655, "C-5706, RUSTOMJEE CROWN", 17, anchor="lm")
    text(845, 1681, "C L I E N T:", 10.5, anchor="lm")
    text(873, 1706, "DR. ASHANK & DR. KONIL BANSAL", 17, anchor="lm")
    text(1616, 1586, "N O R T H:", 10.5, anchor="lm")
    nx, ny = 1700, 1648
    for a, ln in ((105, 48), (195, 30), (285, 48), (15, 30)):
        r = math.radians(a)
        line([(nx - ln * math.cos(r), ny - ln * math.sin(r)), (nx + ln * math.cos(r), ny + ln * math.sin(r))], INK, 0.8)
    d.ellipse(box((nx - 22, ny - 22, nx + 22, ny + 22)), outline=INK, width=s(0.8))
    d.polygon([(s(nx + 6), s(ny - 22)), (s(nx - 6), s(ny + 22)), (s(nx + 2), s(ny))], fill=INK)
    text(nx + 10, ny - 44, "N", 17, INK, "Regular")
    text(1812, 1585, "SCALE:", 10.5, anchor="lm")
    text(1892, 1620, "NTS", 17)
    text(2001, 1585, "D A T E:", 10.5, anchor="lm")
    text(2060, 1620, "17.12.26", 17)
    text(2190, 1585, "D R A W I N G  N O:", 10.5, anchor="lm")
    text(2290, 1620, "04C", 17)
    text(2350, 1658, "D R A W I N G:", 10.5, anchor="rm")
    text(2163, 1697, "LIVING ROOM ELEVATIONS", 17)


def main():
    global img, d
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                             "deliverables", "living_room_elevations_04C_2C.png")
    crockery()
    sofa_mandir()
    tv_unit()
    dining()
    db_wall()
    sheet()
    title_block()
    g = glow.filter(ImageFilter.GaussianBlur(s(7)))
    g2 = glow.filter(ImageFilter.GaussianBlur(s(2)))
    final = ImageChops.screen(img, ImageChops.multiply(g, Image.new("RGB", img.size, (230, 230, 230))))
    final = ImageChops.screen(final, ImageChops.multiply(g2, Image.new("RGB", img.size, (120, 120, 120))))
    img, d = final, ImageDraw.Draw(final)
    for args, kw in TEXTS:
        draw_text(*args, **kw)
    final = img.resize((W * OUT_SCALE, H * OUT_SCALE), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    final.save(out, dpi=(300, 300), optimize=True)
    print("SAVED", os.path.abspath(out), final.size)


main()
