"""POL Kerala Film 02 V21.4: metric camera, product and lighting previz scene.

    blender -b --factory-startup --python scripts/build_previz.py

Writes scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend and deliverables/POL_KERALA_V21_4_CAMERA_AND_LIGHT_STATE.json.
Metres, +X screen-right looking from the gate to the house, +Y from the gate toward the house, +Z up.
Frames in this file are DISPLAYED zero-based frames; Blender frame = displayed + 1 everywhere (bf()).
No measured dimensions were supplied: every size is a proportion estimate from the V21.2 storyboard and is listed
in the JSON "assumptions_unverified".
"""

import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_BLEND = os.path.join(ROOT, "scenes", "POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend")
OUT_JSON = os.path.join(ROOT, "deliverables", "POL_KERALA_V21_4_CAMERA_AND_LIGHT_STATE.json")

FPS = 24
F_OFF, F_ON = 167, 168
NARR_END = 515
LAST = 575


def bf(f):
    return f + 1


PLINTH = 0.45                       # veranda floor height above drive
VER_FRONT, DOOR_WALL = 16.0, 18.5   # veranda edge, door wall
HOUSE_X = 6.0
LOWER_EAVE_Z = PLINTH + 3.0
UPPER_X, UPPER_Y0, UPPER_Y1 = 3.8, 19.5, 27.0
UPPER_EAVE_Z = 6.6
PILLAR_X = (-4.5, -1.5, 1.5, 4.5)
PILLAR_Y = 16.25
GATE_X, GATE_Y = 2.10, 0.0
PIER_H = 1.45
SWITCH_C = Vector((1.15, DOOR_WALL - 0.010, PLINTH + 1.10))
SWITCH_OFF_DEG = 2.6
TREE_C = Vector((3.55, 14.6, 0.0))
TREE_H = 2.3
GABLE_Y, GABLE_BASE_Z, GABLE_APEX_Z, GABLE_HALF_W = 19.15, 7.15, 8.95, 1.35
STAR_C = Vector((0.0, GABLE_Y - 0.06, 7.85))
TS_PITCH = 0.1806
AMBIENT_GAIN = 1.5                  # twilight fill for non-camera rays relative to the visible sky
EXPOSURE = 0.6

COLS = {}
STATE_CHANNELS = []
ASSUME = []
ADJUST = []
RNG = np.random.default_rng(21)


# ------------------------------------------------------------------ basics
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    return sc


def collections(sc):
    for name in ("SITE", "HOUSE", "DECOR", "ROPE_LIGHT", "VIGARO", "TINY_STAR", "GABLE_STAR", "SWITCH",
                 "AMBIENT", "ACTOR_PROXIES", "CAMERAS"):
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        COLS[name] = c
    COLS["ACTOR_PROXIES"].hide_render = True


def srgb(c):
    return tuple((v / 255) ** 2.2 for v in c)


def mat(name, c255, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    rgb = srgb(c255)
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        p.inputs[k].default_value = v
    m.diffuse_color = (*rgb, 1)
    m.roughness = rough
    m.metallic = metal
    return m


def emissive_state_mat(name, c255, rough, emit_rgb, strength, label, **kw):
    m = mat(name, c255, rough, **kw)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (*emit_rgb, 1)
    p.inputs["Emission Strength"].default_value = 0.0
    STATE_CHANNELS.append((label, p.inputs["Emission Strength"], "default_value", strength))
    return m


def banded(name, base, dark, scale, axis="Z", rough=0.6):
    """Wave-banded material: tile rows, timber grain, paving courses."""
    m = mat(name, base, rough)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.bands_direction = axis
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb(dark), 1)
    ramp.color_ramp.elements[1].color = (*srgb(base), 1)
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return m


def obj(name, me, col, mats=()):
    ob = bpy.data.objects.new(name, me)
    for m in mats:
        me.materials.append(m)
    COLS[col].objects.link(ob)
    return ob


def smooth(me):
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))


def box(name, b, m, col, bevel=0.0):
    x0, x1, y0, y1, z0, z1 = b
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= x1 - x0
        v.co.y *= y1 - y0
        v.co.z *= z1 - z0
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = obj(name, me, col, [m])
    ob.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    if bevel:
        md = ob.modifiers.new("Bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
        md.limit_method = "ANGLE"
    return ob


def T(loc=(0, 0, 0), rot=None, scale=(1, 1, 1)):
    m = Matrix.Translation(Vector(loc))
    if rot is not None:
        m = m @ rot.to_4x4()
    return m @ Matrix.Diagonal((*scale, 1.0))


def prim(name, kind, mtx, m, col, **kw):
    bm = bmesh.new()
    if kind == "cyl":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=kw.get("seg", 24), radius1=kw.get("r1", 1.0),
                              radius2=kw.get("r2", kw.get("r1", 1.0)), depth=kw.get("h", 1.0), matrix=mtx)
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=kw.get("u", 16), v_segments=kw.get("v", 10), radius=1.0, matrix=mtx)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    smooth(me)
    return obj(name, me, col, [m])


def lathe_obj(name, prof, m, col, loc, segs=32):
    V, F = [], []
    n = len(prof)
    for i in range(segs):
        a = 2 * math.pi * i / segs
        for r, z in prof:
            V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(segs):
        j = (i + 1) % segs
        for k in range(n - 1):
            F.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    smooth(me)
    ob = obj(name, me, col, [m])
    ob.location = loc
    return ob


def poly_curve(name, splines, radius, m, col, res=2):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    for pts in splines:
        pts = np.asarray(pts, dtype=float)
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        sp.points.foreach_set("co", np.c_[pts, np.ones(len(pts))].ravel())
    return obj(name, cu, col, [m])


def mesh(name, V, F, m, col, sm=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    if sm:
        smooth(me)
    return obj(name, me, col, [m])


def resample(P, step):
    P = np.asarray(P, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.arange(0, d[-1], step)
    return np.stack([np.interp(s, d, P[:, k]) for k in range(3)], 1), float(d[-1])


# ------------------------------------------------------------------ materials
def materials():
    M = {}
    M["lawn"] = mat("MAT_Lawn", (52, 82, 40), 0.9)
    M["paver"] = banded("MAT_Paved_Drive_Granite_Setts", (128, 124, 118), (88, 84, 80), 2.2, "Y", 0.7)
    M["granite"] = mat("MAT_Granite_Dark_Polished", (46, 44, 44), 0.25)
    M["granite_grey"] = mat("MAT_Granite_Pier_Grey", (150, 146, 140), 0.55)
    M["cream"] = mat("MAT_Wall_Cream", (236, 224, 196), 0.8)
    M["teak"] = banded("MAT_Teak_Carved", (120, 70, 36), (74, 40, 18), 9.0, "Z", 0.45)
    M["teak_door"] = banded("MAT_Teak_Door", (110, 62, 30), (66, 36, 16), 14.0, "Z", 0.4)
    M["timber_dark"] = banded("MAT_Gable_Timber_Dark", (70, 40, 22), (40, 22, 12), 16.0, "X", 0.5)
    M["tile"] = banded("MAT_Terracotta_Tile_Rows", (168, 78, 48), (110, 44, 28), 14.0, "Z", 0.65)
    M["glass_win"] = mat("MAT_Window_Dark_Glass", (24, 30, 36), 0.1)
    M["iron"] = mat("MAT_Gate_Black_Iron", (16, 16, 18), 0.45, 0.8)
    M["palm_trunk"] = banded("MAT_Palm_Trunk", (110, 92, 70), (70, 58, 44), 30.0, "Z", 0.85)
    M["palm_leaf"] = mat("MAT_Palm_Frond", (46, 84, 34), 0.6)
    M["shrub"] = mat("MAT_Shrub", (36, 70, 30), 0.8)
    M["needle"] = mat("MAT_Tree_Needles", (28, 66, 34), 0.7)
    M["garland"] = mat("MAT_Garland_Greenery", (34, 74, 36), 0.7)
    M["bow"] = mat("MAT_Bow_Crimson_Velvet", (140, 14, 22), 0.55, **{"Sheen Weight": 0.6})
    M["gold"] = mat("MAT_Ornament_Gold", (220, 172, 80), 0.2, 1.0)
    M["red_orn"] = mat("MAT_Ornament_Red", (170, 16, 26), 0.15, 0.6)
    M["poinsettia"] = mat("MAT_Poinsettia_Red", (186, 20, 30), 0.6)
    M["pot"] = mat("MAT_Terracotta_Pot", (160, 82, 52), 0.7)
    M["gift_red"] = mat("MAT_Gift_Red", (160, 22, 30), 0.5)
    M["gift_gold"] = mat("MAT_Gift_Gold", (214, 170, 90), 0.35, 0.5)
    M["gift_white"] = mat("MAT_Gift_Cream", (232, 222, 200), 0.6)
    M["rattan"] = banded("MAT_Rattan_Twig", (122, 86, 52), (72, 48, 28), 60.0, "X", 0.8)
    M["burlap"] = mat("MAT_Burlap", (176, 146, 104), 0.95)
    M["berry"] = mat("MAT_Red_Berry", (170, 18, 24), 0.3)
    M["pinecone"] = mat("MAT_Pinecone", (96, 62, 34), 0.8)
    M["walnut_plate"] = banded("MAT_Switch_Walnut_Plate_HGrain", (110, 66, 42), (64, 36, 22), 60.0, "Z", 0.4)
    M["rocker"] = mat("MAT_Switch_Rocker_Matte_Black", (18, 18, 19), 0.65)
    M["vig_black"] = mat("MAT_Vigaro_Black", (14, 14, 16), 0.35, 0.3)
    M["vig_clear"] = mat("MAT_Vigaro_Clear_Enclosure", (245, 248, 250), 0.02, **{"Transmission Weight": 1.0,
                                                                                  "IOR": 1.49})
    M["vig_clear"].diffuse_color = (0.85, 0.9, 0.95, 0.15)
    M["vig_petal"] = emissive_state_mat("MAT_Vigaro_Upper_Petal_Yellow", (250, 236, 214), 0.3, (1.0, 0.72, 0.18),
                                        28.0, "vigaro_upper_yellow_emission")
    M["vig_drop"] = emissive_state_mat("MAT_Vigaro_Lower_Teardrop_Blue", (220, 228, 245), 0.3, (0.10, 0.30, 1.0),
                                       30.0, "vigaro_lower_blue_emission")
    M["rope"] = emissive_state_mat("MAT_LED_Rope_Light_WarmWhite", (238, 226, 200), 0.3, (1.0, 0.78, 0.52), 40.0,
                                   "rope_light_emission", **{"Coat Weight": 1.0})
    M["ts_wire"] = mat("MAT_TinyStar_Wire_Amber", (128, 74, 34), 0.35)
    M["ts_tip"] = emissive_state_mat("MAT_TinyStar_Tip_WarmYellow", (242, 206, 96), 0.25, (1.0, 0.66, 0.22), 60.0,
                                     "tiny_star_tip_emission")
    M["star_led"] = emissive_state_mat("MAT_GableStar_LED_WarmYellow", (242, 206, 96), 0.25, (1.0, 0.66, 0.22),
                                       60.0, "gable_star_led_emission")
    for k in ("ts_tip", "star_led"):
        # thousands of 3-5 mm emissive spheres in the light tree blacked out the whole ON frame in Cycles 5.2;
        # they stay visible and reflect, but are not explicitly light-sampled
        M[k].cycles.emission_sampling = "NONE"
    M["proxy"] = mat("MAT_Proxy_Mother", (150, 40, 50), 0.6)
    M["proxy_k"] = mat("MAT_Proxy_Boy", (230, 170, 170), 0.6)
    return M


# ------------------------------------------------------------------ site and house
def hip_roof(name, x0, x1, y0, y1, ze, pitch_deg, m, thick=0.12):
    w, d = x1 - x0, y1 - y0
    t = math.tan(math.radians(pitch_deg))
    if w >= d:
        h = d / 2 * t
        r0, r1 = (x0 + d / 2, (y0 + y1) / 2, ze + h), (x1 - d / 2, (y0 + y1) / 2, ze + h)
    else:
        h = w / 2 * t
        r0, r1 = ((x0 + x1) / 2, y0 + w / 2, ze + h), ((x0 + x1) / 2, y1 - w / 2, ze + h)
    V = [(x0, y0, ze), (x1, y0, ze), (x1, y1, ze), (x0, y1, ze), r0, r1]
    if w >= d:
        F = [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)]
    else:
        F = [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)]
    ob = mesh(name, V, F, m, "HOUSE")
    so = ob.modifiers.new("Solidify", "SOLIDIFY")
    so.thickness = thick
    so.offset = -1
    return ob, ze + h


def site(M):
    C = "SITE"
    box("Ground_Lawn", (-40, 40, -30, 60, -0.05, 0.0), M["lawn"], C)
    box("Drive_Paving", (-1.75, 1.75, -30, VER_FRONT - 1.0, 0.0, 0.012), M["paver"], C)
    box("Forecourt_Paving", (-6.5, 6.5, VER_FRONT - 3.2, VER_FRONT - 0.9, 0.0, 0.012), M["paver"], C)
    for i in range(3):
        d = 0.32 * (3 - i)
        box(f"Granite_Step_{i + 1}", (-1.8, 1.8, VER_FRONT - d, VER_FRONT, 0.0, PLINTH * (i + 1) / 3), M["granite"],
            C, bevel=0.01)
    box("Compound_Wall_L", (-14, -GATE_X - 0.28, -0.12, 0.12, 0.0, 1.2), M["cream"], C)
    box("Compound_Wall_R", (GATE_X + 0.28, 14, -0.12, 0.12, 0.0, 1.2), M["cream"], C)
    for s in (-1, 1):
        x = s * GATE_X
        box(f"Gate_Pier_{'L' if s < 0 else 'R'}", (x - 0.275, x + 0.275, -0.275, 0.275, 0.0, PIER_H),
            M["granite_grey"], C, bevel=0.01)
        box(f"Gate_Pier_Cap_{'L' if s < 0 else 'R'}", (x - 0.33, x + 0.33, -0.33, 0.33, PIER_H, PIER_H + 0.08),
            M["granite"], C, bevel=0.01)
        gate_leaf(M, s)


def gate_leaf(M, s):
    """Leaf hinged at the pier's inner face, already open 90 deg along the drive side (fixed world transform)."""
    name = f"Gate_Leaf_{'L' if s < 0 else 'R'}_FIXED_OPEN"
    hx = s * (GATE_X - 0.30)
    bars = []
    L, H = 1.70, 1.30
    for k in range(16):
        y = 0.12 + k * (L - 0.12) / 15
        bars.append([(hx, y, 0.08), (hx, y, H)])
    for z in (0.08, 0.55, H):
        bars.append([(hx, 0.10, z), (hx, L, z)])
    for k in range(6):
        a = np.linspace(0, math.pi, 12)
        yc = 0.25 + k * 0.27
        bars.append(np.stack([np.full(12, hx), yc + 0.12 * np.cos(a), 0.85 + 0.18 * np.sin(a)], 1))
    poly_curve(name, bars, 0.012, M["iron"], "SITE", res=1)


def house(M):
    C = "HOUSE"
    box("Veranda_Plinth", (-HOUSE_X - 0.4, HOUSE_X + 0.4, VER_FRONT, DOOR_WALL + 10, 0.0, PLINTH), M["granite"], C)
    box("Ground_Floor_Body", (-HOUSE_X, HOUSE_X, DOOR_WALL, DOOR_WALL + 9.5, PLINTH, LOWER_EAVE_Z), M["cream"], C)
    box("Teak_Door_Frame", (-0.72, 0.72, DOOR_WALL - 0.06, DOOR_WALL + 0.02, PLINTH, PLINTH + 2.38), M["teak"], C)
    box("Teak_Door_Leaf_L", (-0.62, -0.01, DOOR_WALL - 0.08, DOOR_WALL - 0.03, PLINTH, PLINTH + 2.25),
        M["teak_door"], C, bevel=0.004)
    box("Teak_Door_Leaf_R", (0.01, 0.62, DOOR_WALL - 0.08, DOOR_WALL - 0.03, PLINTH, PLINTH + 2.25),
        M["teak_door"], C, bevel=0.004)
    for k, x in enumerate((-3.6, 3.6)):
        box(f"Window_GF_{k + 1}", (x - 0.75, x + 0.75, DOOR_WALL - 0.04, DOOR_WALL + 0.01, PLINTH + 0.8,
                                   PLINTH + 2.3), M["glass_win"], C)
        box(f"Window_GF_{k + 1}_Frame", (x - 0.82, x + 0.82, DOOR_WALL - 0.03, DOOR_WALL + 0.02, PLINTH + 0.74,
                                         PLINTH + 2.36), M["teak"], C)
    for x in PILLAR_X:
        prof = [(0.0, 0.0), (0.17, 0.0), (0.17, 0.12), (0.13, 0.16), (0.12, 0.40), (0.15, 0.46), (0.12, 0.52),
                (0.11, 1.8), (0.14, 1.86), (0.11, 1.92), (0.10, 2.65), (0.15, 2.75), (0.17, 2.92), (0.17, 3.0),
                (0.0, 3.0)]
        lathe_obj(f"Teak_Pillar_x{x:+.1f}", prof, M["teak"], C, (x, PILLAR_Y, PLINTH), 20)
    box("Veranda_Beam", (-HOUSE_X - 0.2, HOUSE_X + 0.2, PILLAR_Y - 0.13, PILLAR_Y + 0.13, LOWER_EAVE_Z - 0.28,
                         LOWER_EAVE_Z), M["teak"], C)
    box("Veranda_Ceiling_Teak", (-HOUSE_X - 0.2, HOUSE_X + 0.2, PILLAR_Y, DOOR_WALL, LOWER_EAVE_Z - 0.05,
                                 LOWER_EAVE_Z), M["teak"], C)
    hip_roof("Roof_Lower_Hipped", -HOUSE_X - 0.8, HOUSE_X + 0.8, VER_FRONT - 0.75, DOOR_WALL + 10.3,
             LOWER_EAVE_Z, 28, M["tile"])
    box("Eave_Fascia_Front_Teak", (-HOUSE_X - 0.8, HOUSE_X + 0.8, VER_FRONT - 0.80, VER_FRONT - 0.72,
                                   LOWER_EAVE_Z - 0.16, LOWER_EAVE_Z + 0.04), M["teak"], C)
    box("Upper_Malika_Body", (-UPPER_X, UPPER_X, UPPER_Y0, UPPER_Y1, LOWER_EAVE_Z, UPPER_EAVE_Z), M["cream"], C)
    for k, x in enumerate((-2.2, 2.2)):
        box(f"Window_UF_{k + 1}", (x - 0.6, x + 0.6, UPPER_Y0 - 0.04, UPPER_Y0 + 0.01, 5.15, 6.2),
            M["glass_win"], C)
        box(f"Window_UF_{k + 1}_Frame", (x - 0.67, x + 0.67, UPPER_Y0 - 0.03, UPPER_Y0 + 0.02, 5.08, 6.27),
            M["teak"], C)
    _, ridge = hip_roof("Roof_Upper_Hipped", -UPPER_X - 0.6, UPPER_X + 0.6, UPPER_Y0 - 0.6, UPPER_Y1 + 0.6,
                        UPPER_EAVE_Z, 30, M["tile"])
    box("Upper_Eave_Fascia_Front_Teak", (-UPPER_X - 0.6, UPPER_X + 0.6, UPPER_Y0 - 0.65, UPPER_Y0 - 0.57,
                                         UPPER_EAVE_Z - 0.14, UPPER_EAVE_Z + 0.04), M["teak"], C)
    # Kerala front gable: dark timber triangle with its own little projecting roof
    gy, z0, z1, hw = GABLE_Y, GABLE_BASE_Z, GABLE_APEX_Z, GABLE_HALF_W
    V = [(-hw, gy, z0), (hw, gy, z0), (0, gy, z1), (-hw, gy + 2.4, z0), (hw, gy + 2.4, z0), (0, gy + 2.4, z1)]
    mesh("Gable_Triangle_Timber", V, [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)],
         M["timber_dark"], C)
    for s in (-1, 1):
        V = [(0, gy - 0.35, z1 + 0.14), (s * (hw + 0.35), gy - 0.35, z0 - 0.12), (s * (hw + 0.35), gy + 2.4, z0 - 0.12),
             (0, gy + 2.4, z1 + 0.14)]
        ob = mesh(f"Gable_Roof_{'L' if s < 0 else 'R'}", V, [(0, 1, 2, 3)], M["tile"], C)
        so = ob.modifiers.new("Solidify", "SOLIDIFY")
        so.thickness = 0.08
        ob2 = box(f"Gable_Bargeboard_{'L' if s < 0 else 'R'}", (0, 1, -0.03, 0.03, -0.05, 0.05), M["teak"], C)
        a = Vector((0, gy - 0.37, z1 + 0.10))
        b = Vector((s * (hw + 0.35), gy - 0.37, z0 - 0.16))
        ob2.scale = ((b - a).length, 1, 1)
        ob2.location = (a + b) / 2
        ob2.rotation_euler = (0, math.atan2(-(b.z - a.z), b.x - a.x), 0)
    return ridge


def palm(M, name, base, height, lean, seed):
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 1, 20)
    lx, ly = lean
    P = np.stack([base[0] + lx * t ** 1.6, base[1] + ly * t ** 1.6, height * t], 1)
    poly_curve(f"{name}_Trunk", [P], 0.16, M["palm_trunk"], "SITE", res=2)
    top = P[-1]
    for k in range(13):
        a = 2 * math.pi * k / 13 + rng.uniform(-0.15, 0.15)
        droop = rng.uniform(0.4, 1.1)
        L = rng.uniform(2.6, 3.4)
        n = 14
        V, F = [], []
        for i in range(n):
            s = i / (n - 1)
            r = L * s
            z = top[2] + 0.35 * s - droop * s * s * 1.8
            c = Vector((top[0] + r * math.cos(a), top[1] + r * math.sin(a), z))
            w = 0.42 * math.sin(math.pi * min(1, s * 1.15)) + 0.02
            side = Vector((-math.sin(a), math.cos(a), 0)) * w
            V += [tuple(c - side + Vector((0, 0, -0.05 * w))), tuple(c), tuple(c + side + Vector((0, 0, -0.05 * w)))]
            if i:
                b = 3 * (i - 1)
                F += [(b, b + 3, b + 4, b + 1), (b + 1, b + 4, b + 5, b + 2)]
        mesh(f"{name}_Frond_{k}", V, F, M["palm_leaf"], "SITE", True)


def garden(M):
    for i, (b, h, lean) in enumerate((((-7.5, 9.0), 8.5, (-0.6, 0.3)), ((-10.5, 13.0), 9.5, (-1.0, 0.2)),
                                      ((7.8, 10.5), 8.0, (0.8, 0.2)), ((10.8, 15.5), 9.8, (1.2, -0.1)),
                                      ((-8.5, 22.0), 10.5, (0.3, 0.6)), ((9.0, 24.0), 10.0, (-0.5, 0.6)),
                                      ((-5.0, 2.5), 7.5, (-0.6, -0.4)))):
        palm(M, f"Coconut_Palm_{i + 1}", b, h, lean, i)
    for i in range(26):
        s = -1 if i % 2 == 0 else 1
        x = s * RNG.uniform(2.3, 6.5)
        y = RNG.uniform(1.5, 12.5)
        r = RNG.uniform(0.35, 0.7)
        prim(f"Shrub_{i}", "sph", T((x, y, r * 0.6), scale=(r, r, r * 0.8)), M["shrub"], "SITE", u=12, v=8)
    for i, (x, y) in enumerate(((-1.25, 17.6), (1.65, 17.6), (-2.4, 16.5), (2.7, 16.5))):
        prim(f"Poinsettia_Pot_{i}", "cyl", T((x, y, PLINTH + 0.17)), M["pot"], "DECOR", r1=0.16, r2=0.12, h=0.34)
        for k in range(9):
            a = 2 * math.pi * k / 9
            prim(f"Poinsettia_{i}_Bract_{k}", "sph", T((x + 0.13 * math.cos(a), y + 0.13 * math.sin(a), PLINTH + 0.48),
                 scale=(0.09, 0.05, 0.02)), M["poinsettia"], "DECOR", u=8, v=6).rotation_euler = (0, 0, a)
        prim(f"Poinsettia_{i}_Leaves", "sph", T((x, y, PLINTH + 0.42), scale=(0.2, 0.2, 0.1)), M["shrub"], "DECOR",
             u=10, v=6)


def tree_radius(z):
    return 0.85 * (1 - (z - 0.35) / (TREE_H - 0.25)) + 0.06


def tree_helix():
    t = np.linspace(0, 1, 3000)
    z = 0.45 + (TREE_H - 0.60) * t
    a = 2 * math.pi * 14.0 * t
    r = np.array([tree_radius(v) - 0.07 for v in z])
    return np.stack([TREE_C.x + r * np.cos(a), TREE_C.y + r * np.sin(a), z], 1)


def f07_sample():
    """Point ON the tree Tiny Star wire, near z 1.25, on the side facing the drive (angle -115 deg)."""
    P = tree_helix()
    ang = np.arctan2(P[:, 1] - TREE_C.y, P[:, 0] - TREE_C.x)
    want = math.radians(-115)
    score = np.abs(P[:, 2] - 1.25) * 4 + np.abs(np.angle(np.exp(1j * (ang - want))))
    return Vector(P[int(np.argmin(score))])


# ------------------------------------------------------------------ decor and products
def bow(M, name, c, facing_y=-1, size=0.22):
    C = "DECOR"
    prim(f"{name}_Knot", "sph", T(c, scale=(size * 0.18, size * 0.12, size * 0.18)), M["bow"], C)
    for s in (-1, 1):
        prim(f"{name}_Loop_{s:+d}", "sph", T((c[0] + s * size * 0.42, c[1], c[2] + size * 0.08),
             scale=(size * 0.42, size * 0.10, size * 0.26)), M["bow"], C)
        tail = [(c[0], c[1], c[2]), (c[0] + s * size * 0.25, c[1], c[2] - size * 0.6),
                (c[0] + s * size * 0.32, c[1], c[2] - size * 1.1)]
        poly_curve(f"{name}_Tail_{s:+d}", [tail], size * 0.07, M["bow"], C, res=0)


def swag(a, b, sag, n=40):
    t = np.linspace(0, 1, n)
    P = np.outer(1 - t, a) + np.outer(t, b)
    P[:, 2] -= sag * np.sin(np.pi * t)
    return P


def tiny_star(M, tag, path, pitch=TS_PITCH, stalk=0.009, tip_r=0.0027):
    """Paired insulated wire (two strands twisted) with short stalks and rounded warm-yellow tips at TS pitch."""
    P, length = resample(path, 0.02)
    tang = np.gradient(P, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None] + 1e-9
    up = np.array([0, 0, 1.0])
    nrm = np.cross(tang, up)
    nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-9
    bnm = np.cross(tang, nrm)
    s = np.arange(len(P)) * 0.02
    ph = s / 0.025 * 2 * math.pi
    strands = [P + 0.0008 * (np.cos(ph + o)[:, None] * nrm + np.sin(ph + o)[:, None] * bnm) for o in (0, math.pi)]
    poly_curve(f"TinyStar_{tag}_Wire_Pair", strands, 0.0007, M["ts_wire"], "TINY_STAR", res=1)
    idx = np.arange(0, len(P), max(1, int(round(pitch / 0.02))))
    stems, tips = [], []
    for k, i in enumerate(idx):
        d = bnm[i] * (1 if k % 2 else -1) + 0.4 * nrm[i]
        d /= np.linalg.norm(d)
        stems.append([P[i], P[i] + d * stalk])
        tips.append(P[i] + d * (stalk + tip_r))
    poly_curve(f"TinyStar_{tag}_Stalks", stems, 0.0006, M["ts_wire"], "TINY_STAR", res=0)
    bm = bmesh.new()
    for p in tips:
        bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=tip_r,
                                  matrix=Matrix.Translation(Vector(p)) @ Matrix.Diagonal((1, 1, 1.4, 1)))
    me = bpy.data.meshes.new(f"TinyStar_{tag}_Tips")
    bm.to_mesh(me)
    bm.free()
    smooth(me)
    obj(f"TinyStar_{tag}_Tips", me, "TINY_STAR", [M["ts_tip"]])
    return len(tips), length


def helix(c, r0, r1, z0, z1, turns, n=600):
    t = np.linspace(0, 1, n)
    a = 2 * math.pi * turns * t
    r = r0 + (r1 - r0) * t
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a), z0 + (z1 - z0) * t], 1)


def decor(M):
    C = "DECOR"
    counts = {}
    # veranda garland swags along the beam front, bows at pillar heads
    zb = LOWER_EAVE_Z - 0.32
    yb = PILLAR_Y - 0.16
    xs = [-HOUSE_X - 0.1] + list(PILLAR_X) + [HOUSE_X + 0.1]
    gl_paths = []
    for a, b in zip(xs[:-1], xs[1:]):
        P = swag((a, yb, zb), (b, yb, zb), 0.35)
        gl_paths.append(P)
    poly_curve("Veranda_Garland_Swags", gl_paths, 0.075, M["garland"], C, res=2)
    for x in PILLAR_X:
        bow(M, f"Bow_Pillar_{x:+.1f}", (x, yb - 0.08, zb - 0.02), size=0.26)
        poly_curve(f"Pillar_Garland_Wrap_{x:+.1f}", [helix((x, PILLAR_Y), 0.17, 0.17, PLINTH + 0.3, zb, 3.0, 200)],
                   0.045, M["garland"], C, res=1)
    for i, P in enumerate(gl_paths):
        n, _ = tiny_star(M, f"Veranda_Swag_{i}", P + np.array([0, -0.06, 0.03]))
        counts[f"veranda_swag_{i}"] = n
    for x in PILLAR_X:
        n, _ = tiny_star(M, f"Pillar_Mirchi_{x:+.1f}", helix((x, PILLAR_Y), 0.195, 0.195, PLINTH + 0.3, zb, 7.0, 900))
        counts[f"pillar_{x:+.1f}"] = n
    arch = np.array([(-0.80, DOOR_WALL - 0.10, PLINTH + 0.2), (-0.80, DOOR_WALL - 0.10, PLINTH + 2.45),
                     (0.80, DOOR_WALL - 0.10, PLINTH + 2.45), (0.80, DOOR_WALL - 0.10, PLINTH + 0.2)])
    arch, _ = resample(arch, 0.05)
    wob = arch + np.c_[np.zeros(len(arch)), 0.02 * np.sin(np.arange(len(arch)) * 1.3), np.zeros(len(arch))]
    poly_curve("Door_Garland_Frame", [wob], 0.07, M["garland"], C, res=1)
    n, _ = tiny_star(M, "Door_Garland", arch + np.array([0, -0.07, 0]))
    counts["door_garland"] = n
    # gate piers: garland drape, bows, mirchi
    for s in (-1, 1):
        x = s * GATE_X
        tag = "L" if s < 0 else "R"
        poly_curve(f"Gate_Pier_{tag}_Garland", [helix((x, 0.0), 0.31, 0.31, 0.1, PIER_H - 0.05, 2.0, 200)], 0.06,
                   M["garland"], C, res=1)
        bow(M, f"Bow_Gate_Pier_{tag}", (x, -0.36, PIER_H - 0.25), size=0.3)
        n, _ = tiny_star(M, f"Gate_Pier_{tag}_Mirchi", helix((x, 0.0), 0.335, 0.335, 0.1, PIER_H - 0.05, 4.0, 700))
        counts[f"gate_pier_{tag}"] = n
    # tree right of entrance, gifts only at its base (right side)
    cx, cy = TREE_C.x, TREE_C.y
    prim("Tree_Trunk", "cyl", T((cx, cy, 0.2)), M["palm_trunk"], C, r1=0.06, h=0.4)
    zt = TREE_H - 0.10
    prim("Tree_Core_Cone", "cyl", T((cx, cy, (0.35 + zt) / 2)), M["needle"], C, r1=tree_radius(0.35) - 0.10,
         r2=0.01, h=zt - 0.35, seg=32)
    n_bulk, n_loc, n_nd = 3200, 1400, 22
    n_sp = n_bulk + n_loc
    u = RNG.uniform(0, 1, n_bulk)
    s7 = f07_sample()
    a7 = math.atan2(s7.y - cy, s7.x - cx)
    z = np.r_[0.38 + (zt - 0.45) * (1 - np.sqrt(u)), RNG.uniform(s7.z - 0.35, s7.z + 0.35, n_loc)]
    a = np.r_[RNG.uniform(0, 2 * math.pi, n_bulk), a7 + RNG.uniform(-0.6, 0.6, n_loc)]
    r0 = np.maximum(0.0, np.array([tree_radius(v) for v in z]) - 0.16)
    L = RNG.uniform(0.12, 0.22, n_sp)
    d = np.stack([np.cos(a), np.sin(a), RNG.uniform(0.05, 0.45, n_sp)], 1)
    d /= np.linalg.norm(d, axis=1)[:, None]
    base = np.stack([cx + r0 * np.cos(a), cy + r0 * np.sin(a), z], 1)
    side = np.cross(d, [0, 0, 1.0])
    side /= np.linalg.norm(side, axis=1)[:, None]
    # twig: one thin triangle per sprig
    V = [base - side * 0.005, base + side * 0.005, base + d * L[:, None]]
    t = (np.arange(n_nd) + 0.5) / n_nd
    sgn = np.where(np.arange(n_nd) % 2, 1.0, -1.0)
    P = base[:, None, :] + d[:, None, :] * (L[:, None] * t[None, :])[..., None]
    nd = d[:, None, :] * 0.55 + side[:, None, :] * sgn[None, :, None] * 0.8 + np.array([0, 0, 0.25])
    nd /= np.linalg.norm(nd, axis=2)[..., None]
    nl = (0.028 * (1.1 - 0.4 * t))[None, :, None]
    perp = np.cross(nd, d[:, None, :])
    perp /= np.linalg.norm(perp, axis=2)[..., None] + 1e-9
    V += [(P - perp * 0.0012).reshape(-1, 3), (P + perp * 0.0012).reshape(-1, 3), (P + nd * nl).reshape(-1, 3)]
    tw = np.arange(n_sp)
    F_tw = np.stack([tw, tw + n_sp, tw + 2 * n_sp], 1)
    m_ = n_sp * n_nd
    o = 3 * n_sp
    ni = np.arange(m_)
    F_nd = np.stack([o + ni, o + m_ + ni, o + 2 * m_ + ni], 1)
    Vall = np.concatenate([V[0], V[1], V[2], V[3], V[4], V[5]])
    me = bpy.data.meshes.new("Tree_Branch_Sprigs")
    me.from_pydata(Vall.tolist(), [], np.concatenate([F_tw, F_nd]).tolist())
    obj("Tree_Branch_Sprigs", me, C, [M["needle"]])
    f07 = f07_sample()
    for k in range(40):
        z = RNG.uniform(0.5, TREE_H - 0.3)
        r = tree_radius(z) - 0.02
        a = RNG.uniform(0, 2 * math.pi)
        if (Vector((cx + r * math.cos(a), cy + r * math.sin(a), z)) - f07).length < 0.3:
            continue
        prim(f"Tree_Ornament_{k}", "sph", T((cx + r * math.cos(a), cy + r * math.sin(a), z), scale=(0.045,) * 3),
             M["gold"] if k % 2 else M["red_orn"], C, u=12, v=8)
    tree_path = tree_helix()
    n, L = tiny_star(M, "Tree", tree_path)
    counts["tree"] = n
    for k, (dx, dy, w, h, m) in enumerate(((0.55, -0.55, 0.36, 0.26, "gift_red"), (0.95, -0.2, 0.3, 0.34, "gift_gold"),
                                           (0.8, -0.75, 0.26, 0.2, "gift_white"), (1.15, -0.6, 0.32, 0.24, "gift_red"))):
        box(f"Gift_{k}", (cx + dx - w / 2, cx + dx + w / 2, cy + dy - w / 2, cy + dy + w / 2, 0.0, h), M[m], C,
            bevel=0.005)
    return counts, L


def rope_light(M):
    """LED rope under the lower front and side eaves, behind the fascia line, with concealed feed."""
    C = "ROPE_LIGHT"
    y, z = VER_FRONT - 0.66, LOWER_EAVE_Z - 0.12
    pts_front = [(-HOUSE_X - 0.7, y, z), (HOUSE_X + 0.7, y, z)]
    pts_upper = [(-UPPER_X - 0.5, UPPER_Y0 - 0.50, UPPER_EAVE_Z - 0.10), (UPPER_X + 0.5, UPPER_Y0 - 0.50,
                                                                         UPPER_EAVE_Z - 0.10)]
    sides = []
    for s in (-1, 1):
        sides.append([(s * (HOUSE_X + 0.7), y, z), (s * (HOUSE_X + 0.7), DOOR_WALL + 4.0, z)])
    poly_curve("LED_Rope_Light_Lower_Eave", [pts_front] + sides, 0.0065, M["rope"], C, res=3)
    poly_curve("LED_Rope_Light_Upper_Eave", [pts_upper], 0.0065, M["rope"], C, res=3)
    lights = []
    for name, (a, b) in (("Front", (pts_front[0], pts_front[1])), ("Upper", (pts_upper[0], pts_upper[1]))):
        ld = bpy.data.lights.new(f"Rope_Light_Area_{name}", "AREA")
        ld.shape = "RECTANGLE"
        L = abs(b[0] - a[0])
        ld.size, ld.size_y = L, 0.02
        ld.color = (1.0, 0.80, 0.56)
        ld.energy = 0.0
        ob = obj(f"Rope_Light_Area_{name}", ld, C)
        ob.location = ((a[0] + b[0]) / 2, a[1], a[2] - 0.01)
        ob.rotation_euler = (math.radians(20), 0, 0)
        ob.visible_camera = False
        STATE_CHANNELS.append((f"rope_area_{name}_W", ld, "energy", round(6.0 * L, 1)))
        lights.append(ob)
    return lights


def vigaro(M, s):
    """Vigaro twin-colour gate light on the pier cap: tapered black base, flared flower optic (warm-yellow upper
    petals, blue lower teardrops), clear curved enclosure, black canopy. Proportions from the storyboard sheet."""
    C = "VIGARO"
    tag = "L" if s < 0 else "R"
    x, z = s * GATE_X, PIER_H + 0.08
    lathe_obj(f"Vigaro_{tag}_Base_Tapered", [(0.0, 0.0), (0.085, 0.0), (0.085, 0.012), (0.070, 0.03), (0.050, 0.20),
                                             (0.046, 0.215), (0.0, 0.215)], M["vig_black"], C, (x, GATE_Y, z), 40)
    zo = z + 0.215
    lathe_obj(f"Vigaro_{tag}_Optic_Stem", [(0.0, 0.0), (0.018, 0.0), (0.014, 0.08), (0.020, 0.16), (0.0, 0.17)],
              M["vig_petal"], C, (x, GATE_Y, zo), 24)
    for k in range(8):
        a = 2 * math.pi * k / 8
        R = Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(55), 4, "Y")
        prim(f"Vigaro_{tag}_Upper_Petal_{k}", "sph",
             Matrix.Translation((x, GATE_Y, zo + 0.15)) @ R @ T((0, 0, 0.055), scale=(0.018, 0.012, 0.055)),
             M["vig_petal"], C, u=10, v=8)
        R2 = Matrix.Rotation(a + math.pi / 8, 4, "Z") @ Matrix.Rotation(math.radians(30), 4, "Y")
        prim(f"Vigaro_{tag}_Lower_Teardrop_{k}", "sph",
             Matrix.Translation((x, GATE_Y, zo + 0.07)) @ R2 @ T((0, 0, 0.034), scale=(0.014, 0.014, 0.028)),
             M["vig_drop"], C, u=10, v=8)
    lathe_obj(f"Vigaro_{tag}_Clear_Enclosure", [(0.050, 0.0), (0.10, 0.04), (0.17, 0.13), (0.205, 0.22),
                                                (0.215, 0.29), (0.21, 0.31)], M["vig_clear"], C, (x, GATE_Y, zo), 48)
    lathe_obj(f"Vigaro_{tag}_Canopy", [(0.0, 0.335), (0.12, 0.33), (0.225, 0.312), (0.235, 0.305), (0.225, 0.300),
                                       (0.0, 0.305)], M["vig_black"], C, (x, GATE_Y, zo), 48)
    loc = bpy.data.objects.new(f"Vigaro_{tag}_LOGO_TRACK_LOCATOR", None)
    loc.empty_display_type = "SINGLE_ARROW"
    loc.empty_display_size = 0.05
    loc.location = (x, GATE_Y - 0.068, z + 0.10)
    loc.rotation_euler = (math.radians(90), 0, 0)
    COLS[C].objects.link(loc)
    for part, col, zz, W in (("Upper_Yellow", (1.0, 0.72, 0.20), zo + 0.16, 3.0),
                             ("Lower_Blue", (0.12, 0.32, 1.0), zo + 0.07, 2.0)):
        ld = bpy.data.lights.new(f"Vigaro_{tag}_{part}_Point", "POINT")
        ld.shadow_soft_size = 0.03
        ld.color = col
        ld.energy = 0.0
        ob = obj(f"Vigaro_{tag}_{part}_Point", ld, C)
        ob.location = (x, GATE_Y, zz)
        ob.visible_camera = False
        STATE_CHANNELS.append((f"vigaro_{tag}_{part}_W", ld, "energy", W))


def gable_star(M):
    """Single handcrafted five-point rattan star centred in the gable, tiny warm LEDs on its strands."""
    C = "GABLE_STAR"
    R, r = 0.48, 0.20
    pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        rad = R if k % 2 == 0 else r
        pts.append(Vector((STAR_C.x + rad * math.cos(a), STAR_C.y, STAR_C.z + rad * math.sin(a))))
    loop = [tuple(p) for p in pts] + [tuple(pts[0])]
    strands = []
    for j in range(7):
        off = Vector((RNG.uniform(-0.02, 0.02), RNG.uniform(-0.02, 0.01), RNG.uniform(-0.02, 0.02)))
        strands.append([tuple(Vector(p) + off * (1 + 0.3 * math.sin(i + j))) for i, p in enumerate(loop)])
    poly_curve("Gable_Star_Rattan_Twigs", strands, 0.007, M["rattan"], C, res=1)
    for k in (0, 4, 8):
        p = pts[k]
        prim(f"Gable_Star_Evergreen_{k}", "sph", T((p.x * 0.55, p.y - 0.03, STAR_C.z + (p.z - STAR_C.z) * 0.55),
             scale=(0.08, 0.03, 0.05)), M["garland"], C, u=10, v=6)
    for k in range(9):
        a = RNG.uniform(0, 2 * math.pi)
        rr = RNG.uniform(0.15, 0.35)
        prim(f"Gable_Star_Berry_{k}", "sph", T((STAR_C.x + rr * math.cos(a), STAR_C.y - 0.04,
                                                STAR_C.z + rr * math.sin(a)), scale=(0.014,) * 3), M["berry"], C,
             u=8, v=6)
    for k, (dx, dz) in enumerate(((-0.12, -0.28), (0.13, -0.27))):
        prim(f"Gable_Star_Pinecone_{k}", "sph", T((STAR_C.x + dx, STAR_C.y - 0.04, STAR_C.z + dz),
             scale=(0.028, 0.028, 0.045)), M["pinecone"], C, u=10, v=8)
    prim("Gable_Star_Burlap_Bow", "sph", T((STAR_C.x, STAR_C.y - 0.05, STAR_C.z - 0.33), scale=(0.09, 0.02, 0.04)),
         M["burlap"], C)
    P, _ = resample(loop, 0.06)
    bm = bmesh.new()
    for p in P:
        bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.0035,
                                  matrix=Matrix.Translation(Vector(p) + Vector((0, -0.015, 0))))
    me = bpy.data.meshes.new("Gable_Star_LEDs")
    bm.to_mesh(me)
    bm.free()
    obj("Gable_Star_LEDs", me, C, [M["star_led"]])
    return len(P)


def switch_rig(M):
    """Walnut plate on the veranda wall right of the teak door, three matte rockers: adjacent pair screen-left,
    isolated rocker screen-right (+X). Plate faces -Y. Only the isolated rocker is hinged (axis world X)."""
    C = "SWITCH"
    cx, cy, cz = SWITCH_C
    box("Switch_Walnut_Plate", (cx - 0.060, cx + 0.060, cy, cy + 0.010, cz - 0.043, cz + 0.043), M["walnut_plate"], C,
        bevel=0.002)

    def rocker(name, dx):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= 0.022
            v.co.y = v.co.y * 0.0045 + 0.0018
            v.co.z *= 0.062
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        rk = obj(name, me, C, [M["rocker"]])
        rk.location = (cx + dx, cy - 0.0002 - 0.0045, cz)
        bv = rk.modifiers.new("Bevel", "BEVEL")
        bv.width = 0.0012
        bv.segments = 3
        rk.rotation_euler = (math.radians(SWITCH_OFF_DEG), 0, 0)
        return rk
    rocker("Switch_Rocker_Left_A_Static", -0.0345)
    rocker("Switch_Rocker_Left_B_Static", -0.0120)
    rk = rocker("Switch_Rocker_Right_Operated", 0.0300)
    h = bpy.data.objects.new("Switch_Right_Hinge_Axis_X", None)
    h.empty_display_type = "ARROWS"
    h.empty_display_size = 0.03
    h.location = rk.location
    COLS[C].objects.link(h)
    return rk


def key_rocker(rk):
    """+deg about X = top end proud (OFF) -- UNVERIFIED convention. f149-155 contact, f156-167 one continuous pivot
    stopping short of over-centre, f168 ON detent (cut), latched rigid through f191 and beyond."""
    pref = bpy.context.preferences.edit
    o = SWITCH_OFF_DEG
    keys = [(0, o, "CONSTANT"), (155, o, "LINEAR"), (167, o * 0.12, "CONSTANT"), (168, -o, "CONSTANT"),
            (LAST, -o, "CONSTANT")]
    for f, a, it in keys:
        pref.keyframe_new_interpolation_type = it
        rk.rotation_euler = (math.radians(a), 0, 0)
        rk.keyframe_insert("rotation_euler", index=0, frame=bf(f))
    return keys


# ------------------------------------------------------------------ ambient twilight
def ambient(sc):
    w = bpy.data.worlds.new("World_Kerala_Twilight")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.48, (*srgb((236, 170, 140)), 1)
    e[1].position, e[1].color = 0.75, (*srgb((46, 70, 128)), 1)
    mid = e.new(0.56)
    mid.color = (*srgb((172, 150, 176)), 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    # camera sees the gradient; every other ray gets a flat twilight ambient (the gradient lit nothing reliably)
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (*(v * AMBIENT_GAIN for v in srgb((176, 160, 182))), 1)
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    w.color = srgb((120, 120, 160))
    ld = bpy.data.lights.new("Twilight_Sky_Fill_Sun", "SUN")
    ld.energy = 0.25
    ld.color = (1.0, 0.78, 0.66)
    ld.angle = math.radians(12)
    ob = obj("Twilight_Sky_Fill_Sun", ld, "AMBIENT")
    ob.rotation_euler = (math.radians(78), 0, math.radians(-150))


def key_light_state():
    pref = bpy.context.preferences.edit
    pref.keyframe_new_interpolation_type = "CONSTANT"
    ctrl = bpy.data.objects.new("STATE_MASTER_ONE_CLICK", None)
    ctrl.empty_display_type = "CUBE"
    ctrl.empty_display_size = 0.05
    ctrl.location = SWITCH_C + Vector((0, -0.2, 0.3))
    COLS["SWITCH"].objects.link(ctrl)
    ctrl["master_on"] = 0
    for f, v in ((0, 0), (F_OFF, 0), (F_ON, 1), (LAST, 1)):
        ctrl["master_on"] = v
        ctrl.keyframe_insert('["master_on"]', frame=bf(f))
    for _l, owner, path, on in STATE_CHANNELS:
        for f, v in ((0, 0.0), (F_OFF, 0.0), (F_ON, on), (LAST, on)):
            setattr(owner, path, v)
            owner.keyframe_insert(path, frame=bf(f))
    return ctrl


# ------------------------------------------------------------------ actors (blocking only)
def actor(name, m, loc, height):
    root = bpy.data.objects.new(f"PROXY_{name}", None)
    COLS["ACTOR_PROXIES"].objects.link(root)
    root.location = loc
    k = height / 1.62
    for part, kind, l, s in (("Legs", "cyl", (0, 0, 0.42 * k), (0.12 * k, 0.09 * k, 0.42 * k)),
                             ("Torso", "cyl", (0, 0, 1.12 * k), (0.17 * k, 0.11 * k, 0.29 * k)),
                             ("Head", "sph", (0, 0, 1.52 * k), (0.095 * k, 0.10 * k, 0.12 * k))):
        if kind == "cyl":
            ob = prim(f"PROXY_{name}_{part}", "cyl", T(l, scale=s), m, "ACTOR_PROXIES", r1=1.0, h=2.0, seg=12)
        else:
            ob = prim(f"PROXY_{name}_{part}", "sph", T(l, scale=s), m, "ACTOR_PROXIES")
        ob.parent = root
    return root


def block_actors(M):
    pref = bpy.context.preferences.edit
    mother = actor("Mother", M["proxy"], (-0.55, DOOR_WALL - 0.75, PLINTH), 1.60)
    boy = actor("Boy", M["proxy_k"], (0.55, DOOR_WALL - 0.75, PLINTH), 1.38)
    mother.keyframe_insert("location", frame=bf(0))
    pref.keyframe_new_interpolation_type = "BEZIER"
    for f, x, y in ((0, 0.55, DOOR_WALL - 0.75), (131, 0.55, DOOR_WALL - 0.75), (146, 0.88, DOOR_WALL - 0.42),
                    (191, 0.88, DOOR_WALL - 0.42), (215, 0.75, DOOR_WALL - 0.60), (384, 0.42, DOOR_WALL - 0.75),
                    (LAST, 0.42, DOOR_WALL - 0.75)):
        boy.location = (x, y, PLINTH)
        boy.keyframe_insert("location", frame=bf(f))
    tip = prim("PROXY_Boy_Right_Index_Tip", "sph", T(scale=(0.008,) * 3), M["proxy_k"], "ACTOR_PROXIES")
    pref.keyframe_new_interpolation_type = "LINEAR"
    cx, cy, cz = SWITCH_C
    rx = cx + 0.030
    for f, p in ((131, (0.75, cy - 0.40, cz - 0.30)), (140, (0.95, cy - 0.20, cz - 0.10)),
                 (148, (rx, cy - 0.030, cz + 0.020)), (149, (rx, cy - 0.0115, cz + 0.020)),
                 (155, (rx, cy - 0.0105, cz + 0.020)), (167, (rx, cy - 0.0085, cz + 0.020)),
                 (175, (rx, cy - 0.0085, cz + 0.020)), (183, (rx - 0.05, cy - 0.20, cz - 0.15)),
                 (191, (0.95, cy - 0.35, cz - 0.35))):
        tip.location = p
        tip.keyframe_insert("location", frame=bf(f))
    return mother, boy


# ------------------------------------------------------------------ cameras
SC = SWITCH_C
SHOTS = [
    # id, f0, f1, lens, loc0, loc1, tgt0, tgt1, fstop
    ("F01", 0, 83, 38, (0.0, 11.2, 2.0), (0.0, 11.6, 2.0), (0.1, DOOR_WALL, 1.85), (0.1, DOOR_WALL, 1.85), 5.6),
    ("F02", 84, 131, 60, (-0.75, 15.85, 1.72), (-0.70, 16.05, 1.72), (0.55, 17.75, 1.62), (0.55, 17.75, 1.62), 2.8),
    ("F03", 132, 167, 55, (0.35, 16.45, 1.72), (0.35, 16.45, 1.72), (1.05, 18.5, 1.45), (1.05, 18.5, 1.45), 4.0),
    ("F04", 168, 227, 32, (0.0, -7.0, 1.55), (0.0, -6.85, 1.56), (0.0, 16.0, 3.6), (0.0, 16.0, 3.6), 8.0),
    ("F05", 228, 275, 75, (-1.95, 14.0, 2.35), (-1.15, 14.0, 2.35), (-1.65, 15.4, 3.22), (-0.85, 15.4, 3.22), 2.8),
    ("F06", 276, 335, 70, (3.55, -3.45, 1.20), (3.46, -3.27, 1.21), (GATE_X - 0.05, 0.0, PIER_H + 0.12),
     (GATE_X - 0.05, 0.0, PIER_H + 0.12), 4.0),
    ("F07", 336, 383, 95, None, None, None, None, 2.8),
    ("F08", 384, 455, 50, (-0.55, 16.20, 1.70), (-0.50, 16.38, 1.70), (0.0, DOOR_WALL - 0.75, 1.62),
     (0.0, DOOR_WALL - 0.75, 1.62), 2.8),
    ("F09", 456, 515, 27, (0.0, -3.2, 1.55), (0.0, -8.6, 1.62), (0.0, 16.0, 3.5), (0.0, 16.0, 3.5), 8.0),
]


def f07_view():
    p = f07_sample()
    a = math.atan2(p.y - TREE_C.y, p.x - TREE_C.x)
    out = Vector((math.cos(a), math.sin(a), 0.15)).normalized()
    side = Vector((-math.sin(a), math.cos(a), 0))
    c = p + out * 0.65
    return (tuple(c - side * 0.06), tuple(c + side * 0.06), tuple(p - side * 0.06), tuple(p + side * 0.06))


def cameras(sc):
    out = []
    pref = bpy.context.preferences.edit
    for sid, f0, f1, lens, l0, l1, t0, t1, fs in SHOTS:
        if sid == "F07":
            l0, l1, t0, t1 = f07_view()
        cd = bpy.data.cameras.new(f"CAM_{sid}")
        cd.lens = lens
        cd.sensor_fit = "VERTICAL"
        cd.sensor_height = 36.0
        cd.clip_start = 0.02
        cd.clip_end = 200
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fs
        cam = bpy.data.objects.new(f"CAM_{sid}", cd)
        COLS["CAMERAS"].objects.link(cam)
        pref.keyframe_new_interpolation_type = "BEZIER"
        for f, l, t in ((f0, l0, t0), (f1, l1, t1)):
            l, t = Vector(l), Vector(t)
            cam.location = l
            cam.rotation_euler = (t - l).to_track_quat("-Z", "Y").to_euler()
            cd.dof.focus_distance = (t - l).length
            cam.keyframe_insert("location", frame=bf(f))
            cam.keyframe_insert("rotation_euler", frame=bf(f))
            cd.dof.keyframe_insert("focus_distance", frame=bf(f))
        m = sc.timeline_markers.new(sid, frame=bf(f0))
        m.camera = cam
        out.append({"id": sid, "frames_displayed": [f0, f1], "frames_blender": [bf(f0), bf(f1)], "lens_mm": lens,
                    "sensor": "36 mm vertical fit", "fstop": fs,
                    "start": {"loc": [round(v, 4) for v in l0], "target": [round(v, 4) for v in t0]},
                    "end": {"loc": [round(v, 4) for v in l1], "target": [round(v, 4) for v in t1]}})
    sc.timeline_markers.new("F10_END_ARTWORK_INSERT_IN_EDIT", frame=bf(516))
    return out


def render_settings(sc):
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = bf(0), bf(LAST)
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = 96
    cy.use_adaptive_sampling = True
    cy.use_denoising = True
    cy.max_bounces = 6
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.motion_blur_shutter = 0.5
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = EXPOSURE


def verify_states(sc, ctrl):
    bad = []
    for f in range(0, LAST + 1):
        sc.frame_set(bf(f))
        on = f >= F_ON
        if bool(ctrl["master_on"]) != on:
            bad.append((f, "master"))
        for label, owner, path, val in STATE_CHANNELS:
            v = getattr(owner, path)
            if (abs(v - val) > 1e-4) if on else (v != 0.0):
                bad.append((f, label))
    sc.frame_set(bf(0))
    return {"frames_checked": LAST + 1, "mismatch_count": len(bad), "channels": [c[0] for c in STATE_CHANNELS]}


def main():
    sc = reset()
    collections(sc)
    M = materials()
    site(M)
    house(M)
    garden(M)
    counts, tree_len = decor(M)
    rope_light(M)
    for s in (-1, 1):
        vigaro(M, s)
    n_star = gable_star(M)
    rk = switch_rig(M)
    rkeys = key_rocker(rk)
    ambient(sc)
    ctrl = key_light_state()
    block_actors(M)
    cams = cameras(sc)
    render_settings(sc)
    qa = verify_states(sc, ctrl)
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    data = {
        "film": "POLYCAB CHRISTMAS 2026 | FILM 02 KERALA OUTDOOR",
        "version": "V21.4 metric camera, product and lighting previz",
        "units": "metres; +X screen-right from the gate, +Y gate to house, +Z up",
        "format": {"res": [1080, 1920], "fps": FPS, "displayed_frames": "f000-f575 (576)",
                   "blender_frames": "1-576 (displayed + 1)", "narrative": "f000-f515",
                   "end_artwork": "f516-f575 inserted in edit (plate holds black)"},
        "light_state": {"master": "STATE_MASTER_ONE_CLICK['master_on']", "off": "f000-f167", "on": "f168-f575",
                        "interpolation": "CONSTANT", "channels": [{"label": c[0], "on": c[3]} for c in STATE_CHANNELS],
                        "verification": qa},
        "switch": {"centre_m": [round(v, 4) for v in SWITCH_C], "faces": "-Y",
                   "plate": "walnut, horizontal grain, 120 x 86 mm (proportion estimate)",
                   "rockers": "adjacent pair screen-left static, isolated rocker screen-right operated",
                   "hinge": "world X through the isolated rocker",
                   "convention": "OFF +2.6 deg about X, ON -2.6 deg: UNVERIFIED, replace with measured states",
                   "keys_displayed": [{"frame": f, "deg": a, "interp": i} for f, a, i in rkeys],
                   "insert": "F03 source take rendered f132-f191 from CAM_F03 (separate file); timeline cuts at f168"},
        "geometry": {"veranda_floor_z": PLINTH, "door_wall_y": DOOR_WALL, "pillars_x": PILLAR_X,
                     "lower_eave_z": LOWER_EAVE_Z, "upper_eave_z": UPPER_EAVE_Z,
                     "gate_piers": {"x": [-GATE_X, GATE_X], "y": GATE_Y, "height_m": PIER_H},
                     "gate_leaves": "fixed open 90 deg along drive sides, no keys",
                     "gable_star": {"centre_m": [round(v, 3) for v in STAR_C], "outer_radius_m": 0.48,
                                    "led_count_proxy": n_star},
                     "tree": {"centre_m": list(TREE_C), "height_m": TREE_H, "tiny_star_wire_m": round(tree_len, 2)},
                     "tiny_star_tip_counts": counts},
        "cameras": cams,
        "adjustments": ADJUST,
        "assumptions_unverified": ASSUME,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(data, fh, indent=2)
    print("SAVED", OUT_BLEND, "objects", len(bpy.data.objects), "mismatches", qa["mismatch_count"])


ASSUME += [
    "Supplied: V21.4 prompt/JSON and the V21.2 master storyboard only. Not supplied: original V21 frames, Vigaro "
    "packshots/product sheet, 11-1 (1).webp switch, official wordmark file, rope light packshot, Tiny Star "
    "R1_1_1.png/YELLOW.jpg, star inspiration photo, end artwork, any CAD or site survey.",
    "Villa massing (12 m frontage, 2.5 m veranda, 0.45 m plinth, 3.0 m veranda height, upper malika 7.6 m wide, "
    "28/30 deg hipped roofs, front gable 2.7 m wide), pillar count and spacing, drive width 3.5 m, gate piers "
    "1.45 m at +/-2.1 m: proportion estimates from storyboard F01/F04/F09, not measured.",
    "Vigaro: ~0.55 m overall, canopy 0.47 m dia; petals/teardrops/enclosure shapes are by eye from the storyboard "
    "reference strip. Logo is NOT modelled: Vigaro_*_LOGO_TRACK_LOCATOR marks where the genuine source wordmark "
    "must be tracked in post.",
    "Light powers (rope 6 W/m Blender area proxy, Vigaro 3 W yellow + 2 W blue points, emission strengths) are "
    "look-dev values, not photometry.",
    "Switch: 120 x 86 mm plate, 22 x 62 mm rockers, 1.55 m centre height, +/-2.6 deg travel and direction are "
    "unverified; the brief requires measured OFF/ON states before approval.",
    "Tiny Star: 180.6 mm pitch, 9 mm stalks, 5.4 mm tips, twisted pair: proxies (same as HSM build).",
    "Actors are hidden blocking proxies; castless plates only.",
]


if __name__ == "__main__":
    main()
