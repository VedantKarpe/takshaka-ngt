"""
guards.py: the temple guard roster on the MakeHuman base (realistic anatomy, posed rig).

Military only, no priests. Six types share one kit of armour pieces:
  spearman   round shield and spear, the common guard
  archer     recurve bow and quiver, fire arrows from the galleries
  binder     weighted hook-chain: snares Takshaka and drags him toward the fire lines
  firekeeper torch and oil jar: lights and feeds the fire lines
  drummer    war drum: raises the alarm, rallies nearby guards
  captain    heavy lamellar, sword and shield: the boss of each zone
"""
import math

import bpy  # noqa: I001  (bpy must load before bmesh)
import bmesh
from mathutils import Matrix, Vector

import kit
import naga_raja as NR

BODY = (("male_muscle", 1.2), ("male_ideal", 0.5), ("male_tall", 0.2))

POSES = {
    "spearman": {
        "upperarm01.R": [((0, 1, 0), -8), ((1, 0, 0), -12)],
        "lowerarm01.R": [((1, 0, 0), -75)],
        "upperarm01.L": [((0, 1, 0), -25), ((0, 0, 1), -35)],
        "lowerarm01.L": [((0, 0, 1), -70)],
        "upperleg01.L": [((1, 0, 0), 12)],
        "lowerleg01.L": [((1, 0, 0), -10)],
        "upperleg01.R": [((1, 0, 0), -8)],
    },
    "archer": {
        "spine03": [((0, 0, 1), 30)],
        "upperarm01.L": [((0, 1, 0), -48), ((0, 0, 1), -62)],
        "upperarm01.R": [((0, 1, 0), 45), ((0, 0, 1), 55)],
        "lowerarm01.R": [((0, 0, 1), 120)],
        "head": [((0, 0, 1), -40)],
        "upperleg01.L": [((0, 1, 0), -8)],
        "upperleg01.R": [((0, 1, 0), 8)],
    },
    "binder": {
        "spine03": [((0, 0, 1), -15)],
        "upperarm01.R": [((0, 1, 0), 120), ((1, 0, 0), -20)],
        "lowerarm01.R": [((1, 0, 0), -30)],
        "upperarm01.L": [((0, 1, 0), -20), ((0, 0, 1), -40)],
        "lowerarm01.L": [((0, 0, 1), -60)],
        "upperleg01.L": [((1, 0, 0), 15)],
        "upperleg01.R": [((1, 0, 0), -10)],
    },
    "firekeeper": {
        "upperarm01.R": [((0, 1, 0), 60), ((1, 0, 0), -25)],
        "lowerarm01.R": [((1, 0, 0), -50)],
        "upperarm01.L": [((0, 1, 0), -10), ((0, 0, 1), -15)],
        "lowerarm01.L": [((1, 0, 0), -60)],
    },
    "drummer": {
        "upperarm01.R": [((0, 1, 0), 25), ((0, 0, 1), 30)],
        "lowerarm01.R": [((1, 0, 0), -80)],
        "upperarm01.L": [((0, 1, 0), -25), ((0, 0, 1), -30)],
        "lowerarm01.L": [((1, 0, 0), -80)],
    },
    "captain": {
        "spine03": [((0, 0, 1), -10)],
        "upperarm01.R": [((0, 1, 0), 30), ((0, 0, 1), 55)],
        "lowerarm01.R": [((1, 0, 0), -45)],
        "upperarm01.L": [((0, 1, 0), -25), ((0, 0, 1), -40)],
        "lowerarm01.L": [((0, 0, 1), -70)],
        "upperleg01.L": [((1, 0, 0), 18)],
        "lowerleg01.L": [((1, 0, 0), -15)],
        "upperleg01.R": [((1, 0, 0), -12)],
    },
}


def _bw(arm, bn, tail=False):
    return NR.bone_world(arm, bn, tail)


def _hand(arm, side):
    w = _bw(arm, "wrist." + side)
    t = _bw(arm, "wrist." + side, tail=True)
    return w.lerp(t, 0.6), (t - w).normalized()


def _ring(bm, center, rx, ry, plates, h, mat, tilt=0.0, plate_w=None):
    """A row of lamellar plates around an elliptical torso section."""
    for k in range(plates):
        a = 2 * math.pi * k / plates
        p = center + Vector((math.cos(a) * rx, math.sin(a) * ry, 0))
        w = plate_w or (2 * math.pi * (rx + ry) / 2 / plates) * 1.25
        kit.box(bm, p.x, p.y, p.z - h / 2, w, 0.012, h, rz=a + math.pi / 2, mat=mat)


TORSO_GROUPS = ("spine01", "spine02", "spine03", "spine04", "spine05", "breast.L", "breast.R", "pelvis.L", "pelvis.R",
                "clavicle.L", "clavicle.R", "shoulder01.L", "shoulder01.R", "levator")


def body_shell(body, groups, thickness, min_w=0.5, z_min=None, z_max=None):
    """Copy the posed body faces that belong to `groups`, pushed out along the normals: armour that fits."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    gi = {g.index for g in body.vertex_groups if g.name.startswith(groups)}
    keep = set()
    for v in body.data.vertices:
        w = sum(g.weight for g in v.groups if g.group in gi)
        if w >= min_w:
            keep.add(v.index)
    bm = bmesh.new()
    vmap = {}
    mw = body.matrix_world
    for i in keep:
        co = mw @ me.vertices[i].co
        if (z_min is not None and co.z < z_min) or (z_max is not None and co.z > z_max):
            continue
        n = (mw.to_3x3() @ me.vertices[i].normal).normalized()
        vmap[i] = bm.verts.new(co + n * thickness)
    for p in me.polygons:
        if all(i in vmap for i in p.vertices):
            try:
                bm.faces.new([vmap[i] for i in p.vertices])
            except ValueError:
                pass
    ev.to_mesh_clear()
    return bm


def lamellar(bm, arm, rows=6, mat=1, heavy=False):
    s1, s5 = _bw(arm, "spine01"), _bw(arm, "spine05")
    for r in range(rows):
        t = r / (rows - 1)
        c = s1.lerp(s5, 0.05 + 0.85 * t)
        rx = 0.165 + 0.035 * math.sin(math.pi * t * 0.9) + (0.01 if heavy else 0)
        ry = 0.13 + 0.025 * math.sin(math.pi * t * 0.9) + (0.01 if heavy else 0)
        _ring(bm, c + Vector((0, 0.005, 0)), rx, ry, 26, 0.085, mat)
    # shoulder guards
    for side in ("L", "R"):
        sh = _bw(arm, "upperarm01." + side)
        kit.sphere(bm, sh + Vector((0, 0, 0.02)), 0.085 if heavy else 0.07, scale=(1.1, 1.0, 0.6), mat=mat)


def kilt(bm, arm, mat=2, belt_mat=3, length=0.42):
    root = _bw(arm, "root")
    sp1 = _bw(arm, "spine01")
    hip = root.lerp(sp1, 0.25)
    wrap = bmesh.new()
    kit.lathe(wrap, [(0.22, -length), (0.205, -length * 0.6), (0.19, -length * 0.25), (0.172, 0.02), (0.165, 0.08)], seg=36,
              matrix=Matrix.Translation(hip), mat=mat, cap=False)
    for v in wrap.verts:
        d = v.co - hip
        v.co = hip + Vector((d.x, d.y * 0.8, d.z))
    me = bpy.data.meshes.new("tmp")
    wrap.to_mesh(me)
    wrap.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    kit.lathe(bm, [(0.178, 0.05), (0.182, 0.07), (0.182, 0.11), (0.175, 0.13)], seg=36, matrix=Matrix.Translation(hip), mat=belt_mat)
    kit.box(bm, hip.x, hip.y - 0.16, hip.z - length * 0.9, 0.13, 0.015, length * 0.95, mat=belt_mat)


def helmet(bm, arm, mat=1, crest=False, plume_mat=2):
    hc = _bw(arm, "head").lerp(_bw(arm, "head", tail=True), 0.55)
    r = 0.112
    kit.lathe(bm, [(r * 1.08, -r * 0.35), (r * 1.1, -r * 0.1), (r * 1.06, r * 0.2), (r * 0.9, r * 0.55), (r * 0.55, r * 0.85),
                   (r * 0.2, r * 1.05), (r * 0.06, r * 1.3), (0, r * 1.55)], seg=28, matrix=Matrix.Translation(hc + Vector((0, 0.01, 0.01))), mat=mat)
    # neck and cheek guard of small plates
    for k in range(16):
        a = math.radians(-20 + 220 * k / 15) + math.pi / 2
        p = hc + Vector((math.cos(a) * r * 1.08, math.sin(a) * r * 1.08 + 0.01, -r * 0.62))
        kit.box(bm, p.x, p.y, p.z - 0.05, 0.03, 0.01, 0.1, rz=a + math.pi / 2, mat=mat)
    if crest:
        for k in range(9):
            t = k / 8
            p = hc + Vector((0, 0.06 - 0.16 * t, r * 1.45 + 0.04 * math.sin(math.pi * t)))
            kit.sphere(bm, p, 0.03, scale=(0.4, 1.4, 1.2), mat=plume_mat)


def bracers(bm, arm, mat=1):
    for side in ("L", "R"):
        a, b = _bw(arm, "lowerarm01." + side).lerp(_bw(arm, "wrist." + side), 0.45), _bw(arm, "wrist." + side)
        NR.bangle(bm, a, b, 0.045, mat=mat)
        a, b = _bw(arm, "lowerleg01." + side).lerp(_bw(arm, "foot." + side), 0.15), _bw(arm, "foot." + side) + Vector((0, 0, 0.06))
        NR.bangle(bm, a, b, 0.058, mat=mat)


def round_shield(bm, at, facing, r=0.36, wood=4, rim=3):
    rot = Vector((0, 0, 1)).rotation_difference(facing).to_matrix().to_4x4()
    m = Matrix.Translation(at) @ rot
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=36, radius1=r, radius2=r * 0.95, depth=0.03, matrix=m)
    kit._setmat(res["verts"], wood)
    res = bmesh.ops.create_cone(bm, cap_ends=False, segments=36, radius1=r * 1.01, radius2=r * 1.01, depth=0.045, matrix=m)
    kit._setmat(res["verts"], rim)
    kit.sphere(bm, at + facing * 0.03, r * 0.2, scale=(1, 1, 1), mat=rim)
    for k in range(8):  # bronze studs
        a = 2 * math.pi * k / 8
        loc = m @ Vector((math.cos(a) * r * 0.62, math.sin(a) * r * 0.62, 0.02))
        kit.sphere(bm, loc, 0.018, mat=rim)


def spear(bm, hand, length=2.4, up=Vector((0, 0, 1)), wood=4, metal=5):
    a = hand - up * length * 0.35
    b = hand + up * length * 0.65
    kit.cone_between(bm, a, b, 0.016, 0.015, seg=8, mat=wood)
    kit.cone_between(bm, b, b + up * 0.32, 0.035, 0.0, seg=4, mat=metal)
    kit.lathe(bm, [(0.02, 0), (0.022, 0.05)], seg=8, matrix=Matrix.Translation(b - up * 0.02), mat=metal)


LEGS_IN = {"upperleg01.L": [((0, 1, 0), 6)], "upperleg01.R": [((0, 1, 0), -6)]}


def build_guard(name, kind, mats, collection=None, loc=(0, 0, 0), rz=0.0):
    """mats: dict(skin, armour, cloth, gold, wood, metal, flame, leather, hair)."""
    body, arm = NR.build_human(name, targets=BODY, collection=collection, mat=mats["skin"])[:2]
    bpy.context.view_layer.update()
    ground = -min(_bw(arm, "foot.L").z, _bw(arm, "foot.R").z) + 0.075  # MakeHuman's origin is at the hips
    rots = {k: list(v) for k, v in LEGS_IN.items()}
    for k, v in POSES.get(kind, {}).items():
        rots[k] = rots.get(k, []) + list(v)
    NR.pose(arm, rots)
    bm = bmesh.new()
    SK, AR, CL, GD, WD, MT, FL, LE = range(8)
    heavy = kind == "captain"
    root_z = _bw(arm, "root").z
    shell = body_shell(body, TORSO_GROUPS, 0.022 if heavy else 0.016, min_w=0.55, z_min=root_z + 0.06)
    me_s = bpy.data.meshes.new(name + "_cuirass")
    shell.to_mesh(me_s)
    shell.free()
    cu = bpy.data.objects.new(name + "_cuirass", me_s)
    (collection or bpy.context.scene.collection).objects.link(cu)
    me_s.materials.append(mats["lamellar"])
    for poly in me_s.polygons:
        poly.use_smooth = True
    so = cu.modifiers.new("solid", "SOLIDIFY")
    so.thickness = 0.012
    cu.parent = arm
    cu.matrix_parent_inverse = arm.matrix_world.inverted()
    for side in ("L", "R"):  # shoulder guards
        sh = _bw(arm, "upperarm01." + side)
        kit.sphere(bm, sh + Vector((0, 0, 0.025)), 0.09 if heavy else 0.075, scale=(1.15, 1.0, 0.55), mat=MT)
    kilt(bm, arm, mat=CL, belt_mat=LE, length=0.5 if heavy else 0.42)
    helmet(bm, arm, mat=MT, crest=heavy, plume_mat=CL)
    bracers(bm, arm, mat=LE)
    NR.add_eyes(bm, arm, 8, 9)
    hR, dR = _hand(arm, "R")
    hL, dL = _hand(arm, "L")
    if kind in ("spearman",):
        spear(bm, hR, wood=WD, metal=MT)
        round_shield(bm, hL + Vector((0.02, -0.08, 0)), Vector((0.2, -1, 0)).normalized(), wood=WD, rim=GD)
    elif kind == "captain":
        kit.cone_between(bm, hR, hR + Vector((-0.25, -0.55, 0.55)), 0.022, 0.01, seg=6, mat=MT)       # sword blade
        kit.box(bm, hR.x, hR.y, hR.z - 0.01, 0.16, 0.025, 0.025, mat=GD)                               # guard
        round_shield(bm, hL + Vector((0.02, -0.1, 0)), Vector((0.3, -1, 0.1)).normalized(), r=0.42, wood=WD, rim=GD)
    elif kind == "archer":
        # recurve bow held in the left hand, string to the right hand
        up = Vector((0, 0, 1))
        pts = []
        for k in range(13):
            t = -1 + 2 * k / 12
            bend = 0.16 * (1 - t * t) - 0.06 * abs(t) ** 3
            pts.append(hL + up * t * 0.72 + Vector((0, -bend, 0)))
        for a_, b_ in zip(pts, pts[1:]):
            kit.cone_between(bm, a_, b_, 0.016, 0.016, seg=6, mat=WD)
        kit.cone_between(bm, pts[0], hR, 0.003, 0.003, seg=3, mat=LE)
        kit.cone_between(bm, hR, pts[-1], 0.003, 0.003, seg=3, mat=LE)
        kit.cone_between(bm, hR, hL + Vector((0, -0.25, 0)), 0.006, 0.006, seg=4, mat=WD)                # arrow
        q = _bw(arm, "spine04") + Vector((0.08, 0.16, 0))
        kit.cone_between(bm, q - Vector((0, 0, 0.3)), q + Vector((0.08, 0, 0.25)), 0.06, 0.065, seg=12, mat=LE)  # quiver
    elif kind == "binder":
        # hooked chain swung overhead from the right hand, coil in the left
        c = hR
        r = 0.55
        for k in range(26):
            a0, a1 = 2 * math.pi * k / 26, 2 * math.pi * (k + 1) / 26
            p0 = c + Vector((math.cos(a0) * r, math.sin(a0) * r, 0.1 + 0.05 * math.sin(a0 * 2)))
            p1 = c + Vector((math.cos(a1) * r, math.sin(a1) * r, 0.1 + 0.05 * math.sin(a1 * 2)))
            kit.cone_between(bm, p0, p1, 0.012, 0.012, seg=5, mat=MT)
        hook = c + Vector((r, 0, 0.1))
        kit.cone_between(bm, hook, hook + Vector((0.1, 0, -0.12)), 0.02, 0.005, seg=5, mat=MT)
        kit.sphere(bm, hook, 0.05, mat=MT)
        for k in range(4):
            NR.bangle(bm, hL + Vector((0, 0, -0.04 * k)), hL + Vector((0, 0, -0.04 * k + 0.02)), 0.09 - 0.008 * k, mat=MT)
    elif kind == "firekeeper":
        top = hR + Vector((0, 0, 0.45))
        kit.cone_between(bm, hR - Vector((0, 0, 0.25)), top, 0.022, 0.03, seg=8, mat=WD)
        kit.sphere(bm, top + Vector((0, 0, 0.12)), 0.08, scale=(1, 1, 2.2), mat=FL)
        kit.lathe(bm, [(0.0, 0), (0.1, 0.02), (0.15, 0.12), (0.14, 0.22), (0.07, 0.28), (0.075, 0.32)], seg=18,
                  matrix=Matrix.Translation(hL + Vector((0, -0.05, -0.2))), mat=GD)  # oil jar
    elif kind == "drummer":
        mid = hR.lerp(hL, 0.5) + Vector((0, -0.05, -0.22))
        rot = Vector((0, 0, 1)).rotation_difference(Vector((1, 0, 0))).to_matrix().to_4x4()
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.2, radius2=0.2, depth=0.5,
                                    matrix=Matrix.Translation(mid) @ rot)
        kit._setmat(res["verts"], WD)
        for side, h in (("L", hL), ("R", hR)):
            kit.cone_between(bm, h, h + Vector((0, -0.25, 0.08)), 0.012, 0.018, seg=6, mat=WD)
    dress = kit.bm_obj(name + "_kit", bm, [mats[k] for k in ("skin", "armour", "cloth", "gold", "wood", "metal", "flame", "leather", "sclera", "iris")],
                       collection, smooth=True)
    dress.parent = arm
    dress.matrix_parent_inverse = arm.matrix_world.inverted()
    arm.location = Vector(loc) + Vector((0, 0, ground))
    arm.rotation_euler = (0, 0, rz)
    return arm
