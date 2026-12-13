"""RAPPID VALVES - Marine Storm Valve - 'THE BACKFLOW CHALLENGE' (15 s, 450 frames @ 30 fps, Cycles).

    blender -b --factory-startup --python scripts/RAPPID_BUILD_01.py
Writes scenes/RAPPID_BLENDER_01.blend and reports/_build_meta.json.

STATUS (see README): exterior reconstructed from the RAPPID_PRODUCT_01 identity sheet only (no manufacturer photo/CAD);
internal mechanism, hinge, seat and flow direction are PROVISIONAL - PENDING MANUFACTURER VERIFICATION.
Scale: normalised model units (1 BU ~ 1 m), not engineering dimensions.
"""
import json
import math
import os
import random

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(ROOT, "scenes", "RAPPID_BLENDER_01.blend")
rnd = random.Random(3)
FPS, F0, F1 = 30, 1, 450

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "RAPPID_BACKFLOW_CHALLENGE"

COLL = {}
for n in ("00_REFERENCE_ASSETS", "01_PRODUCT_MASTER", "02_PRODUCT_EXTERNAL_COMPONENTS", "03_PRODUCT_INTERNAL_COMPONENTS",
          "04_DEMONSTRATION_RIG", "05_FLUID_SIMULATION", "06_SECTIONAL_VISUALIZATION", "07_STUDIO_ENVIRONMENT", "08_LIGHTING",
          "09_CAMERAS", "10_BRANDING", "11_ANIMATION_CONTROLLERS", "12_RENDER_PASSES"):
    c = bpy.data.collections.new(n)
    sc.collection.children.link(c)
    COLL[n] = c
EXT, INT, RIG, FLU, SEC = ("02_PRODUCT_EXTERNAL_COMPONENTS", "03_PRODUCT_INTERNAL_COMPONENTS", "04_DEMONSTRATION_RIG",
                           "05_FLUID_SIMULATION", "06_SECTIONAL_VISUALIZATION")


def link(o, coll):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    COLL[coll].objects.link(o)
    return o


def fcurves(idb):
    ad = idb.animation_data
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves


def interp(idb, kind, easing=None):
    for fc in fcurves(idb):
        for kp in fc.keyframe_points:
            kp.interpolation = kind
            if easing:
                kp.easing = easing


# ------------------------------------------------------------------ materials (brief material library)
def principled(name, col=(0.5, 0.5, 0.5), metal=0.0, rough=0.5, coat=0.0, transmission=0.0, ior=1.45, aniso=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Transmission Weight"].default_value = transmission
    p.inputs["IOR"].default_value = ior
    p.inputs["Anisotropic"].default_value = aniso
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*col, 1)
    return m, p


def add_noise_bump(m, p, scale, strength, rough_var=0.0, coord="Object", stretch=None):
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 10
    src = tc.outputs[coord]
    if stretch:   # anisotropic machining marks: squash noise along one axis
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        nt.links.new(src, mp.inputs["Vector"])
        src = mp.outputs[0]
    nt.links.new(src, nz.inputs["Vector"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = 0.002
    nt.links.new(nz.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    if rough_var:
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = p.inputs["Roughness"].default_value - rough_var
        mr.inputs["To Max"].default_value = p.inputs["Roughness"].default_value + rough_var
        nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], p.inputs["Roughness"])


BLUE_SRGB = (35, 62, 190)          # sampled from RAPPID_PRODUCT_01 (lit elbow ~ (42,74,218)); re-sample from the original photo
BLUE = tuple(((v / 255 + 0.055) / 1.055) ** 2.4 for v in BLUE_SRGB)
MAT = {}
MAT["BLUE"], p = principled("MAT_BLUE_CAST_METAL", BLUE, 0.25, 0.34, coat=0.12)
add_noise_bump(MAT["BLUE"], p, 220, 0.08, 0.03)
MAT["FLANGE"], p = principled("MAT_DARK_FLANGE_METAL", (0.16, 0.17, 0.18), 0.9, 0.36)
add_noise_bump(MAT["FLANGE"], p, 400, 0.04, 0.04)
MAT["SPINDLE"], p = principled("MAT_SPINDLE_METAL", (0.62, 0.62, 0.63), 1.0, 0.23, aniso=0.3)
add_noise_bump(MAT["SPINDLE"], p, 300, 0.05, 0.02, stretch=(60, 60, 1))
MAT["WHEEL"], p = principled("MAT_HANDWHEEL_BLACK", (0.025, 0.025, 0.028), 0.2, 0.43)
add_noise_bump(MAT["WHEEL"], p, 260, 0.03)
MAT["INTERNAL"], p = principled("MAT_INTERNAL_METAL", (0.55, 0.55, 0.56), 0.9, 0.27)
MAT["SEAT"], p = principled("MAT_INTERNAL_SEAT_FACE", (0.72, 0.70, 0.66), 1.0, 0.18)
MAT["CUT"], p = principled("MAT_SECTION_CUT_FACE", (0.50, 0.50, 0.51), 1.0, 0.30)
add_noise_bump(MAT["CUT"], p, 900, 0.03, 0.04, stretch=(1, 1, 80))
MAT["PIPE"], p = principled("MAT_TRANSPARENT_PIPE", (1, 1, 1), 0.0, 0.025, transmission=1.0, ior=1.49)
MAT["WATER"], p = principled("MAT_WATER", (1, 1, 1), 0.0, 0.025, transmission=1.0, ior=1.333)
MAT["TRACER"], p = principled("MAT_FLOW_TRACER", (0.85, 0.9, 0.95), 0.0, 0.35)
MAT["FLOOR"], p = principled("MAT_STUDIO_FLOOR", (0.035, 0.04, 0.05), 0.25, 0.32)
MAT["RIGMETAL"], p = principled("MAT_RIG_SUPPORT_METAL", (0.08, 0.085, 0.09), 0.8, 0.4)

# ------------------------------------------------------------------ mesh helpers
def finish(o, name, m, coll, smooth=True, bevel=0.0):
    o.name = name
    if m:
        o.data.materials.clear()
        o.data.materials.append(m)
    if smooth:
        bpy.ops.object.shade_smooth()
        o.data.shade_smooth()
        if hasattr(o.data, "set_sharp_from_angle"):
            o.data.set_sharp_from_angle(angle=math.radians(35))
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
        o.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL").keep_sharp = True
    return link(o, coll)


def cube(name, size, loc, m, coll, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, m, coll, smooth=False, bevel=bevel)


def cyl(name, r, h, loc, m, coll, rot=(0, 0, 0), verts=64, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    return finish(bpy.context.object, name, m, coll, bevel=bevel)


def torus(name, R, r, loc, m, coll, rot=(0, 0, 0), maj=96, minr=16):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=maj, minor_segments=minr, location=loc, rotation=rot)
    return finish(bpy.context.object, name, m, coll)


def boolean(target, cutter, op="DIFFERENCE", apply=True):
    md = target.modifiers.new(f"BOOL_{cutter.name}", "BOOLEAN")
    md.operation, md.object, md.solver = op, cutter, "EXACT"
    if apply:
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.modifier_apply(modifier=md.name)
    return md


def tmp_cyl(r, h, loc, rot=(0, 0, 0), verts=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    return bpy.context.object


def kill(o):
    bpy.data.objects.remove(o, do_unlink=True)


def flange(name, center, axis, r_out, thick, r_bore, n_holes, pcd_r, hole_r, coll):
    """Flat flange disc with bore and bolt holes. axis: 'X' or 'Z' (face normal)."""
    rot = (0, math.radians(90), 0) if axis == "X" else (0, 0, 0)
    f = cyl(name, r_out, thick, center, MAT["FLANGE"], coll, rot=rot, verts=96)
    b = tmp_cyl(r_bore, thick * 3, center, rot)
    boolean(f, b)
    kill(b)
    for k in range(n_holes):
        a = 2 * math.pi * (k + 0.5) / n_holes
        if axis == "X":
            p = Vector(center) + Vector((0, pcd_r * math.cos(a), pcd_r * math.sin(a)))
        else:
            p = Vector(center) + Vector((pcd_r * math.cos(a), pcd_r * math.sin(a), 0))
        h = tmp_cyl(hole_r, thick * 3, p, rot, 24)
        boolean(f, h)
        kill(h)
    bv = f.modifiers.new("Bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method = 0.002, 2, "ANGLE"
    return f


# ------------------------------------------------------------------ product exterior (normalised proportions from the sheet)
G = dict(body=(0.25, 0.21, 0.19), cavity_x=(-0.095, 0.085), cavity_y=0.075, cavity_z=(-0.08, 0.20),
         port_r=0.05, seat_bore=0.040, neck_r=0.065, h_flange_x=(-0.22, -0.19), h_flange_r=0.15,
         elbow_r=0.065, elbow_bend_c=(0.20, 0.10), elbow_top=0.17, v_flange_r=0.125, bonnet_z=(0.095, 0.13),
         wheel_z=0.585, wheel_R=0.17)
master = bpy.data.objects.new("RAPPID_MARINE_STORM_VALVE", None)
master.empty_display_type, master.empty_display_size = "PLAIN_AXES", 0.4
COLL["01_PRODUCT_MASTER"].objects.link(master)

bx, by, bz = G["body"]
body = cube("MSV_BODY_01", (bx, by, bz), (0, 0, 0), MAT["BLUE"], EXT)
bm = body.modifiers.new("cast_round", "BEVEL")
bm.width, bm.segments = 0.03, 6
bpy.context.view_layer.objects.active = body
bpy.ops.object.modifier_apply(modifier=bm.name)
for o in body.modifiers:
    body.modifiers.remove(o)
cx0, cx1 = G["cavity_x"]
cz0, cz1 = G["cavity_z"]
cav = bpy.data.objects.new("tmp", None)
bpy.ops.mesh.primitive_cube_add(size=1, location=((cx0 + cx1) / 2, 0, (cz0 + cz1) / 2))
cav = bpy.context.object
cav.scale = (cx1 - cx0, 2 * G["cavity_y"], cz1 - cz0)
bpy.ops.object.transform_apply(scale=True)
boolean(body, cav)
kill(cav)
for x0, r in ((cx1, G["seat_bore"]), (cx0, G["port_r"])):        # inlet port (seat bore) and outlet port
    c = tmp_cyl(r, 0.08, (x0 + (0.03 if x0 > 0 else -0.03), 0, 0), (0, math.radians(90), 0))
    boolean(body, c)
    kill(c)
bpy.ops.object.shade_smooth()
body.data.set_sharp_from_angle(angle=math.radians(40))
body.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL").keep_sharp = True

# horizontal neck + flange (horizontal connection axis X)
neck = cyl("MSV_NECK_HORIZONTAL_01", G["neck_r"], 0.085, (-0.155, 0, 0), MAT["BLUE"], EXT, rot=(0, math.radians(90), 0))
b = tmp_cyl(G["port_r"], 0.2, (-0.155, 0, 0), (0, math.radians(90), 0))
boolean(neck, b)
kill(b)
hx0, hx1 = G["h_flange_x"]
fh = flange("MSV_FLANGE_HORIZONTAL_01", ((hx0 + hx1) / 2, 0, 0), "X", G["h_flange_r"], hx1 - hx0, G["port_r"], 8, 0.115, 0.012, EXT)

# elbow: straight from the body, 90 deg bend, vertical rise to the vertical flange
bcx, bcz = G["elbow_bend_c"]
R_b = bcz
pts = [Vector((0.105, 0, 0)), Vector((bcx, 0, 0))]
for i in range(1, 17):
    a = math.pi / 2 * i / 16
    pts.append(Vector((bcx + R_b * math.sin(a), 0, bcz - R_b * math.cos(a))))
pts.append(Vector((bcx + R_b, 0, G["elbow_top"])))
cu = bpy.data.curves.new("MSV_ELBOW_01_path", "CURVE")
cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", G["elbow_r"], 12, False
sp = cu.splines.new("POLY")
sp.points.add(len(pts) - 1)
for pt, v in zip(sp.points, pts):
    pt.co = (*v, 1)
eo = bpy.data.objects.new("MSV_ELBOW_01", cu)
sc.collection.objects.link(eo)
bpy.context.view_layer.objects.active = eo
for o in bpy.context.selected_objects:
    o.select_set(False)
eo.select_set(True)
bpy.ops.object.convert(target="MESH")
eo = bpy.context.object
so = eo.modifiers.new("wall", "SOLIDIFY")
so.thickness, so.offset, so.use_rim = G["elbow_r"] - G["port_r"], -1, True
bpy.ops.object.modifier_apply(modifier=so.name)
finish(eo, "MSV_ELBOW_01", MAT["BLUE"], EXT)
VX = bcx + R_b
fv = flange("MSV_FLANGE_VERTICAL_01", (VX, 0, G["elbow_top"] + 0.0125), "Z", G["v_flange_r"], 0.025, G["port_r"], 8, 0.095, 0.011, EXT)

# bonnet, fasteners, stem housing, spindle, handwheel
z0, z1 = G["bonnet_z"]
bon = cube("MSV_BONNET_01", (0.27, 0.23, z1 - z0), (0, 0, (z0 + z1) / 2), MAT["FLANGE"], EXT, bevel=0.003)
cube("MSV_BONNET_GASKET_01", (0.262, 0.222, 0.004), (0, 0, z0 - 0.001), MAT["FLANGE"], EXT)
fast_pos = [(x, y) for x in (-0.115, 0.115) for y in (-0.085, 0.0, 0.085)] + [(x, y) for x in (-0.05, 0.05) for y in (-0.098, 0.098)]
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0125, depth=0.012, location=(0, 0, 0))
nut_src = bpy.context.object
studs = []
for i, (x, y) in enumerate(fast_pos):
    n = nut_src.copy()
    n.data = nut_src.data.copy()
    n.location = (x, y, z1 + 0.006)
    sc.collection.objects.link(n)
    finish(n, f"MSV_FASTENER_NUT_{i:02d}", MAT["SPINDLE"], EXT, smooth=False, bevel=0.0015)
    studs.append(cyl(f"MSV_FASTENER_STUD_{i:02d}", 0.006, 0.03, (x, y, z1 + 0.012), MAT["SPINDLE"], EXT, verts=16))
kill(nut_src)
cyl("MSV_BODY_DRAIN_PLUG_01", 0.016, 0.012, (0.07, -by / 2 - 0.004, -0.045), MAT["SPINDLE"], EXT, rot=(math.radians(90), 0, 0), verts=6,
    bevel=0.0015)
cube("MSV_STEM_HOUSING_01_COLLAR", (0.13, 0.11, 0.045), (0, 0, z1 + 0.0225), MAT["BLUE"], EXT, bevel=0.012)
for i, (r, za, zb, m) in enumerate(((0.043, 0.175, 0.27, "BLUE"), (0.040, 0.27, 0.36, "SPINDLE"), (0.044, 0.36, 0.46, "BLUE"))):
    cyl(f"MSV_STEM_HOUSING_01_SEC{i + 1}", r, zb - za, (0, 0, (za + zb) / 2), MAT[m], EXT, bevel=0.003)
sp_top = G["wheel_z"] + 0.03
spindle = cyl("MSV_SPINDLE_01", 0.0145, sp_top - 0.105, (0, 0, (sp_top + 0.105) / 2), MAT["SPINDLE"], EXT, verts=32)
wz = G["wheel_z"]
torus("MSV_HANDWHEEL_01_RIM", G["wheel_R"], 0.013, (0, 0, wz), MAT["WHEEL"], EXT)
cyl("MSV_HANDWHEEL_01_HUB", 0.032, 0.04, (0, 0, wz), MAT["WHEEL"], EXT, bevel=0.004)
for k in range(5):
    a = 2 * math.pi * k / 5
    sp_ = cyl(f"MSV_HANDWHEEL_01_SPOKE_{k}", 0.0085, G["wheel_R"] - 0.03, (0, 0, 0), MAT["WHEEL"], EXT, verts=16)
    mid = (G["wheel_R"] + 0.03) / 2
    sp_.location = (mid * math.cos(a), mid * math.sin(a), wz)
    sp_.rotation_euler = (0, math.radians(90), a)
cyl("MSV_HANDWHEEL_01_NUT", 0.017, 0.016, (0, 0, wz + 0.028), MAT["SPINDLE"], EXT, verts=6, bevel=0.0015)

# ------------------------------------------------------------------ provisional internal mechanism (PENDING VERIFICATION)
SEAT_X = cx1                       # inner face of the inlet wall
seat = cyl("MSV_SEAT_01", 0.056, 0.004, (SEAT_X - 0.002, 0, 0), MAT["SEAT"], INT, rot=(0, math.radians(90), 0))
b = tmp_cyl(G["seat_bore"], 0.02, (SEAT_X, 0, 0), (0, math.radians(90), 0))
boolean(seat, b)
kill(b)
HINGE = Vector((0.072, 0, 0.068))
hinge = bpy.data.objects.new("MSV_HINGE_01", None)
hinge.empty_display_type, hinge.empty_display_size = "ARROWS", 0.04
hinge.location = HINGE
hinge.rotation_mode = "XYZ"
COLL[INT].objects.link(hinge)
DISC_T, DISC_R = 0.012, 0.048
disc_c = Vector((SEAT_X - 0.004 - DISC_T / 2, 0, 0))
disc = cyl("MSV_DISC_01", DISC_R, DISC_T, disc_c, MAT["INTERNAL"], INT, rot=(0, math.radians(90), 0), bevel=0.002)
cyl("MSV_DISC_01_BOSS", 0.018, 0.012, disc_c - Vector((DISC_T / 2 + 0.006, 0, 0)), MAT["INTERNAL"], INT, rot=(0, math.radians(90), 0))
arm = cube("MSV_DISC_01_ARM", (0.012, 0.022, HINGE.z - disc_c.z + 0.005), (HINGE.x - 0.004, 0, (HINGE.z + disc_c.z) / 2 + 0.0),
           MAT["INTERNAL"], INT, bevel=0.002)
pin = cyl("MSV_HINGE_01_PIN", 0.0075, 0.13, HINGE, MAT["SPINDLE"], INT, rot=(math.radians(90), 0, 0), verts=24)
for k in (-1, 1):
    cube(f"MSV_HINGE_01_BRACKET_{k}", (0.03, 0.012, 0.03), (HINGE.x + 0.006, k * 0.068, HINGE.z), MAT["INTERNAL"], INT, bevel=0.002)
for o in [disc, arm] + [o for o in bpy.data.objects if o.name == "MSV_DISC_01_BOSS"]:
    mw = o.matrix_world.copy()
    o.parent = hinge
    o.matrix_parent_inverse = hinge.matrix_world.inverted() if False else Matrix.Translation(-HINGE)
cyl("MSV_CLOSING_DEVICE_01", 0.022, 0.03, (0, 0, G["bonnet_z"][0] - 0.004), MAT["INTERNAL"], INT, verts=32)   # spindle tip, raised
DISC_OPEN = 68.0          # provisional travel (deg); replace with manufacturer stop angle

# ------------------------------------------------------------------ section cutter (front half, -Y, below the bonnet top)
SECTION_PARTS = [body, neck, eo, fh, fv, bon] + [o for o in bpy.data.objects if o.name in ("MSV_BONNET_GASKET_01", "MSV_BODY_DRAIN_PLUG_01")
                                               or (o.name.startswith("MSV_FASTENER") and o.location.y < -0.01)]
bpy.ops.mesh.primitive_cube_add(size=1)
cutter = bpy.context.object
cutter.name = "SECTION_CUTTER_01"
cutter.scale = (1.4, 1.0, 0.9)
bpy.ops.object.transform_apply(scale=True)
cutter.data.materials.append(MAT["CUT"])
cutter.display_type = "WIRE"
cutter.hide_render = True
link(cutter, SEC)
CUT_Z = (G["bonnet_z"][1] + 0.002) - 0.45          # box top sits just above the bonnet
for o in SECTION_PARTS:
    md = o.modifiers.new("SECTION", "BOOLEAN")
    md.operation, md.object, md.solver, md.material_mode = "DIFFERENCE", cutter, "EXACT", "TRANSFER"
    o.modifiers.move(len(o.modifiers) - 1, 0)

# ------------------------------------------------------------------ demonstration rig (transparent pipes on the real flange axes)
PIPE_RO, PIPE_RI, WATER_R = 0.058, 0.050, 0.0495
H_LEN, V_LEN = 1.05, 0.62
h_end = hx0 - 0.03 - H_LEN
pipes = []


def glass_tube(name, a, b):
    a, b = Vector(a), Vector(b)
    d = b - a
    o = cyl(name, PIPE_RO, d.length, (a + b) / 2, MAT["PIPE"], RIG, verts=96)
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    i = tmp_cyl(PIPE_RI, d.length + 0.02, (a + b) / 2)
    i.rotation_euler = o.rotation_euler
    bpy.context.view_layer.update()
    boolean(o, i)
    kill(i)
    w = cyl(name.replace("PIPE", "WATER"), WATER_R, d.length - 0.002, (a + b) / 2, MAT["WATER"], FLU, verts=96)
    w.rotation_euler = o.rotation_euler
    return o, w


hp, hw = glass_tube("RIG_HORIZONTAL_PIPE", (hx0 - 0.03, 0, 0), (h_end, 0, 0))
vtop = G["elbow_top"] + 0.025 + 0.03 + V_LEN
vp, vw = glass_tube("RIG_VERTICAL_PIPE", (VX, 0, G["elbow_top"] + 0.025 + 0.03), (VX, 0, vtop))
fa = flange("RIG_FLANGE_ADAPTER_A", (hx0 - 0.015, 0, 0), "X", G["h_flange_r"], 0.03, PIPE_RO, 8, 0.115, 0.012, RIG)
fb = flange("RIG_FLANGE_ADAPTER_B", (VX, 0, G["elbow_top"] + 0.025 + 0.015), "Z", G["v_flange_r"], 0.03, PIPE_RO, 8, 0.095, 0.011, RIG)
for nm, c, ax in (("RIG_PRESSURE_BOUNDARY_A", (h_end - 0.06, 0, 0), "X"), ("RIG_PRESSURE_BOUNDARY_B", (VX, 0, vtop + 0.06), "Z")):
    rot = (0, math.radians(90), 0) if ax == "X" else (0, 0, 0)
    cyl(nm, 0.085, 0.12, c, MAT["RIGMETAL"], RIG, rot=rot, bevel=0.006)
FLOOR_Z = -G["h_flange_r"] - 0.001
for nm, x in (("RIG_SUPPORT_A", -0.62), ("RIG_SUPPORT_B", h_end + 0.08)):
    cube(nm + "_POST", (0.04, 0.04, -FLOOR_Z - PIPE_RO), (x, 0, (FLOOR_Z - PIPE_RO) / 2), MAT["RIGMETAL"], RIG, bevel=0.004)
    cube(nm + "_FOOT", (0.16, 0.16, 0.012), (x, 0, FLOOR_Z + 0.006), MAT["RIGMETAL"], RIG, bevel=0.003)
    torus(nm + "_CLAMP", PIPE_RO + 0.006, 0.006, (x, 0, 0), MAT["RIGMETAL"], RIG, rot=(0, math.radians(90), 0))
for k in (-1, 1):   # vertical pipe stay: off the hero silhouette, behind the pipe (+Y)
    pass
cube("RIG_SUPPORT_B_STAY", (0.03, 0.03, vtop - FLOOR_Z - 0.1), (VX + 0.12, 0.10, (vtop + FLOOR_Z - 0.1) / 2), MAT["RIGMETAL"], RIG, bevel=0.003)
torus("RIG_SUPPORT_B_STAY_CLAMP", PIPE_RO + 0.006, 0.006, (VX, 0, vtop - 0.12), MAT["RIGMETAL"], RIG)
cube("RIG_SUPPORT_B_STAY_ARM", (0.13, 0.016, 0.02), (VX + 0.065, 0.05, vtop - 0.12), MAT["RIGMETAL"], RIG)

# flow domain path (inlet = vertical connection, outlet = horizontal connection - PROVISIONAL DIRECTION)
path = [Vector((VX, 0, vtop)), Vector((VX, 0, G["elbow_top"]))]
for i in range(1, 17):
    a = math.pi / 2 * i / 16
    path.append(Vector((bcx + R_b * math.cos(a), 0, bcz - R_b * math.sin(a))))
path += [Vector((0.125, 0, 0)), Vector((SEAT_X, 0, 0)), Vector((0.045, 0, -0.03)), Vector((-0.045, 0, -0.03)), Vector((cx0, 0, 0)),
         Vector((h_end, 0, 0))]
L = [0.0]
for a, b in zip(path, path[1:]):
    L.append(L[-1] + (b - a).length)
S_SEAT = L[path.index(Vector((SEAT_X, 0, 0)))]
fcu = bpy.data.curves.new("RIG_FLOW_DOMAIN_PATH", "CURVE")
fcu.dimensions = "3D"
spl = fcu.splines.new("POLY")
spl.points.add(len(path) - 1)
for pt, v in zip(spl.points, path):
    pt.co = (*v, 1)
fpath = bpy.data.objects.new("RIG_FLOW_DOMAIN", fcu)
COLL[RIG].objects.link(fpath)
fpath.hide_render = True

# ------------------------------------------------------------------ flow tracers: geometry nodes on the path, driven by two keyed scalars
tr_obj = bpy.data.objects.new("FLOW_TRACERS", bpy.data.meshes.new("FLOW_TRACERS"))
COLL[FLU].objects.link(tr_obj)
ng = bpy.data.node_groups.new("GN_FLOW_TRACERS", "GeometryNodeTree")
ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
for nm, dv in (("Count", 200), ("Spread", 0.026), ("Seat_s", S_SEAT), ("Length", L[-1])):
    s = ng.interface.new_socket(nm, in_out="INPUT", socket_type="NodeSocketInt" if nm == "Count" else "NodeSocketFloat")
    s.default_value = dv
N = ng.nodes
lk = ng.links.new
gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
idx = N.new("GeometryNodeInputIndex")
FLOWCTL = bpy.data.objects.new("FLOW_CONTROLLER", None)       # location.x = forward displacement, location.y = reverse displacement
FLOWCTL.empty_display_type, FLOWCTL.empty_display_size = "PLAIN_AXES", 0.05
COLL["11_ANIMATION_CONTROLLERS"].objects.link(FLOWCTL)
ctl = N.new("GeometryNodeObjectInfo")
ctl.inputs["Object"].default_value = FLOWCTL
ctl_xyz = N.new("ShaderNodeSeparateXYZ")
ng.links.new(ctl.outputs["Location"], ctl_xyz.inputs[0])
D_FWD, D_REV = ctl_xyz.outputs["X"], ctl_xyz.outputs["Y"]


def rnd_val(seed, lo, hi):
    r = N.new("FunctionNodeRandomValue")
    r.data_type = "FLOAT"
    r.inputs["Min"].default_value, r.inputs["Max"].default_value = lo, hi
    r.inputs["Seed"].default_value = seed
    lk(idx.outputs[0], r.inputs["ID"])
    return r.outputs["Value"]


def math_node(op, a, b=None):
    m = N.new("ShaderNodeMath")
    m.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            lk(v, m.inputs[i])
    return m.outputs[0]


s0 = rnd_val(1, 0.0, 1.0)
s0 = math_node("MULTIPLY", s0, gi.outputs["Length"])
s_f = math_node("FLOORED_MODULO", math_node("ADD", s0, D_FWD), gi.outputs["Length"])
s_r = math_node("SUBTRACT", s_f, D_REV)
down = math_node("GREATER_THAN", s_f, gi.outputs["Seat_s"])                       # downstream of the seat
clamped = math_node("MAXIMUM", s_r, math_node("ADD", gi.outputs["Seat_s"], 0.012))  # cannot pass back through the seat
mix = N.new("ShaderNodeMix")
mix.data_type = "FLOAT"
lk(down, mix.inputs["Factor"])
lk(s_r, mix.inputs["A"])
lk(clamped, mix.inputs["B"])
s_fin = math_node("MAXIMUM", mix.outputs["Result"], 0.0)
oi = N.new("GeometryNodeObjectInfo")
oi.inputs["Object"].default_value = fpath
samp = N.new("GeometryNodeSampleCurve")
samp.mode = "LENGTH"
lk(oi.outputs["Geometry"], samp.inputs["Curves"])
lk(s_fin, samp.inputs["Length"])
bin_ = N.new("ShaderNodeVectorMath")
bin_.operation = "CROSS_PRODUCT"
lk(samp.outputs["Tangent"], bin_.inputs[0])
lk(samp.outputs["Normal"], bin_.inputs[1])


def scaled(vec, val):
    v = N.new("ShaderNodeVectorMath")
    v.operation = "SCALE"
    lk(vec, v.inputs[0])
    lk(val, v.inputs["Scale"])
    return v.outputs[0]


ang = rnd_val(2, 0.0, 6.2832)
rad = math_node("MULTIPLY", math_node("SQRT", rnd_val(3, 0.0, 1.0)), gi.outputs["Spread"])
off = N.new("ShaderNodeVectorMath")
off.operation = "ADD"
lk(scaled(samp.outputs["Normal"], math_node("MULTIPLY", math_node("COSINE", ang), rad)), off.inputs[0])
lk(scaled(bin_.outputs[0], math_node("MULTIPLY", math_node("SINE", ang), rad)), off.inputs[1])
pos = N.new("ShaderNodeVectorMath")
pos.operation = "ADD"
lk(samp.outputs["Position"], pos.inputs[0])
lk(off.outputs[0], pos.inputs[1])
# disc keep-out: in the disc's closed frame, any tracer inside the disc volume is pushed to its downstream face
hi = N.new("GeometryNodeObjectInfo")
hi.inputs["Object"].default_value = hinge
to_closed = N.new("ShaderNodeVectorRotate")
to_closed.rotation_type, to_closed.invert = "EULER_XYZ", True
lk(pos.outputs[0], to_closed.inputs["Vector"])
lk(hi.outputs["Location"], to_closed.inputs["Center"])
lk(hi.outputs["Rotation"], to_closed.inputs["Rotation"])
lc = N.new("ShaderNodeSeparateXYZ")
lk(to_closed.outputs[0], lc.inputs[0])
KEEP_M = 0.0035
DISC_DN = disc_c.x - DISC_T / 2 - KEEP_M
r_yz = math_node("SQRT", math_node("ADD", math_node("MULTIPLY", lc.outputs["Y"], lc.outputs["Y"]),
                                   math_node("MULTIPLY", lc.outputs["Z"], lc.outputs["Z"])))
DISC_UP = disc_c.x + DISC_T / 2 + KEEP_M          # upstream face + margin (fluid on the inlet side is pushed back, never through)
inside = math_node("MULTIPLY", math_node("MULTIPLY", math_node("LESS_THAN", r_yz, DISC_R + KEEP_M),
                                         math_node("GREATER_THAN", lc.outputs["X"], DISC_DN - 0.012)),
                   math_node("LESS_THAN", lc.outputs["X"], DISC_UP))
mxx = N.new("ShaderNodeMix")
mxx.data_type = "FLOAT"
lk(inside, mxx.inputs["Factor"])
lk(lc.outputs["X"], mxx.inputs["A"])
# extra depth where the hub boss (r < 18 mm, 12 mm deep) and the hinge arm (|y| < 11 mm, above centre, 7 mm deep) stand proud
boss = math_node("MULTIPLY", math_node("LESS_THAN", r_yz, 0.018 + KEEP_M), 0.012)
armz = math_node("MULTIPLY", math_node("MULTIPLY", math_node("LESS_THAN", math_node("ABSOLUTE", lc.outputs["Y"]), 0.011 + KEEP_M),
                                       math_node("GREATER_THAN", lc.outputs["Z"], -KEEP_M)), 0.007)
target_x = math_node("SUBTRACT", DISC_DN, math_node("MAXIMUM", boss, armz))
side = N.new("ShaderNodeMix")                     # nearer face: upstream side of the disc centre -> upstream face
side.data_type = "FLOAT"
lk(math_node("GREATER_THAN", lc.outputs["X"], disc_c.x), side.inputs["Factor"])
lk(target_x, side.inputs["A"])
side.inputs["B"].default_value = DISC_UP
lk(side.outputs["Result"], mxx.inputs["B"])
cmb = N.new("ShaderNodeCombineXYZ")
lk(mxx.outputs["Result"], cmb.inputs["X"])
lk(lc.outputs["Y"], cmb.inputs["Y"])
lk(lc.outputs["Z"], cmb.inputs["Z"])
back = N.new("ShaderNodeVectorRotate")
back.rotation_type = "EULER_XYZ"
lk(cmb.outputs[0], back.inputs["Vector"])
lk(hi.outputs["Location"], back.inputs["Center"])
lk(hi.outputs["Rotation"], back.inputs["Rotation"])
pts_n = N.new("GeometryNodePoints")
lk(gi.outputs["Count"], pts_n.inputs["Count"])
lk(back.outputs[0], pts_n.inputs["Position"])
pts_n.inputs["Radius"].default_value = 0.003
ico = N.new("GeometryNodeMeshIcoSphere")
ico.inputs["Radius"].default_value = 0.0024
ico.inputs["Subdivisions"].default_value = 2
inst = N.new("GeometryNodeInstanceOnPoints")
lk(pts_n.outputs[0], inst.inputs["Points"])
lk(ico.outputs[0], inst.inputs["Instance"])
smat = N.new("GeometryNodeSetMaterial")
smat.inputs["Material"].default_value = MAT["TRACER"]
lk(inst.outputs[0], smat.inputs["Geometry"])
lk(smat.outputs[0], go.inputs[0])
gn = tr_obj.modifiers.new("FLOW", "NODES")
gn.node_group = ng
SOCK = {it.name: it.identifier for it in ng.interface.items_tree if getattr(it, "in_out", "") == "INPUT"}

# ------------------------------------------------------------------ timeline: flow kinematics, disc, section, visibility
# forward speed (model m/s); flow starts with the disc opening after the section reveal (131-150)
V_FWD = 0.30
VEL = {1: 0, 131: 0, 150: V_FWD, 181: V_FWD, 240: 0.0}          # forward phase, then decelerates to zero by 240
REV = {240: 0.0, 270: 0.10, 300: 0.05, 315: 0.0}                 # reverse through-flow, arrested when the disc seats (315)


def integrate(table, f):
    ks = sorted(table)
    d = 0.0
    for a, b in zip(ks, ks[1:]):
        if f <= a:
            break
        fb_ = min(f, b)
        va, vb = table[a], table[b]
        vm = va + (vb - va) * ((fb_ - a) / (b - a))
        d += (va + vm) / 2 * (fb_ - a) / FPS
    return d


for f in range(F0, F1 + 1):
    FLOWCTL.location = (integrate(VEL, f), integrate(REV, min(f, 315)) if f > 240 else 0.0, 0.0)
    FLOWCTL.keyframe_insert("location", frame=f)
for fc in fcurves(FLOWCTL):
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"

DISC_KEYS = [(1, 0.0), (131, 0.0), (150, DISC_OPEN), (181, DISC_OPEN), (240, 36.0), (271, 22.0), (315, 0.0), (450, 0.0)]
for f, a in DISC_KEYS:
    hinge.rotation_euler.y = math.radians(a)
    hinge.keyframe_insert("rotation_euler", frame=f, index=1)
interp(hinge, "BEZIER")
for fc in fcurves(hinge):
    for kp in fc.keyframe_points:
        kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"

CUT_IN, CUT_OUT = -0.5 - 0.6, -0.5      # box centre y: fully clear vs. front face at y = 0
for f, y in ((1, CUT_IN), (110, CUT_IN), (111, CUT_IN + 0.12), (130, CUT_OUT), (360, CUT_OUT), (361, CUT_IN)):
    cutter.location = (0, y, CUT_Z + 0.45)
    cutter.keyframe_insert("location", frame=f)
interp(cutter, "BEZIER")
for fc in fcurves(cutter):
    for kp in fc.keyframe_points:
        if kp.co[0] in (110, 360):
            kp.interpolation = "CONSTANT"

rig_objs = [o for o in bpy.data.objects if o.name.startswith("RIG_") and o.type == "MESH"] + [vw, hw, tr_obj]
for o in rig_objs:
    for f, v in ((1, True), (90, True), (91, False), (360, False), (361, True)):
        o.hide_render = v
        o.keyframe_insert("hide_render", frame=f)
    interp(o, "CONSTANT")

# ------------------------------------------------------------------ studio
st = "07_STUDIO_ENVIRONMENT"
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, FLOOR_Z))
finish(bpy.context.object, "STUDIO_FLOOR", MAT["FLOOR"], st, smooth=False)
bg = bpy.data.materials.new("MAT_STUDIO_BACKDROP_GRADIENT")
bg.use_nodes = True
nt = bg.node_tree
pb = nt.nodes["Principled BSDF"]
pb.inputs["Roughness"].default_value = 0.9
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.010, 0.016, 0.035, 1)     # dark navy (low)
ramp.color_ramp.elements[1].color = (0.030, 0.032, 0.036, 1)     # graphite (high)
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], pb.inputs["Base Color"])
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 6, 3), rotation=(math.radians(90), 0, 0))
bd = bpy.context.object
bd.scale = (30, 10, 1)
bpy.ops.object.transform_apply(scale=True)
finish(bd, "STUDIO_BACKDROP", bg, st, smooth=False)
world = bpy.data.worlds.new("WORLD_STUDIO")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.012, 0.016, 0.026, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6

# ------------------------------------------------------------------ lighting (brief positions, scaled powers)
K = {5600: (1.0, 0.95, 0.90), 6500: (0.97, 0.98, 1.0), 7500: (0.90, 0.93, 1.0)}


def area(name, loc, power, col, size, size_y=None, target=(0, 0, 0.1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color, ld.size = power, col, size
    if size_y:
        ld.shape, ld.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new(name, ld)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    COLL["08_LIGHTING"].objects.link(o)
    return o


area("LIGHT_KEY_01", (3, -4, 5), 900, K[5600], 2.2)
area("LIGHT_FILL_01", (-4, -2, 3), 320, K[6500], 3.0)
area("LIGHT_RIM_01", (2, 4, 4), 650, K[7500], 1.6)
area("LIGHT_TOP_STRIP_01", (0, 0, 6), 520, K[6500], 0.6, 4.0)
area("LIGHT_MACRO_01", (0.25, -0.9, 0.35), 6, K[6500], 0.25, target=(0.03, 0, 0.0))

# ------------------------------------------------------------------ cameras
for nm, p in (("TARGET_PRODUCT_CENTRE", (0.03, 0, 0.21)), ("TARGET_HANDWHEEL", (0, 0, G["wheel_z"])), ("TARGET_FLANGE", (hx0, 0, 0)),
              ("TARGET_INTERNAL_DISC", (0.055, 0, 0.012)), ("TARGET_FINAL_HERO", (0.02, 0, 0.17)), ("TARGET_RIG", (-0.40, 0, 0.30))):
    e = bpy.data.objects.new(nm, None)
    e.empty_display_type, e.empty_display_size, e.location = "SPHERE", 0.03, p
    COLL["11_ANIMATION_CONTROLLERS"].objects.link(e)
TGT = {o.name: o for o in COLL["11_ANIMATION_CONTROLLERS"].objects}
CAMS = {}


def camera(name, lens, fstop, target, focus):
    cd = bpy.data.cameras.new(name)
    cd.lens, cd.sensor_width, cd.sensor_fit = lens, 36.0, "HORIZONTAL"
    cd.clip_start, cd.clip_end = 0.01, 100
    cd.dof.use_dof, cd.dof.aperture_fstop, cd.dof.focus_object = True, fstop, TGT[focus]
    c = bpy.data.objects.new(name, cd)
    COLL["09_CAMERAS"].objects.link(c)
    tt = c.constraints.new("TRACK_TO")
    tt.target, tt.track_axis, tt.up_axis = TGT[target], "TRACK_NEGATIVE_Z", "UP_Y"
    CAMS[name] = c
    return c


def sph(az, el, d, tgt):
    a, e = math.radians(az), math.radians(el)
    return Vector(tgt) + d * Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


# SHOT_01 hero: three-quarter from front-left (horizontal flange toward camera-left), 15 deg orbit + dolly
c1 = camera("CAM_01_HERO", 70, 5.6, "TARGET_PRODUCT_CENTRE", "TARGET_PRODUCT_CENTRE")
pc = TGT["TARGET_PRODUCT_CENTRE"].location
for f, az, d in ((1, -128.0, 3.35), (90, -113.0, 3.1)):
    c1.location = sph(az, 11, d, pc)
    c1.keyframe_insert("location", frame=f)
# SHOT_02 rig: medium-wide frontal, slow dolly toward the valve chamber
c2 = camera("CAM_02_RIG", 50, 8.0, "TARGET_RIG", "TARGET_PRODUCT_CENTRE")
for f, d in ((91, 4.1), (180, 3.6)):
    c2.location = sph(-90, 7, d, TGT["TARGET_RIG"].location)
    c2.keyframe_insert("location", frame=f)
# SHOT_03 pressure: sectional view, restrained lateral track (+X), along the same frontal axis
c3 = camera("CAM_03_PRESSURE", 65, 8.0, "TARGET_INTERNAL_DISC", "TARGET_INTERNAL_DISC")
for f, x in ((181, -0.06), (270, 0.10)):
    c3.location = Vector((x, -1.55, 0.16))
    c3.keyframe_insert("location", frame=f)
# SHOT_04 macro disc: 100 mm, minimal push
c4 = camera("CAM_04_DISC_MACRO", 100, 11.0, "TARGET_INTERNAL_DISC", "TARGET_INTERNAL_DISC")
for f, d in ((271, 0.95), (360, 0.88)):
    c4.location = sph(-132, 8, d, TGT["TARGET_INTERNAL_DISC"].location)
    c4.keyframe_insert("location", frame=f)
# SHOT_05 brand hero: product left of centre (camera aims right of the product), very subtle dolly
c5 = camera("CAM_05_FINAL", 85, 7.1, "TARGET_FINAL_HERO", "TARGET_FINAL_HERO")
TGT["TARGET_FINAL_HERO"].location = (0.02, 0, 0.17)
aimr = bpy.data.objects.new("TARGET_FINAL_FRAMING", None)
aimr.empty_display_size = 0.03
COLL["11_ANIMATION_CONTROLLERS"].objects.link(aimr)
c5.constraints[0].target = aimr
for f, d in ((361, 3.9), (450, 3.75)):
    p = sph(-122, 9, d, TGT["TARGET_FINAL_HERO"].location)
    c5.location = p
    c5.keyframe_insert("location", frame=f)
    right = Vector((math.cos(math.radians(-122 + 90)), math.sin(math.radians(-122 + 90)), 0))
    aimr.location = TGT["TARGET_FINAL_HERO"].location + right * 0.42 * (d / 3.9)
    aimr.keyframe_insert("location", frame=f)
for c in CAMS.values():
    interp(c, "BEZIER")
for o in (aimr,):
    interp(o, "BEZIER")
SHOTS = [("SHOT_01", "PRECISION_REVEALED", 1, 90, "CAM_01_HERO"), ("SHOT_02", "FORWARD_FLOW", 91, 180, "CAM_02_RIG"),
         ("SHOT_03", "THE_BACKFLOW_CHALLENGE", 181, 270, "CAM_03_PRESSURE"),
         ("SHOT_04", "AUTOMATIC_PROTECTION", 271, 360, "CAM_04_DISC_MACRO"), ("SHOT_05", "RAPPID_BRAND_HERO", 361, 450, "CAM_05_FINAL")]
for sid, nm, a, b, cn in SHOTS:
    m = sc.timeline_markers.new(f"{sid}_{nm}", frame=a)
    m.camera = CAMS[cn]
sc.camera = CAMS["CAM_01_HERO"]

# ------------------------------------------------------------------ branding end slate (logo artwork NOT supplied -> marked placeholder)
BR = "10_BRANDING"
slate = bpy.data.objects.new("BRAND_SLATE_ROOT", None)
COLL[BR].objects.link(slate)
slate.parent = c5
SLATE_D = 3.8                             # on CAM_05's focus plane so DOF keeps the type sharp
slate.location = (0.105 * SLATE_D, 0.0, -SLATE_D)
slate.scale = (SLATE_D,) * 3
txt_m = bpy.data.materials.new("MAT_BRAND_TEXT")
txt_m.use_nodes = True
nt = txt_m.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
em = nt.nodes.new("ShaderNodeEmission")
em.inputs["Color"].default_value = (0.92, 0.93, 0.95, 1)
tr = nt.nodes.new("ShaderNodeBsdfTransparent")
mx = nt.nodes.new("ShaderNodeMixShader")
mx.name = "BRAND_FADE"
mx.inputs[0].default_value = 0.0
nt.links.new(tr.outputs[0], mx.inputs[1])
nt.links.new(em.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs[0])
for f, v in ((1, 0.0), (391, 0.0), (412, 1.0), (450, 1.0)):
    mx.inputs[0].default_value = v
    mx.inputs[0].keyframe_insert("default_value", frame=f)


def text(name, body, size, loc, font="/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", spacing=1.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    cu.space_character = spacing
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    o = bpy.data.objects.new(name, cu)
    o.data.materials.append(txt_m)
    COLL[BR].objects.link(o)
    o.parent = slate
    o.location = loc
    return o


# logo placeholder: a framed box reserved for the official artwork (import RAPPID_LOGO_01 here; never redraw it)
frame_w, frame_h = 0.16, 0.06
for nm, sz, lc in (("T", (frame_w, 0.0012, 1), (0, frame_h / 2)), ("B", (frame_w, 0.0012, 1), (0, -frame_h / 2)),
                   ("L", (0.0012, frame_h, 1), (-frame_w / 2, 0)), ("R", (0.0012, frame_h, 1), (frame_w / 2, 0))):
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.object
    o.name = f"BRAND_LOGO_PLACEHOLDER_FRAME_{nm}"
    o.scale = sz
    o.data.materials.append(txt_m)
    link(o, BR)
    o.parent = slate
    o.location = (lc[0], lc[1] + 0.035, 0)
text("BRAND_LOGO_PLACEHOLDER_LABEL", "RAPPID VALVES\nOFFICIAL LOGO ARTWORK PENDING", 0.0085, (0, 0.035, 0),
     "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf")
text("BRAND_TAGLINE", "ENGINEERED TO PREVENT BACKFLOW.", 0.0085, (0, -0.02, 0), spacing=1.15)

# ------------------------------------------------------------------ render settings (previs defaults; see render script for overrides)
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples, sc.cycles.preview_samples = 256, 32
sc.cycles.use_adaptive_sampling, sc.cycles.adaptive_threshold = True, 0.01
sc.cycles.use_denoising = True
sc.cycles.max_bounces, sc.cycles.transmission_bounces, sc.cycles.glossy_bounces = 16, 12, 6
sc.cycles.transparent_max_bounces = 16
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 0.35
sc.render.fps, sc.frame_start, sc.frame_end = FPS, F0, F1
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 3840, 2160, 100
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure, sc.view_settings.gamma = 0.0, 1.0
sc.render.image_settings.file_format = "OPEN_EXR"
sc.render.filepath = "//../renders/final/RAPPID_####"
sc.unit_settings.system = "METRIC"
vl = sc.view_layers[0]
vl.use_pass_z = vl.use_pass_normal = True
COLL["12_RENDER_PASSES"]["note"] = "Passes enabled on ViewLayer: Combined, Z, Normal, Denoising data"

ref = bpy.data.objects.new("REF_RAPPID_PRODUCT_01", None)
ref.empty_display_type, ref.empty_display_size = "IMAGE", 1.2
ref.data = bpy.data.images.load(os.path.join(ROOT, "reference", "RAPPID_PRODUCT_01_identity_sheet.webp"))
ref.location, ref.rotation_euler = (0, 1.5, 0.5), (math.radians(90), 0, 0)
ref.hide_render = True
COLL["00_REFERENCE_ASSETS"].objects.link(ref)

# parent everything product-side to the master (origin = body centre)
for coll in (EXT, INT):
    for o in COLL[coll].objects:
        if o.parent is None:
            o.parent = master
bpy.context.view_layer.update()

meta = dict(path=[list(v) for v in path], path_lengths=L, seat_s=S_SEAT, disc_keys=DISC_KEYS, disc_open_deg=DISC_OPEN,
            hinge=list(HINGE), vel=VEL, rev=REV, shots=SHOTS, floor_z=FLOOR_Z, blue_srgb=BLUE_SRGB, geometry=G,
            tracer_sockets=SOCK)
json.dump(meta, open(os.path.join(ROOT, "reports", "_build_meta.json"), "w"), indent=1, default=list)
sc.frame_set(1)
bpy.ops.file.make_paths_relative()
os.makedirs(os.path.dirname(BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED", BLEND)
