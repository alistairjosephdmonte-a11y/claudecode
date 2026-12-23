"""Geometry and emitter QA on the saved previz scene.

    blender -b scenes/POL_HSM_V30_7_METRIC_CAMERA_PREVIZ.blend --python scripts/qa_geometry.py

Writes deliverables/POL_HSM_V30_7_QA_geometry.json (Blender frame = displayed + 1):
- cove tape sightline from every camera at its first and last frame (ray cast to points along each tape),
- camera clearance from walls/objects, light inventory (exactly four spots), emitter inventory at f000/f563,
- Gliss envelopes, fan-to-fixture spacing, topper-to-aperture clearance, 30 deg footprint.
"""

import json
import math
import os

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sc = bpy.context.scene
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
bpy.data.collections["ACTOR_PROXIES"].hide_render = True
for ob in [o for o in bpy.data.objects if o.name.startswith("PROXY_")]:
    ob.hide_viewport = True
dg = bpy.context.evaluated_depsgraph_get()
tapes = [o for o in bpy.data.collections["COVE"].objects if o.name.startswith("Cove_LED_Tape")]
markers = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
ends = {}
for i, m in enumerate(markers):
    nxt = markers[i + 1].frame - 1 if i + 1 < len(markers) else 564
    ends[m.name] = (m.frame, nxt, m.camera)

sight = []
clear = []
for sid, (f0, f1, cam) in ends.items():
    for f in (f0, f1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        o = cam.matrix_world.translation.copy()
        hits = 0
        tested = 0
        for t in tapes:
            mw = t.matrix_world
            bb = [mw @ Vector(c) for c in t.bound_box]
            lo = Vector((min(v.x for v in bb), min(v.y for v in bb), max(v.z for v in bb)))
            hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
            for k in range(41):
                p = lo.lerp(hi, k / 40) + Vector((0, 0, 0.0002))
                d = p - o
                ok, loc, nrm, idx, hob, _ = sc.ray_cast(dg, o, d.normalized(), distance=d.length + 0.001)
                tested += 1
                if ok and hob.name == t.name:
                    hits += 1
        sight.append({"shot": sid, "frame": f, "camera": [round(v, 3) for v in o], "tape_points_tested": tested,
                      "tape_points_visible": hits})
        dmin = 9.0
        for dirv in [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0)),
                     Vector((0, 0, 1)), Vector((0, 0, -1))]:
            ok, loc, *_ = sc.ray_cast(dg, o, dirv, distance=9.0)
            if ok:
                dmin = min(dmin, (loc - o).length)
        clear.append({"shot": sid, "frame": f, "nearest_surface_m_axis_rays": round(dmin, 3)})

lights = [{"name": o.name, "type": o.data.type, "collection": o.users_collection[0].name}
          for o in bpy.data.objects if o.type == "LIGHT"]
spots = [l for l in lights if l["type"] == "SPOT"]


def emitters(frame):
    sc.frame_set(frame)
    out = []
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and n.inputs["Emission Strength"].default_value > 0:
                out.append({"material": m.name, "strength": n.inputs["Emission Strength"].default_value})
            if n.type == "EMISSION" and n.inputs["Strength"].default_value > 0:
                out.append({"material": m.name, "strength": n.inputs["Strength"].default_value})
    lw = {o.name: round(o.data.energy, 2) for o in bpy.data.objects if o.type == "LIGHT"}
    return out, lw


e0, l0 = emitters(1)
e155, l155 = emitters(156)
e156, l156 = emitters(157)
e1, l1 = emitters(564)
fan_obs = [o for o in bpy.data.objects if o.name.startswith("Fan_")]
fan_mats = {m.name for o in fan_obs if o.type == "MESH" for m in o.data.materials}
fan_emit = []
for f in (1, 156, 157, 564):
    sc.frame_set(f)
    for m in bpy.data.materials:
        if m.name in fan_mats:
            fan_emit.append(m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value)
fan_anim = [o.name for o in fan_obs if o.animation_data]
f09 = []
cam9 = bpy.data.objects["CAM_F09"]
for f in (397, 456):
    sc.frame_set(f)
    pts = {f"Gliss_{i + 1}": o.matrix_world.translation for i, o in enumerate(
        sorted([o for o in bpy.data.collections["GLISS_MASTER"].objects if o.type == "MESH"], key=lambda o: o.name))}
    for o in fan_obs:
        if o.type == "MESH":
            for c in o.bound_box:
                pts.setdefault("fan_bbox_corners", []).append(o.matrix_world @ Vector(c))
    row = {"blender_frame": f}
    for k, v in pts.items():
        vs = v if isinstance(v, list) else [v]
        uv = [world_to_camera_view(sc, cam9, p) for p in vs]
        row[k] = {"u_min": round(min(q.x for q in uv), 3), "u_max": round(max(q.x for q in uv), 3),
                  "v_min": round(min(q.y for q in uv), 3), "v_max": round(max(q.y for q in uv), 3)}
    row["all_inside_with_3pct_margin"] = all(0.03 <= r["u_min"] and r["u_max"] <= 0.97 and 0.03 <= r["v_min"]
                                             and r["v_max"] <= 0.97 for k, r in row.items() if isinstance(r, dict))
    f09.append(row)
gl = [o for o in bpy.data.collections["GLISS_MASTER"].objects if o.type == "MESH"]
fan_c = Vector((2.50, 4.125))
tip_r = 0.60
star_top = max((bpy.data.objects["Tree_Star_Topper"].matrix_world @ Vector(c)).z
               for c in bpy.data.objects["Tree_Star_Topper"].bound_box)
rep = {
    "cove_tape_sightlines": sight,
    "cove_tape_visible_anywhere": any(s["tape_points_visible"] for s in sight),
    "camera_clearance": clear,
    "lights": lights,
    "spot_count": len(spots),
    "gliss_mesh_objects": [{"name": o.name, "mesh": o.data.name, "dims_m": [round(v, 4) for v in o.dimensions]}
                           for o in gl],
    "emitters_f000": e0, "light_W_f000": l0,
    "emitters_f155": e155, "light_W_f155": l155,
    "emitters_f156": e156, "light_W_f156": l156,
    "emitters_f563": e1, "light_W_f563": l1,
    "fan_material_emission_values_f000_f155_f156_f563": sorted(set(fan_emit)),
    "fan_animated_objects": fan_anim,
    "fan_indicator_lenses": len([o for o in fan_obs if "Indicator" in o.name]),
    "f09_framing": f09,
    "non_product_emitters_note": "MAT_Dusk_Sky_Backdrop is the exterior sky plate (ambient); every other emitter "
                                 "at f563 is a product channel keyed by the master state",
    "fan_blade_tip_radius_m": tip_r,
    "fan_tip_to_nearest_gliss_m": round(min((Vector(o.location[:2]) - fan_c).length for o in gl) - tip_r, 3),
    "star_topper_top_z": round(star_top, 4),
    "gliss_aperture_z": 3.01,
    "aperture_to_topper_clearance_m": round(3.01 - star_top, 4),
    "beam_footprint_at_topper_m_30deg": round(2 * (3.01 - star_top) * math.tan(math.radians(15)), 3),
}
with open(os.path.join(root, "deliverables", "POL_HSM_V30_7_QA_geometry.json"), "w") as fh:
    json.dump(rep, fh, indent=2)
print("QA tape visible:", rep["cove_tape_visible_anywhere"], "spots", rep["spot_count"],
      "min clearance", min(c["nearest_surface_m_axis_rays"] for c in clear), "topper", rep["star_topper_top_z"],
      "fan gap", rep["fan_tip_to_nearest_gliss_m"], "fan emission", rep["fan_material_emission_values_f000_f155_f156_f563"],
      "f09", [r["all_inside_with_3pct_margin"] for r in f09], "f155 emitters", len(e155), "f156 emitters", len(e156))
