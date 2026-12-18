"""3D build of drawing 04C "Living Room Elevations, Option 2C" (Rock Paper Scissors) for Cycles renders.

    blender -b --factory-startup --python scripts/build_3d.py      -> scenes/living_room_04C_2C.blend

Each of the five elevations is built as its own wall bay, in metres, from the same sheet coordinates used by
draw_elevations.py (the A3 PDF at 150 dpi). Scale comes from the dimensioned wall heights: 9'-8" floor to false
ceiling is 554 px on the upper band (188.0 px/m) and 541 px on the lower band (183.5 px/m). Depths are not on the
drawing; they are standard joinery depths (console 450, mandir 450, TV drawers 15" = 380, shelves 350 mm).
Bays sit 14 m apart and each has its own room shell, lights and camera.
"""

import math
import os

import bpy
import bmesh
from mathutils import Vector

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TEX = os.path.join(ROOT, "textures")
FT = 0.3048
FC_H = 9 * FT + 8 * 0.0254          # 9'-8" floor to false ceiling = 2.946 m


# ------------------------------------------------------------------ scene and materials
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    return sc


def node_mat(name, color, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return m, nt, p


def lin(c):
    return tuple(((v / 255) ** 2.2) for v in c)


def image(nt, name, proj="BOX", extension="REPEAT", noncolor=False):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    if noncolor:
        t.image.colorspace_settings.name = "Non-Color"
    t.projection = proj
    t.projection_blend = 0.2
    t.extension = extension
    return t


def mapping(nt, scale, coord="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs[coord], mp.inputs["Vector"])
    return mp


def walnut(name, base=(112, 72, 50), vertical=True):
    m, nt, p = node_mat(name, lin(base), 0.42)
    p.inputs["Coat Weight"].default_value = 0.25
    p.inputs["Coat Roughness"].default_value = 0.25
    mp = mapping(nt, (40.0, 40.0, 1.2) if vertical else (1.2, 40.0, 40.0))
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Distortion"].default_value = 2.5
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "X" if vertical else "Z"
    wv.inputs["Scale"].default_value = 2.0
    wv.inputs["Distortion"].default_value = 8.0
    wv.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.5
    nt.links.new(nz.outputs["Fac"], mix.inputs["A"])
    nt.links.new(wv.outputs["Fac"], mix.inputs["B"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*lin(tuple(v * 0.62 for v in base)), 1)
    ramp.color_ramp.elements[1].color = (*lin(tuple(min(255, v * 1.25) for v in base)), 1)
    nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.05
    nt.links.new(mix.outputs["Result"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def build_materials():
    M = {}
    M["paint"], _, _ = node_mat("MAT_Wall_Paint", lin((240, 233, 222)), 0.75)
    M["moulding"], _, _ = node_mat("MAT_Moulding_Paint", lin((246, 241, 232)), 0.55)
    M["ceiling"], _, _ = node_mat("MAT_Ceiling", lin((246, 244, 240)), 0.85)
    M["skirting"], _, _ = node_mat("MAT_Skirting", lin((236, 229, 218)), 0.5)
    M["walnut"] = walnut("MAT_Walnut_Veneer")
    M["walnut_h"] = walnut("MAT_Walnut_Veneer_H", (104, 66, 46), vertical=False)
    M["walnut_dark"] = walnut("MAT_Walnut_Groove", (58, 36, 22))
    M["brass"], _, _ = node_mat("MAT_Brass", lin((214, 170, 92)), 0.3, 1.0)
    M["bronze"], _, _ = node_mat("MAT_Bronze_Handle", lin((150, 110, 70)), 0.35, 1.0)
    M["black"], _, _ = node_mat("MAT_Black_Satin", lin((22, 22, 24)), 0.4)
    M["switch"], _, _ = node_mat("MAT_Switch_White", lin((248, 248, 246)), 0.3)
    # floor: large beige marble slabs
    m, nt, p = node_mat("MAT_Floor_Marble", lin((226, 214, 196)), 0.18)
    mp = mapping(nt, (1, 1, 1))
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 1.2
    br.inputs["Row Height"].default_value = 0.6
    br.inputs["Mortar Size"].default_value = 0.0015
    br.inputs["Color1"].default_value = (*lin((228, 216, 198)), 1)
    br.inputs["Color2"].default_value = (*lin((222, 208, 188)), 1)
    br.inputs["Mortar"].default_value = (*lin((170, 156, 136)), 1)
    vn = nt.nodes.new("ShaderNodeTexNoise")
    vn.inputs["Scale"].default_value = 2.6
    vn.inputs["Detail"].default_value = 12
    vn.inputs["Distortion"].default_value = 4
    vr = nt.nodes.new("ShaderNodeValToRGB")
    vr.color_ramp.elements[0].position = 0.492
    vr.color_ramp.elements[0].color = (*lin((150, 134, 112)), 1)
    vr.color_ramp.elements[1].position = 0.5
    vr.color_ramp.elements[1].color = (1, 1, 1, 1)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.22
    for a, b in ((mp.outputs["Vector"], br.inputs["Vector"]), (mp.outputs["Vector"], vn.inputs["Vector"]),
                 (vn.outputs["Fac"], vr.inputs["Fac"]), (br.outputs["Color"], mix.inputs["A"]),
                 (vr.outputs["Color"], mix.inputs["B"]), (mix.outputs["Result"], p.inputs["Base Color"])):
        nt.links.new(a, b)
    M["floor"] = m
    # wallpaper
    m, nt, p = node_mat("MAT_Wallpaper", lin((226, 205, 176)), 0.7)
    mp = mapping(nt, (2.2, 2.2, 2.2))
    t = image(nt, "wallpaper.png")
    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    M["wallpaper"] = m
    # jali: walnut lattice, glowing holes (LED strip behind)
    m, nt, p = node_mat("MAT_Jali_Backlit", lin((120, 78, 50)), 0.45)
    mp = mapping(nt, (9, 9, 9))
    t = image(nt, "jali_mask.png", noncolor=True)
    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    p.inputs["Emission Color"].default_value = (1.0, 0.72, 0.38, 1)
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(t.outputs["Color"], inv.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 6.0
    nt.links.new(inv.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], p.inputs["Emission Strength"])
    M["jali"] = m
    # backlit acrylic with laser-cut pattern (UV mapped across the arch)
    m, nt, p = node_mat("MAT_Backlit_Acrylic", lin((250, 238, 214)), 0.3)
    t = image(nt, "acrylic_cut.png", proj="FLAT", extension="CLIP", noncolor=True)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["UV"], t.inputs["Vector"])
    p.inputs["Emission Color"].default_value = (1.0, 0.86, 0.62, 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 3.2
    nt.links.new(t.outputs["Color"], mul.inputs[0])
    nt.links.new(mul.outputs[0], p.inputs["Emission Strength"])
    M["acrylic"] = m
    # rattan cane insert
    m, nt, p = node_mat("MAT_Rattan_Cane", lin((214, 168, 96)), 0.55)
    mp = mapping(nt, (9, 9, 9))
    t = image(nt, "rattan.png")
    h = image(nt, "rattan_height.png", noncolor=True)
    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], h.inputs["Vector"])
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.2
    nt.links.new(h.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    M["rattan"] = m
    # boucle sofa
    m, nt, p = node_mat("MAT_Boucle_Blush", lin((214, 184, 174)), 0.95)
    p.inputs["Sheen Weight"].default_value = 0.6
    nz = nt.nodes.new("ShaderNodeTexVoronoi")
    nz.inputs["Scale"].default_value = 420
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    nt.links.new(nz.outputs["Distance"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    M["boucle"] = m
    m, nt, p = node_mat("MAT_Curtain_Linen", lin((222, 210, 190)), 0.9)
    p.inputs["Transmission Weight"].default_value = 0.0
    p.inputs["Subsurface Weight"].default_value = 0.25
    M["curtain"] = m
    # glass (lets shadow rays through so the shelves are not black)
    m, nt, p = node_mat("MAT_Glass", (1, 1, 1), 0.02, **{"Transmission Weight": 1.0, "IOR": 1.5})
    out = nt.nodes["Material Output"]
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs["Fac"])
    nt.links.new(p.outputs["BSDF"], mx.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    M["glass"] = m
    m, nt, p = node_mat("MAT_TV_Screen", lin((5, 6, 8)), 0.12, **{"Coat Weight": 0.35, "Coat Roughness": 0.08})
    M["screen"] = m
    m, nt, p = node_mat("MAT_LED_Warm", (1, 0.8, 0.55), 0.5, **{"Emission Strength": 8.0})
    p.inputs["Emission Color"].default_value = (1.0, 0.78, 0.5, 1)
    M["led"] = m
    m, nt, p = node_mat("MAT_Wall_Light_Diffuser", (1, 0.85, 0.6), 0.4, **{"Emission Strength": 6.0})
    p.inputs["Emission Color"].default_value = (1.0, 0.8, 0.52, 1)
    M["wall_light"] = m
    for i, n in enumerate(("painting_main.png", "painting_dining_1.png", "painting_dining_2.png",
                           "painting_dining_3.png")):
        m, nt, p = node_mat("MAT_Painting_%d" % i, (1, 1, 1), 0.7)
        t = image(nt, n, proj="FLAT", extension="CLIP")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["UV"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
        M["painting%d" % i] = m
    for k, c in (("vase", (232, 226, 214)), ("vase_dark", (60, 52, 46)), ("book1", (150, 92, 70)),
                 ("book2", (90, 110, 100)), ("book3", (230, 220, 200)), ("diya", (200, 140, 60))):
        M[k], _, _ = node_mat("MAT_Decor_" + k, lin(c), 0.5)
    return M


# ------------------------------------------------------------------ geometry helpers
class Bay:
    """A wall bay: converts sheet px to bay-local metres. Wall face at y=0, room toward -y."""

    def __init__(self, name, x0px, x1px, floor_px, fc_px, kpx, offset_x, room_margin=1.0, depth=6.0):
        self.name = name
        self.x0, self.x1, self.fy, self.k = x0px, x1px, floor_px, kpx
        self.ox = offset_x
        self.width = (x1px - x0px) / kpx
        self.coll = bpy.data.collections.new("BAY_" + name)
        bpy.context.scene.collection.children.link(self.coll)
        self.margin = room_margin
        self.depth = depth

    def X(self, px):
        return self.ox + (px - self.x0) / self.k

    def Z(self, py):
        return (self.fy - py) / self.k

    def obj(self, name, me):
        ob = bpy.data.objects.new("%s_%s" % (self.name, name), me)
        self.coll.objects.link(ob)
        return ob


def cuboid(bay, name, x0, x1, z0, z1, y0, y1, mat, bevel=0.0):
    """Axis-aligned box in metres (x, z world; y is depth, negative toward the room)."""
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = False
    ob = bay.obj(name, me)
    uv_box(ob)
    if bevel > 0:
        md = ob.modifiers.new("Bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
        md.limit_method = "NONE"
    return ob


def uv_box(ob):
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")


def pbox(bay, name, b, y0, y1, mat, bevel=0.0):
    """Box from a sheet rectangle (x0, top, x1, bottom px) and a depth range in metres."""
    return cuboid(bay, name, bay.X(b[0]), bay.X(b[2]), bay.Z(b[3]), bay.Z(b[1]), y0, y1, mat, bevel)


def frame(bay, name, b, width_px, mat, proud=0.016, base=0.0):
    """Moulding frame along a sheet rectangle; width_px is the drawn moulding width."""
    x0, t, x1, btm = b
    w = width_px
    parts = [(x0, t, x1, t + w), (x0, btm - w, x1, btm), (x0, t + w, x0 + w, btm - w), (x1 - w, t + w, x1, btm - w)]
    for i, p in enumerate(parts):
        pbox(bay, "%s_%d" % (name, i), p, -base - proud, -base, mat, bevel=0.003)


def flat_uv_plane(bay, name, b, y, mat):
    x0, x1, z0, z1 = bay.X(b[0]), bay.X(b[2]), bay.Z(b[3]), bay.Z(b[1])
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(mat)
    return bay.obj(name, me)


def room_shell(bay, M, fc_top_px):
    w0 = bay.ox - bay.margin
    w1 = bay.ox + bay.width + bay.margin
    d = bay.depth
    cuboid(bay, "Wall", w0, w1, 0, FC_H, 0.0, 0.12, M["paint"])
    cuboid(bay, "Floor", w0 - 0.2, w1 + 0.2, -0.05, 0, -d, 0.12, M["floor"])
    cuboid(bay, "FalseCeiling", w0 - 0.2, w1 + 0.2, FC_H, FC_H + 0.03, -d, 0.12, M["ceiling"])
    cuboid(bay, "SideWall_L", w0 - 0.12, w0, 0, FC_H, -d, 0.12, M["paint"])
    cuboid(bay, "SideWall_R", w1, w1 + 0.12, 0, FC_H, -d, 0.12, M["paint"])
    cuboid(bay, "BackWall", w0, w1, 0, FC_H, -d - 0.12, -d, M["paint"])


def light(bay, name, kind, loc, energy, color=(1.0, 0.82, 0.62), rot=(0, 0, 0), size=0.1, spot=None):
    ld = bpy.data.lights.new("%s_%s" % (bay.name, name), kind)
    ld.energy = energy
    ld.color = color
    if kind == "AREA":
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size if isinstance(size, tuple) else (size, size)
    elif kind in ("SPOT", "POINT"):
        ld.shadow_soft_size = size
    if spot:
        ld.spot_size = math.radians(spot)
        ld.spot_blend = 0.6
    ob = bpy.data.objects.new("%s_%s" % (bay.name, name), ld)
    ob.location = loc
    ob.rotation_euler = rot
    bay.coll.objects.link(ob)
    return ob


def downlights(bay, M, n, y=-0.45):
    """Recessed downlights on a line in front of the wall, as housings plus spot lamps."""
    for i in range(n):
        x = bay.ox + bay.width * (i + 0.5) / n
        bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.01, location=(x, y, FC_H - 0.004))
        ob = bpy.context.object
        for c in ob.users_collection:
            c.objects.unlink(ob)
        bay.coll.objects.link(ob)
        ob.data.materials.append(M["led"])
        light(bay, "Downlight_%d" % i, "SPOT", (x, y, FC_H - 0.02), 7, size=0.03, spot=70)


def camera(bay, name, loc, target_xz, lens, shift_y=0.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.shift_y = shift_y
    cam = bpy.data.objects.new(name, cd)
    cam.location = loc
    dx = target_xz[0] - loc[0]
    dy = 0 - loc[1]
    cam.rotation_euler = (math.radians(90), 0, math.atan2(dx, dy) * -1)
    bay.coll.objects.link(cam)
    return cam


def mesh_from_profile(bay, name, pts, y0, y1, mat, uv_box_bounds=None):
    """Extrudes a polygon in the x-z plane (metres) from y0 to y1, with UVs normalised to its bounds."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y0, z)) for x, z in pts]
    face = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y = y1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    uv = me.uv_layers.new(name="UVMap")
    xs = [p[0] for p in pts]
    zs = [p[1] for p in pts]
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x - min(xs)) / (max(xs) - min(xs)), (co.z - min(zs)) / (max(zs) - min(zs)))
    me.materials.append(mat)
    return bay.obj(name, me)


# ------------------------------------------------------------------ bays
def door(bay, M, tag, frame_b, leaf_b, up, up_slot, lo, lo_slot, handle):
    """Flush door with 20 mm architrave, painted leaf, moulded panels and a bronze lever."""
    x0, t, x1, b = frame_b
    a = (leaf_b[0] - x0)
    for i, p in enumerate(((x0, t, x1, t + a), (x0, t + a, x0 + a, b), (x1 - a, t + a, x1, b))):
        pbox(bay, "%s_Architrave_%d" % (tag, i), p, -0.022, 0.0, M["moulding"], 0.003)
    pbox(bay, tag + "_Leaf", leaf_b, -0.006, 0.0, M["moulding"])
    frame(bay, tag + "_PanelUp", up, 7, M["moulding"], base=0.006)
    frame(bay, tag + "_PanelLo", lo, 7, M["moulding"], base=0.006)
    pbox(bay, tag + "_SlotUp", up_slot, -0.010, -0.006, M["skirting"], 0.002)
    pbox(bay, tag + "_SlotLo", lo_slot, -0.010, -0.006, M["skirting"], 0.002)
    hx0, ht, hx1, hb = handle
    pbox(bay, tag + "_LeverRose", (hx1 - 5, ht - 4, hx1 + 1, hb + 4), -0.03, -0.006, M["bronze"], 0.002)
    pbox(bay, tag + "_Lever", (hx0, ht, hx1, hb), -0.07, -0.05, M["bronze"], 0.003)
    pbox(bay, tag + "_LeverNeck", (hx1 - 4, ht, hx1, hb), -0.05, -0.03, M["bronze"], 0.002)


def skirting(bay, M, x0, x1, top_px, bottom_px):
    pbox(bay, "Skirting_%d" % int(x0), (x0, top_px, x1, bottom_px), -0.012, 0.0, M["skirting"], 0.002)


def painting(bay, M, tag, b, matkey):
    pbox(bay, tag + "_Frame", (b[0] - 3, b[1] - 3, b[2] + 3, b[3] + 3), -0.035, -0.006, M["black"], 0.003)
    flat_uv_plane(bay, tag + "_Canvas", b, -0.0365, M[matkey])


def picture_light(bay, M, tag, b, target_z, energy=6, spread=80):
    """Bar light (sheet rect) on a short arm, with a spot aimed down at the art."""
    pbox(bay, tag + "_Bar", b, -0.12, -0.08, M["brass"], 0.004)
    xm = (bay.X(b[0]) + bay.X(b[2])) / 2
    zc = bay.Z((b[1] + b[3]) / 2)
    cuboid(bay, tag + "_Arm", xm - 0.006, xm + 0.006, zc - 0.006, zc + 0.006, -0.08, 0.0, M["brass"])
    tilt = math.atan2(0.10, zc - target_z)
    light(bay, tag + "_Lamp", "SPOT", (xm, -0.11, zc - 0.012), energy, size=0.02, spot=spread,
          rot=(tilt, 0, 0))


def bay_crockery(M, ox):
    bay = Bay("A_Crockery", 248, 443, 721, 167, 188.0, ox, room_margin=1.2, depth=4.5)
    bay.mat_moulding = M["moulding"]
    room_shell(bay, M, 124)
    frame(bay, "Panel_Outer", (278, 195, 414, 538), 4, M["moulding"])
    frame(bay, "Panel_Inner", (310, 230, 380, 510), 4, M["moulding"])
    pbox(bay, "SwitchBoard", (367, 510, 403, 528), -0.012, 0.0, M["switch"], 0.002)
    d = 0.45
    pbox(bay, "Console_Body", (248, 548, 443, 705), -d + 0.02, 0.0, M["walnut"])
    pbox(bay, "Console_Top", (246, 546, 445, 552), -d - 0.01, 0.0, M["walnut_h"], 0.002)
    pbox(bay, "Console_Plinth", (252, 705, 439, 721), -d + 0.06, 0.0, M["walnut_dark"])
    for i, x in enumerate((252, 256, 260, 264, 427, 431, 435, 439)):
        pbox(bay, "Console_Flute_%d" % i, (x - 1.2, 552, x + 1.2, 705), -d + 0.012, -d + 0.02, M["walnut_dark"])
    pbox(bay, "Console_Shutter_L", (266, 552, 344.5, 705), -d + 0.002, -d + 0.02, M["walnut"])
    pbox(bay, "Console_Shutter_R", (346.5, 552, 425, 705), -d + 0.002, -d + 0.02, M["walnut"])
    for i, (x, z) in enumerate(((341, 628), (350, 628))):
        pbox(bay, "Console_Pull_%d" % i, (x - 1, z - 14, x + 1, z + 14), -d - 0.008, -d + 0.002, M["brass"], 0.001)
    # a few objects on the console
    xm = bay.X(345)
    zt = bay.Z(546)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=0.26, location=(xm - 0.22, -0.25, zt + 0.13))
    _adopt(bay, M["vase"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, location=(xm + 0.18, -0.24, zt + 0.09))
    _adopt(bay, M["vase_dark"])
    downlights(bay, M, 2)
    light(bay, "Fill", "AREA", (xm, -bay.depth + 0.4, 1.6), 45, (0.95, 0.97, 1.0), (math.radians(90), 0, 0),
          (bay.width + 2.0, 2.0))
    camera(bay, "CAM_A_Crockery", (xm + 0.35, -3.7, 1.35), (xm, 1.2), 20, 0.02)
    return bay


def _adopt(bay, mat):
    ob = bpy.context.object
    for c in ob.users_collection:
        c.objects.unlink(ob)
    bay.coll.objects.link(ob)
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def bay_sofa_mandir(M, ox):
    bay = Bay("B_SofaMandir", 543, 1931, 721, 167, 188.0, ox, room_margin=0.5, depth=6.4)
    bay.mat_moulding = M["moulding"]
    room_shell(bay, M, 124)
    skirting(bay, M, 543, 795, 707, 721)
    skirting(bay, M, 1081, 1893, 707, 721)
    frame(bay, "L_Up_Outer", (572, 195, 686, 538), 4, M["moulding"])
    frame(bay, "L_Up_Inner", (606, 230, 652, 510), 4, M["moulding"])
    frame(bay, "L_Lo_Outer", (572, 567, 686, 692), 4, M["moulding"])
    frame(bay, "L_Lo_Inner", (607, 602, 652, 658), 4, M["moulding"])
    for tag, b in (("WallLight_L", (739, 365, 756, 488)), ("WallLight_R", (1124, 365, 1140, 488))):
        pbox(bay, tag + "_Body", (b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2), -0.05, 0.0, M["brass"], 0.004)
        pbox(bay, tag + "_Diffuser", b, -0.052, -0.048, M["wall_light"], 0.002)
        x = (bay.X(b[0]) + bay.X(b[2])) / 2
        light(bay, tag + "_Lamp", "POINT", (x, -0.09, bay.Z((b[1] + b[3]) / 2)), 9, size=0.05)
    # ---- mandir unit
    D = 0.45
    md = M["walnut"]
    pbox(bay, "Mandir_StileL", (795, 167, 809, 577), -D, 0.0, md)
    pbox(bay, "Mandir_StileL2", (837, 167, 845, 577), -D, 0.0, md)
    pbox(bay, "Mandir_StileR", (1068, 167, 1081, 577), -D, 0.0, md)
    pbox(bay, "Mandir_StileR2", (1031, 167, 1039, 577), -D, 0.0, md)
    pbox(bay, "Mandir_TopL", (809, 167, 837, 175), -D, 0.0, md)
    pbox(bay, "Mandir_TopR", (1039, 167, 1068, 177), -D, 0.0, md)
    pbox(bay, "Mandir_Head", (845, 167, 1031, 175), -D, 0.0, md)
    for tag, b in (("Jali_L", (809, 175, 837, 577)), ("Jali_R", (1039, 177, 1068, 577))):
        pbox(bay, tag, b, -D + 0.02, -D + 0.035, M["jali"])
        pbox(bay, tag + "_Back", b, -D + 0.08, 0.0, M["walnut_dark"])
        x = (bay.X(b[0]) + bay.X(b[2])) / 2
        light(bay, tag + "_Glow", "AREA", (x, -D + 0.06, (bay.Z(b[1]) + bay.Z(b[3])) / 2), 6,
              (1.0, 0.75, 0.45), (math.radians(-90), 0, 0), (0.12, 2.0))
    # niche: wallpapered back, veneer sides, arched backlit acrylic
    pbox(bay, "Niche_Back", (845, 175, 1031, 577), -0.06, 0.0, M["wallpaper"])
    cx, r, spring = 937.5, 84.5, 324
    pts = [(bay.X(853), bay.Z(577)), (bay.X(1022), bay.Z(577))]
    pts += [(bay.X(cx + r * math.cos(t)), bay.Z(spring - r * math.sin(t))) for t in
            [i * math.pi / 48 for i in range(49)]]
    mesh_from_profile(bay, "Arch_Acrylic", pts, -0.075, -0.06, M["acrylic"])
    pts_frame = [(bay.X(849), bay.Z(577)), (bay.X(1026), bay.Z(577))]
    pts_frame += [(bay.X(cx + (r + 4) * math.cos(t)), bay.Z(spring - (r + 4) * math.sin(t))) for t in
                  [i * math.pi / 48 for i in range(49)]]
    mesh_from_profile(bay, "Arch_Frame", pts_frame, -0.07, -0.062, M["walnut_dark"])
    light(bay, "Arch_Bounce", "AREA", (bay.X(cx), -0.09, bay.Z(450)), 25, (1.0, 0.85, 0.62),
          (math.radians(-90), 0, 0), (0.6, 1.2))
    for i, x in enumerate((884, 980)):
        cuboid(bay, "Spot_Housing_%d" % i, bay.X(x) - 0.02, bay.X(x) + 0.02, bay.Z(175) - 0.03, bay.Z(175),
               -0.24, -0.2, M["brass"])
        light(bay, "Mandir_Spot_%d" % i, "SPOT", (bay.X(x), -0.22, bay.Z(175) - 0.035), 10, size=0.01, spot=40,
              rot=(math.radians(8), 0, 0))
    # LED strips up the jali (the drawing's arrows)
    for i, x in enumerate((823, 1053)):
        pbox(bay, "LED_Strip_%d" % i, (x - 1.2, 180, x + 1.2, 380), -D + 0.012, -D + 0.02, M["led"])
    # diya and bell on the platform
    zt = bay.Z(577)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=0.025, location=(bay.X(905), -0.28, zt + 0.0125))
    _adopt(bay, M["brass"])
    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=0.025, location=(bay.X(970), -0.28, zt + 0.0125))
    _adopt(bay, M["brass"])
    light(bay, "Diya_0", "POINT", (bay.X(905), -0.28, zt + 0.05), 0.6, (1.0, 0.6, 0.25), size=0.01)
    light(bay, "Diya_1", "POINT", (bay.X(970), -0.28, zt + 0.05), 0.6, (1.0, 0.6, 0.25), size=0.01)
    # drawers below the niche (2'-6" high)
    pbox(bay, "Mandir_Platform", (793, 577, 1083, 595), -D - 0.02, 0.0, M["walnut_h"], 0.003)
    pbox(bay, "Mandir_DrawerCarcass", (795, 595, 1081, 707), -D + 0.02, 0.0, M["walnut_dark"])
    pbox(bay, "Mandir_Plinth", (800, 707, 1076, 721), -D + 0.07, 0.0, M["walnut_dark"])
    rows = ((595, 633), (633, 670), (670, 707))
    for ri, (t, b) in enumerate(rows):
        for ci, (x0, x1) in enumerate(((795, 938), (938, 1081))):
            pbox(bay, "Drawer_%d_%d" % (ri, ci), (x0 + 1, t + 1, x1 - 1, b - 1), -D, -D + 0.02, M["walnut_h"], 0.002)
            kx = 870 if ci == 0 else 1005
            ky = (608, 646, 685)[ri]
            pbox(bay, "Knob_%d_%d" % (ri, ci), (kx - 4, ky - 4, kx + 4, ky + 4), -D - 0.02, -D, M["brass"], 0.003)
    # ---- door, panels, painting, sofa, curtain
    frame(bay, "DoorTop_Panel", (1190, 195, 1361, 263), 8, M["moulding"])
    pbox(bay, "DoorTop_Slot", (1225, 227, 1325, 232), -0.006, 0.0, M["skirting"])
    door(bay, M, "GuestDoor", (1190, 291, 1361, 721), (1198, 299, 1353, 721), (1227, 329, 1323, 539),
         (1262, 364, 1290, 504), (1227, 567, 1323, 689), (1262, 601, 1290, 659), (1316, 546, 1342, 554))
    frame(bay, "Art_Outer", (1391, 195, 1720, 539), 7, M["moulding"])
    frame(bay, "Art_Inner", (1424, 230, 1687, 505), 6, M["moulding"])
    painting(bay, M, "Art", (1495, 295, 1616, 456), "painting0")
    picture_light(bay, M, "ArtLight", (1500, 255, 1609, 266), bay.Z(380), 8, 90)
    frame(bay, "R_Up_Outer", (1749, 195, 1865, 539), 4, M["moulding"])
    frame(bay, "R_Up_Inner", (1781, 230, 1831, 505), 4, M["moulding"])
    frame(bay, "R_Lo_Outer", (1749, 567, 1865, 692), 4, M["moulding"])
    frame(bay, "R_Lo_Inner", (1783, 601, 1831, 659), 4, M["moulding"])
    sofa(bay, M, 1380, 1736, 575, 721)
    curtain(bay, M, 1893, 1931 + 30, 167, 721)
    downlights(bay, M, 5, -1.0)
    xm = bay.ox + bay.width / 2
    light(bay, "Window_Fill", "AREA", (xm, -bay.depth + 0.3, 1.7), 160, (0.95, 0.97, 1.0),
          (math.radians(90), 0, 0), (bay.width, 2.2))
    camera(bay, "CAM_B_SofaMandir", (xm + 0.4, -5.0, 1.3), (xm, 1.3), 20, 0.03)
    return bay


def sofa(bay, M, x0px, x1px, top_px, floor_px):
    """Three-seat bouclé sofa, rounded, 0.92 m deep, sized from the elevation outline."""
    x0, x1 = bay.X(x0px), bay.X(x1px)
    h = bay.Z(top_px)
    dpt = 0.92
    y_back, y_front = -0.06, -0.06 - dpt
    B = M["boucle"]
    cuboid(bay, "Sofa_Base", x0 + 0.04, x1 - 0.04, 0.08, 0.40, y_front + 0.04, y_back, B, 0.06)
    cuboid(bay, "Sofa_Back", x0 + 0.06, x1 - 0.06, 0.32, h, y_back - 0.24, y_back, B, 0.11)
    cuboid(bay, "Sofa_Arm_L", x0, x0 + 0.20, 0.08, h - 0.16, y_front, y_back, B, 0.09)
    cuboid(bay, "Sofa_Arm_R", x1 - 0.20, x1, 0.08, h - 0.16, y_front, y_back, B, 0.09)
    seat_w = (x1 - x0 - 0.40) / 2
    for i in range(2):
        sx = x0 + 0.20 + i * seat_w
        cuboid(bay, "Sofa_Seat_%d" % i, sx + 0.005, sx + seat_w - 0.005, 0.38, 0.50, y_front + 0.02, y_back - 0.22, B,
               0.06)
        cuboid(bay, "Sofa_BackCushion_%d" % i, sx + 0.02, sx + seat_w - 0.02, 0.48, h - 0.05, y_back - 0.42,
               y_back - 0.22, B, 0.09)
    for i, xx in enumerate((x0 + 0.1, x1 - 0.1)):
        for j, yy in enumerate((y_front + 0.1, y_back - 0.1)):
            cuboid(bay, "Sofa_Foot_%d%d" % (i, j), xx - 0.02, xx + 0.02, 0, 0.08, yy - 0.02, yy + 0.02, M["black"])
    for i, xx in enumerate((x0 + 0.42, x1 - 0.42)):
        cuboid(bay, "Sofa_Pillow_%d" % i, xx - 0.22, xx + 0.22, 0.50, 0.92, y_back - 0.50, y_back - 0.40,
               M["book2"], 0.07)


def curtain(bay, M, x0px, x1px, top_px, floor_px):
    """Gathered linen curtain stack at the wall end: a folded sheet hanging from a rod below the ceiling."""
    x0, x1 = bay.X(x0px), bay.X(x1px)
    z0, z1 = 0.01, bay.Z(top_px) - 0.04
    n = 48
    verts, faces = [], []
    for j, z in enumerate((z0, z1)):
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            y = -0.10 - 0.035 * math.sin(i / n * math.pi * 7) - 0.02
            verts.append((x, y, z))
    for i in range(n):
        faces.append((i, i + 1, n + 2 + i, n + 1 + i))
    me = bpy.data.meshes.new("Curtain")
    me.from_pydata(verts, [], faces)
    me.materials.append(M["curtain"])
    ob = bay.obj("Curtain", me)
    sol = ob.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.004
    for p in me.polygons:
        p.use_smooth = True
    cuboid(bay, "CurtainRod", x0 - 0.05, x1 + 0.6, z1 + 0.005, z1 + 0.025, -0.14, -0.12, M["brass"])


def bay_tv(M, ox):
    bay = Bay("C_TV", 319, 836, 1443, 902, 183.5, ox, room_margin=1.0, depth=5.0)
    bay.mat_moulding = M["moulding"]
    room_shell(bay, M, 861)
    curtain(bay, M, 300, 356, 902, 1443)
    # AC grill in the bulkhead under the false ceiling
    pbox(bay, "Bulkhead", (356, 902, 836, 958), -0.40, 0.0, M["ceiling"])
    pbox(bay, "ACGrill_Frame", (356, 905, 822, 938), -0.405, -0.40, M["switch"], 0.002)
    for i in range(7):
        z = 905 + (i + 1) * 4.1
        pbox(bay, "ACGrill_Slot_%d" % i, (360, z - 1.0, 818, z + 1.0), -0.41, -0.404, M["black"])
    # TV wall panel with mouldings
    pbox(bay, "TV_BackPanel", (426, 958, 836, 1360), -0.04, 0.0, M["moulding"])
    frame(bay, "TV_Outer", (455, 987, 807, 1331), 7, M["moulding"], base=0.04)
    frame(bay, "TV_Inner", (486, 1019, 776, 1301), 6, M["moulding"], base=0.04)
    pbox(bay, "TV_Body", (496, 1110, 768, 1269), -0.075, -0.04, M["black"], 0.004)
    flat_uv_plane(bay, "TV_Screen", (499, 1113, 765, 1266), -0.0755, M["screen"])
    # glass-shutter display unit
    D = 0.35
    pbox(bay, "Shelf_Carcass_Back", (356, 958, 426, 1360), -0.02, 0.0, M["walnut"])
    pbox(bay, "Shelf_Side_L", (356, 958, 361, 1360), -D, 0.0, M["walnut"])
    pbox(bay, "Shelf_Side_R", (421, 958, 426, 1360), -D, 0.0, M["walnut"])
    pbox(bay, "Shelf_Top", (356, 958, 426, 963), -D, 0.0, M["walnut"])
    pbox(bay, "Shelf_Bottom", (356, 1355, 426, 1360), -D, 0.0, M["walnut"])
    for i, y in enumerate((1066, 1138, 1210, 1283)):
        pbox(bay, "Shelf_%d" % i, (361, y - 2, 421, y + 2), -D + 0.02, 0.0, M["walnut"])
    pbox(bay, "Shelf_Glass", (362, 964, 420, 1354), -D - 0.006, -D, M["glass"])
    pbox(bay, "Shelf_GlassFrame_L", (361, 963, 364, 1355), -D - 0.008, -D, M["walnut_dark"])
    pbox(bay, "Shelf_GlassFrame_R", (418, 963, 421, 1355), -D - 0.008, -D, M["walnut_dark"])
    shelf_decor(bay, M, (963, 1064, 1136, 1208, 1281, 1355))
    levels_top = lambda z: z                                         # noqa: E731
    for i, z in enumerate((963, 1068, 1140, 1212, 1285)):
        light(bay, "Shelf_LED_%d" % i, "AREA", (bay.X(391), -D * 0.5, bay.Z(levels_top(z)) - 0.01), 1.2,
              (1.0, 0.8, 0.55), (0, 0, 0), (0.3, 0.25))
    # floating veneer drawers
    pbox(bay, "TV_Drawers_Carcass", (356, 1362, 836, 1416), -0.38, 0.0, M["walnut_dark"], 0.002)
    for i, (x0, x1) in enumerate(((356, 516), (516, 677), (677, 836))):
        pbox(bay, "TV_Drawer_%d" % i, (x0 + 1, 1363, x1 - 1, 1415), -0.40, -0.38, M["walnut_h"], 0.002)
    light(bay, "TV_Drawer_Underglow", "AREA", (bay.X(596), -0.2, bay.Z(1416) - 0.005), 4, (1.0, 0.78, 0.5),
          (0, 0, 0), (2.4, 0.3))
    skirting(bay, M, 356, 836, 1429, 1443)
    downlights(bay, M, 3)
    xm = bay.ox + bay.width / 2
    light(bay, "Window_Fill", "AREA", (xm, -bay.depth + 0.3, 1.7), 80, (0.95, 0.97, 1.0),
          (math.radians(90), 0, 0), (bay.width + 1.6, 2.2))
    camera(bay, "CAM_C_TV", (xm + 0.45, -4.0, 1.3), (xm, 1.3), 24, 0.04)
    return bay


def shelf_decor(bay, M, levels):
    import random
    r = random.Random(5)
    xs = (bay.X(368), bay.X(391), bay.X(412))
    for i in range(len(levels) - 1):
        z = bay.Z(levels[i + 1] - 2) + 0.004
        kind = i % 3
        if kind == 0:
            for j in range(5):
                h = r.uniform(0.16, 0.24)
                x = xs[0] - 0.01 + j * 0.025
                cuboid(bay, "Book_%d_%d" % (i, j), x, x + 0.022, z, z + h, -0.26, -0.06, M["book%d" % (j % 3 + 1)],
                       0.001)
        elif kind == 1:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=0.2, location=(xs[1], -0.17, z + 0.1))
            _adopt(bay, M["vase_dark"])
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(xs[1], -0.17, z + 0.06))
            _adopt(bay, M["vase"])


def bay_dining(M, ox):
    bay = Bay("D_Dining", 923, 1817, 1443, 968, 183.3, ox, room_margin=0.7, depth=5.4)
    bay.mat_moulding = M["moulding"]
    room_shell(bay, M, 870)
    door(bay, M, "KidsDoor", (950, 1025, 1118, 1443), (958, 1033, 1110, 1443), (987, 1061, 1080, 1265),
         (1020, 1094, 1048, 1232), (987, 1293, 1080, 1417), (1020, 1326, 1048, 1383), (1073, 1272, 1101, 1280))
    skirting(bay, M, 1118, 1788, 1429, 1443)
    for x0, x1 in ((1159, 1271), (1636, 1748)):
        frame(bay, "Col_%d_UpO" % x0, (x0, 1025, x1, 1265), 4, M["moulding"])
        frame(bay, "Col_%d_UpI" % x0, (x0 + 32, 1057, x1 - 32, 1233), 4, M["moulding"])
        frame(bay, "Col_%d_LoO" % x0, (x0, 1293, x1, 1417), 4, M["moulding"])
        frame(bay, "Col_%d_LoI" % x0, (x0 + 32, 1326, x1 - 32, 1383), 4, M["moulding"])
    frame(bay, "Mid_UpO", (1312, 1025, 1607, 1265), 4, M["moulding"])
    frame(bay, "Mid_UpI", (1345, 1057, 1575, 1233), 4, M["moulding"])
    frame(bay, "Mid_LoO", (1312, 1293, 1607, 1417), 4, M["moulding"])
    frame(bay, "Mid_LoI", (1345, 1326, 1575, 1383), 4, M["moulding"])
    for i, (lx, px) in enumerate(((1391, 1362), (1463, 1434), (1534, 1504))):
        painting(bay, M, "Art_%d" % i, (px, 1108, px + 59, 1217), "painting%d" % (i + 1))
        picture_light(bay, M, "ArtLight_%d" % i, (lx - 8, 1081, lx + 9, 1092), bay.Z(1165), 4, 70)
    pbox(bay, "DB_Box", (1788, 968, 1817, 1443), -0.30, 0.0, M["paint"], 0.003)
    downlights(bay, M, 4)
    xm = bay.ox + bay.width / 2
    light(bay, "Window_Fill", "AREA", (xm, -bay.depth + 0.3, 1.7), 110, (0.95, 0.97, 1.0),
          (math.radians(90), 0, 0), (bay.width + 1.2, 2.2))
    camera(bay, "CAM_D_Dining", (xm - 0.4, -4.6, 1.3), (xm, 1.3), 24, 0.04)
    return bay


def bay_db(M, ox):
    bay = Bay("E_DBWall", 1931, 2285, 1443, 968, 183.3, ox, room_margin=1.1, depth=4.6)
    bay.mat_moulding = M["moulding"]
    room_shell(bay, M, 870)
    pbox(bay, "DB_Carcass", (1931, 968, 2285, 1443), -0.10, 0.0, M["walnut_dark"])
    for side, (x0, x1) in enumerate(((1931, 2106), (2111, 2285))):
        pbox(bay, "Shutter_%d" % side, (x0, 969, x1, 1442), -0.12, -0.10, M["walnut"], 0.002)
        xo = 0 if side == 0 else 187
        for k, b in enumerate(((1959 + xo, 1023, 2071 + xo, 1265), (1959 + xo, 1293, 2071 + xo, 1415))):
            frame(bay, "Shutter_%d_Mould_%d" % (side, k), b, 5, M["walnut"], proud=0.025, base=0.12)
        for k, b in enumerate(((1993 + xo, 1058, 2039 + xo, 1233), (1993 + xo, 1326, 2039 + xo, 1383))):
            pbox(bay, "Shutter_%d_Rattan_%d" % (side, k), b, -0.124, -0.118, M["rattan"])
            pbox(bay, "Shutter_%d_RattanFrame_%d" % (side, k), (b[0] - 3, b[1] - 3, b[2] + 3, b[3] + 3), -0.13,
                 -0.12, M["walnut_dark"], 0.002)
    downlights(bay, M, 2)
    xm = bay.ox + bay.width / 2
    light(bay, "Window_Fill", "AREA", (xm, -bay.depth + 0.3, 1.7), 55, (0.95, 0.97, 1.0),
          (math.radians(90), 0, 0), (bay.width + 2.2, 2.2))
    camera(bay, "CAM_E_DBWall", (xm + 0.45, -3.8, 1.3), (xm, 1.3), 20, 0.02)
    return bay


def render_settings(sc):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 128
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 8
    sc.cycles.light_sampling_threshold = 0.01
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.95, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.05


def main():
    sc = reset()
    M = build_materials()
    bays = [bay_crockery(M, 0.0), bay_sofa_mandir(M, 14.0), bay_tv(M, 30.0), bay_dining(M, 44.0), bay_db(M, 58.0)]
    render_settings(sc)
    sc.camera = bpy.data.objects["CAM_B_SofaMandir"]
    out = os.path.join(ROOT, "scenes", "living_room_04C_2C.blend")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    print("SAVED", out, "objects", len(bpy.data.objects), "bays", [b.name for b in bays], flush=True)


main()
