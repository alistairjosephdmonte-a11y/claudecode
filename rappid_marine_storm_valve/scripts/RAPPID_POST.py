"""Post steps (system python3 + PIL + ffmpeg):
  deliverables/RAPPID_PREVIS_01.mp4        previs frames + sound guide (H.264/AAC, 30 fps, 450 frames)
  deliverables/RAPPID_CAMERA_OVERVIEW.png  top-down plan of the product, rig and the five camera paths
  deliverables/RAPPID_HERO_vs_SHEET.png    hero still beside the identity-sheet hero (secondary reference only)
  deliverables/RAPPID_MECHANISM_PREVIEW.png  disc states: open / closing / seated (from previs frames)
    python3 scripts/RAPPID_POST.py
"""
import json
import math
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "deliverables")
FR = os.path.join(D, "previs_frames")
F_REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
F_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

n = len([f for f in os.listdir(FR) if f.endswith(".png")])
assert n == 450, f"expected 450 previs frames, found {n}"
mp4 = os.path.join(D, "RAPPID_PREVIS_01.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-start_number", "1", "-i", os.path.join(FR, "RAPPID_%04d.png"),
                "-i", os.path.join(ROOT, "audio", "RAPPID_SFX_GUIDE_15S.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "16",
                "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", "15", "-movflags", "+faststart", mp4], check=True)
print(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                      "stream=nb_read_frames,width,height,r_frame_rate", "-of", "csv=p=0", mp4], capture_output=True, text=True).stdout.strip())

# camera overview (plan view, +X right, +Y up)
cp = json.load(open(os.path.join(ROOT, "reports", "_camera_paths.json")))
W, H = 1800, 1300
img = Image.new("RGB", (W, H), (14, 18, 28))
d = ImageDraw.Draw(img)
fb, fr = ImageFont.truetype(F_BOLD, 30), ImageFont.truetype(F_REG, 20)
x0, x1, y0, y1 = -1.9, 1.2, -4.6, 0.9
sx = (W - 160) / (x1 - x0)
S = min(sx, (H - 220) / (y1 - y0))


def P(x, y):
    return (80 + (x - x0) * S, H - 80 - (y - y0) * S)


for gx in [i * 0.5 for i in range(-4, 3)]:
    d.line([P(gx, y0), P(gx, y1)], fill=(28, 34, 48))
for gy in [i * 0.5 for i in range(-9, 2)]:
    d.line([P(x0, gy), P(x1, gy)], fill=(28, 34, 48))
for o in cp["objects"]:
    xs = [v[0] for v in o["bbox"]]
    ys = [v[1] for v in o["bbox"]]
    col = (70, 110, 230) if o["name"].startswith("MSV_") else (110, 130, 150)
    a, b = P(min(xs), max(ys)), P(max(xs), min(ys))
    d.rectangle([a, b], outline=col)
cols = [(250, 200, 60), (90, 220, 160), (240, 110, 90), (190, 120, 240), (120, 200, 250)]
for (name, c), col in zip(cp["cameras"].items(), cols):
    pts = [P(s["pos"][0], s["pos"][1]) for s in c["samples"]]
    d.line(pts, fill=col, width=4)
    for s, q in ((c["samples"][0], pts[0]), (c["samples"][-1], pts[-1])):
        f = s["fwd"]
        L = 0.45
        tip = P(s["pos"][0] + f[0] * L, s["pos"][1] + f[1] * L)
        d.line([q, tip], fill=col, width=2)
        d.ellipse([q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6], fill=col)
    lab = f"{name}  {c['lens']:.0f} mm f/{c['fstop']:.1f}  frames {c['frames'][0]}-{c['frames'][1]}"
    d.text((pts[0][0] + 12, pts[0][1] - 10), name.replace("CAM_", ""), font=fr, fill=col)
legend_y = 70
d.text((40, 20), "RAPPID MARINE STORM VALVE - CAMERA OVERVIEW (plan, metres; +X right, +Y away from the CAM_02 frontal axis)", font=fb, fill=(230, 232, 236))
for (name, c), col in zip(cp["cameras"].items(), cols):
    d.rectangle([40, legend_y + 8, 60, legend_y + 22], fill=col)
    d.text((70, legend_y + 2), f"{name}  {c['lens']:.0f} mm  f/{c['fstop']:.1f}  frames {c['frames'][0]}-{c['frames'][1]}", font=fr, fill=(220, 222, 228))
    legend_y += 30
d.text((40, H - 40), "Blue: product components.  Grey: demonstration rig.  Dots: start/end of each camera move; short lines: view direction.",
       font=fr, fill=(170, 175, 185))
img.save(os.path.join(D, "RAPPID_CAMERA_OVERVIEW.png"))

# hero vs identity sheet (secondary reference)
sheet = Image.open(os.path.join(ROOT, "reference", "RAPPID_PRODUCT_01_identity_sheet.webp")).convert("RGB").crop((0, 120, 775, 722))
hero = Image.open(os.path.join(D, "stills", "RAPPID_SHOT_01_HERO.png")).convert("RGB")
hero = hero.resize((int(hero.width * sheet.height / hero.height), sheet.height))
c = Image.new("RGB", (sheet.width + hero.width + 30, sheet.height + 70), (16, 18, 24))
c.paste(sheet, (0, 70))
c.paste(hero, (sheet.width + 30, 70))
d = ImageDraw.Draw(c)
d.text((10, 15), "Identity sheet hero (RAPPID_PRODUCT_01 - secondary reference)", font=fr, fill=(230, 230, 230))
d.text((sheet.width + 40, 15), "Blender reconstruction, SHOT_01 (frame 60)", font=fr, fill=(230, 230, 230))
d.text((10, 42), "Original manufacturer photograph not supplied: silhouette approval PENDING.", font=fr, fill=(250, 190, 80))
c.save(os.path.join(D, "RAPPID_HERO_vs_SHEET.png"))

# mechanism preview from the previs frames
tiles = [(165, "Forward flow - disc open"), (250, "Reverse pressure - disc closing"), (300, "Closing"), (340, "Seated - reverse flow arrested")]
ims = [Image.open(os.path.join(FR, f"RAPPID_{f:04d}.png")).convert("RGB") for f, _ in tiles]
w, h = ims[0].size
m = Image.new("RGB", (w * 2, (h + 34) * 2), (16, 18, 24))
dm = ImageDraw.Draw(m)
for i, (im, (f, lab)) in enumerate(zip(ims, tiles)):
    x, y = (i % 2) * w, (i // 2) * (h + 34)
    m.paste(im, (x, y + 34))
    dm.text((x + 8, y + 6), f"frame {f}: {lab}  (PROVISIONAL mechanism)", font=fr, fill=(230, 230, 230))
m.save(os.path.join(D, "RAPPID_MECHANISM_PREVIEW.png"))
print("post outputs written")
