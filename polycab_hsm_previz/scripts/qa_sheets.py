"""QA sheets from the Cycles stills: labelled contact sheet and the f155/f156 cutover comparison.

    python3 scripts/qa_sheets.py deliverables/qa_cycles

Labels sit in the sheet margins only; the stills themselves carry no overlay text.
"""

import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

src = sys.argv[1]
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 26)
small = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Regular.otf", 22)

files = sorted(glob.glob(os.path.join(src, "f*.png")))
w, h = 360, 640
cols = 7
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w + (cols + 1) * 12, rows * (h + 48) + 12), (245, 243, 240))
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    x = 12 + (i % cols) * (w + 12)
    y = 12 + (i // cols) * (h + 48)
    sheet.paste(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
    name = os.path.basename(f)[:-4]
    fr, shot = name[1:4], name[5:]
    d.text((x, y + h + 8), f"{shot}  f{fr}  {'ON' if int(fr) >= 156 else 'OFF'}", font=font, fill=(30, 30, 30))
sheet.save(os.path.join(root, "deliverables", "POL_HSM_V23_QA_contact_sheet.jpg"), quality=90)

a = np.asarray(Image.open(os.path.join(src, "f155_F03.png")).convert("RGB")).astype(np.float32)
b = np.asarray(Image.open(os.path.join(src, "f156_F03.png")).convert("RGB")).astype(np.float32)
diff = np.abs(b - a).mean(axis=2)
lum = lambda im: (0.2126 * im[..., 0] + 0.7152 * im[..., 1] + 0.0722 * im[..., 2])
stats = {"f155_mean_luma": round(float(lum(a).mean()), 2), "f156_mean_luma": round(float(lum(b).mean()), 2),
         "mean_abs_diff": round(float(diff.mean()), 2),
         "f155_mean_rgb": [round(float(v), 2) for v in a.reshape(-1, 3).mean(0)],
         "f156_mean_rgb": [round(float(v), 2) for v in b.reshape(-1, 3).mean(0)],
         "camera": "CAM_F03 locked, identical exposure (AgX, 0 EV), identical white balance, motion blur off"}
heat = np.clip(diff * 6, 0, 255).astype(np.uint8)
hw, hh = 540, 960
cmp_ = Image.new("RGB", (hw * 3 + 48, hh + 110), (245, 243, 240))
dc = ImageDraw.Draw(cmp_)
for k, (im, lab) in enumerate(((a, "f155  OFF (rocker at end of travel)"), (b, "f156  ON (latched, all groups on)"),
                               (np.stack([heat] * 3, axis=2), "|f156 - f155| x6"))):
    cmp_.paste(Image.fromarray(im.astype(np.uint8)).resize((hw, hh), Image.LANCZOS), (12 + k * (hw + 12), 12))
    dc.text((12 + k * (hw + 12), hh + 22), lab, font=font, fill=(30, 30, 30))
dc.text((12, hh + 62), f"mean luma {stats['f155_mean_luma']} -> {stats['f156_mean_luma']}   "
                       f"mean |diff| {stats['mean_abs_diff']} / 255", font=small, fill=(60, 60, 60))
cmp_.save(os.path.join(root, "deliverables", "POL_HSM_V23_QA_f155_vs_f156.jpg"), quality=92)
with open(os.path.join(root, "deliverables", "POL_HSM_V23_QA_f155_f156_stats.json"), "w") as fh:
    json.dump(stats, fh, indent=2)
print(json.dumps(stats))
