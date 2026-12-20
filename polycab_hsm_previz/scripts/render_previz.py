"""Render plates and proofs from the V25 previz scene.

    blender -b scenes/POL_HSM_V25_METRIC_CAMERA_PREVIZ.blend --python scripts/render_previz.py -- wb <f0> <f1> <out_dir> [pct]
    blender -b scenes/POL_HSM_V25_METRIC_CAMERA_PREVIZ.blend --python scripts/render_previz.py -- cy <f,f,..> <out_dir> [samples] [pct]

    blender -b scenes/POL_HSM_V25_METRIC_CAMERA_PREVIZ.blend --python scripts/render_previz.py -- pass <off|on> <f,f,..> <out_dir> [samples]

wb: castless Workbench geometry/camera plate (frame_####.png). cy: castless Cycles stills (f###_<shot>.png).
pass: F03 controlled insert pass with the light state forced OFF or ON for every frame, while the rocker keeps its
animated pose (f03_<off|on>_f###.png). The edit selects OFF for f144-155 and ON for f156-179 (binary, no dissolve).
The active camera always comes from the shot marker at or before the frame. Motion blur (180 deg) is used in
Cycles except on F03 frames 144-179, so no shutter interval straddles the f155/f156 switch.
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


def prep(f):
    sc.frame_set(f)
    m = shot_at(f)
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
elif mode == "pass":
    state, frames, out = args[1], [int(v) for v in args[2].split(",")], args[3]
    sc.cycles.samples = int(args[4]) if len(args) > 4 else 128
    # force every light-state fcurve (keys flip between f155 and f156) to its OFF or ON value; transforms untouched
    forced = 0
    for act in bpy.data.actions:
        for lay in act.layers:
            for stp in lay.strips:
                for cb in stp.channelbags:
                    for fc in cb.fcurves:
                        if any(k in fc.data_path for k in ("rotation", "location", "scale", "hide")):
                            continue
                        v155, v156 = fc.evaluate(155), fc.evaluate(156)
                        if abs(v155 - v156) < 1e-9:
                            continue
                        val = v155 if state == "off" else v156
                        for kp in fc.keyframe_points:
                            kp.co[1] = val
                            kp.handle_left[1] = kp.handle_right[1] = val
                        forced += 1
    print("PASS", state, "forced_fcurves", forced, flush=True)
    sc.render.engine = "CYCLES"
    sc.render.use_motion_blur = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"
    os.makedirs(out, exist_ok=True)
    for f in frames:
        prep(f)
        sc.render.filepath = os.path.join(out, f"f03_{state}_f{f:03d}.png")
        bpy.ops.render.render(write_still=True)
        print("PASS", state, f, flush=True)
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
        sc.render.use_motion_blur = not (144 <= f <= 179)
        sc.render.filepath = os.path.join(out, f"f{f:03d}_{name}.png")
        bpy.ops.render.render(write_still=True)
        print("CY", f, name, "mb", sc.render.use_motion_blur, flush=True)
