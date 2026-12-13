"""Support outputs (nothing is saved back into the .blend):
  deliverables/RAPPID_WIREFRAME_{FRONT,SIDE,TOP}.png   Workbench wireframe orthographic views of the product
  deliverables/RAPPID_MATERIAL_PREVIEW.png             Cycles swatch spheres of the material library
  reports/_camera_paths.json                           camera positions per frame (for the camera overview drawing)
    blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_SHEETS.py
"""
import json
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEL = os.path.join(ROOT, "deliverables")
sc = bpy.context.scene
OB = bpy.data.objects

# camera paths
paths = {}
for m in sorted(sc.timeline_markers, key=lambda m: m.frame):
    pass
shots = [(1, 90, "CAM_01_HERO"), (91, 180, "CAM_02_RIG"), (181, 270, "CAM_03_PRESSURE"), (271, 360, "CAM_04_DISC_MACRO"),
         (361, 450, "CAM_05_FINAL")]
for a, b, cn in shots:
    pts = []
    for f in range(a, b + 1, 3):
        sc.frame_set(f)
        c = OB[cn]
        fwd = c.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        pts.append(dict(frame=f, pos=list(c.matrix_world.translation), fwd=list(fwd)))
    paths[cn] = dict(frames=[a, b], lens=c.data.lens, fstop=c.data.dof.aperture_fstop, samples=pts)
rig = [dict(name=o.name, bbox=[list(o.matrix_world @ Vector(v)) for v in o.bound_box]) for o in OB
       if o.type == "MESH" and (o.name.startswith(("RIG_", "MSV_")))]
json.dump(dict(cameras=paths, objects=rig), open(os.path.join(ROOT, "reports", "_camera_paths.json"), "w"))
print("camera paths written")

# wireframe orthographic views at frame 1 (section cutter clear, rig hidden)
sc.frame_set(1)
keep = {o.name for o in OB if o.name.startswith("MSV_") or o.name == "RAPPID_MARINE_STORM_VALVE"}
for o in OB:
    if o.type in ("MESH", "CURVE", "FONT") and o.name not in keep:
        o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light, sh.color_type = "FLAT", "SINGLE"
sh.single_color = (0.92, 0.93, 0.95)
sh.show_object_outline = False
sc.display.shading.background_type = "VIEWPORT" if hasattr(sc.display.shading, "background_type") else None
for o in OB:
    if o.name in keep and o.type == "MESH":
        w = o.modifiers.new("WIRE_VIEW", "WIREFRAME")
        w.thickness, w.use_replace = 0.0012, True
sc.render.resolution_x, sc.render.resolution_y = 1200, 1200
sc.render.image_settings.file_format = "PNG"
sc.render.film_transparent = False
sc.world.color = (0.02, 0.03, 0.06)
cd = bpy.data.cameras.new("ORTHO_TMP")
cd.type, cd.ortho_scale = "ORTHO", 1.05
cam = bpy.data.objects.new("ORTHO_TMP", cd)
sc.collection.objects.link(cam)
sc.camera = cam
sc.timeline_markers.clear()
centre = Vector((0.04, 0, 0.21))
for nm, d in (("FRONT", Vector((0, -1, 0))), ("SIDE", Vector((-1, 0, 0))), ("TOP", Vector((0, 0, 1)))):
    cam.location = centre + d * 3
    up = "Y" if nm != "TOP" else "Y"
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y" if nm == "TOP" else "Z").to_euler()
    if nm == "TOP":
        cam.rotation_euler = (0, 0, 0)
    sc.render.filepath = os.path.join(DEL, f"RAPPID_WIREFRAME_{nm}.png")
    bpy.ops.render.render(write_still=True)
    print("wrote wireframe", nm)

# material preview: fresh scene, one sphere per material, Cycles
ms = bpy.data.scenes.new("MAT_PREVIEW")
bpy.context.window.scene = ms if bpy.context.window else None
names = ["MAT_BLUE_CAST_METAL", "MAT_DARK_FLANGE_METAL", "MAT_SPINDLE_METAL", "MAT_HANDWHEEL_BLACK", "MAT_INTERNAL_METAL",
         "MAT_SECTION_CUT_FACE", "MAT_TRANSPARENT_PIPE", "MAT_WATER", "MAT_STUDIO_FLOOR"]
mesh = bpy.data.meshes.new("swatch")
import bmesh  # noqa: E402
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=0.4)
bm.to_mesh(mesh)
for p in mesh.polygons:
    p.use_smooth = True
for i, n in enumerate(names):
    o = bpy.data.objects.new(n, mesh.copy())
    o.data.materials.append(bpy.data.materials[n])
    o.location = ((i % 5) * 1.0, -(i // 5) * 1.1, 0.4)
    ms.collection.objects.link(o)
floor = bpy.data.objects.new("floor", bpy.data.meshes.new("floor"))
floor.data.from_pydata([(-2, -3, 0), (7, -3, 0), (7, 2, 0), (-2, 2, 0)], [], [(0, 1, 2, 3)])
floor.data.materials.append(bpy.data.materials["MAT_STUDIO_FLOOR"])
ms.collection.objects.link(floor)
for nm, loc, pw in (("k", (1, -4, 5), 1500), ("r", (3, 4, 4), 900)):
    ld = bpy.data.lights.new(nm, "AREA")
    ld.energy, ld.size = pw, 3
    lo = bpy.data.objects.new(nm, ld)
    lo.location = loc
    lo.rotation_euler = (Vector((2, -0.5, 0.4)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    ms.collection.objects.link(lo)
cd2 = bpy.data.cameras.new("mc")
cd2.lens = 50
mc = bpy.data.objects.new("mc", cd2)
mc.location = (2, -7.2, 2.2)
mc.rotation_euler = (Vector((2, -0.55, 0.35)) - mc.location).to_track_quat("-Z", "Y").to_euler()
ms.collection.objects.link(mc)
ms.camera = mc
ms.world = bpy.data.worlds["WORLD_STUDIO"]
ms.render.engine = "CYCLES"
ms.cycles.samples, ms.cycles.use_denoising, ms.cycles.device = 64, True, "CPU"
ms.view_settings.view_transform, ms.view_settings.look = "AgX", "AgX - Medium High Contrast"
ms.render.resolution_x, ms.render.resolution_y = 1600, 700
ms.render.image_settings.file_format = "PNG"
ms.render.filepath = os.path.join(DEL, "RAPPID_MATERIAL_PREVIEW.png")
bpy.ops.render.render(write_still=True, scene=ms.name)
print("wrote material preview")
