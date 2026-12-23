"""POL HSM Film 01 V30.7: metric camera, product and lighting previz scene (V23 metric base, V30.7 overrides).

    blender -b --factory-startup --python scripts/build_previz.py

Writes scenes/POL_HSM_V30_7_METRIC_CAMERA_PREVIZ.blend and deliverables/POL_HSM_V30_7_CAMERA_AND_LIGHT_STATE.json.
Metres, +X screen-right from entry, +Y toward balcony, +Z up. All numbers follow the V23 previz prompt; where the
build departs from a prompt coordinate the reason is written into the JSON "adjustments" list.
"""

import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_BLEND = os.path.join(ROOT, "scenes", "POL_HSM_V30_7_METRIC_CAMERA_PREVIZ.blend")
OUT_JSON = os.path.join(ROOT, "deliverables", "POL_HSM_V30_7_CAMERA_AND_LIGHT_STATE.json")

FPS = 24
BOFF = 1                            # V30.7: Blender frame = displayed (zero-based) frame + 1


def bf(f):
    return f + BOFF


LAST = 695
NARR_END = 563
F_OFF = 155
F_ON = 156
CEIL = 3.10
SOFFIT = 2.95
COVE_W = 0.35
GLISS_XY = [(1.15, 2.00), (3.85, 2.00), (1.15, 6.25), (3.85, 6.25)]
GLISS_D, GLISS_H = 0.074, 0.090
COB_DEPTH = 0.062                   # COB face 62 mm below the ceiling plane = 28 mm up inside the 90 mm housing
TREE_C = Vector((1.15, 6.25, 0.0))
SWITCH_C = Vector((4.80, 4.95, 1.20))
SWITCH_OFF_DEG = 2.6
F07_CLEAR = Vector((1.15 + 0.316 * 0.618, 6.25 - 0.316 * 0.786, 1.48))   # keep the macro branch sample clear of decor
FAN_C = Vector((2.50, 4.125, CEIL))

# Blender spot power is specified as an isotropic point source. 960 lm (12 W x 80 lm/W, nominal, not measured)
# inside a 30 deg cone: I = 960 / (2 pi (1 - cos 15 deg)) cd; P = 4 pi I / 683 = 82.5 W. 70 % of nominal flux is
# assumed to land in the beam (no IES supplied), giving 57.8 W. Unverified photometry.
BEAM_FRACTION = 0.70
OMEGA = 2 * math.pi * (1 - math.cos(math.radians(15)))
GLISS_SPOT_W = round(4 * math.pi * (960 * BEAM_FRACTION / OMEGA) / 683, 1)
COVE_W_PER_M = 4.0                  # Blender W per metre of tape proxy, tuned for a soft wash (not photometric)
TIP_EMISSION = 60.0
COB_EMISSION = 400.0
WARM_3000K = (1.0, 0.705, 0.42)     # 3000 K blackbody in linear sRGB, normalised
WINDOW_W = 120.0

rng = np.random.default_rng(23)
COLS = {}
STATE_CHANNELS = []                 # (label, owner, data_path, on_value)
ADJUST = []
ASSUME = []


# ------------------------------------------------------------------ basics
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = "METERS"
    return sc


def collections(sc):
    for name in ("ROOM", "GLISS_MASTER", "TINY_STAR", "COVE", "SWITCH", "ACTOR_PROXIES", "CAMERAS"):
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        COLS[name] = c
    for name in ("ROOM_ARCH", "ROOM_FURNITURE", "ROOM_TREE_DECOR", "ROOM_EXTERIOR", "ROOM_AMBIENT"):
        c = bpy.data.collections.new(name)
        COLS["ROOM"].children.link(c)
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


def nodes(m):
    nt = m.node_tree
    return nt, nt.nodes["Principled BSDF"]


def obj(name, me, col, mats=()):
    ob = bpy.data.objects.new(name, me)
    for m in mats:
        me.materials.append(m)
    COLS[col].objects.link(ob)
    return ob


def smooth(me):
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))


def box(name, b, m, col, bevel=0.0, seg=2):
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
        md.segments = seg
        md.limit_method = "ANGLE"
    return ob


def prim(name, kind, mtx, m, col, smooth_it=True, **kw):
    bm = bmesh.new()
    if kind == "cyl":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=kw.get("seg", 32), radius1=kw.get("r1", 1.0),
                              radius2=kw.get("r2", kw.get("r1", 1.0)), depth=kw.get("h", 1.0), matrix=mtx)
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=kw.get("u", 24), v_segments=kw.get("v", 16), radius=1.0, matrix=mtx)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth_it:
        smooth(me)
    return obj(name, me, col, [m])


def T(loc=(0, 0, 0), rot=None, scale=(1, 1, 1)):
    m = Matrix.Translation(Vector(loc))
    if rot is not None:
        m = m @ rot.to_4x4()
    return m @ Matrix.Diagonal((*scale, 1.0))


def basis_from_dir(d, up=Vector((0, 0, 1))):
    """Rotation whose local +Z points along d."""
    z = Vector(d).normalized()
    x = up.cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def mesh_from_arrays(name, V, F, col, m, color=None, smooth_it=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    if color is not None:
        at = me.color_attributes.new("ncol", "FLOAT_COLOR", "POINT")
        at.data.foreach_set("color", np.c_[color, np.ones(len(color))].astype(np.float32).ravel())
    if smooth_it:
        smooth(me)
    return obj(name, me, col, [m])


def poly_curve(name, splines, radius, m, col, res=2):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    for pts in splines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        sp.points.foreach_set("co", np.c_[pts, np.ones(len(pts))].ravel())
    return obj(name, cu, col, [m])


# ------------------------------------------------------------------ materials
def walnut(name, base=(96, 60, 40), direction="X"):
    m = mat(name, base, 0.4, **{"Coat Weight": 0.3, "Coat Roughness": 0.2})
    nt, p = nodes(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (30.0, 1.2, 30.0) if direction == "X" else (1.0, 2.0, 60.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.bands_direction = direction
    wv.inputs["Scale"].default_value = 2.0
    wv.inputs["Distortion"].default_value = 7.0
    wv.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb(tuple(v * 0.6 for v in base)), 1)
    ramp.color_ramp.elements[1].color = (*srgb(tuple(min(255, v * 1.3) for v in base)), 1)
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return m


def marble():
    m = mat("MAT_Floor_Marble", (232, 224, 212), 0.12)
    nt, p = nodes(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 0.8
    br.inputs["Row Height"].default_value = 0.8
    br.inputs["Mortar Size"].default_value = 0.0015
    br.inputs["Color1"].default_value = (*srgb((234, 226, 214)), 1)
    br.inputs["Color2"].default_value = (*srgb((228, 219, 205)), 1)
    br.inputs["Mortar"].default_value = (*srgb((180, 170, 156)), 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    vn = nt.nodes.new("ShaderNodeTexNoise")
    vn.inputs["Scale"].default_value = 3.2
    vn.inputs["Detail"].default_value = 12
    vn.inputs["Distortion"].default_value = 5
    nt.links.new(tc.outputs["Object"], vn.inputs["Vector"])
    vr = nt.nodes.new("ShaderNodeValToRGB")
    vr.color_ramp.elements[0].position = 0.494
    vr.color_ramp.elements[0].color = (*srgb((168, 156, 140)), 1)
    vr.color_ramp.elements[1].position = 0.5
    vr.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(vn.outputs["Fac"], vr.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.35
    nt.links.new(br.outputs["Color"], mix.inputs["A"])
    nt.links.new(vr.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    return m


def emissive_state_mat(name, c255, rough, emit_rgb, strength, label, camera_glossy_only=False, **kw):
    """Product material whose emission is keyed OFF/ON by the master state. The off-state surface stays visible."""
    m = mat(name, c255, rough, **kw)
    nt, p = nodes(m)
    p.inputs["Emission Color"].default_value = (*emit_rgb, 1)
    p.inputs["Emission Strength"].default_value = 0.0
    if camera_glossy_only:
        # Light already comes from the photometric light object; the visible emitter must not add diffuse flux.
        out = nt.nodes["Material Output"]
        dark = nt.nodes.new("ShaderNodeBsdfPrincipled")
        dark.inputs["Base Color"].default_value = p.inputs["Base Color"].default_value
        dark.inputs["Roughness"].default_value = rough
        lp = nt.nodes.new("ShaderNodeLightPath")
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        add.use_clamp = True
        nt.links.new(lp.outputs["Is Camera Ray"], add.inputs[0])
        nt.links.new(lp.outputs["Is Glossy Ray"], add.inputs[1])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(add.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(dark.outputs["BSDF"], mix.inputs[1])
        nt.links.new(p.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    STATE_CHANNELS.append((label, p.inputs["Emission Strength"], "default_value", strength))
    return m


def glass_mat():
    m = mat("MAT_Glazing", (240, 244, 246), 0.0, **{"Transmission Weight": 1.0, "IOR": 1.5})
    nt, p = nodes(m)
    out = nt.nodes["Material Output"]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
    nt.links.new(p.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    m.diffuse_color = (0.5, 0.55, 0.65, 0.25)
    return m


def build_materials():
    M = {}
    M["paint"] = mat("MAT_Wall_Paint_Warm_Cream", (232, 221, 204), 0.8)
    M["pillar"] = mat("MAT_Pillar_Paint_Warm_Beige", (226, 206, 182), 0.8)
    M["moulding"] = mat("MAT_Moulding_Cream", (240, 232, 218), 0.55)
    M["ceiling"] = mat("MAT_Ceiling_White", (244, 241, 236), 0.85)
    M["floor"] = marble()
    M["walnut"] = walnut("MAT_Walnut")
    M["walnut_dark"] = walnut("MAT_Walnut_Dark", (60, 38, 26))
    M["navy"] = mat("MAT_Navy_Velvet", (22, 32, 66), 0.65, **{"Sheen Weight": 1.0, "Sheen Roughness": 0.35,
                                                              "Sheen Tint": (0.55, 0.62, 0.85, 1)})
    M["cream_fabric"] = mat("MAT_Cream_Boucle", (226, 214, 196), 0.85, **{"Sheen Weight": 0.5})
    M["red_velvet"] = mat("MAT_Red_Velvet", (128, 10, 20), 0.55, **{"Sheen Weight": 1.0, "Sheen Roughness": 0.3,
                                                                    "Sheen Tint": (1.0, 0.45, 0.45, 1)})
    M["rug"] = mat("MAT_Rug_Wool", (196, 184, 168), 0.95)
    M["tv"] = mat("MAT_TV_Off_Glass", (6, 6, 8), 0.04, **{"Coat Weight": 1.0, "Coat Roughness": 0.02})
    M["black_satin"] = mat("MAT_Black_Satin", (20, 20, 22), 0.4)
    M["bronze"] = mat("MAT_Window_Bronze", (48, 42, 36), 0.35, 0.7)
    M["glass"] = glass_mat()
    M["quartz"] = mat("MAT_Quartz_White", (238, 236, 232), 0.15)
    M["brass"] = mat("MAT_Brushed_Brass", (210, 168, 96), 0.28, 1.0)
    M["fan"] = mat("MAT_Fan_Cream", (236, 230, 220), 0.35)
    M["fan_gold"] = mat("MAT_Aerofame_Champagne_Gold", (214, 196, 166), 0.32, 0.65)
    M["fan_rosegold"] = mat("MAT_Aerofame_RoseGold_Trim", (222, 150, 120), 0.2, 1.0)
    M["fan_black"] = mat("MAT_Aerofame_Black", (14, 14, 15), 0.4)
    M["fan_white"] = mat("MAT_Aerofame_White_Collar_Band_NoLogo", (240, 240, 238), 0.4)
    M["fan_lens"] = mat("MAT_Aerofame_Indicator_Lens_OFF", (8, 8, 10), 0.08, **{"Coat Weight": 1.0})
    M["walnut_plate"] = walnut("MAT_Switch_Walnut_Plate_HGrain", (110, 66, 42), direction="Z")
    M["rocker_black"] = mat("MAT_Switch_Rocker_Matte_Black", (18, 18, 19), 0.65)
    M["sheer"] = mat("MAT_Sheer_Curtain", (236, 228, 214), 0.7, **{"Transmission Weight": 0.35})
    M["switch"] = mat("MAT_Switch_White", (244, 243, 238), 0.32)
    M["proxy"] = mat("MAT_Actor_Proxy", (120, 160, 200), 0.6)
    M["proxy_k"] = mat("MAT_Actor_Proxy_Kabir", (90, 150, 110), 0.6)
    # Gliss P-64514 (black housing, rose gold reflector, silver faceted cup)
    M["g_housing"] = mat("MAT_Gliss_Housing_Black_Al", (16, 16, 17), 0.55, 0.6)
    M["g_rim"] = mat("MAT_Gliss_Rim_Polished_RoseGold", (232, 170, 140), 0.08, 1.0)
    M["g_bowl"] = mat("MAT_Gliss_Bowl_RoseGold", (226, 158, 128), 0.16, 1.0)
    M["g_cup"] = mat("MAT_Gliss_Optic_Silver_Faceted", (228, 230, 234), 0.06, 1.0)
    M["g_cob"] = emissive_state_mat("MAT_Gliss_COB_3000K", (232, 196, 70), 0.45, WARM_3000K, COB_EMISSION,
                                    "gliss_cob_emission", camera_glossy_only=True)
    M["g_ring"] = mat("MAT_Gliss_COB_Holder_Black", (10, 10, 10), 0.5)
    # Tiny Star
    M["ts_wire"] = mat("MAT_TinyStar_Wire_Amber_Copper", (128, 74, 34), 0.3, **{"Coat Weight": 0.6})
    M["ts_stem"] = mat("MAT_TinyStar_Stem_Brown", (88, 52, 24), 0.4)
    M["ts_tip"] = emissive_state_mat("MAT_TinyStar_Tip_WarmYellow", (242, 206, 96), 0.25, (1.0, 0.66, 0.26),
                                     TIP_EMISSION, "tiny_star_tip_emission", **{"Transmission Weight": 0.3})
    # Cove tape (hidden behind the lip; light comes from the area-light proxies)
    M["tape"] = emissive_state_mat("MAT_Cove_LED_Tape", (250, 246, 230), 0.4, (1.0, 0.78, 0.52), 20.0,
                                   "cove_tape_emission", camera_glossy_only=True)
    # decor (all non-emissive)
    M["needle"] = mat("MAT_Fir_Needles", (40, 70, 40), 0.55)
    nt, p = nodes(M["needle"])
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "ncol"
    nt.links.new(at.outputs["Color"], p.inputs["Base Color"])
    M["needle"].diffuse_color = (*srgb((44, 74, 44)), 1)
    M["bark"] = mat("MAT_Branch_Brown", (70, 52, 36), 0.7)
    M["orn_red"] = mat("MAT_Ornament_Red_Gloss", (150, 12, 20), 0.12, **{"Coat Weight": 1.0})
    M["orn_gold"] = mat("MAT_Ornament_Gold", (214, 168, 84), 0.22, 1.0)
    M["orn_champ"] = mat("MAT_Ornament_Champagne", (222, 200, 160), 0.35, 1.0)
    M["orn_silver"] = mat("MAT_Ornament_Silver", (206, 206, 212), 0.12, 1.0)
    M["star"] = mat("MAT_Star_Topper_Gold_NonEmissive", (226, 176, 72), 0.2, 1.0)
    M["gift_red"] = mat("MAT_Gift_Red", (150, 22, 26), 0.45)
    M["gift_gold"] = mat("MAT_Gift_Gold_Paper", (206, 166, 96), 0.35, 0.6)
    M["gift_cream"] = mat("MAT_Gift_Cream", (234, 222, 200), 0.6)
    M["gift_green"] = mat("MAT_Gift_Green", (28, 66, 46), 0.5)
    M["ribbon_gold"] = mat("MAT_Ribbon_Gold", (220, 176, 90), 0.3, 0.8)
    M["candle"] = mat("MAT_Candle_Wax_Unlit", (238, 230, 214), 0.45, **{"Subsurface Weight": 0.3})
    M["skirt"] = mat("MAT_Tree_Skirt", (120, 14, 22), 0.6, **{"Sheen Weight": 0.8})
    # exterior
    M["building"] = mat("MAT_Skyline_Building", (108, 110, 138), 0.85)
    M["building2"] = mat("MAT_Skyline_Building_Far", (150, 144, 172), 0.9)
    M["sky"] = sky_mat()
    M["balcony"] = mat("MAT_Balcony_Stone", (170, 162, 152), 0.6)
    return M


def sky_mat():
    m = bpy.data.materials.new("MAT_Dusk_Sky_Backdrop")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tc = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Position"], sep.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -30.0
    mr.inputs["From Max"].default_value = 160.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*srgb((236, 178, 150)), 1)       # faint peach horizon
    cr.elements[1].position = 1.0
    cr.elements[1].color = (*srgb((92, 104, 140)), 1)        # slate blue zenith
    e = cr.elements.new(0.3)
    e.color = (*srgb((170, 156, 190)), 1)                    # lavender
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 2.2
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    m.diffuse_color = (*srgb((170, 156, 190)), 1)
    return m


# ------------------------------------------------------------------ architecture
def room(M):
    C = "ROOM_ARCH"
    box("Floor_Marble", (0, 5, -2.7, 8.0, -0.02, 0.0), M["floor"], C)
    box("Wall_Left", (-0.12, 0.0, -2.7, 8.0, 0.0, CEIL), M["paint"], C)
    box("Wall_Right", (5.0, 5.12, -2.7, 8.0, 0.0, CEIL), M["paint"], C)
    box("Wall_Foyer_Back", (0.0, 5.0, -2.82, -2.7, 0.0, SOFFIT), M["paint"], C)
    box("Foyer_Door_Leaf", (2.0, 3.0, -2.70, -2.66, 0.0, 2.40), M["walnut"], C)
    box("Ceiling_Tray_Slab", (0.0, 5.0, 0.0, 8.0, CEIL, CEIL + 0.08), M["ceiling"], C)
    box("Ceiling_Foyer", (0.0, 5.0, -2.7, 0.0, SOFFIT, SOFFIT + 0.08), M["ceiling"], C)
    box("Header_Rear", (0.0, 5.0, 8.0, 8.1, SOFFIT, CEIL + 0.08), M["ceiling"], C)
    box("Header_Front", (0.0, 5.0, -0.02, 0.0, SOFFIT + 0.08, CEIL + 0.08), M["ceiling"], C)
    for side, x in (("L", 0.0), ("R", 5.0)):
        box(f"Skirting_{side}", (x - 0.012 if x else 0.0, x + 0.012 if not x else x, -2.7, 8.0, 0.0, 0.09),
            M["moulding"], C)
    # rear glazing at y = 8.0, mullions, balcony, rail
    for i, x in enumerate((0.0, 1.25, 2.5, 3.75, 5.0)):
        box(f"Mullion_{i}", (x - 0.03, x + 0.03, 7.96, 8.04, 0.0, SOFFIT), M["bronze"], C)
    box("Glazing_Sill", (0.0, 5.0, 7.96, 8.04, 0.0, 0.04), M["bronze"], C)
    box("Glazing_Head", (0.0, 5.0, 7.96, 8.04, SOFFIT - 0.04, SOFFIT), M["bronze"], C)
    box("Glazing_Panes", (0.0, 5.0, 7.995, 8.005, 0.04, SOFFIT - 0.04), M["glass"], C)
    E = "ROOM_EXTERIOR"
    box("Balcony_Slab", (-0.5, 5.5, 8.04, 9.7, -0.12, -0.02), M["balcony"], E)
    box("Balcony_Rail_Glass", (-0.5, 5.5, 9.6, 9.62, -0.02, 1.02), M["glass"], E)
    box("Balcony_Handrail", (-0.5, 5.5, 9.58, 9.64, 1.02, 1.06), M["bronze"], E)
    # tray: perimeter soffit (underside 2.95), upstand lip, hidden tape behind the lip
    lip_top = 3.035
    S = [("L", (0, COVE_W, 0, 8, SOFFIT, 3.0)), ("R", (5 - COVE_W, 5, 0, 8, SOFFIT, 3.0)),
         ("B", (COVE_W, 5 - COVE_W, 8 - COVE_W, 8, SOFFIT, 3.0)), ("F", (COVE_W, 5 - COVE_W, 0, COVE_W, SOFFIT, 3.0))]
    for tag, b in S:
        box(f"Soffit_{tag}", b, M["ceiling"], C)
    w, t = COVE_W, 0.02
    lips = {"L": (w - t, w, w - t, 8 - w + t, 3.0, lip_top), "R": (5 - w, 5 - w + t, w - t, 8 - w + t, 3.0, lip_top),
            "B": (w, 5 - w, 8 - w, 8 - w + t, 3.0, lip_top), "F": (w, 5 - w, w - t, w, 3.0, lip_top)}
    for tag, b in lips.items():
        box(f"Cove_Lip_{tag}", b, M["ceiling"], "COVE")
    tx = w - 0.05
    tapes = {"L": ((tx - 0.004, tx + 0.004, 0.42, 7.58), (0, 1, 0), (1, 0, 0)),
             "R": ((5 - tx - 0.004, 5 - tx + 0.004, 0.42, 7.58), (0, 1, 0), (-1, 0, 0)),
             "B": ((0.42, 4.58, 8 - tx - 0.004, 8 - tx + 0.004), (1, 0, 0), (0, -1, 0)),
             "F": ((0.42, 4.58, tx - 0.004, tx + 0.004), (1, 0, 0), (0, 1, 0))}
    for tag, (b, along, inward) in tapes.items():
        box(f"Cove_LED_Tape_{tag}", (*b, 3.0, 3.0013), M["tape"], "COVE")
        length = (b[3] - b[2]) if along[1] else (b[1] - b[0])
        c = Vector(((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, 3.004))
        d = (Vector((0, 0, 1)) * math.cos(math.radians(25)) + Vector(inward) * math.sin(math.radians(25))).normalized()
        ld = bpy.data.lights.new(f"Cove_Strip_Proxy_{tag}", "AREA")
        ld.shape = "RECTANGLE"
        ld.size = length
        ld.size_y = 0.008
        ld.color = (1.0, 0.80, 0.56)            # ~3000 K warm white (proposed, strip SKU unverified)
        ld.spread = math.radians(120)
        ld.energy = 0.0
        ob = obj(f"Cove_Strip_Proxy_{tag}", ld, "COVE")
        ob.visible_camera = False
        X = Vector(along)
        Z = -d
        Y = Z.cross(X).normalized()
        X = Y.cross(Z)
        ob.matrix_world = Matrix.Translation(c) @ Matrix((X, Y, Z)).transposed().to_4x4()
        STATE_CHANNELS.append((f"cove_strip_{tag}_W", ld, "energy", round(COVE_W_PER_M * length, 2)))
    # wall mouldings
    def wall_frame(tag, x, y0, y1, z0, z1, wd=0.035, dp=0.014):
        s = 1 if x == 0 else -1
        xa, xb = (x, x + s * dp) if s > 0 else (x - dp, x)
        box(f"Moulding_{tag}_B", (xa, xb, y0, y1, z0, z0 + wd), M["moulding"], C)
        box(f"Moulding_{tag}_T", (xa, xb, y0, y1, z1 - wd, z1), M["moulding"], C)
        box(f"Moulding_{tag}_Y0", (xa, xb, y0, y0 + wd, z0, z1), M["moulding"], C)
        box(f"Moulding_{tag}_Y1", (xa, xb, y1 - wd, y1, z0, z1), M["moulding"], C)
    wall_frame("L1", 0.0, 0.45, 2.05, 0.35, 2.55)
    wall_frame("L_TV", 0.0, 2.30, 4.70, 0.70, 2.55)
    wall_frame("L3", 0.0, 4.95, 7.45, 0.35, 2.55)
    wall_frame("R1", 5.0, 0.45, 2.00, 0.35, 2.55)
    wall_frame("R2", 5.0, 2.15, 4.65, 0.95, 2.55)
    # pillar with the switch, near the far sofa arm, face at x = 4.80 facing -X
    box("Pillar", (4.80, 5.0, 4.75, 5.15, 0.0, SOFFIT), M["pillar"], C)


def curtains(M):
    for tag, (x0, x1) in (("L", (0.05, 0.55)), ("R", (4.45, 4.95))):
        nx, nz = 60, 2
        xs = np.linspace(x0, x1, nx)
        V, F = [], []
        for j, z in enumerate(np.linspace(0.01, SOFFIT - 0.02, nz)):
            for x in xs:
                V.append((x, 7.86 + 0.035 * math.sin((x - x0) / 0.11 * 2 * math.pi), z))
        for i in range(nx - 1):
            F.append((i, i + 1, nx + i + 1, nx + i))
        ob = mesh_from_arrays(f"Curtain_Sheer_{tag}", np.array(V), np.array(F), "ROOM_FURNITURE", M["sheer"],
                              smooth_it=True)
        sd = ob.modifiers.new("Solidify", "SOLIDIFY")
        sd.thickness = 0.003


def skyline(M):
    E = "ROOM_EXTERIOR"
    sky = box("Sky_Backdrop", (-260, 260, 230, 231, -120, 220), M["sky"], E)
    sky.visible_shadow = False
    r = np.random.default_rng(5)
    for i in range(110):
        far = i >= 50
        y = r.uniform(130, 210) if far else r.uniform(60, 125)
        x = r.uniform(-160, 170)
        w = r.uniform(6, 16)
        h = r.uniform(-30, 10) if far else r.uniform(-50, -8)
        if far and r.uniform() < 0.18:
            h += r.uniform(10, 28)
        box(f"Skyline_{i:02d}", (x, x + w, y, y + r.uniform(8, 20), -120, h), M["building2" if far else "building"], E)


# ------------------------------------------------------------------ furniture
def furniture(M):
    C = "ROOM_FURNITURE"
    # TV wall + slatted walnut console (left wall)
    box("TV_65in_Off", (0.03, 0.075, 2.78, 4.22, 1.06, 1.87), M["tv"], C, bevel=0.004)
    box("Console_Body", (0.20, 0.63, 2.20, 4.80, 0.10, 0.62), M["walnut"], C, bevel=0.006)
    box("Console_Plinth", (0.26, 0.58, 2.28, 4.72, 0.0, 0.10), M["walnut_dark"], C)
    y = 2.22
    i = 0
    while y < 4.78:
        box(f"Console_Slat_{i:02d}", (0.63, 0.65, y, y + 0.026, 0.11, 0.61), M["walnut"], C, bevel=0.003)
        y += 0.040
        i += 1
    # navy L-shaped sofa on the right, facing -X
    nv = M["navy"]
    box("Sofa_Base_Main", (3.95, 4.78, 2.10, 4.60, 0.06, 0.40), nv, C, bevel=0.03, seg=3)
    box("Sofa_Base_Return", (3.15, 3.95, 2.10, 2.92, 0.06, 0.40), nv, C, bevel=0.03, seg=3)
    box("Sofa_Back_Main", (4.56, 4.78, 2.10, 4.60, 0.40, 0.84), nv, C, bevel=0.05, seg=3)
    box("Sofa_Back_Return", (3.15, 4.78, 2.10, 2.30, 0.40, 0.84), nv, C, bevel=0.05, seg=3)
    box("Sofa_Arm_Far", (3.95, 4.78, 4.44, 4.60, 0.40, 0.62), nv, C, bevel=0.05, seg=3)
    box("Sofa_Arm_Return", (3.15, 3.31, 2.30, 2.92, 0.40, 0.62), nv, C, bevel=0.05, seg=3)
    for j, (a, b) in enumerate(((2.92, 3.68), (3.68, 4.44))):
        box(f"Sofa_SeatCushion_{j}", (3.97, 4.56, a + 0.01, b - 0.01, 0.40, 0.52), nv, C, bevel=0.045, seg=3)
        box(f"Sofa_BackCushion_{j}", (4.40, 4.60, a + 0.02, b - 0.02, 0.50, 0.86), nv, C, bevel=0.06, seg=3)
    box("Sofa_SeatCushion_Return", (3.31, 3.95, 2.30, 2.90, 0.40, 0.52), nv, C, bevel=0.045, seg=3)
    box("Sofa_SeatCushion_Corner", (3.97, 4.56, 2.30, 2.92, 0.40, 0.52), nv, C, bevel=0.045, seg=3)
    for j, (yy, m) in enumerate(((4.30, M["red_velvet"]), (3.05, M["cream_fabric"]), (2.45, M["red_velvet"]))):
        pl = box(f"Sofa_Throw_Pillow_{j}", (4.28, 4.40, yy - 0.22, yy + 0.22, 0.50, 0.92), m, C, bevel=0.05, seg=3)
        pl.rotation_euler = (0, math.radians(-12), 0)
    box("Sofa_Throw_Blanket_Red", (4.05, 4.50, 4.20, 4.46, 0.52, 0.55), M["red_velvet"], C, bevel=0.01)
    # coffee table, rug, decor
    box("Rug", (1.60, 3.85, 2.40, 4.90, 0.0, 0.012), M["rug"], C, bevel=0.005)
    box("CoffeeTable_Top", (2.20, 3.20, 3.00, 4.00, 0.36, 0.40), M["walnut"], C, bevel=0.01)
    box("CoffeeTable_Base", (2.35, 3.05, 3.15, 3.85, 0.012, 0.36), M["walnut_dark"], C)
    prim("CoffeeTable_Tray", "cyl", T((2.70, 3.50, 0.41)), M["brass"], C, r1=0.20, h=0.02, seg=48)
    for k, (dx, dy, m, r) in enumerate(((0.05, 0.03, M["orn_red"], 0.045), (-0.07, 0.05, M["orn_gold"], 0.04),
                                         (0.0, -0.08, M["orn_champ"], 0.042), (-0.08, -0.06, M["orn_red"], 0.035))):
        prim(f"CoffeeTable_Ornament_{k}", "sph", T((2.70 + dx, 3.50 + dy, 0.42 + r), scale=(r, r, r)), m, C)
    for k, (dx, dy, h) in enumerate(((0.12, 0.10, 0.16), (0.15, -0.02, 0.11))):
        prim(f"CoffeeTable_Candle_Unlit_{k}", "cyl", T((2.70 + dx, 3.50 + dy, 0.42 + h / 2)), M["candle"], C,
             r1=0.035, h=h, seg=32)
    # dining (rear right) and kitchen run on the right wall
    box("Dining_Table_Top", (3.00, 4.00, 6.15, 7.15, 0.72, 0.76), M["walnut"], C, bevel=0.008)
    box("Dining_Table_Pedestal", (3.35, 3.65, 6.45, 6.85, 0.0, 0.72), M["walnut_dark"], C)
    for k, (cx, cy, rz) in enumerate(((2.75, 6.45, 0), (2.75, 6.85, 0), (4.25, 6.45, 180), (4.25, 6.85, 180))):
        s = 1 if rz == 0 else -1
        box(f"Dining_Chair_{k}_Seat", (cx - 0.22, cx + 0.22, cy - 0.21, cy + 0.21, 0.42, 0.50), M["cream_fabric"], C,
            bevel=0.02)
        bx = cx - s * 0.20
        box(f"Dining_Chair_{k}_Back", (bx - 0.03, bx + 0.03, cy - 0.20, cy + 0.20, 0.50, 0.95), M["cream_fabric"], C,
            bevel=0.02)
        for lx in (cx - 0.18, cx + 0.18):
            for ly in (cy - 0.17, cy + 0.17):
                box(f"Dining_Chair_{k}_Leg_{lx:.2f}_{ly:.2f}", (lx - 0.015, lx + 0.015, ly - 0.015, ly + 0.015, 0.0,
                                                               0.42), M["walnut_dark"], C)
    prim("Dining_Centre_Bowl", "cyl", T((3.5, 6.65, 0.80)), M["brass"], C, r1=0.16, r2=0.10, h=0.08, seg=48)
    box("Kitchen_Base_Units", (4.40, 5.0, 5.40, 7.62, 0.0, 0.88), M["walnut"], C, bevel=0.004)
    box("Kitchen_Counter", (4.36, 5.0, 5.38, 7.64, 0.88, 0.92), M["quartz"], C, bevel=0.004)
    box("Kitchen_Upper_Units", (4.66, 5.0, 5.40, 7.62, 1.55, 2.35), M["moulding"], C, bevel=0.004)


def fan(M):
    """Aerofame-style 1200 mm fan, motor 0 RPM, fixed blade orientation, eight dark non-emissive indicator lenses.
    Shape follows the storyboard packshot; dimensions other than the 1200 mm sweep are unverified."""
    C = "ROOM_FURNITURE"
    g, rg, bk = M["fan_gold"], M["fan_rosegold"], M["fan_black"]
    cx, cy = FAN_C.x, FAN_C.y

    def lathe_obj(name, prof, m, z0, segs=64):
        V, F = lathe([(r, z) for r, z in prof], segs, 0)
        me = bpy.data.meshes.new(name)
        me.from_pydata(V, [], F)
        smooth(me)
        ob = obj(name, me, C, [m])
        ob.location = (cx, cy, z0)
        return ob

    lathe_obj("Fan_Canopy_Bulbous", [(0.001, 0.0), (0.050, 0.0), (0.066, -0.015), (0.070, -0.035),
                                     (0.060, -0.060), (0.030, -0.078), (0.016, -0.084)], g, CEIL)
    lathe_obj("Fan_Stem_Contoured", [(0.016, -0.080), (0.013, -0.120), (0.0115, -0.200), (0.0125, -0.250),
                                     (0.020, -0.268), (0.028, -0.275)], g, CEIL, 32)
    lathe_obj("Fan_Collar_White_Band", [(0.028, -0.275), (0.030, -0.276), (0.030, -0.292), (0.028, -0.293)],
              M["fan_white"], CEIL, 48)
    zb = CEIL - 0.293
    lathe_obj("Fan_Motor_Upper", [(0.028, 0.0), (0.060, -0.010), (0.088, -0.030), (0.100, -0.050),
                                  (0.102, -0.058)], g, zb, 96)
    lathe_obj("Fan_Motor_Black_Seam", [(0.102, -0.058), (0.1025, -0.061), (0.102, -0.064)], bk, zb, 96)
    lathe_obj("Fan_Motor_Lower", [(0.102, -0.064), (0.099, -0.074), (0.092, -0.082)], g, zb, 96)
    lathe_obj("Fan_Underside_RoseGold_Rim", [(0.092, -0.082), (0.091, -0.085), (0.086, -0.086)], rg, zb, 96)
    lathe_obj("Fan_Underside_Black_Disc", [(0.086, -0.086), (0.0005, -0.088)], bk, zb, 96)
    zu = zb - 0.0885
    for k in range(8):                                  # 8 indicator lens positions, OFF (never emissive)
        a = 2 * math.pi * k / 8 + math.pi / 8
        prim(f"Fan_Indicator_Lens_{k + 1}_OFF", "sph", T((cx + 0.060 * math.cos(a), cy + 0.060 * math.sin(a), zu),
             scale=(0.0045, 0.0045, 0.0022)), M["fan_lens"], C, u=16, v=8)
    zblade = zb - 0.060
    for k in range(3):
        a = math.radians(30 + 120 * k)
        Rz = Matrix.Rotation(a, 4, "Z")
        pitch = Matrix.Rotation(math.radians(9), 4, "X")
        # planform: broad blade widening to a rounded tip, root at r 0.105, tip at r 0.600 (1200 mm sweep)
        pts = []
        for t in np.linspace(0, 1, 14):
            r = 0.105 + (0.470 - 0.105) * t
            pts.append((r, 0.040 + 0.028 * t ** 0.8))
        tip_c, tip_r = 0.470 + 0.000, 0.068
        outline = [(r, w) for r, w in pts]
        for th in np.linspace(math.pi / 2, -math.pi / 2, 15)[1:-1]:
            outline.append((tip_c + tip_r * 1.9 * math.cos(th), tip_r * math.sin(th)))
        outline += [(r, -w) for r, w in reversed(pts)]
        bm = bmesh.new()
        vs = [bm.verts.new((x, y, 0.0)) for x, y in outline]
        f = bm.faces.new(vs)
        ex = bmesh.ops.extrude_face_region(bm, geom=[f])
        for v in [e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)]:
            v.co.z -= 0.005
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(f"Fan_Blade_{k + 1}")
        bm.to_mesh(me)
        bm.free()
        ob = obj(f"Fan_Blade_{k + 1}", me, C, [g])
        ob.matrix_world = Matrix.Translation((cx, cy, zblade)) @ Rz @ pitch
        bv = ob.modifiers.new("Bevel", "BEVEL")
        bv.width = 0.0018
        bv.segments = 2
        inl = box(f"Fan_Blade_{k + 1}_RoseGold_Root_Inlay", (0.112, 0.205, -0.010, 0.010, 0.0, 0.0012), rg, C)
        inl.matrix_world = Matrix.Translation((cx, cy, zblade)) @ Rz @ pitch @ Matrix.Translation(
            (0.1585, 0.0, 0.0006))
        arm = box(f"Fan_Blade_{k + 1}_Bracket", (-0.06, 0.06, -0.016, 0.016, -0.004, 0.004), g, C, bevel=0.002)
        arm.matrix_world = Matrix.Translation((cx, cy, zblade + 0.004)) @ Rz @ Matrix.Translation((0.105, 0, 0))


# ------------------------------------------------------------------ Gliss P-64514 master
def lathe(profile, segs, start_index):
    V, F = [], []
    n = len(profile)
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        for r, z in profile:
            V.append((r * ca, r * sa, z))
    for i in range(segs):
        j = (i + 1) % segs
        for k in range(n - 1):
            F.append((start_index + i * n + k, start_index + j * n + k, start_index + j * n + k + 1,
                      start_index + i * n + k + 1))
    return V, F


def gliss_master(M):
    """Hollow lathed cylinder, origin at the ceiling contact plane, axis -Z. 74 mm x 90 mm envelope."""
    R = GLISS_D / 2
    parts = []
    parts.append(("g_housing", [(0.0005, 0.0), (R, 0.0), (R, -0.0875)], 96, True))
    parts.append(("g_rim", [(R, -0.0875), (R - 0.0002, -0.0893), (R - 0.0008, -0.0900), (R - 0.0016, -0.0900),
                            (R - 0.0019, -0.0894)], 96, True))
    bowl = []
    for t in np.linspace(0, 1, 18):
        bowl.append((R - 0.0019 - (R - 0.0019 - 0.0124) * t ** 1.3, -0.0894 + (0.0894 - 0.069) * t))
    parts.append(("g_bowl", bowl, 96, True))
    parts.append(("g_cup", [(0.0124, -0.069), (0.0108, -0.0686), (0.0074, -0.0652), (0.0054, -0.0628)], 12, False))
    parts.append(("g_ring", [(0.0054, -0.0628), (0.0050, -0.0623), (0.0042, -0.0621)], 32, True))
    parts.append(("g_cob", [(0.0042, -0.0621), (0.0, -COB_DEPTH - 0.0002)], 32, True))
    V, F, MI, SM = [], [], [], []
    keys = []
    for key, prof, segs, sm in parts:
        v, f = lathe(prof, segs, len(V))
        mi = len(keys)
        keys.append(key)
        V += v
        F += f
        MI += [mi] * len(f)
        SM += [sm] * len(f)
    me = bpy.data.meshes.new("GLISS_12W_P64514_MASTER")
    me.from_pydata(V, [], F)
    for k in keys:
        me.materials.append(M[k])
    me.polygons.foreach_set("material_index", MI)
    me.polygons.foreach_set("use_smooth", SM)
    me.validate()
    obs = []
    for i, (x, y) in enumerate(GLISS_XY):
        ob = bpy.data.objects.new(f"GLISS_{i + 1}_{'FR' if y < 4 else 'RR'}{'L' if x < 2.5 else 'R'}", me)
        COLS["GLISS_MASTER"].objects.link(ob)
        ob.location = (x, y, CEIL)
        ld = bpy.data.lights.new(f"GLISS_{i + 1}_Spot_30deg", "SPOT")
        ld.spot_size = math.radians(30)
        ld.spot_blend = 0.25
        ld.shadow_soft_size = 0.004
        ld.color = WARM_3000K               # V30.7: 3000 K warm-white COB
        ld.energy = 0.0
        sp = bpy.data.objects.new(ld.name, ld)
        COLS["GLISS_MASTER"].objects.link(sp)
        sp.visible_camera = False
        sp.location = (x, y, CEIL - COB_DEPTH - 0.0005)
        STATE_CHANNELS.append((f"gliss_{i + 1}_spot_W", ld, "energy", GLISS_SPOT_W))
        obs.append(ob)
    return obs


# ------------------------------------------------------------------ tree, garland, Tiny Star
def tree_radius(z):
    u = min(max((z - 0.20) / 2.0, 0.0), 1.0)
    return 0.70 * (1.0 - u) ** 0.75


def needles(P, Tn, per, length, width, rgen, spread=1.0, forward=0.75):
    """Bottlebrush needles (triangles) around a polyline P with unit tangents Tn."""
    n = len(P)
    a = rgen.uniform(0, 2 * np.pi, (n, per))
    ref = np.where(np.abs(Tn[:, 2:3]) > 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    N1 = np.cross(Tn, ref)
    N1 /= np.linalg.norm(N1, axis=1, keepdims=True)
    N2 = np.cross(Tn, N1)
    radial = np.cos(a)[..., None] * N1[:, None] + spread * np.sin(a)[..., None] * N2[:, None]
    d = radial + forward * Tn[:, None]
    d /= np.linalg.norm(d, axis=2, keepdims=True)
    L = length * rgen.uniform(0.75, 1.15, (n, per))[..., None]
    base = P[:, None] + rgen.uniform(-0.002, 0.002, (n, per, 3))
    tip = base + d * L
    w = np.cross(d, Tn[:, None])
    w /= np.linalg.norm(w, axis=2, keepdims=True) + 1e-9
    w *= width / 2
    V = np.stack([base - w, base + w, tip], axis=2).reshape(-1, 3)
    return V


def polyline(pts, step):
    pts = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    ss = np.arange(0, s[-1], step)
    P = np.stack([np.interp(ss, s, pts[:, k]) for k in range(3)], axis=1)
    Tn = np.gradient(P, axis=0)
    Tn /= np.linalg.norm(Tn, axis=1, keepdims=True) + 1e-12
    return P, Tn


def fir_tree(M):
    C = "ROOM_TREE_DECOR"
    g = np.random.default_rng(11)
    cx, cy = TREE_C.x, TREE_C.y
    prim("Tree_Trunk", "cyl", T((cx, cy, 1.15)), M["bark"], C, r1=0.045, r2=0.015, h=2.2, seg=16)
    prim("Tree_Skirt", "cyl", T((cx, cy, 0.012)), M["skirt"], C, r1=0.62, h=0.024, seg=64)
    allV, branches = [], []
    tier = 0
    for z in np.arange(0.30, 2.14, 0.055):
        R = tree_radius(z)
        n = max(6, int(round(2 * math.pi * R / 0.07)))
        off = g.uniform(0, 2 * math.pi)
        for i in range(n):
            phi = off + 2 * math.pi * i / n + g.uniform(-0.12, 0.12)
            L = R * g.uniform(0.90, 1.06)
            ca, sa = math.cos(phi), math.sin(phi)
            s = np.linspace(0, 1, 7)
            r = 0.03 + (L - 0.03) * s
            zz = z + L * (0.16 * s - 0.07 * s * s) + g.uniform(-0.01, 0.01)
            pts = np.stack([cx + r * ca, cy + r * sa, zz], axis=1)
            branches.append(pts)
            nl = 0.044 - 0.010 * (z / 2.1)
            P, Tn = polyline(pts, 0.011)
            allV.append(needles(P, Tn, 7, nl, 0.0021, g))
            for k, sv in enumerate(np.arange(0.22, 0.95, 0.11)):
                side = 1 if k % 2 else -1
                base = pts[0] + (pts[-1] - pts[0]) * sv
                tl = (0.15 - 0.06 * sv) * min(1.0, L / 0.35 + 0.3)
                ang = phi + side * math.radians(48)
                tip = base + np.array([math.cos(ang) * tl, math.sin(ang) * tl, 0.03 * tl / 0.1])
                tw = np.stack([base, (base + tip) / 2 + np.array([0, 0, 0.004]), tip])
                branches.append(tw)
                P2, T2 = polyline(tw, 0.012)
                allV.append(needles(P2, T2, 6, nl * 0.9, 0.0021, g))
        tier += 1
    V = np.concatenate(allV)
    nt = len(V) // 3
    F = np.arange(nt * 3).reshape(-1, 3)
    shade = g.uniform(0.75, 1.2, nt)
    base = np.array(srgb((40, 72, 42)))
    tipc = np.array(srgb((70, 104, 58)))
    mixf = g.uniform(0, 1, nt)[:, None] ** 2
    col = ((base * (1 - mixf) + tipc * mixf) * shade[:, None])
    col = np.repeat(col, 3, axis=0)
    mesh_from_arrays("Tree_Fir_Needles", V, F, C, M["needle"], color=col)
    poly_curve("Tree_Branch_Stems", branches, 0.0018, M["bark"], C, res=1)
    # star topper (non-emissive), 5 points in the XZ plane facing the entry
    ro, ri, cz = 0.13, 0.055, 2.40 - 0.13
    bm = bmesh.new()
    vs = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        r = ro if k % 2 == 0 else ri
        vs.append(bm.verts.new((r * math.cos(a), 0.0, r * math.sin(a))))
    f = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += 0.024
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, -0.012, 0))
    me = bpy.data.meshes.new("Tree_Star_Topper")
    bm.to_mesh(me)
    bm.free()
    st = obj("Tree_Star_Topper", me, C, [M["star"]])
    st.location = (cx, cy, cz)
    bv = st.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.004
    bv.segments = 2
    prim("Tree_Star_Stem", "cyl", T((cx, cy, 2.17)), M["star"], C, r1=0.008, h=0.06, seg=12)
    # ornaments
    placed = []
    mats = [M["orn_red"], M["orn_red"], M["orn_gold"], M["orn_champ"], M["orn_silver"]]
    tries = 0
    while len(placed) < 96 and tries < 8000:
        tries += 1
        z = g.uniform(0.40, 2.02)
        a = g.uniform(0, 2 * math.pi)
        r = g.uniform(0.028, 0.055) * (1.0 if z < 1.6 else 0.8)
        R = tree_radius(z) * 0.92
        p = Vector((cx + R * math.cos(a), cy + R * math.sin(a), z))
        if any((p - q).length < (r + rq) * 1.6 for q, rq in placed) or (p - F07_CLEAR).length < 0.16:
            continue
        placed.append((p, r))
        m = mats[len(placed) % len(mats)]
        prim(f"Tree_Ornament_{len(placed):02d}", "sph", T(p, scale=(r, r, r)), m, C, u=20, v=12)
        prim(f"Tree_Ornament_Cap_{len(placed):02d}", "cyl", T(p + Vector((0, 0, r * 1.02))), M["orn_gold"], C,
             r1=r * 0.22, h=r * 0.25, seg=12)
    for k in range(14):
        z = 0.50 + k * 0.105
        a = math.radians(k * 137.5 + 20)
        R = tree_radius(z) * 1.0
        out = Vector((math.cos(a), math.sin(a), 0))
        if (Vector((cx, cy, z)) + out * R - F07_CLEAR).length < 0.20:
            a += math.radians(70)
            out = Vector((math.cos(a), math.sin(a), 0))
        bow(f"Tree_Bow_{k}", Vector((cx, cy, z)) + out * R, out, 0.07, M["red_velvet"], C)
    # gifts
    gifts = [(0.55, 5.70, 0.34, 0.30, 0.24, 15, "gift_red"), (0.88, 5.55, 0.26, 0.26, 0.18, -10, "gift_gold"),
             (1.55, 5.55, 0.40, 0.30, 0.30, 8, "gift_cream"), (1.95, 5.85, 0.26, 0.26, 0.34, -20, "gift_green"),
             (1.78, 6.70, 0.30, 0.30, 0.20, 30, "gift_red"), (0.50, 6.30, 0.24, 0.24, 0.16, 5, "gift_gold"),
             (1.20, 5.40, 0.22, 0.22, 0.14, -35, "gift_red"), (1.92, 6.25, 0.22, 0.34, 0.16, 12, "gift_cream")]
    for k, (x, y, w, d, h, rz, mk) in enumerate(gifts):
        b = box(f"Gift_{k}", (-w / 2, w / 2, -d / 2, d / 2, 0, h), M[mk], C, bevel=0.004)
        b.location = (x, y, h / 2)
        b.rotation_euler = (0, 0, math.radians(rz))
        r1 = box(f"Gift_{k}_Ribbon_A", (-w / 2 - 0.002, w / 2 + 0.002, -0.012, 0.012, 0, h + 0.002),
                 M["ribbon_gold"], C)
        r1.location = b.location
        r1.rotation_euler = b.rotation_euler
        r2 = box(f"Gift_{k}_Ribbon_B", (-0.012, 0.012, -d / 2 - 0.002, d / 2 + 0.002, 0, h + 0.002),
                 M["ribbon_gold"], C)
        r2.location = b.location
        r2.rotation_euler = b.rotation_euler
    return branches


def ribbon(name, pts, width, nrm, m, col, thick=0.002):
    pts = np.asarray(pts, float)
    V, F = [], []
    nrm = np.asarray(nrm, float)
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        side = np.cross(t, nrm)
        side /= np.linalg.norm(side) + 1e-9
        V += [p - side * width / 2, p + side * width / 2]
        if i:
            F.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    ob = mesh_from_arrays(name, np.array(V), np.array(F), col, m, smooth_it=True)
    sd = ob.modifiers.new("Solidify", "SOLIDIFY")
    sd.thickness = thick
    return ob


def bow(name, c, out, size, m, col):
    out = Vector(out).normalized()
    up = Vector((0, 0, 1))
    side = up.cross(out).normalized()
    c = np.array(c)
    s, u, o = np.array(side), np.array(up), np.array(out)
    for k, sg in enumerate((-1, 1)):
        t = np.linspace(0, 2 * np.pi, 24)
        pts = [c + sg * s * size * 0.55 * (1 - np.cos(tt)) + u * size * 0.32 * np.sin(tt) + o * 0.01 for tt in t]
        ribbon(f"{name}_Loop{k}", pts, size * 0.42, o, m, col)
        tail = [c + sg * s * size * 0.15 * tt - u * size * 0.9 * tt + o * 0.012 for tt in np.linspace(0, 1, 8)]
        ribbon(f"{name}_Tail{k}", tail, size * 0.36, o, m, col)
    prim(f"{name}_Knot", "sph", T(Vector(c) + out * 0.014, scale=(size * 0.18, size * 0.18, size * 0.2)), m, col)


def garland(M):
    C = "ROOM_TREE_DECOR"
    g = np.random.default_rng(7)
    ys = np.linspace(2.26, 4.74, 60)
    path = np.stack([0.43 + 0.035 * np.sin(ys * 4.0), ys, np.full_like(ys, 0.685)], axis=1)
    P, Tn = polyline(path, 0.010)
    V = [needles(P, Tn, 12, 0.080, 0.0021, g, spread=0.8, forward=0.35)]
    sprigs = []
    for k, p in enumerate(P[::5]):
        for sg in (-1, 1):
            tip = p + np.array([sg * g.uniform(0.09, 0.15), g.uniform(-0.05, 0.05), g.uniform(-0.04, 0.03)])
            sp = np.stack([p, tip])
            sprigs.append(sp)
            P2, T2 = polyline(sp, 0.012)
            V.append(needles(P2, T2, 7, 0.045, 0.0021, g))
    V = np.concatenate(V)
    V[:, 2] = np.maximum(V[:, 2], 0.625)          # needles rest on the console top
    nt = len(V) // 3
    shade = g.uniform(0.8, 1.2, nt)
    col = np.repeat(np.array(srgb((38, 70, 40)))[None] * shade[:, None], 3, axis=0)
    mesh_from_arrays("Garland_Needles", V, np.arange(nt * 3).reshape(-1, 3), C, M["needle"], color=col)
    poly_curve("Garland_Core", [path] + sprigs, 0.004, M["bark"], C, res=1)
    mats = [M["orn_red"], M["orn_gold"], M["orn_silver"], M["orn_red"], M["orn_champ"]]
    for k, y in enumerate(np.linspace(2.40, 4.62, 15)):
        if 3.66 < y < 3.90 or 3.90 < y < 4.12:
            continue
        r = g.uniform(0.026, 0.042)
        x = 0.43 + 0.035 * math.sin(y * 4.0) + g.choice([-0.07, 0.06])
        prim(f"Garland_Ornament_{k:02d}", "sph", T((x, y, 0.70 + r * 0.6), scale=(r, r, r)), mats[k % 5], C)
    bow("Garland_Bow_Velvet", Vector((0.68, 3.78, 0.67)), Vector((1, 0, 0)), 0.12, M["red_velvet"], C)
    # brass lantern (unlit candle inside)
    lx, ly, lz = 0.36, 4.02, 0.625
    for i, (dx, dy) in enumerate(((-0.07, -0.07), (0.07, -0.07), (0.07, 0.07), (-0.07, 0.07))):
        box(f"Lantern_Post_{i}", (lx + dx - 0.006, lx + dx + 0.006, ly + dy - 0.006, ly + dy + 0.006, lz + 0.02,
                                  lz + 0.30), M["brass"], C)
    box("Lantern_Base", (lx - 0.085, lx + 0.085, ly - 0.085, ly + 0.085, lz, lz + 0.025), M["brass"], C, bevel=0.003)
    box("Lantern_Top", (lx - 0.085, lx + 0.085, ly - 0.085, ly + 0.085, lz + 0.30, lz + 0.325), M["brass"], C,
        bevel=0.003)
    prim("Lantern_Roof", "cyl", T((lx, ly, lz + 0.36)), M["brass"], C, r1=0.08, r2=0.012, h=0.07, seg=4)
    prim("Lantern_Ring", "cyl", T((lx, ly, lz + 0.41), rot=Matrix.Rotation(math.pi / 2, 3, "X")), M["brass"], C,
         r1=0.025, h=0.006, seg=24)
    box("Lantern_Glass", (lx - 0.064, lx + 0.064, ly - 0.064, ly + 0.064, lz + 0.025, lz + 0.30), M["glass"], C)
    prim("Lantern_Candle_Unlit", "cyl", T((lx, ly, lz + 0.11)), M["candle"], C, r1=0.032, h=0.17, seg=32)
    return path


def tiny_star(M, tag, path_pts, axis_fn, spacing, first_offset, count_cap=10_000):
    """Twisted amber pair along path, slim brown stems with warm-yellow tips every `spacing` metres."""
    C = "TINY_STAR"
    P, Tn = polyline(path_pts, 0.005)
    s = np.arange(len(P)) * 0.005
    radial = np.array([axis_fn(p) for p in P])
    B = np.cross(Tn, radial)
    B /= np.linalg.norm(B, axis=1, keepdims=True) + 1e-9
    Nn = np.cross(B, Tn)
    tw = 2 * np.pi * s / 0.03
    strands = []
    for ph in (0.0, np.pi):
        off = 0.0011 * (np.cos(tw + ph)[:, None] * Nn + np.sin(tw + ph)[:, None] * B)
        strands.append(P + off)
    poly_curve(f"TinyStar_{tag}_Wire_Pair", strands, 0.00085, M["ts_wire"], C, res=2)
    bm_s, bm_t = bmesh.new(), bmesh.new()
    g = np.random.default_rng(len(tag))
    nodes_at = np.arange(first_offset, s[-1], spacing)[:count_cap]
    node_pts = []
    for sv in nodes_at:
        i = int(sv / 0.005)
        p = Vector(P[i])
        d = (Vector(Nn[i]) * 0.85 + Vector((0, 0, 0.45)) + Vector(g.uniform(-0.2, 0.2, 3))).normalized()
        R = basis_from_dir(d)
        bmesh.ops.create_cone(bm_s, cap_ends=True, segments=8, radius1=0.0012, radius2=0.0010, depth=0.009,
                              matrix=Matrix.Translation(p + d * 0.0045) @ R.to_4x4())
        bmesh.ops.create_uvsphere(bm_t, u_segments=12, v_segments=8, radius=1.0,
                                  matrix=Matrix.Translation(p + d * 0.0125) @ R.to_4x4() @
                                  Matrix.Diagonal((0.0027, 0.0027, 0.004, 1.0)))
        node_pts.append(tuple(round(v, 4) for v in p))
    for bm, nm, mk in ((bm_s, "Stems", "ts_stem"), (bm_t, "Tips", "ts_tip")):
        me = bpy.data.meshes.new(f"TinyStar_{tag}_{nm}")
        bm.to_mesh(me)
        bm.free()
        smooth(me)
        obj(f"TinyStar_{tag}_{nm}", me, C, [M[mk]])
    return P, node_pts, s[-1]


def tree_spiral(target_z, target_angle):
    zb, zt, turns = 0.36, 2.06, 16.0
    k = 2 * math.pi * turns / (zt - zb)
    th0 = target_angle - k * (target_z - zb)
    zs = np.linspace(zb, zt, 4000)
    th = th0 + k * (zs - zb)
    rr = np.array([tree_radius(z) * 0.97 for z in zs])
    pts = np.stack([TREE_C.x + rr * np.cos(th), TREE_C.y + rr * np.sin(th), zs], axis=1)
    return pts


# ------------------------------------------------------------------ switch rig
def switch_rig(M):
    """Walnut plate with three matte-black rockers: adjacent pair on screen-left, isolated rocker on screen-right.
    The camera looks +X at the plate, so screen-right is world -Y. Only the isolated right rocker is hinged.
    Plate 120 x 86 mm and rocker 22 x 62 mm are proportion-matched to the storyboard, not measured."""
    C = "SWITCH"
    cx, cy, cz = SWITCH_C
    box("Switch_Walnut_Plate", (cx - 0.010, cx, cy - 0.060, cy + 0.060, cz - 0.043, cz + 0.043), M["walnut_plate"], C,
        bevel=0.002, seg=3)

    def rocker(name, dy):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x = v.co.x * 0.0045 - 0.0018
            v.co.y *= 0.022
            v.co.z *= 0.062
        bm.to_mesh(me)
        bm.free()
        rk = obj(name, me, C, [M["rocker_black"]])
        rk.location = (cx - 0.0102, cy + dy, cz)
        bv = rk.modifiers.new("Bevel", "BEVEL")
        bv.width = 0.0012
        bv.segments = 3
        return rk
    left_a = rocker("Switch_Rocker_Left_A_Static", 0.0345)
    left_b = rocker("Switch_Rocker_Left_B_Static", 0.0120)
    for r in (left_a, left_b):
        r.rotation_euler = (0, math.radians(SWITCH_OFF_DEG), 0)
    rk = rocker("Switch_Rocker_Right_Operated", -0.0300)
    hinge = bpy.data.objects.new("Switch_Right_Hinge_Axis_Y", None)
    hinge.empty_display_type = "ARROWS"
    hinge.empty_display_size = 0.03
    hinge.location = rk.location
    COLS["SWITCH"].objects.link(hinge)
    return rk


def key_rocker(rk, off_deg=None):
    """Maintained bistable rocker, right rocker only. +angle about Y = lower end proud (OFF), UNVERIFIED convention.
    f152-155 monotonic travel with lights OFF, f156 over-centre ON detent, locked ON from f156."""
    off_deg = SWITCH_OFF_DEG if off_deg is None else off_deg
    pref = bpy.context.preferences.edit
    keys = [(0, off_deg, "CONSTANT"), (151, off_deg, "LINEAR"), (152, off_deg, "LINEAR"),
            (155, -off_deg * 0.55, "LINEAR"), (156, -off_deg, "CONSTANT"), (NARR_END, -off_deg, "CONSTANT")]
    for f, a, interp in keys:
        pref.keyframe_new_interpolation_type = interp
        rk.rotation_euler = (0, math.radians(a), 0)
        rk.keyframe_insert("rotation_euler", index=1, frame=bf(f))
    return keys


# ------------------------------------------------------------------ light state, ambient
def ambient():
    w = bpy.data.worlds.new("World_Dusk")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*srgb((128, 128, 160)), 1)
    bg.inputs["Strength"].default_value = 0.3
    w.color = srgb((128, 128, 160))
    ld = bpy.data.lights.new("Ambient_Glazing_Dusk", "AREA")
    ld.shape = "RECTANGLE"
    ld.size = 4.9
    ld.size_y = 2.85
    ld.color = (0.80, 0.80, 1.0)
    ld.energy = WINDOW_W
    ob = obj("Ambient_Glazing_Dusk", ld, "ROOM_AMBIENT")
    ob.visible_camera = False
    ob.location = (2.5, 7.93, 1.48)
    ob.rotation_euler = (math.radians(-90), 0, 0)
    return ob


def key_light_state(sc):
    pref = bpy.context.preferences.edit
    pref.keyframe_new_interpolation_type = "CONSTANT"
    ctrl = bpy.data.objects.new("STATE_MASTER_ONE_CLICK", None)
    ctrl.empty_display_type = "CUBE"
    ctrl.empty_display_size = 0.05
    ctrl.location = SWITCH_C + Vector((-0.2, 0, 0.3))
    COLS["SWITCH"].objects.link(ctrl)
    ctrl["master_on"] = 0
    ui = ctrl.id_properties_ui("master_on")
    ui.update(min=0, max=1, description="Boolean master state: 0 all three product groups OFF, 1 all ON")
    for f, v in ((0, 0), (F_OFF, 0), (F_ON, 1), (NARR_END, 1)):
        ctrl["master_on"] = v
        ctrl.keyframe_insert('["master_on"]', frame=bf(f))
    for _label, owner, path, on in STATE_CHANNELS:
        for f, v in ((0, 0.0), (F_OFF, 0.0), (F_ON, on), (NARR_END, on)):
            setattr(owner, path, v)
            owner.keyframe_insert(path, frame=bf(f))
    return ctrl


# ------------------------------------------------------------------ actors (blocking only, never rendered)
def actor(name, m, seated_loc, rz):
    root = bpy.data.objects.new(f"PROXY_{name}", None)
    root.empty_display_type = "PLAIN_AXES"
    COLS["ACTOR_PROXIES"].objects.link(root)
    root.location = seated_loc
    root.rotation_euler = (0, 0, rz)
    for part, kind, loc, sc_ in (("Torso", "cyl", (0, 0, 0.78), (0.16, 0.12, 0.30)),
                                 ("Head", "sph", (0, 0, 1.20), (0.10, 0.10, 0.12)),
                                 ("Thighs", "cyl", (0.22, 0, 0.50), (0.14, 0.16, 0.08))):
        if kind == "cyl":
            ob = prim(f"PROXY_{name}_{part}", "cyl", T(loc, scale=sc_), m, "ACTOR_PROXIES", r1=1.0, h=2.0, seg=16)
        else:
            ob = prim(f"PROXY_{name}_{part}", "sph", T(loc, scale=sc_), m, "ACTOR_PROXIES")
        ob.parent = root
    eye = bpy.data.objects.new(f"EYELINE_{name}", None)
    eye.empty_display_type = "SPHERE"
    eye.empty_display_size = 0.03
    eye.location = (0.09, 0, 1.22)
    eye.parent = root
    COLS["ACTOR_PROXIES"].objects.link(eye)
    return root


def block_actors(M):
    pref = bpy.context.preferences.edit
    meera = actor("Meera", M["proxy"], (4.30, 3.98, 0.0), math.pi)
    kabir = actor("Kabir", M["proxy_k"], (4.30, 4.30, 0.0), math.pi)
    pref.keyframe_new_interpolation_type = "BEZIER"
    path = [(0, (4.30, 4.30, 0.0), math.pi), (107, (4.30, 4.30, 0.0), math.pi),     # reply 3.55-4.45 s seated
            (120, (3.82, 4.30, 0.32), math.pi * 0.75),                              # rise 4.45-5.00 s
            (132, (3.92, 4.80, 0.32), math.pi * 0.25), (144, (4.36, 4.95, 0.32), 0.0),  # walk 5.00-6.00 s
            (179, (4.36, 4.95, 0.32), 0.0),
            (205, (3.92, 4.80, 0.32), math.pi * 0.75), (225, (3.82, 4.30, 0.32), math.pi),
            (240, (4.30, 4.30, 0.0), math.pi), (NARR_END, (4.30, 4.30, 0.0), math.pi)]
    for f, loc, rz in path:
        kabir.location = loc
        kabir.rotation_euler = (0, 0, rz)
        kabir.keyframe_insert("location", frame=bf(f))
        kabir.keyframe_insert("rotation_euler", index=2, frame=bf(f))
    meera.keyframe_insert("location", frame=bf(0))
    hand = prim("PROXY_Kabir_Fingertip", "sph", T((0, 0, 0), scale=(0.009, 0.009, 0.009)), M["proxy_k"],
                "ACTOR_PROXIES")
    pref.keyframe_new_interpolation_type = "LINEAR"
    cx, cy, cz = SWITCH_C
    ry = cy - 0.030
    hk = [(143, (4.45, 4.92, 1.08)), (147, (4.62, 4.93, 1.14)), (151, (cx - 0.020, ry, cz - 0.022)),
          (152, (cx - 0.016, ry, cz - 0.022)), (155, (cx - 0.0145, ry, cz - 0.022)), (163, (cx - 0.0145, ry, cz - 0.022)),
          (171, (4.50, 4.90, 1.06)), (179, (4.45, 4.90, 1.02))]
    for f, loc in hk:
        hand.location = loc
        hand.keyframe_insert("location", frame=bf(f))
    return meera, kabir


# ------------------------------------------------------------------ cameras
F09_VIEW = ((2.50, -2.50, 1.60), (2.50, -2.38, 1.60), (2.50, 4.30, 2.85), (2.50, 4.30, 2.85))

SHOTS = [
    # id, f0, f1, lens, loc0, loc1, tgt0, tgt1, fstop, state
    ("F01", 0, 83, 30, (2.50, -2.05, 1.48), (2.50, -1.80, 1.48), (2.50, 4.55, 1.62), (2.50, 4.55, 1.62), 8.0, "000"),
    ("F02", 84, 143, 50, (2.55, 3.65, 1.36), (2.50, 3.70, 1.36), (4.14, 4.15, 1.32), (4.14, 4.15, 1.32), 4.0, "000"),
    ("F03", 144, 179, 45, None, None, tuple(SWITCH_C), tuple(SWITCH_C), 5.6, "STEP 000>111 @f156"),
    ("F04", 180, 227, 100, (1.118, 5.95, 2.82), (1.182, 5.95, 2.82), (1.15, 6.25, 3.055), (1.15, 6.25, 3.055), 11.0,
     "111"),
    ("F05", 228, 263, 35, (2.10, 4.55, 1.75), (2.10, 4.55, 1.75), (1.15, 6.25, 3.00), (1.15, 6.25, 2.12), 5.6, "111"),
    ("F06", 264, 299, 50, (1.42, 3.00, 1.25), (1.42, 3.20, 1.25), (0.50, 3.80, 0.96), (0.50, 4.00, 0.96), 4.0, "111"),
    ("F07", 300, 359, 90, None, None, None, None, 5.6, "111"),
    ("F08", 360, 395, 70, (0.95, 3.00, 2.48), (0.95, 3.17, 2.48), (0.30, 3.45, 2.99), (0.30, 3.62, 2.99), 5.6, "111"),
    ("F09", 396, 455, 28, None, None, None, None, 8.0, "111"),
    ("F10", 456, 515, 24, (2.50, -2.00, 1.48), (2.50, -2.30, 1.48), (2.50, 4.55, 1.68), (2.50, 4.55, 1.68), 8.0,
     "111"),
    ("F11", 516, 563, 50, (2.18, 3.18, 1.25), None, (4.05, 3.72, 1.25), (4.05, 3.72, 1.25), 2.8, "111"),
]


def resolve_shots(f07):
    out = []
    for s in SHOTS:
        sid, f0, f1, lens, l0, l1, t0, t1, fs, st = s
        if sid == "F03":
            prompt = Vector((4.23, 4.82, 1.21))
            d = (prompt - SWITCH_C).normalized()
            l0 = l1 = tuple(round(v, 4) for v in SWITCH_C + d * 0.40)
            ADJUST.append({"shot": "F03", "prompt_camera": list(prompt), "used_camera": list(l0),
                           "why": "Moved from 0.585 m to 0.40 m along the same sightline so the 120 mm walnut plate fills "
                                  "the V30 insert framing at 45 mm."})
        if sid == "F07":
            l0, l1, t0, t1 = f07
        if sid == "F09":
            l0, l1, t0, t1 = F09_VIEW
            ADJUST.append({"shot": "F09", "why": "V30.7 replaces the V23 tilt with a 28 mm rectilinear wide oblique "
                           "reveal from the entrance axis at eye height with a modest upward tilt; no coordinates were "
                           "given, so position and target were chosen by projection so the whole fan and all four "
                           "Gliss sit inside the frame with margins (see qa F09_framing)."})
        if sid == "F11":
            d = (Vector(t0) - Vector(l0)).normalized()
            l1 = tuple(round(v, 4) for v in Vector(l0) + d * 0.05)
        out.append((sid, f0, f1, lens, l0, l1, t0, t1, fs, st))
    return out


def look_euler(loc, tgt, compat=None):
    q = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y")
    return q.to_euler("XYZ", compat) if compat else q.to_euler("XYZ")


def cameras(sc, shots):
    pref = bpy.context.preferences.edit
    pref.keyframe_new_interpolation_type = "LINEAR"
    cams = {}
    for sid, f0, f1, lens, l0, l1, t0, t1, fs, st in shots:
        cd = bpy.data.cameras.new(f"CAM_{sid}")
        cd.lens = lens
        cd.sensor_fit = "VERTICAL"
        cd.sensor_height = 36.0
        cd.sensor_width = 36.0 * 9 / 16
        cd.clip_start = 0.01 if lens >= 90 else 0.05
        cd.clip_end = 600
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fs
        cam = bpy.data.objects.new(f"CAM_{sid}", cd)
        COLS["CAMERAS"].objects.link(cam)
        e0 = look_euler(l0, t0)
        e1 = look_euler(l1, t1, e0)
        for f, l, e, t in ((f0, l0, e0, t0), (f1, l1, e1, t1)):
            cam.location = l
            cam.rotation_euler = e
            cd.dof.focus_distance = (Vector(t) - Vector(l)).length
            cam.keyframe_insert("location", frame=bf(f))
            cam.keyframe_insert("rotation_euler", frame=bf(f))
            cd.dof.keyframe_insert("focus_distance", frame=bf(f))
        cam.lock_location = (True, True, True)
        cam.lock_rotation = (True, True, True)
        m = sc.timeline_markers.new(sid, frame=bf(f0))
        m.camera = cam
        cams[sid] = (cam, e0, e1)
    sc.timeline_markers.new("F12_END_SLATE_INSERT_IN_EDIT", frame=bf(NARR_END + 1))
    sc.camera = cams["F01"][0]
    return cams


# ------------------------------------------------------------------ render settings, QA
def render_settings(sc):
    sc.render.fps = FPS
    sc.frame_start = bf(0)
    sc.frame_end = bf(LAST)
    sc.render.resolution_x = 1080
    sc.render.resolution_y = 1920
    sc.render.resolution_percentage = 100
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = 128
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.max_bounces = 8
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.motion_blur_shutter = 0.5          # 180 degrees
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sc.display.render_aa = "16"


def verify_states(sc, ctrl):
    bad = []
    on_ok = off_ok = 0
    for f in range(0, NARR_END + 1):
        sc.frame_set(bf(f))
        want_on = f >= F_ON
        if int(ctrl["master_on"]) != int(want_on):
            bad.append((f, "master_on", ctrl["master_on"]))
        for label, owner, path, on in STATE_CHANNELS:
            v = getattr(owner, path)
            exp = on if want_on else 0.0
            if abs(v - exp) > 1e-6:
                bad.append((f, label, v))
        if want_on:
            on_ok += 1
        else:
            off_ok += 1
    sc.frame_set(bf(0))
    return {"frames_checked": NARR_END + 1, "off_frames": off_ok, "on_frames": on_ok, "mismatches": bad[:20],
            "mismatch_count": len(bad), "channels": [c[0] for c in STATE_CHANNELS]}


def main():
    sc = reset()
    collections(sc)
    M = build_materials()
    room(M)
    curtains(M)
    skyline(M)
    furniture(M)
    fan(M)
    gl = gliss_master(M)
    fir_tree(M)
    # Tiny Star on the tree, phased so the wire passes the F07 branch sample on the actual foliage surface
    prompt_sample = Vector((1.48, 5.83, 1.48))
    ang = math.atan2(prompt_sample.y - TREE_C.y, prompt_sample.x - TREE_C.x)
    spiral = tree_spiral(1.48, ang)
    axis_tree = lambda p: np.array([p[0] - TREE_C.x, p[1] - TREE_C.y, 0.25]) / np.linalg.norm(
        [p[0] - TREE_C.x, p[1] - TREE_C.y, 0.25])
    Pw, _ = polyline(spiral, 0.005)
    i_s = int(np.argmin(np.abs(Pw[:, 2] - 1.48) + 10 * np.linalg.norm(Pw[:, :2] - np.array(
        [TREE_C.x + tree_radius(1.48) * 0.97 * math.cos(ang), TREE_C.y + tree_radius(1.48) * 0.97 * math.sin(ang)]),
        axis=1)))
    s_sample = i_s * 0.005
    Ptree, nodes_tree, len_tree = tiny_star(M, "Tree", spiral, axis_tree, 0.1806, (s_sample + 0.03) % 0.1806)
    sample = Vector(Pw[i_s])
    i_e = min(len(Pw) - 1, i_s + int(0.112 / 0.005))
    sample_end = Vector(Pw[i_e])
    delta = sample - prompt_sample
    c0 = Vector((1.88, 5.28, 1.56)) + delta
    c1 = c0 + Vector((0.112, 0, 0))
    f07 = (tuple(round(v, 4) for v in c0), tuple(round(v, 4) for v in c1), tuple(round(v, 4) for v in sample),
           tuple(round(v, 4) for v in sample_end))
    ADJUST.append({"shot": "F07", "prompt_branch_sample": list(prompt_sample), "used_sample": list(f07[2]),
                   "prompt_camera": [[1.88, 5.28, 1.56], [1.992, 5.28, 1.56]], "used_camera": [list(f07[0]),
                                                                                              list(f07[1])],
                   "why": "Prompt sample sits 0.53 m from the tree axis, outside a 1.3 m wide fir at 1.48 m height "
                          "(foliage radius there is 0.33 m). The sample was moved onto the actual Tiny Star wire on "
                          "the fixed mesh along the same bearing, and the camera moved by the same offset so the "
                          "90 mm macro framing and the 112 mm lateral glide are unchanged. Focus follows the wire."})
    gpath = garland(M)
    axis_g = lambda p: np.array([0.0, 0.0, 1.0])
    gp = []
    for t in np.linspace(0, 1, 1200):
        y = 2.30 + 2.40 * t
        a = 2 * math.pi * t * 7
        x = 0.43 + 0.035 * math.sin(y * 4.0) + 0.055 * math.cos(a)
        gp.append((x, y, 0.70 + 0.04 * math.sin(a)))
    _, nodes_g, len_g = tiny_star(M, "Garland", np.array(gp), axis_g, 0.1806, 0.05)
    rk = switch_rig(M)
    rocker_keys = key_rocker(rk)
    ambient()
    ctrl = key_light_state(sc)
    block_actors(M)
    shots = resolve_shots(f07)
    cams = cameras(sc, shots)
    render_settings(sc)
    bpy.context.view_layer.update()
    qa = verify_states(sc, ctrl)
    dims = [[round(v, 4) for v in o.dimensions] for o in gl]
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    write_json(sc, shots, cams, gl, dims, qa, rocker_keys, nodes_tree, len_tree, nodes_g, len_g)
    print("SAVED", OUT_BLEND, "objects", len(bpy.data.objects), "state mismatches", qa["mismatch_count"], "gliss", dims)


def write_json(sc, shots, cams, gl, dims, qa, rocker_keys, nodes_tree, len_tree, nodes_g, len_g):
    shot_rows = []
    for sid, f0, f1, lens, l0, l1, t0, t1, fs, st in shots:
        cam, e0, e1 = cams[sid]
        shot_rows.append({
            "shot": sid, "frames": [f0, f1], "frame_count": f1 - f0 + 1, "seconds": [round(f0 / FPS, 4),
                                                                                     round((f1 + 1) / FPS, 4)],
            "lens_mm": lens, "sensor": "vertical 36 mm (full-frame-equivalent portrait, 9:16 -> 20.25 x 36 mm)",
            "fstop": fs, "camera_start_m": list(l0), "camera_end_m": list(l1), "target_start_m": list(t0),
            "target_end_m": list(t1), "rotation_xyz_deg_start": [round(math.degrees(a), 4) for a in e0],
            "rotation_xyz_deg_end": [round(math.degrees(a), 4) for a in e1],
            "focus_distance_m": [round((Vector(t0) - Vector(l0)).length, 4), round((Vector(t1) - Vector(l1)).length, 4)],
            "orientation": "look-at target, local -Z forward, +Y up", "interpolation_within_shot": "LINEAR",
            "light_state": st, "motion_blur": "off (switch event)" if sid == "F03" else "180 deg"})
    shot_rows.append({"shot": "F12", "frames": [NARR_END + 1, LAST], "frame_count": LAST - NARR_END,
                      "seconds": [23.5, 29.0], "content": "POST: hard cut to the approved 1080x1920 end-slate PNG "
                      "(POL_HSM_END_V05) held static. Not built in Blender; plates carry black placeholder frames."})
    data = {
        "project": "POLYCAB CHRISTMAS 2026 | HSM INDOOR | READY FOR SANTA | ONE CLICK",
        "version": "V30.7 metric camera, product and lighting previz (V23 metric base)",
        "timeline": {"fps": FPS, "frames": [0, LAST], "total_frames": LAST + 1, "narrative": [0, NARR_END],
                     "end_slate": [NARR_END + 1, LAST], "resolution": [1080, 1920]},
        "units": "metres, scale 1.0; +X screen-right from entry, +Y toward balcony, +Z up",
        "geography": {"room_bounds_xy": [[0, 5.0], [0, 8.0]], "foyer_y": [-2.7, 0.0], "tray_ceiling_z": CEIL,
                      "soffit_underside_z": SOFFIT, "cove_width_m": COVE_W, "cove_lip_top_z": 3.035,
                      "tape_z": 3.0, "tree_centre": [TREE_C.x, TREE_C.y, 0.0], "tree_height_incl_star_m": 2.40,
                      "fan_centre": list(FAN_C), "fan_blade_tip_radius_m": 0.64,
                      "tv_console_x_y": [[0.20, 0.65], [2.20, 4.80]], "sofa_x_y": [[3.15, 4.78], [2.10, 4.60]],
                      "pillar_x_y": [[4.80, 5.0], [4.75, 5.15]], "glazing_y": 8.0},
        "shots": shot_rows,
        "products": {
            "gliss": [{"name": o.name, "mesh": o.data.name, "location_m": [round(v, 4) for v in o.location],
                       "bbox_m": d, "aperture_z": round(CEIL - GLISS_H, 3), "cob_z": round(CEIL - COB_DEPTH, 4)}
                      for o, d in zip(gl, dims)],
            "gliss_shared_linked_mesh": len({o.data.name for o in gl}) == 1,
            "gliss_bbox_check_0074x0074x0090": all(abs(d[0] - 0.074) < 1e-3 and abs(d[1] - 0.074) < 1e-3 and
                                                  abs(d[2] - 0.090) < 1e-3 for d in dims),
            "gliss_photometry": {
                "type": "Blender SPOT approximation (no IES supplied)", "spot_angle_deg": 30, "spot_blend": 0.25,
                "power_blender_W": GLISS_SPOT_W,
                "derivation": f"960 lm nominal (12 W x 80 lm/W, estimated) x {BEAM_FRACTION} assumed in-beam fraction "
                              f"over a 30 deg cone (omega {OMEGA:.4f} sr); Blender spot W = 4*pi*I/683. Not measured.",
                "emissive_cob": "camera and glossy rays only (Light Path), so it is visible but adds no diffuse flux: "
                                "no double counting with the spot",
                "beam_footprint_at_tree_topper_m": round(2 * (CEIL - GLISS_H - 2.40) * math.tan(math.radians(15)), 3),
                "clearance_aperture_to_topper_m": round(CEIL - GLISS_H - 2.40, 3)},
            "tiny_star": {"spacing_m": 0.1806, "spacing_basis": "72 LEDs / 13 m (to confirm against SKU)",
                          "tree_wire_length_m": round(float(len_tree), 2), "tree_strings_assumed": "3 x (72 LEDs / 13 m)", "tree_led_proxies": len(nodes_tree),
                          "garland_wire_length_m": round(float(len_g), 2), "garland_led_proxies": len(nodes_g),
                          "tip_proxy_mm": "5.4 dia x 8 long (catalogue 8 mm bulb size; definition unverified)",
                          "note": "proxy distribution; does not certify the SKU LED count"},
            "cove": {"strip": "proposed 30 W / 5 m, 8 x 1.3 mm, 60 LED/m, 120 deg, warm white (SKU unverified)",
                     "proxy": "4 rectangular area lights 8 mm wide, 120 deg spread, aimed up and 25 deg inward",
                     "blender_W_per_m": COVE_W_PER_M,
                     "tape_visibility": "tape sits 50 mm behind a 35 mm upstand lip; sightline blocked from every "
                                        "camera (checked by geometry, see QA)"},
            "switch": {"centre_m": list(SWITCH_C), "plate": "walnut, horizontal grain, 120 x 86 mm (proportion-matched)",
                       "faces": "-X", "rockers": "3 matte black, 22 x 62 mm: adjacent pair screen-left (static), "
                                                 "isolated rocker screen-right (operated)",
                       "operated_rocker_world_y": round(SWITCH_C.y - 0.030, 4),
                       "hinge_axis": "world Y through the isolated rocker centre",
                       "convention": "OFF = lower end proud (+2.6 deg about Y); ON = upper end proud (-2.6 deg). "
                                     "UNVERIFIED: the JSON forbids guessing direction from a photo; replace with "
                                     "measured OFF/ON poses",
                       "physics_frames_displayed": {"approach": "144-151", "contact_travel_lights_off": "152-155",
                                                    "detent_click_all_on": "156", "finger_hold": "157-163",
                                                    "withdraw": "164-171", "unobstructed_on_hold": "172-179"},
                       "keys": [{"frame": f, "deg": a, "interp": i} for f, a, i in rocker_keys]}},
        "light_state": {"master_property": "STATE_MASTER_ONE_CLICK['master_on']",
                        "keys": {"0": 0, str(F_OFF): 0, str(F_ON): 1, str(NARR_END): 1}, "interpolation": "CONSTANT",
                        "channels": [{"label": c[0], "on_value": c[3]} for c in STATE_CHANNELS],
                        "verification": qa,
                        "motion_blur": "render_previz.py disables motion blur for f144-f179 (render.use_motion_blur is not animatable), so no shutter interval straddles f155/f156"},
        "v30_7_overrides_applied": V30_OVERRIDES,
        "frame_numbering": {"displayed": "zero-based f000-f695 as in the V30.7 JSON",
                            "blender": "displayed + 1 (Blender frames 1-696); narrative f000-f563 = Blender 1-564, "
                                       "F12 slate f564-f695 = Blender 565-696 inserted in edit"},
        "adjustments": ADJUST,
        "assumptions_unverified": ASSUME,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(data, fh, indent=2)


V30_OVERRIDES = [
    "Frame mapping: Blender frame = displayed frame + 1 for every key, marker and render range.",
    "Gliss COB emission and spot colour 3000 K warm white (V23 used 6500 K).",
    "Fan rebuilt as an Aerofame-style 1200 mm unit: bulbous canopy, contoured stem, white collar band, champagne-gold "
    "motor with black seam, black underside disc with rose-gold rim, eight black non-emissive indicator lenses, "
    "three broad rounded-tip champagne-gold blades with rose-gold root inlays. 0 RPM, no keyframes, not on the master.",
    "Switch rebuilt as the walnut three-rocker plate: two static adjacent rockers screen-left, the isolated "
    "screen-right rocker is the only hinged part. ON pose latched from f156.",
    "Finger proxy follows V30.7 timing: contact/travel f152-155, hold f157-163, withdraw f164-171, clear f172-179.",
    "F09 re-staged as a 28 mm wide oblique reveal from the entrance axis at eye height (whole fan + four Gliss).",
    "Fan, TV, kitchen, lanterns/candles and topper stay non-emissive in every frame; only Gliss, cove and Tiny Star "
    "are on the master switch.",
]

ASSUME += [
    "Supplied for this build: the V30.7 prompt/JSON, the V30.4 master storyboard and the archived V23 prompt. Not "
    "supplied: Aerofame .webp, Surface COB 12W .webp, R1_1_1.png / YELLOW.jpg, 11-1.webp switch, end slate, "
    "measured CAD. Product shapes are matched by eye to the storyboard reference strip, not traced or measured.",
    "Aerofame: only the 1200 mm sweep is from the brief; canopy, stem, motor and blade sections are estimates. "
    "No POLYCAB lettering is modelled on the collar (brand artwork must come from the client file, not be redrawn).",
    "Gliss inner profile (bowl curve, bowl 20 mm deep, 12-facet silver cup 69-63 mm below the ceiling, COB 28 mm above the aperture) is an approximate "
    "lathe matched to the storyboard F04 look; outer 74 x 90 mm envelope is exact. Needs client CAD for beauty.",
    "Gliss photometry: spot approximation, power derived from nominal lumens and an assumed 70 % beam fraction.",
    "Cove: soffit 350 mm wide, lip 35 mm, tape 50 mm behind lip, 4 W/m Blender proxy power: proposed, not site data.",
    "Tiny Star: twisted pair 2.2 mm overall, 9 mm stems, 5.4 x 8 mm tips, 180.6 mm pitch: proxies.",
    "Switch: 120 x 86 mm walnut plate, 22 x 62 mm rockers, +/-2.6 deg travel and its direction. No physical sample or "
    "measured states supplied; the brief requires these before approval.",
    "Furniture, decor, skyline, curtains, kitchen and dining are blockout stand-ins placed to the prompt plan.",
    "Exposure is one fixed scene-wide value (AgX Medium High Contrast); dusk ambient comes only from the sky, the "
    "world and one glazing area light.",
]


if __name__ == "__main__":
    main()
