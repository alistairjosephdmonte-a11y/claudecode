"""Cycles render of the master scene. Skips frames already on disk unless --force.
    blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_RENDER.py -- --range 1 450 --res 640 360 --samples 16 --out deliverables/previs_frames
    blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_RENDER.py -- --frames 60,150 --res 1920 1080 --samples 128 --out deliverables/stills --names A,B
"""
import argparse
import os
import sys
import time

import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--range", nargs=2, type=int)
ap.add_argument("--frames", type=str)
ap.add_argument("--names", type=str, help="comma list of output basenames matching --frames")
ap.add_argument("--res", nargs=2, type=int, default=(3840, 2160))
ap.add_argument("--samples", type=int, default=256)
ap.add_argument("--out", required=True)
ap.add_argument("--no-blur", action="store_true")
ap.add_argument("--exr", action="store_true")
ap.add_argument("--force", action="store_true")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = a.res
sc.render.resolution_percentage = 100
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
sc.cycles.device = "CPU"
sc.render.use_motion_blur = not a.no_blur
sc.render.image_settings.file_format = "OPEN_EXR" if a.exr else "PNG"
if not a.exr:
    sc.render.image_settings.color_depth = "8"
frames = list(range(a.range[0], a.range[1] + 1)) if a.range else [int(f) for f in a.frames.split(",")]
names = a.names.split(",") if a.names else None
os.makedirs(a.out, exist_ok=True)
ext = ".exr" if a.exr else ".png"
t0 = time.time()
for i, f in enumerate(frames):
    base = names[i] if names else f"RAPPID_{f:04d}"
    p = os.path.join(os.path.abspath(a.out), base + ext)
    if not a.force and os.path.exists(p) and os.path.getsize(p) > 2000:
        continue
    sc.frame_set(f)
    sc.render.filepath = p
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {f} {time.time() - t:.1f}s (total {time.time() - t0:.0f}s)", flush=True)
print("RENDER_COMPLETE", len(frames), f"{time.time() - t0:.0f}s")
