"""Assemble the controlled F03 insert (36 frames, f144-f179) from the OFF and ON passes (system python3 + PIL).

    python3 scripts/compose_f03.py <pass_dir> <seq_out_dir>

Binary per-frame selection, no dissolve: OFF pass for f144-f155, ON pass for f156-f179. The castless rocker is
static at its OFF pose until f151 and latched ON from f156 (fixed Cycles seed, no motion blur), so f144-f151 reuse
the f151 OFF render and f157-f179 reuse the f156 ON render. Also writes the pass proof sheet and its stats."""
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

src, out = sys.argv[1], sys.argv[2]
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.makedirs(out, exist_ok=True)
pick = {}
for f in range(144, 180):
    if f <= 151:
        pick[f] = ("off", 151)
    elif f <= 155:
        pick[f] = ("off", f)
    else:
        pick[f] = ("on", 156)
for i, f in enumerate(range(144, 180)):
    st, g = pick[f]
    shutil.copyfile(os.path.join(src, f"f03_{st}_f{g:03d}.png"), os.path.join(out, f"frame_{i:02d}.png"))
arr = lambda n: np.asarray(Image.open(os.path.join(src, n)).convert("RGB"), dtype=np.float32)
off155, on155 = arr("f03_off_f155.png"), arr("f03_on_f155.png")
off156, on156 = arr("f03_off_f156.png"), arr("f03_on_f156.png")
stats = {
    "selection": {f"f{f:03d}": f"{st} pass, render f{g:03d}" for f, (st, g) in pick.items()},
    "mean_rgb": {"off_f155": off155.mean((0, 1)).round(2).tolist(), "on_f156": on156.mean((0, 1)).round(2).tolist()},
    "on_minus_off_same_pose_f156_mean": round(float((on156 - off156).mean()), 3),
    "on_minus_off_same_pose_f155_mean": round(float((on155 - off155).mean()), 3),
    "edit_cut_f155_to_f156_mean_delta": round(float((on156 - off155).mean()), 3),
    "rocker_only_delta_off_f155_vs_off_f156": round(float(np.abs(off156 - off155).mean()), 3),
    "note": "castless insert: no hand rendered; the hand comes from the practical plate or controlled CG alignment."}
font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 24)
w, h = 360, 640
sheet = Image.new("RGB", (4 * w + 5 * 12, h + 60), (245, 243, 240))
d = ImageDraw.Draw(sheet)
for i, (n, lab) in enumerate((("f03_off_f155.png", "f155 OFF pass (used)"), ("f03_on_f155.png", "f155 ON pass (proof)"),
                              ("f03_off_f156.png", "f156 OFF pass (proof)"), ("f03_on_f156.png", "f156 ON pass (used)"))):
    x = 12 + i * (w + 12)
    sheet.paste(Image.open(os.path.join(src, n)).convert("RGB").resize((w, h), Image.LANCZOS), (x, 12))
    d.text((x, h + 20), lab, fill=(30, 30, 30), font=font)
sheet.save(os.path.join(root, "deliverables", "POL_HSM_V25_F03_PASS_PROOF.jpg"), quality=92)
json.dump(stats, open(os.path.join(root, "deliverables", "POL_HSM_V25_F03_PASS_STATS.json"), "w"), indent=2)
print("F03_DONE", json.dumps(stats)[:300])
