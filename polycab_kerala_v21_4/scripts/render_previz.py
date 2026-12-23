"""Render plates and proofs from the Kerala V21.4 previz scene. Frame arguments are DISPLAYED (zero-based) frames;
the script sets Blender frame = displayed + 1.

    blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend --python scripts/render_previz.py -- wb <f0> <f1> <out_dir> [pct]
    blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend --python scripts/render_previz.py -- cy <f,f,..> <out_dir> [samples] [pct]

wbcam/cycam <CAM_NAME> ...: same, but every frame from that camera (F03 source-take insert past the f168 cut).
wb: castless Workbench geometry/camera plate (frame_####.png). cy: castless Cycles stills (f###_<shot>.png).
The active camera always comes from the shot marker at or before the frame. Motion blur (180 deg) is used in
Cycles except on F03 frames 132-191, so no shutter interval straddles the f167/f168 switch.
"""

import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
mode = args[0]
sc = bpy.context.scene
bpy.data.collections["ACTOR_PROXIES"].hide_render = True


def shot_at(f):
    ms = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    cur = ms[0]
    for m in ms:
        if m.frame <= f:
            cur = m
    return cur


FORCE_CAM = None
if args[0].endswith("cam"):
    # "<mode>cam <CAM_NAME> ...": render the source take from one camera regardless of the edit (F03 insert)
    FORCE_CAM = bpy.data.objects[args[1]]
    args = [args[0][:-3]] + args[2:]
    mode = args[0]
    for mk in sc.timeline_markers:
        mk.camera = None
    bpy.data.collections["ACTOR_PROXIES"].hide_render = False      # show only the fingertip contact proxy
    for o in [o for o in bpy.data.objects if o.name.startswith("PROXY_")]:
        o.hide_render = "Index_Tip" not in o.name


def prep(f):
    sc.frame_set(f + 1)
    if FORCE_CAM:
        sc.camera = FORCE_CAM
        return FORCE_CAM.name[4:] + "_SOURCE"
    m = shot_at(f + 1)
    sc.camera = m.camera
    return m.name


if mode == "wb":
    f0, f1, out = int(args[1]), int(args[2]), args[3]
    pct = int(args[4]) if len(args) > 4 else 100
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_percentage = pct
    sc.render.use_motion_blur = False
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.6
    # software GL here: stencil shadows cost ~70 s per wide frame, so geometry proof uses cavity only
    sc.display.render_aa = "5"
    sc.display.shading.show_shadows = False
    sc.display.shading.show_cavity = True
    sc.display.shading.cavity_type = "SCREEN"
    os.makedirs(out, exist_ok=True)
    for f in range(f0, f1 + 1):
        prep(f)
        sc.render.filepath = os.path.join(out, f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("WB", f, flush=True)
else:
    frames = [int(v) for v in args[1].split(",")]
    out = args[2]
    sc.cycles.samples = int(args[3]) if len(args) > 3 else 128
    sc.render.resolution_percentage = int(args[4]) if len(args) > 4 else 100
    sc.render.engine = "CYCLES"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"
    os.makedirs(out, exist_ok=True)
    for f in frames:
        name = prep(f)
        sc.render.use_motion_blur = not (132 <= f <= 191)
        sc.render.filepath = os.path.join(out, f"f{f:03d}_{name}.png")
        bpy.ops.render.render(write_still=True)
        print("CY", f, name, "mb", sc.render.use_motion_blur, flush=True)
