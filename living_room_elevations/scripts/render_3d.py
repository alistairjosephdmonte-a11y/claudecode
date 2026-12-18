"""Renders the bay cameras of scenes/living_room_04C_2C.blend, one bay visible at a time.

    blender -b scenes/living_room_04C_2C.blend --python scripts/render_3d.py -- <cams|all> <width> <samples> [out_dir]
"""

import os
import sys
import time

import bpy

NAMES = {"CAM_A_Crockery": "crockery_console", "CAM_B_SofaMandir": "sofa_mandir_wall_option_2c",
         "CAM_C_TV": "tv_unit", "CAM_D_Dining": "dining_wall", "CAM_E_DBWall": "db_board_wall"}
a = sys.argv[sys.argv.index("--") + 1:]
cams = list(NAMES) if a[0] == "all" else a[0].split(",")
width, samples = int(a[1]), int(a[2])
out = a[3] if len(a) > 3 else os.path.join(os.path.dirname(bpy.data.filepath), "..", "deliverables", "renders")
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
sc.cycles.samples = samples
for cam in cams:
    bay = "BAY_" + cam[4:]
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = lc.name != bay
    sc.camera = bpy.data.objects[cam]
    sc.render.resolution_x = width
    sc.render.resolution_y = round(width * 9 / 16)
    path = os.path.abspath(os.path.join(out, "%s_%dp.png" % (NAMES[cam], sc.render.resolution_y)))
    sc.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("RENDERED %s %s %.1fs" % (cam, path, time.time() - t), flush=True)
