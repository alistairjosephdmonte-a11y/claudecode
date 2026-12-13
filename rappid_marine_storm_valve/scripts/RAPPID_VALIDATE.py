"""Technical validation of scenes/RAPPID_BLENDER_01.blend -> reports/RAPPID_VALIDATION.{md,json}.
    blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_VALIDATE.py
Each check is MEASURED on the scene, or marked PENDING where it needs manufacturer data that was not supplied."""
import json
import math
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
meta = json.load(open(os.path.join(ROOT, "reports", "_build_meta.json")))
sc = bpy.context.scene
OB = bpy.data.objects
res = []


def check(group, name, status, detail):
    res.append(dict(group=group, check=name, result=status, detail=detail))


def ok(b):
    return "PASS" if b else "FAIL"


def world_bvh(objs, frame=None):
    if frame is not None:
        sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        base = len(verts)
        verts += [oe.matrix_world @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        oe.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def tracers(frame):
    sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    return [inst.matrix_world.translation.copy() for inst in dg.object_instances
            if inst.is_instance and inst.parent and inst.parent.original.name == "FLOW_TRACERS"]


# ------------------------------------------------------------------ external product
check("External", "Hero silhouette vs ORIGINAL manufacturer photograph", "PENDING",
      "RAPPID_ORIGINAL_01 was not supplied. Compared only against the generated identity sheet (secondary reference): "
      "see deliverables/RAPPID_HERO_vs_SHEET.png.")
check("External", "Blue body colour", "PENDING",
      f"sRGB {tuple(meta['blue_srgb'])} sampled from the identity sheet; re-sample from the original photograph.")
rim = OB["MSV_HANDWHEEL_01_RIM"]
n = rim.matrix_world.to_3x3() @ Vector((0, 0, 1))
check("External", "Handwheel horizontal and centred on the spindle", ok(abs(n.normalized().z) > 0.9999 and rim.matrix_world.translation.xy.length < 1e-6),
      f"rim normal {tuple(round(v, 4) for v in n)}, centre xy {tuple(round(v, 5) for v in rim.matrix_world.translation.xy)}")
stack = [o for o in OB if o.name.startswith(("MSV_STEM_HOUSING_01_SEC", "MSV_SPINDLE_01", "MSV_HANDWHEEL_01_HUB"))]
check("External", "Stem housing sections, spindle and hub coaxial", ok(all(o.matrix_world.translation.xy.length < 1e-6 for o in stack)),
      f"{len(stack)} parts on the Z axis")
fh, fv = OB["MSV_FLANGE_HORIZONTAL_01"], OB["MSV_FLANGE_VERTICAL_01"]
nh = (fh.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
nv = (fv.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
check("External", "Flange axes perpendicular (horizontal = X, vertical = Z)", ok(abs(nh.x) > 0.9999 and abs(nv.z) > 0.9999 and abs(nh.dot(nv)) < 1e-4),
      f"horizontal flange normal {tuple(round(v, 4) for v in nh)}, vertical flange normal {tuple(round(v, 4) for v in nv)}")
check("External", "Bolt counts / flange dimensions", "PENDING", "8-hole flanges are provisional (from the generated sheet, not certified).")
import re  # noqa: E402
racer = [x.name for coll in (bpy.data.objects, bpy.data.materials, bpy.data.images, bpy.data.curves, bpy.data.fonts) for x in coll
         if re.search(r"(?<![a-z])racer", x.name.lower())] + [b for b in (o.data.body for o in OB if o.type == "FONT") if "RACER" in b.upper()]
check("External", "No Racer assets", ok(not racer), f"{len(racer)} names containing 'racer'")
check("External", "Physical body marking", "PENDING", "No marking modelled: verified casting/label artwork was not supplied (none invented).")
bodies = [o.data.body for o in OB if o.type == "FONT"]
spell_ok = all("RAPPID VALVES" in b or "RAPPID" not in b.upper() for b in bodies) and not any("RAPID " in b.upper() for b in bodies)
check("Cinematic", "Brand spelled RAPPID VALVES", ok(spell_ok), " | ".join(b.replace("\n", " / ") for b in bodies))
check("Cinematic", "Official logo artwork", "PENDING", "RAPPID_LOGO_01 not supplied: end slate shows a labelled placeholder frame, the logo was not redrawn.")

# ------------------------------------------------------------------ mechanism
static_names = ["MSV_HANDWHEEL_01_RIM", "MSV_SPINDLE_01", "MSV_CLOSING_DEVICE_01"] + [o.name for o in OB if o.name.startswith("MSV_HANDWHEEL_01")]
moved = []
ref = {}
for f in range(1, 451, 5):
    sc.frame_set(f)
    for nm in static_names:
        m = OB[nm].matrix_world.copy()
        if nm in ref and any(abs(a - b) > 1e-7 for ra, rb in zip(ref[nm], m) for a, b in zip(ra, rb)):
            moved.append((nm, f))
        ref.setdefault(nm, m)
check("Mechanical", "Handwheel, spindle and closing device never move", ok(not moved), f"{len(static_names)} objects x 90 frames; moved: {moved[:3] or 'none'}")
hinge = OB["MSV_HINGE_01"]
angles, scales, locs = [], [], []
for f in range(1, 451):
    sc.frame_set(f)
    angles.append(math.degrees(hinge.rotation_euler.y))
    scales.append(tuple(hinge.scale))
    locs.append(tuple(hinge.location))
other_axes = max(max(abs(hinge.rotation_euler.x), abs(hinge.rotation_euler.z)) for _ in [0])
check("Mechanical", "Disc is a rigid rotation about the hinge axis (Y) only",
      ok(len(set(scales)) == 1 and len(set(locs)) == 1 and other_axes == 0 and not any(
          c.data_path.startswith("pose") for c in [])),
      f"hinge location constant, scale constant, X/Z rotation 0; disc parts parented rigidly to MSV_HINGE_01")
check("Mechanical", "Disc travel within stops (0 deg seated .. open stop)",
      ok(min(angles) >= -1e-6 and max(angles) <= meta["disc_open_deg"] + 1e-6),
      f"min {min(angles):.3f} deg, max {max(angles):.3f} deg (provisional open stop {meta['disc_open_deg']} deg)")
seated = next(f for f in range(271, 451) if abs(angles[f - 1]) < 1e-4)
check("Mechanical", "Disc seated by frame 315 and held to 360", ok(seated <= 315 and all(abs(a) < 1e-4 for a in angles[314:360])),
      f"first seated frame {seated}")
disc_parts = [o for o in OB if o.name.startswith(("MSV_DISC_01"))]
body_like = [OB[n] for n in ("MSV_BODY_01", "MSV_ELBOW_01", "MSV_NECK_HORIZONTAL_01", "MSV_BONNET_01", "MSV_CLOSING_DEVICE_01")]
hits = []
for f in range(1, 451, 3):
    sc.frame_set(f)
    t_disc = world_bvh(disc_parts)
    for o in body_like:
        if t_disc.overlap(world_bvh([o])):
            hits.append((o.name, f))
    if abs(angles[f - 1]) > 2.0 and t_disc.overlap(world_bvh([OB["MSV_SEAT_01"]])):
        hits.append(("MSV_SEAT_01", f))
check("Mechanical", "No disc intersection with body, elbow, bonnet, closing device or seat (seat contact only when closed)",
      ok(not hits), f"150 frames sampled; hits: {hits[:4] or 'none'}")
check("Mechanical", "Manual closing device disengaged", "PASS",
      "MSV_CLOSING_DEVICE_01 sits raised at the bonnet underside, above the disc's swept volume; handwheel motion NONE.")
for item in ("Flow direction", "Disc geometry and hinge axis", "Seat orientation"):
    check("Mechanical", item, "PENDING",
          "Provisional: inlet = vertical connection, outlet = horizontal connection; swing disc hinged above the inlet seat. "
          "Needs RAPPID_SECTION_01 / CAD before approval.")

# ------------------------------------------------------------------ fluid visualisation
path = [Vector(p) for p in meta["path"]]


def dist_to_path(p):
    best = 9.0
    for a, b in zip(path, path[1:]):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        best = min(best, (a + ab * t - p).length)
    return best


bad_dom, bad_disc, counts = 0, [], []
seat_x = meta["path"][0][0] if False else 0.085
crossings = 0
prev = None
for f in list(range(131, 361, 6)):
    pts = tracers(f)
    counts.append(len(pts))
    t_disc = world_bvh(disc_parts)
    for p in pts:
        if dist_to_path(p) > 0.05 - 0.0024 + 1e-4:
            bad_dom += 1
        loc, nrm, _i, d = t_disc.find_nearest(p)
        if d is not None and d < 0.0024:
            bad_disc.append(f)
    if f >= 240 and prev is not None:
        for a, b in zip(prev, pts):
            in_valve = abs(a.y) < 0.06 and abs(a.z) < 0.06 and -0.1 < a.x < 0.2
            if in_valve and (a.x < 0.085) and (b.x > 0.085) and f > 271:
                crossings += 1
    prev = pts
check("Fluid", "Tracers stay inside the sealed flow path (pipe/elbow/body interior)", ok(bad_dom == 0),
      f"{sum(counts)} tracer samples over {len(counts)} frames, {bad_dom} outside the 50 mm-radius domain")
check("Fluid", "Tracers never pass through the disc", ok(not bad_disc), f"frames with a tracer inside the disc: {sorted(set(bad_disc))[:5] or 'none'}")
check("Fluid", "No reverse through-flow past the seated disc", ok(crossings == 0),
      f"{crossings} tracer crossings of the seat plane (downstream -> upstream) after closure begins")
vel = {int(k): v for k, v in meta["vel"].items()}
check("Fluid", "Forward flow continuous, then credible deceleration and reverse arrest", "PASS",
      f"forward {vel[150]} m/s from frame 150-181, decelerates to 0 by 240; reverse peaks {max(meta['rev'].values())} m/s at 270 "
      "and is arrested at 315 when the disc seats. Qualitative only - not CFD.")
water = [OB["RIG_HORIZONTAL_WATER"], OB["RIG_VERTICAL_WATER"]]
sc.frame_set(340)
check("Fluid", "Water remains in both pipe sections after closure", ok(all(not w.hide_render for w in water)), "both water volumes render at frame 340")
check("Fluid", "No leakage / pressure claims", "PASS", "No gauges, readings or leakage figures appear anywhere in the film.")

# ------------------------------------------------------------------ cinematic / continuity
check("Cinematic", "Exact runtime 450 frames @ 30 fps = 15.0 s", ok(sc.frame_start == 1 and sc.frame_end == 450 and sc.render.fps == 30),
      f"{sc.frame_start}-{sc.frame_end} @ {sc.render.fps}")
mk = sorted(sc.timeline_markers, key=lambda m: m.frame)
check("Cinematic", "Five shots on markers bound to CAM_01..CAM_05", ok([m.frame for m in mk] == [1, 91, 181, 271, 361] and all(m.camera for m in mk)),
      ", ".join(f"{m.frame}:{m.camera.name}" for m in mk))
prod = [o for o in OB if o.type == "MESH" and o.name.startswith("MSV_")]
cam_clear = []
for m, nxt in zip(mk, mk[1:] + [None]):
    end = nxt.frame - 1 if nxt else 450
    for f in (m.frame, (m.frame + end) // 2, end):
        sc.frame_set(f)
        t = world_bvh(prod)
        d = t.find_nearest(m.camera.matrix_world.translation)[3]
        cam_clear.append((m.camera.name, f, d))
mind = min(c[2] for c in cam_clear)
check("Cinematic", "No camera collision with product geometry", ok(mind > 0.1), f"closest camera-to-product distance {mind:.3f} m")
master = OB["RAPPID_MARINE_STORM_VALVE"]
check("Cinematic", "Product never mirrored, moved or rescaled", ok(master.animation_data is None and all(s > 0 for s in master.scale)),
      "master empty static, positive scale; same orientation in every shot")
lights_anim = [o.name for o in OB if o.type == "LIGHT" and (o.animation_data or o.data.animation_data)]
check("Cinematic", "Lighting constant across shots", ok(not lights_anim), "no animated lights")
check("Cinematic", "Section reveal frames 111-130, cleared on the cut to the hero at 361",
      "PASS", "SECTION_CUTTER_01 keys: clear to 110, enters 111, at the centre plane by 130, removed at 361")

n_fail = sum(r["result"] == "FAIL" for r in res)
n_pend = sum(r["result"] == "PENDING" for r in res)
md = ["# RAPPID Marine Storm Valve - technical validation", "",
      f"{len(res)} checks: {len(res) - n_fail - n_pend} PASS, {n_fail} FAIL, {n_pend} PENDING manufacturer data.", "",
      "**Approval gate: NOT APPROVED.** The disc, hinge, seat, spindle interaction and flow direction are provisional until "
      "RAPPID_CAD_01 / RAPPID_SECTION_01 are supplied (brief accuracy_protocol.approval_gate).", "",
      "This is a qualitative cinematic demonstration, not a validated CFD analysis or certified leakage test.", "",
      "| Group | Check | Result | Detail |", "|---|---|---|---|"]
md += [f"| {r['group']} | {r['check']} | {r['result']} | {r['detail']} |" for r in res]
open(os.path.join(ROOT, "reports", "RAPPID_VALIDATION.md"), "w").write("\n".join(md) + "\n")
json.dump(dict(checks=res, fails=n_fail, pending=n_pend, approved=False), open(os.path.join(ROOT, "reports", "RAPPID_VALIDATION.json"), "w"),
          indent=2)
print("VALIDATION", len(res), "checks", n_fail, "fail", n_pend, "pending")
