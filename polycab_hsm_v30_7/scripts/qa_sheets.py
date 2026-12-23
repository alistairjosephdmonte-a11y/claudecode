"""Contact sheet and OFF/ON cut comparison from Cycles QA stills.

    python3 scripts/qa_sheets.py <stills_dir> <out_prefix> <off_frame> <on_frame> <title>

Writes <out_prefix>_contact_sheet.jpg, <out_prefix>_fOFF_vs_fON.jpg and <out_prefix>_cut_stats.json.
"""

import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

src, prefix, f_off, f_on, title = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
FONT = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"


def font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except OSError:
        return ImageFont.load_default()


files = sorted(glob.glob(os.path.join(src, "f*.png")))
thumbs = []
for f in files:
    im = Image.open(f).convert("RGB")
    im.thumbnail((360, 640))
    thumbs.append((os.path.basename(f)[:-4], im))
cols = 5
rows = (len(thumbs) + cols - 1) // cols
W, H = 360, 640
sheet = Image.new("RGB", (cols * (W + 16) + 16, rows * (H + 50) + 80), (18, 18, 20))
d = ImageDraw.Draw(sheet)
d.text((16, 20), title, fill=(235, 235, 235), font=font(30))
for i, (name, im) in enumerate(thumbs):
    x, y = 16 + (i % cols) * (W + 16), 80 + (i // cols) * (H + 50)
    sheet.paste(im, (x, y))
    d.text((x, y + H + 8), name, fill=(220, 220, 220), font=font(22))
sheet.save(prefix + "_contact_sheet.jpg", quality=90)


def find(fr):
    return [f for f in files if os.path.basename(f).startswith(f"f{fr:03d}_")][0]


a = np.asarray(Image.open(find(f_off)).convert("RGB"), dtype=np.float32)
b = np.asarray(Image.open(find(f_on)).convert("RGB"), dtype=np.float32)
lum = lambda x: (0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2])
pair = Image.new("RGB", (a.shape[1] * 2 + 48, a.shape[0] + 90), (18, 18, 20))
pair.paste(Image.fromarray(a.astype(np.uint8)), (16, 74))
pair.paste(Image.fromarray(b.astype(np.uint8)), (a.shape[1] + 32, 74))
d = ImageDraw.Draw(pair)
d.text((16, 20), f"f{f_off:03d} last OFF frame", fill=(235, 235, 235), font=font(30))
d.text((a.shape[1] + 32, 20), f"f{f_on:03d} first ON frame", fill=(235, 235, 235), font=font(30))
pair.save(f"{prefix}_f{f_off:03d}_vs_f{f_on:03d}.jpg", quality=90)
stats = {"off_frame": f_off, "on_frame": f_on, "off_file": os.path.basename(find(f_off)),
         "on_file": os.path.basename(find(f_on)), "mean_luma_off": round(float(lum(a).mean()), 2),
         "mean_luma_on": round(float(lum(b).mean()), 2),
         "same_size": a.shape == b.shape,
         "mean_abs_diff": round(float(np.abs(a - b).mean()), 2) if a.shape == b.shape else None,
         "note": "different cameras if the cut lands on a shot change (Kerala F03 -> F04)"}
with open(prefix + "_cut_stats.json", "w") as fh:
    json.dump(stats, fh, indent=2)
print(stats)
