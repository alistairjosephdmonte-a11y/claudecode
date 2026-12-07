"""Build a house model in Blender from plan.json.

Run inside Blender (via the Blender MCP's execute_blender_code, or
`blender -b -P build_house.py -- plan.json out.blend`). Expects PLAN_PATH and
BLEND_OUT in globals when exec'd through MCP.
"""
import json
import math
import sys

import bpy
from mathutils import Vector

if "PLAN_PATH" not in globals():
    argv = sys.argv[sys.argv.index("--") + 1:]
    PLAN_PATH, BLEND_OUT = argv[0], argv[1]

PLAN = json.load(open(PLAN_PATH))
S = PLAN["px_to_m"]
OX, OY = PLAN["origin_px"]
FX0, FY0, FX1, FY1 = PLAN["footprint_px"]
STOREY = PLAN["storey_height"]
CEIL = PLAN["ceiling_height"]
EXT_T = PLAN["exterior_wall"]
INT_T = PLAN["interior_wall"]
EYE = 1.6
FLOOR_Z = {"G": 0.0, "F": STOREY}


# ---------------------------------------------------------------- coordinates
def yscale(fl):
    a, b = fl["y_map"]
    return (FY1 - FY0) / (b - a)


def to_m(fl, x, y):
    a, _ = fl["y_map"]
    yg = FY0 + (y - a) * yscale(fl)
    return Vector(((x - OX) * S, (OY - yg) * S))


def rect_m(fl, r):
    p0, p1 = to_m(fl, r[0], r[1]), to_m(fl, r[2], r[3])
    return min(p0.x, p1.x), min(p0.y, p1.y), max(p0.x, p1.x), max(p0.y, p1.y)


# ---------------------------------------------------------------- scene reset
def reset():
    # Not read_factory_settings: that would unload the MCP add-on serving this session.
    sc = bpy.context.scene
    for c in list(sc.collection.children):
        sc.collection.children.unlink(c)
    for o in list(sc.collection.objects):
        sc.collection.objects.unlink(o)
    for block in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights,
                  bpy.data.materials, bpy.data.collections, bpy.data.worlds):
        for item in list(block):
            block.remove(item)


def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


# ---------------------------------------------------------------- materials
def new_mat(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1.0)
    return m


def principled(m):
    return m.node_tree.nodes["Principled BSDF"]


def obj_coords(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs["Object"]


def mat_concrete():
    m = new_mat("raw_concrete", (0.46, 0.45, 0.43))
    nt, bsdf = m.node_tree, principled(m)
    co = obj_coords(nt)
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 2.5
    n1.inputs["Detail"].default_value = 10
    n1.inputs["Roughness"].default_value = 0.6
    nt.links.new(co, n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.33, 0.325, 0.31, 1)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (0.52, 0.51, 0.49, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    pores = nt.nodes.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = 90
    nt.links.new(co, pores.inputs["Vector"])
    pr = nt.nodes.new("ShaderNodeMapRange")
    pr.inputs["From Min"].default_value = 0.0
    pr.inputs["From Max"].default_value = 0.06
    pr.inputs["To Min"].default_value = 0.6
    pr.inputs["To Max"].default_value = 1.0
    nt.links.new(pores.outputs["Distance"], pr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
    nt.links.new(pr.outputs["Result"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    nt.links.new(pr.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def mat_pine():
    m = new_mat("light_pine", (0.78, 0.6, 0.4))
    nt, bsdf = m.node_tree, principled(m)
    co = obj_coords(nt)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 6.0, 1.0)
    nt.links.new(co, mp.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.inputs["Scale"].default_value = 1.2
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 3.0
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.62, 0.42, 0.22, 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (0.82, 0.64, 0.42, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.004
    brick.inputs["Brick Width"].default_value = 1.8
    brick.inputs["Row Height"].default_value = 0.16
    brick.inputs["Color1"].default_value = (1, 1, 1, 1)
    brick.inputs["Color2"].default_value = (0.9, 0.9, 0.9, 1)
    brick.inputs["Mortar"].default_value = (0.35, 0.3, 0.25, 1)
    nt.links.new(co, brick.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
    nt.links.new(brick.outputs["Color"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.15
    return m


def mat_linen():
    m = new_mat("white_linen", (0.92, 0.9, 0.85))
    nt, bsdf = m.node_tree, principled(m)
    co = obj_coords(nt)
    bsdf.inputs["Base Color"].default_value = (0.8, 0.78, 0.73, 1)
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Sheen Weight"].default_value = 0.4
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 260
    nt.links.new(co, n.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def mat_simple(name, color, rough, metal=0.0):
    m = new_mat(name, color)
    b = principled(m)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def mat_glass():
    m = new_mat("glass", (0.6, 0.75, 0.8))
    m.diffuse_color = (0.6, 0.75, 0.8, 0.3)
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    nt.nodes.remove(principled(m))
    glass = nt.nodes.new("ShaderNodeBsdfGlossy")
    glass.inputs["Roughness"].default_value = 0.08
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs["Color"].default_value = (0.96, 0.98, 0.98, 1)
    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.inputs["IOR"].default_value = 1.5
    # Full-strength Fresnel mirroring turned thin panes black at grazing angles; keep a quarter of it.
    weak = nt.nodes.new("ShaderNodeMath")
    weak.operation = "MULTIPLY"
    weak.inputs[1].default_value = 0.25
    nt.links.new(fres.outputs["Fac"], weak.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(weak.outputs[0], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(glass.outputs["BSDF"], mix.inputs[2])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix2 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix2.inputs["Fac"])
    nt.links.new(mix.outputs["Shader"], mix2.inputs[1])
    nt.links.new(trans.outputs["BSDF"], mix2.inputs[2])
    nt.links.new(mix2.outputs["Shader"], out.inputs["Surface"])
    m.blend_method = "BLEND"
    return m


def mat_emit(name, color, strength):
    m = new_mat(name, color)
    nt = m.node_tree
    nt.nodes.remove(principled(m))
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def make_materials():
    return {
        "raw_concrete": mat_concrete(),
        "light_pine": mat_pine(),
        "white_linen": mat_linen(),
        "plaster": mat_simple("plaster", (0.86, 0.85, 0.82), 0.9),
        "steel": mat_simple("black_steel", (0.025, 0.025, 0.025), 0.35, 0.8),
        "ceramic": mat_simple("ceramic", (0.93, 0.93, 0.92), 0.08),
        "screen": mat_simple("screen", (0.01, 0.01, 0.012), 0.05),
        "grass": mat_simple("grass", (0.13, 0.2, 0.07), 1.0),
        "paving": mat_simple("paving", (0.42, 0.41, 0.39), 0.8),
        "glass": mat_glass(),
        "mirror": mat_simple("mirror", (0.92, 0.92, 0.9), 0.02, 1.0),
        "path": mat_emit("camera_path", (1.0, 0.08, 0.05), 3.0),
    }


# ---------------------------------------------------------------- geometry
def box(name, c, mat, cx, cy, z0, sx, sy, sz, rot=0.0):
    co, si = math.cos(rot), math.sin(rot)
    verts = []
    for dz in (0.0, sz):
        for dx, dy in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
            verts.append((cx + dx * co - dy * si, cy + dx * si + dy * co, z0 + dz))
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    c.objects.link(ob)
    return ob


def box_rect(name, c, mat, x0, y0, x1, y1, z0, z1):
    return box(name, c, mat, (x0 + x1) / 2, (y0 + y1) / 2, z0, x1 - x0, y1 - y0, z1 - z0)


def slab_with_hole(name, c, mat, outer, hole, z0, z1):
    x0, y0, x1, y1 = outer
    if hole is None:
        box_rect(name, c, mat, x0, y0, x1, y1, z0, z1)
        return
    hx0, hy0, hx1, hy1 = hole
    box_rect(name + "_s", c, mat, x0, y0, x1, hy0, z0, z1)
    box_rect(name + "_n", c, mat, x0, hy1, x1, y1, z0, z1)
    box_rect(name + "_w", c, mat, x0, hy0, hx0, hy1, z0, z1)
    box_rect(name + "_e", c, mat, hx1, hy0, x1, hy1, z0, z1)


def wall_with_openings(name, c, M, a, b, thick, z0, height, openings):
    d = b - a
    length = d.length
    u = d / length
    ang = math.atan2(u.y, u.x)
    ext = thick / 2

    def piece(tag, t0, t1, zb, zt, mat=None):
        if t1 - t0 < 0.005 or zt - zb < 0.005:
            return
        mid = a + u * ((t0 + t1) / 2)
        box(f"{name}_{tag}", c, mat or M["raw_concrete"], mid.x, mid.y, z0 + zb, t1 - t0, thick, zt - zb, ang)

    cursor = -ext
    for i, op in enumerate(sorted(openings, key=lambda o: o["t"])):
        t0, t1 = op["t"] - op["w"] / 2, op["t"] + op["w"] / 2
        piece(f"solid{i}", cursor, t0, 0, height)
        if op["kind"] == "door":
            piece(f"lintel{i}", t0, t1, op["h"], height)
        else:
            sill, top = op["sill"], op["sill"] + op["h"]
            piece(f"below{i}", t0, t1, 0, sill)
            piece(f"above{i}", t0, t1, top, height)
            mid = a + u * op["t"]
            box(f"{name}_glass{i}", c, M["glass"], mid.x, mid.y, z0 + sill, op["w"], 0.012, op["h"], ang)
            f = 0.05
            for tag, tt0, tt1, zb, zt in (
                ("fl", t0, t0 + f, sill, top), ("fr", t1 - f, t1, sill, top),
                ("fb", t0, t1, sill, sill + f), ("ft", t0, t1, top - f, top),
            ):
                m2 = a + u * ((tt0 + tt1) / 2)
                box(f"{name}_{tag}{i}", c, M["steel"], m2.x, m2.y, z0 + zb, tt1 - tt0, 0.07, zt - zb, ang)
        cursor = t1
    piece("solidN", cursor, length + ext, 0, height)


def build_walls(key, fl, c, M):
    z0 = FLOOR_Z[key]
    k = yscale(fl)
    fp = [(FX0, FY1), (FX1, FY1), (FX1, FY0), (FX0, FY0)]
    walls = []
    for i in range(4):
        (x1, y1), (x2, y2) = fp[i], fp[(i + 1) % 4]
        if key == "F":
            a_, b_ = fl["y_map"]
            y1 = a_ + (y1 - FY0) / k
            y2 = a_ + (y2 - FY0) / k
        walls.append(((x1, y1, x2, y2), EXT_T, STOREY))
    for w in fl["walls"]:
        walls.append((tuple(w), INT_T, CEIL))

    ops = [dict(o, kind="door") for o in fl.get("doors", [])]
    ops += [dict(o, kind="window") for o in fl.get("windows", [])]
    assigned = [[] for _ in walls]
    for o in ops:
        p = to_m(fl, *o["at"])
        best = None
        for wi, ((x1, y1, x2, y2), thick, _) in enumerate(walls):
            a, b = to_m(fl, x1, y1), to_m(fl, x2, y2)
            u = (b - a).normalized()
            t = (p - a).dot(u)
            dist = abs((p - a).x * u.y - (p - a).y * u.x)
            if -0.05 <= t <= (b - a).length + 0.05 and dist < 0.2 and (best is None or dist < best[0]):
                best = (dist, wi, t, abs(x1 - x2) < 1e-6)
        if best is None:
            print("unplaced opening", key, o)
            continue
        _, wi, t, vertical = best
        w_m = o["w"] * S * (k if vertical else 1.0)
        assigned[wi].append({"t": t, "w": w_m, "kind": o["kind"], "h": o.get("h", 2.1),
                             "sill": o.get("sill", 0.9)})
    for wi, ((x1, y1, x2, y2), thick, h) in enumerate(walls):
        wall_with_openings(f"{key}_wall{wi:02d}", c, M, to_m(fl, x1, y1), to_m(fl, x2, y2),
                           thick, z0, h, assigned[wi])


# ---------------------------------------------------------------- furniture
class Frame:
    def __init__(self, c, cx, cy, z, rot):
        self.c, self.cx, self.cy, self.z, self.rot = c, cx, cy, z, rot
        self.co, self.si = math.cos(rot), math.sin(rot)
        self.n = 0

    def part(self, name, mat, lx, ly, z0, sx, sy, sz):
        # Grow each later part a hair so no two parts share a coplanar face (Cycles renders those black).
        e = 0.0015 * self.n
        self.n += 1
        sx, sy, sz, z0 = sx + e, sy + e, sz + e, z0 - e / 2
        x = self.cx + lx * self.co - ly * self.si
        y = self.cy + lx * self.si + ly * self.co
        return box(name, self.c, mat, x, y, self.z + z0, sx, sy, sz, self.rot)


def furnish(key, fl, c, M):
    P, L, C, ST, CE = M["light_pine"], M["white_linen"], M["raw_concrete"], M["steel"], M["ceramic"]
    for i, f in enumerate(fl.get("furniture", [])):
        t = f["type"]
        p = to_m(fl, *f["at"])
        w, d = f.get("size", [0.5, 0.5])
        fr = Frame(c, p.x, p.y, FLOOR_Z[key], math.radians(f.get("rot", 0)))
        n = f"{key}_{t}{i:02d}"
        if t == "rug":
            fr.part(n, L, 0, 0, 0.0, w, d, 0.012)
        elif t == "sofa":
            fr.part(n + "_base", P, 0, 0, 0.0, w, d, 0.12)
            fr.part(n + "_seat", L, 0, -0.05, 0.12, w - 0.3, d - 0.2, 0.3)
            fr.part(n + "_back", L, 0, d / 2 - 0.11, 0.12, w, 0.22, 0.6)
            fr.part(n + "_armL", L, -w / 2 + 0.09, 0, 0.12, 0.18, d, 0.45)
            fr.part(n + "_armR", L, w / 2 - 0.09, 0, 0.12, 0.18, d, 0.45)
        elif t == "armchair":
            fr.part(n + "_base", P, 0, 0, 0.0, w, d, 0.1)
            fr.part(n + "_seat", L, 0, -0.05, 0.1, w - 0.2, d - 0.2, 0.32)
            fr.part(n + "_back", L, 0, d / 2 - 0.09, 0.1, w, 0.18, 0.62)
            fr.part(n + "_armL", L, -w / 2 + 0.06, 0, 0.1, 0.12, d, 0.5)
            fr.part(n + "_armR", L, w / 2 - 0.06, 0, 0.1, 0.12, d, 0.5)
        elif t in ("coffee_table", "nightstand"):
            w, d = (w, d) if t == "coffee_table" else (0.5, 0.42)
            h = 0.38 if t == "coffee_table" else 0.5
            fr.part(n + "_top", P, 0, 0, h - 0.05, w, d, 0.05)
            fr.part(n + "_body", C if t == "coffee_table" else P, 0, 0, 0, w * 0.6, d * 0.6, h - 0.05)
        elif t == "tv_unit":
            fr.part(n + "_unit", P, 0, 0, 0, w, d, 0.45)
            fr.part(n + "_tv", M["screen"], 0, 0.05, 0.75, 1.45, 0.04, 0.82)
        elif t == "dining":
            fr.part(n + "_top", P, 0, 0, 0.72, w, d, 0.04)
            for sx_ in (-1, 1):
                for sy_ in (-1, 1):
                    fr.part(n + f"_leg{sx_}{sy_}", ST, sx_ * (w / 2 - 0.08), sy_ * (d / 2 - 0.08), 0, 0.04, 0.04, 0.72)
            n_ch = f.get("chairs", 3)
            for j in range(n_ch):
                lx = -w / 2 + w * (j + 0.5) / n_ch
                for side in (-1, 1):
                    cy_ = side * (d / 2 + 0.22)
                    fr.part(n + f"_ch{j}{side}s", P, lx, cy_, 0.43, 0.44, 0.42, 0.04)
                    fr.part(n + f"_ch{j}{side}b", P, lx, cy_ + side * 0.19, 0.47, 0.44, 0.04, 0.4)
                    for lxx in (-0.19, 0.19):
                        for lyy in (-0.18, 0.18):
                            fr.part(n + f"_ch{j}{side}l{lxx}{lyy}", ST, lx + lxx, cy_ + lyy, 0, 0.025, 0.025, 0.43)
        elif t in ("counter", "island", "vanity"):
            h = 0.9 if t != "vanity" else 0.85
            fr.part(n + "_cab", P, 0, 0.03, 0.1, w, d - 0.06, h - 0.14)
            fr.part(n + "_kick", ST, 0, 0.08, 0, w - 0.05, d - 0.16, 0.1)
            fr.part(n + "_top", C, 0, 0, h - 0.04, w, d, 0.04)
            if t == "vanity":
                fr.part(n + "_mirror", M["mirror"], 0, d / 2 - 0.04, 1.05, min(w, 1.2), 0.01, 0.8)
                fr.part(n + "_basin", CE, 0, 0, h, min(w * 0.5, 0.45), d * 0.6, 0.12)
            if t == "island":
                fr.part(n + "_over", C, 0, 0, h - 0.04, w, d + 0.3, 0.04)
        elif t == "fridge":
            fr.part(n, ST, 0, 0, 0, w, d, 2.0)
        elif t == "stool":
            fr.part(n + "_seat", L, 0, 0, 0.68, 0.38, 0.38, 0.06)
            fr.part(n + "_post", ST, 0, 0, 0, 0.05, 0.05, 0.68)
            fr.part(n + "_foot", ST, 0, 0, 0, 0.36, 0.36, 0.02)
        elif t == "tub":
            fr.part(n + "_body", CE, 0, 0, 0, w, d, 0.55)
            fr.part(n + "_water", M["glass"], 0, 0, 0.5, w - 0.12, d - 0.12, 0.06)
        elif t == "shower":
            fr.part(n + "_tray", CE, 0, 0, 0, w, d, 0.05)
            fr.part(n + "_glassF", M["glass"], 0, -d / 2 + 0.01, 0.05, w, 0.01, 1.95)
            fr.part(n + "_head", ST, 0, d / 2 - 0.15, 2.0, 0.25, 0.25, 0.02)
        elif t == "wc":
            fr.part(n + "_bowl", CE, 0, -0.05, 0, 0.38, 0.5, 0.4)
            fr.part(n + "_tank", CE, 0, 0.22, 0, 0.4, 0.18, 0.8)
        elif t == "bed":
            fr.part(n + "_frame", P, 0, 0, 0, w + 0.1, d + 0.05, 0.3)
            fr.part(n + "_matt", L, 0, -0.02, 0.3, w, d - 0.05, 0.24)
            fr.part(n + "_throw", L, 0, -d / 2 + 0.35, 0.54, w + 0.04, 0.6, 0.03)
            fr.part(n + "_head", P, 0, d / 2 + 0.03, 0, w + 0.3, 0.06, 1.1)
            for sx_ in (-1, 1):
                fr.part(n + f"_pillow{sx_}", L, sx_ * w / 4, d / 2 - 0.3, 0.54, w / 2 - 0.12, 0.38, 0.13)
        elif t == "wardrobe":
            fr.part(n, P, 0, 0, 0, w, d, 2.3)
            for j in range(1, max(2, round(w / 0.5))):
                fr.part(n + f"_gap{j}", ST, -w / 2 + j * w / max(2, round(w / 0.5)), -d / 2, 0.05, 0.006, 0.006, 2.2)
        elif t == "dresser":
            fr.part(n, P, 0, 0, 0, w, d, 0.8)
            fr.part(n + "_top", C, 0, 0, 0.8, w, d, 0.03)
        else:
            print("unknown furniture", t)


# ---------------------------------------------------------------- stairs
def build_ground_stair(fl, c_steps, c_upper, M):
    x0, y0, x1, y1 = rect_m(fl, fl["stair"]["rect"])
    n = fl["stair"]["steps"]
    rise, tread = STOREY / n, (y1 - y0) / n
    for i in range(n):
        box_rect(f"G_step{i:02d}", c_steps, M["light_pine"], x0, y0 + i * tread, x1, y0 + (i + 1) * tread,
                 0.0, (i + 1) * rise)
    box_rect("G_stair_glass", c_steps, M["glass"], x0 - 0.01, y0, x0 + 0.01, y1, 0.0, STOREY + 0.9)
    for i in range(n):
        box_rect(f"G_rail{i:02d}", c_steps, M["steel"], x0 - 0.025, y0 + i * tread, x0 + 0.025,
                 y0 + (i + 1) * tread, (i + 1) * rise + 0.9, (i + 1) * rise + 0.94)
    t = 0.1
    for name, r in (("w", (x0 - t, y0, x0, y1)), ("e", (x1, y0, x1 + t, y1)),
                    ("s", (x0, y0 - t, x1, y0)), ("n", (x0, y1, x1, y1 + t))):
        box_rect(f"G_shaft_{name}", c_upper, M["raw_concrete"], *r, CEIL, 2 * STOREY - 0.3)
    box_rect("G_shaft_cap", c_upper, M["plaster"], x0 - t, y0 - t, x1 + t, y1 + t, 2 * STOREY - 0.3, 2 * STOREY)
    return (x0, y0, x1, y1)


def build_first_void(fl, c, M):
    x0, y0, x1, y1 = rect_m(fl, fl["void"]["rect"])
    gx0 = to_m(fl, fl["void"]["rail_gap"][0], 0).x
    z_top, bottom, n = STOREY, 0.8, 11
    rise = (z_top - bottom) / n
    tread = (y1 - y0) / n
    for i in range(n):
        box_rect(f"F_step{i:02d}", c, M["light_pine"], gx0, y1 - (i + 1) * tread, x1, y1 - i * tread,
                 bottom, z_top - (i + 1) * rise)
    box_rect("F_pit_floor", c, M["light_pine"], x0, y0, x1, y1, bottom - 0.05, bottom)
    t = 0.1
    for name, r in (("w", (x0 - t, y0, x0, y1)), ("e", (x1, y0, x1 + t, y1)),
                    ("s", (x0, y0 - t, x1, y0)), ("n", (x0, y1, x1, y1 + t))):
        box_rect(f"F_pit_{name}", c, M["raw_concrete"], *r, bottom - 0.05, z_top)
    ld = bpy.data.lights.new("F_void_light", "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = (x1 - x0) * 0.8, (y1 - y0) * 0.8
    ld.energy = 140
    ld.color = (1.0, 0.86, 0.72)
    ob = bpy.data.objects.new(ld.name, ld)
    ob.location = ((x0 + x1) / 2, (y0 + y1) / 2, z_top - 0.08)
    ob.visible_camera = False
    ob.visible_glossy = False
    c.objects.link(ob)
    box_rect("F_rail_glass_s", c, M["glass"], x0, y0 - 0.01, gx0, y0 + 0.01, z_top, z_top + 1.0)
    box_rect("F_rail_top_s", c, M["steel"], x0, y0 - 0.025, gx0, y0 + 0.025, z_top + 1.0, z_top + 1.04)
    box_rect("F_rail_glass_w", c, M["glass"], gx0 - 0.01, y0, gx0 + 0.01, y1, z_top, z_top + 1.0)
    box_rect("F_rail_top_w", c, M["steel"], gx0 - 0.025, y0, gx0 + 0.025, y1, z_top + 1.0, z_top + 1.04)
    return (x0, y0, x1, y1)


# ---------------------------------------------------------------- lights, world
def area_lights(key, fl, c, hole):
    x0, y0, x1, y1 = rect_m(PLAN["floors"]["G"], PLAN["footprint_px"])
    z = FLOOR_Z[key] + CEIL - 0.03
    nx, ny = max(1, round((x1 - x0) / 2.4)), max(1, round((y1 - y0) / 2.4))
    for i in range(nx):
        for j in range(ny):
            x = x0 + (i + 0.5) * (x1 - x0) / nx
            y = y0 + (j + 0.5) * (y1 - y0) / ny
            # The ground-floor hole opens into the stair shaft; the first-floor void has the roof above it.
            if key == "G" and hole and hole[0] <= x <= hole[2] and hole[1] <= y <= hole[3]:
                continue
            ld = bpy.data.lights.new(f"{key}_light{i}{j}", "AREA")
            ld.size = 0.9
            ld.energy = 55
            ld.color = (1.0, 0.86, 0.72)
            ob = bpy.data.objects.new(ld.name, ld)
            ob.location = (x, y, z)
            ob.visible_camera = False
            ob.visible_glossy = False
            c.objects.link(ob)


def world_and_sun(c):
    w = bpy.data.worlds.new("Sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(32)
    sky.sun_rotation = math.radians(200)
    sky.altitude = 200
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = 0.22
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    sd = bpy.data.lights.new("Sun", "SUN")
    sd.energy = 3.2
    sd.angle = math.radians(1.5)
    sd.color = (1.0, 0.95, 0.88)
    sun = bpy.data.objects.new("Sun", sd)
    sun.rotation_euler = (math.radians(58), 0, math.radians(-35))
    c.objects.link(sun)


# ---------------------------------------------------------------- cameras
def catmull(points, samples=24):
    pts = [points[0]] + points + [points[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(points[-1])
    return out


def along(curve, cum, s):
    s = max(0.0, min(s, cum[-1]))
    lo, hi = 0, len(cum) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum[mid] <= s:
            lo = mid
        else:
            hi = mid
    seg = cum[hi] - cum[lo]
    f = 0 if seg == 0 else (s - cum[lo]) / seg
    return curve[lo].lerp(curve[hi], f)


def walk_camera(key, fl, c, speed=0.9, fps=24, accel=1.2, hold=1.2, look=1.6, samples=24):
    pts = [to_m(fl, p[0], p[1]) for p in fl["path"]]
    targets = [to_m(fl, p[2], p[3]) if len(p) >= 4 else None for p in fl["path"]]
    curve = catmull(pts, samples)
    cum = [0.0]
    for a, b in zip(curve, curve[1:]):
        cum.append(cum[-1] + (b - a).length)
    length = cum[-1]
    vert_s = [cum[min(i * samples, len(cum) - 1)] for i in range(len(pts))]
    total = length / speed + accel
    n_move = int(math.ceil(total * fps))
    dists = []
    for f in range(n_move + 1):
        t = f / fps
        if t < accel:
            s = 0.5 * speed * t * t / accel
        elif t > total - accel:
            s = length - 0.5 * speed * (total - t) ** 2 / accel
        else:
            s = 0.5 * speed * accel + speed * (t - accel)
        dists.append(min(max(s, 0), length))
    dists += [length] * int(hold * fps)
    end_dir = (curve[-1] - curve[-4]).normalized()

    def tangent_dir(s):
        p = along(curve, cum, s)
        ahead = s + look
        q = along(curve, cum, ahead) + end_dir * max(0.0, ahead - length)
        return (q - p).normalized()

    def vertex_dir(i):
        if targets[i] is None:
            return tangent_dir(vert_s[i])
        return (targets[i] - pts[i]).normalized()

    dirs = []
    for s in dists:
        i = max(j for j in range(len(pts)) if vert_s[j] <= s + 1e-9)
        if i >= len(pts) - 1:
            dirs.append(vertex_dir(len(pts) - 1))
            continue
        f = (s - vert_s[i]) / max(1e-6, vert_s[i + 1] - vert_s[i])
        f = f * f * (3 - 2 * f)
        dirs.append(vertex_dir(i).lerp(vertex_dir(i + 1), f).normalized())
    win = 14
    sm = []
    for i in range(len(dirs)):
        v = Vector((0, 0))
        for j in range(max(0, i - win), min(len(dirs), i + win + 1)):
            v += dirs[j]
        sm.append(v.normalized())

    cd = bpy.data.cameras.new(f"Walk_{key}")
    cd.lens = 20
    cd.clip_start = 0.05
    cam = bpy.data.objects.new(f"Walk_{key}", cd)
    c.objects.link(cam)
    z = FLOOR_Z[key] + EYE
    prev = None
    for f, (s, v) in enumerate(zip(dists, sm), start=1):
        p = along(curve, cum, s)
        yaw = math.atan2(v.y, v.x) - math.pi / 2
        if prev is not None:
            while yaw - prev > math.pi:
                yaw -= 2 * math.pi
            while yaw - prev < -math.pi:
                yaw += 2 * math.pi
        prev = yaw
        cam.location = (p.x, p.y, z)
        cam.rotation_euler = (math.radians(87), 0, yaw)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
    cam["floor"] = key
    cam["frames"] = len(dists)
    return cam, curve


def path_overlay(key, curve, c, M):
    cd = bpy.data.curves.new(f"Path_{key}", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.06
    sp = cd.splines.new("POLY")
    sp.points.add(len(curve) - 1)
    z = FLOOR_Z[key] + 2.6
    for i, p in enumerate(curve):
        sp.points[i].co = (p.x, p.y, z, 1)
    ob = bpy.data.objects.new(f"Path_{key}", cd)
    ob.data.materials.append(M["path"])
    c.objects.link(ob)
    end = curve[-1]
    head = box(f"Path_{key}_end", c, M["path"], end.x, end.y, z - 0.15, 0.35, 0.35, 0.3)
    head.data.materials[0] = M["path"]


def still_cameras(key, fl, c):
    for i, st in enumerate(fl.get("stills", [])):
        a, b = to_m(fl, *st["from"]), to_m(fl, *st["to"])
        cd = bpy.data.cameras.new(f"Still_{key}_{st['name']}")
        cd.lens = 17
        cd.clip_start = 0.05
        cd.shift_y = -0.06
        cam = bpy.data.objects.new(cd.name, cd)
        z = FLOOR_Z[key] + 1.35
        cam.location = (a.x, a.y, z)
        d = Vector((b.x - a.x, b.y - a.y, 0))
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam["floor"] = key
        cam["order"] = i
        c.objects.link(cam)


def plan_camera(key, c):
    x0, y0, x1, y1 = rect_m(PLAN["floors"]["G"], PLAN["footprint_px"])
    cd = bpy.data.cameras.new(f"Plan_{key}")
    cd.type = "ORTHO"
    cd.ortho_scale = max(x1 - x0, y1 - y0) * 1.12
    cam = bpy.data.objects.new(cd.name, cd)
    cam.location = ((x0 + x1) / 2, (y0 + y1) / 2 - 0.2, FLOOR_Z[key] + 25)
    cam["floor"] = key
    c.objects.link(cam)


# ---------------------------------------------------------------- main
def build():
    reset()
    M = make_materials()
    root = bpy.context.scene.collection
    cols = {n: coll(n) for n in ("Site", "G", "G_only", "G_upper", "F", "F_only", "Roof",
                                 "Lights_G", "Lights_F", "Overlay_G", "Overlay_F", "Cams")}
    G, F = PLAN["floors"]["G"], PLAN["floors"]["F"]
    outer = rect_m(G, PLAN["footprint_px"])
    x0, y0, x1, y1 = outer

    box_rect("ground", cols["Site"], M["grass"], x0 - 30, y0 - 30, x1 + 30, y1 + 30, -0.32, -0.3)
    fd = to_m(G, *G["doors"][0]["at"])
    box_rect("front_path", cols["Site"], M["paving"], fd.x - 0.8, y0 - 4.0, fd.x + 0.8, y0, -0.3, -0.02)
    box_rect("foundation", cols["Site"], M["raw_concrete"], x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1, -0.3, -0.02)
    world_and_sun(cols["Site"])

    for key, fl in (("G", G), ("F", F)):
        z = FLOOR_Z[key]
        c = cols[key]
        build_walls(key, fl, c, M)
        furnish(key, fl, c, M)
        for fi, fin in enumerate(fl.get("finishes", [])):
            box_rect(f"{key}_finish{fi}", c, M[fin["material"]], *rect_m(fl, fin["rect"]), z - 0.01, z + 0.004)

    box_rect("G_floor", cols["G"], M["light_pine"], *outer, -0.02, 0.0)
    g_hole = build_ground_stair(G, cols["G_only"], cols["G_upper"], M)
    f_hole = build_first_void(F, cols["F_only"], M)
    slab_with_hole("slab_A", cols["G_upper"], M["plaster"], outer, g_hole, CEIL, STOREY - 0.02)
    slab_with_hole("slab_B", cols["F_only"], M["plaster"], outer, f_hole, CEIL, STOREY - 0.02)
    slab_with_hole("F_floor", cols["F"], M["light_pine"], outer, f_hole, STOREY - 0.02, STOREY)
    box_rect("roof", cols["Roof"], M["raw_concrete"], x0 - 0.35, y0 - 0.35, x1 + 0.35, y1 + 0.35,
             STOREY + CEIL, 2 * STOREY + 0.1)
    area_lights("G", G, cols["Lights_G"], g_hole)
    area_lights("F", F, cols["Lights_F"], f_hole)

    for key, fl in (("G", G), ("F", F)):
        _, curve = walk_camera(key, fl, cols["Cams"])
        path_overlay(key, curve, cols[f"Overlay_{key}"], M)
        still_cameras(key, fl, cols["Cams"])
        plan_camera(key, cols["Cams"])

    sc = bpy.context.scene
    sc.render.fps = 24
    sc.camera = bpy.data.objects["Walk_G"]
    sc.frame_start, sc.frame_end = 1, bpy.data.objects["Walk_G"]["frames"]
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    return {k: len(v.all_objects) for k, v in cols.items()}


RESULT = build()
print("BUILD_OK", RESULT, {k: bpy.data.objects[f"Walk_{k}"]["frames"] for k in ("G", "F")})
