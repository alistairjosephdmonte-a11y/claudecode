"""Kerala V21.4 scene QA.

    blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend --python scripts/qa_geometry.py

Writes deliverables/POL_KERALA_V21_4_QA_geometry.json. Frames below are DISPLAYED frames (Blender = +1).
"""

import json
import os

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sc = bpy.context.scene
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def at(f):
    sc.frame_set(f + 1)


def emitters(f):
    at(f)
    mats = {}
    for m in bpy.data.materials:
        p = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
        if p and p.inputs["Emission Strength"].default_value > 0:
            mats[m.name] = p.inputs["Emission Strength"].default_value
    lights = {o.name: round(o.data.energy, 3) for o in bpy.data.objects if o.type == "LIGHT" and o.data.energy > 0}
    return mats, lights


def rocker_deg(name, f):
    at(f)
    return round(bpy.data.objects[name].matrix_world.to_euler().x * 57.29578, 4)


def bbox_uv(cam, obs):
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    uv = [world_to_camera_view(sc, cam, p) for p in pts]
    return {"u": [round(min(q.x for q in uv), 3), round(max(q.x for q in uv), 3)],
            "v": [round(min(q.y for q in uv), 3), round(max(q.y for q in uv), 3)]}


rep = {}
for f in (0, 167, 168, 515):
    m, l = emitters(f)
    rep[f"emitters_f{f:03d}"] = {"materials": m, "lights": l}
rep["f167_controlled_emitters"] = len(rep["emitters_f167"]["materials"]) + sum(
    1 for k in rep["emitters_f167"]["lights"] if not k.startswith("Twilight"))
rk = "Switch_Rocker_Right_Operated"
rep["rocker_right_deg"] = {str(f): rocker_deg(rk, f) for f in (0, 148, 155, 160, 167, 168, 175, 183, 191, 515)}
rep["rocker_on_latch_f168_equals_f191"] = rep["rocker_right_deg"]["168"] == rep["rocker_right_deg"]["191"]
rep["left_rockers_static"] = all(rocker_deg(n, f) == rocker_deg(n, 0) for n in ("Switch_Rocker_Left_A_Static",
                                                                                "Switch_Rocker_Left_B_Static")
                                 for f in (150, 168, 191))
rep["gate_leaves_animated"] = [o.name for o in bpy.data.objects if o.name.startswith("Gate_Leaf") and o.animation_data]
vig_r = [o for o in bpy.data.collections["VIGARO"].objects if o.name.startswith("Vigaro_R_") and o.type == "MESH"]
cam6 = bpy.data.objects["CAM_F06"]
rep["F06_vigaro_R_frame_fraction"] = {}
for f in (276, 335):
    at(f)
    b = bbox_uv(cam6, vig_r)
    rep["F06_vigaro_R_frame_fraction"][str(f)] = {**b, "height_fraction": round(b["v"][1] - b["v"][0], 3)}
cam4 = bpy.data.objects["CAM_F04"]
at(168)
rep["F04_house_and_both_vigaro_in_frame"] = {
    "vigaro_L": bbox_uv(cam4, [o for o in bpy.data.collections["VIGARO"].objects if o.name.startswith("Vigaro_L_")
                               and o.type == "MESH"]),
    "vigaro_R": bbox_uv(cam4, vig_r),
    "gable_star": bbox_uv(cam4, [o for o in bpy.data.collections["GABLE_STAR"].objects if o.type != "EMPTY"])}
tips = sum(len(o.data.vertices) for o in bpy.data.collections["TINY_STAR"].objects if o.name.endswith("_Tips"))
rep["tiny_star_tip_vertex_total"] = tips
with open(os.path.join(root, "deliverables", "POL_KERALA_V21_4_QA_geometry.json"), "w") as fh:
    json.dump(rep, fh, indent=2)
print("QA f167 controlled emitters", rep["f167_controlled_emitters"], "f168 mats", len(rep["emitters_f168"]["materials"]),
      "latch", rep["rocker_on_latch_f168_equals_f191"], "left static", rep["left_rockers_static"],
      "gate anim", rep["gate_leaves_animated"], "F06", rep["F06_vigaro_R_frame_fraction"])
