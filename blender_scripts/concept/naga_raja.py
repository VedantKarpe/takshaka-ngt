"""
naga_raja.py: Takshaka as a half-human naga king, and a realistic human base for the guards.

The human body comes from the MakeHuman base mesh, rig and skin weights, all released
as CC0 by the MakeHuman project. They are downloaded once into .mh_cache/ (not committed).
Targets morph the neutral base into a muscular adult male.

Takshaka = posed human torso + serpent tail from the hips + a canopy of seven cobra hoods
+ Khmer-style gold crown and ornaments. Skin turns to scales below the navel and along
the forearms.
"""
import json
import math
import os
import random
import urllib.request

import bpy  # noqa: I001  (bpy must load before bmesh)
import bmesh
from mathutils import Matrix, Quaternion, Vector

import kit

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".mh_cache")
MH_RAW = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/"
MH_FILES = {
    "base.obj": "3dobjs/base.obj",
    "default.mhskel": "rigs/default.mhskel",
    "default_weights.mhw": "rigs/default_weights.mhw",
    "male_muscle.target": "targets/macrodetails/universal-male-young-maxmuscle-averageweight.target",
    "male_lean.target": "targets/macrodetails/universal-male-young-maxmuscle-minweight.target",
    "male_tall.target": "targets/macrodetails/height/male-young-maxmuscle-averageweight-maxheight.target",
    "male_ideal.target": "targets/macrodetails/proportions/male-young-maxmuscle-averageweight-idealproportions.target",
}
LEG_BONES = ("upperleg", "lowerleg", "foot", "toe")


def fetch():
    os.makedirs(CACHE, exist_ok=True)
    for name, rel in MH_FILES.items():
        p = os.path.join(CACHE, name)
        if not os.path.exists(p):
            urllib.request.urlretrieve(MH_RAW + rel, p)
    return CACHE


def _load_obj(path):
    verts, faces = [], []
    g = None
    with open(path) as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("g "):
                g = line.split()[1]
            elif line.startswith("f "):
                faces.append((g, [int(p.split("/")[0]) - 1 for p in line.split()[1:]]))
    return verts, faces


def _apply_target(verts, path, w):
    with open(path) as f:
        for line in f:
            if line[0] in "#\n":
                continue
            i, dx, dy, dz = line.split()
            v = verts[int(i)]
            v[0] += w * float(dx)
            v[1] += w * float(dy)
            v[2] += w * float(dz)


def _to_blender(v, scale):
    # MakeHuman: Y up, Z toward the viewer, decimetres. Blender: Z up, figure faces -Y, metres.
    return Vector((v[0] * scale, -v[2] * scale, v[1] * scale))


def build_human(name, targets=(("male_muscle", 1.6), ("male_ideal", 0.6), ("male_tall", 0.35)), scale=0.1,
                drop_legs=False, collection=None, mat=None, flatten_chest=0.8):
    """Returns (mesh_object, armature_object). drop_legs removes everything below the hips."""
    d = fetch()
    verts, faces = _load_obj(os.path.join(d, "base.obj"))
    for t, w in targets:
        _apply_target(verts, os.path.join(d, t + ".target"), w)
    skel = json.load(open(os.path.join(d, "default.mhskel")))
    weights = json.load(open(os.path.join(d, "default_weights.mhw")))["weights"]

    joints = {}
    for jn, idx in skel["joints"].items():
        p = Vector((0, 0, 0))
        for i in idx:
            p += _to_blender(verts[i], scale)
        joints[jn] = p / len(idx)

    leg_w = [0.0] * len(verts)
    for bone, vw in weights.items():
        if bone.startswith(LEG_BONES):
            for i, w in vw:
                leg_w[i] += w
    keep = set()
    body_faces = []
    for g, f in faces:
        if g != "body":
            continue
        if drop_legs and all(leg_w[i] > 0.45 for i in f):
            continue
        body_faces.append(f)
        keep.update(f)
    remap = {old: new for new, old in enumerate(sorted(keep))}
    co = {i: _to_blender(verts[i], scale) for i in keep}
    if flatten_chest > 0:
        # the neutral base carries a small bust; press it back toward the pectoral plane
        for side in ("L", "R"):
            bh = joints[skel["bones"]["breast." + side]["head"]]
            plane = bh.y - 0.045
            for i, p in co.items():
                dd = (Vector((p.x, 0, p.z)) - Vector((bh.x, 0, bh.z))).length
                if dd < 0.13 and p.y < plane:
                    f = (1 - dd / 0.13) ** 1.2
                    p.y += f * flatten_chest * (plane - p.y)
    me = bpy.data.meshes.new(name)
    me.from_pydata([co[i] for i in sorted(keep)], [], [[remap[i] for i in f] for f in body_faces])
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if mat:
        me.materials.append(mat)

    # armature
    ad = bpy.data.armatures.new(name + "_rig")
    arm = bpy.data.objects.new(name + "_rig", ad)
    (collection or bpy.context.scene.collection).objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for bn, b in skel["bones"].items():
        eb = ad.edit_bones.new(bn)
        eb.head = joints[b["head"]]
        eb.tail = joints[b["tail"]]
        if (eb.tail - eb.head).length < 1e-4:
            eb.tail = eb.head + Vector((0, 0, 0.01))
        ebs[bn] = eb
    for bn, b in skel["bones"].items():
        if b["parent"]:
            ebs[bn].parent = ebs[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    for bone, vw in weights.items():
        vg = ob.vertex_groups.new(name=bone)
        for i, w in vw:
            if i in remap:
                vg.add([remap[i]], w, "REPLACE")
    mod = ob.modifiers.new("rig", "ARMATURE")
    mod.object = arm
    ob.parent = arm
    sub = ob.modifiers.new("sub", "SUBSURF")
    sub.levels = 0
    sub.render_levels = 1
    return ob, arm, joints


def add_eyes(bm, arm, sclera, iris, r=0.0122):
    """MakeHuman's base has empty sockets; drop eyeballs in at the eye bones, iris looking along the bone."""
    for side in ("L", "R"):
        h = bone_world(arm, "eye." + side)
        t = bone_world(arm, "eye." + side, tail=True)
        d = (t - h).normalized()
        kit.sphere(bm, h, r, u=16, v=10, mat=sclera)
        kit.sphere(bm, h + d * r * 0.72, r * 0.52, scale=(1, 1, 1), u=14, v=8, mat=iris)


def pose(arm, rots):
    """rots: {bone: [(axis_xyz_in_armature_space, degrees), ...]} applied on top of rest pose."""
    for bn, lst in rots.items():
        pb = arm.pose.bones.get(bn)
        if pb is None:
            continue
        rest = pb.bone.matrix_local.to_3x3()
        q = Quaternion()
        for axis, deg in lst:
            q = Quaternion(Vector(axis).normalized(), math.radians(deg)) @ q
        local = rest.inverted() @ q.to_matrix() @ rest
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = local.to_quaternion()
    bpy.context.view_layer.update()


def bone_world(arm, bn, tail=False):
    pb = arm.pose.bones[bn]
    return arm.matrix_world @ (pb.tail if tail else pb.head)


# --------------------------------------------------------------------------
# materials
# --------------------------------------------------------------------------
def naga_skin_mat(scales_mat_fn, NB, skin_col=(0.075, 0.042, 0.024), waist_z=0.95, forearm=True):
    """Human skin with subsurface, blending into scales below the navel (object-space z)."""
    m = bpy.data.materials.new("naga_skin")
    nt = m.node_tree
    nb = NB(nt)
    skin = nt.nodes.get("Principled BSDF")
    skin.inputs["Base Color"].default_value = (*skin_col, 1)
    skin.inputs["Roughness"].default_value = 0.48
    skin.inputs["Subsurface Weight"].default_value = 0.25
    skin.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.2)
    skin.inputs["Subsurface Scale"].default_value = 0.012
    skin.inputs["Coat Weight"].default_value = 0.08
    tc = nb("ShaderNodeTexCoord")
    pores = nb("ShaderNodeTexNoise", i_Scale=900.0, i_Detail=4.0)
    nb.link(tc.outputs["Object"], pores.inputs["Vector"])
    nb.link(nb.bump(pores.outputs["Fac"], 0.12, 0.002), skin.inputs["Normal"])
    # scales
    sc = nb("ShaderNodeBsdfPrincipled")
    vor = nb("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", i_Scale=70.0, i_Randomness=0.6)
    nb.link(tc.outputs["Object"], vor.inputs["Vector"])
    col = nb.ramp(vor.outputs["Distance"], [(0.0, (0.004, 0.008, 0.005)), (0.06, (0.03, 0.075, 0.035)), (0.3, (0.012, 0.04, 0.02))])
    nb.link(col.outputs[0], sc.inputs["Base Color"])
    sc.inputs["Roughness"].default_value = 0.4
    sc.inputs["Coat Weight"].default_value = 0.25
    sc.inputs["Thin Film Thickness"].default_value = 380.0
    nb.link(nb.bump(vor.outputs["Distance"], 0.5, 0.004), sc.inputs["Normal"])
    # mask: below the waist, plus irregular patches creeping up the flanks
    sep = nb("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Object"], sep.inputs[0])
    n = nb("ShaderNodeTexNoise", i_Scale=6.0, i_Detail=6.0)
    nb.link(tc.outputs["Object"], n.inputs["Vector"])
    zz = nb("ShaderNodeMath", operation="ADD")
    nb.link(sep.outputs[2], zz.inputs[0])
    off = nb("ShaderNodeMath", operation="MULTIPLY")
    nb.link(n.outputs["Fac"], off.inputs[0])
    off.inputs[1].default_value = 0.35
    nb.link(off.outputs[0], zz.inputs[1])
    mask = nb("ShaderNodeMapRange", i_From_Min=waist_z + 0.12, i_From_Max=waist_z + 0.2, i_To_Min=1.0, i_To_Max=0.0)
    nb.link(zz.outputs[0], mask.inputs[0])
    mix = nb("ShaderNodeMixShader")
    nb.link(mask.outputs[0], mix.inputs[0])
    nb.link(skin.outputs[0], mix.inputs[1])
    nb.link(sc.outputs[0], mix.inputs[2])
    out = nt.nodes.get("Material Output")
    nb.link(mix.outputs[0], out.inputs[0])
    return m


# --------------------------------------------------------------------------
# ornaments
# --------------------------------------------------------------------------
def khmer_crown(bm, head_top, head_r, mat=0):
    """Tall conical mukuta: diadem band, stacked lotus tiers, flame finial."""
    base = head_top - Vector((0, 0, head_r * 0.55))
    kit.lathe(bm, [(head_r * 1.02, 0), (head_r * 1.08, head_r * 0.12), (head_r * 1.04, head_r * 0.22),
                   (head_r * 1.1, head_r * 0.32), (head_r * 0.98, head_r * 0.42)],
              seg=32, matrix=Matrix.Translation(base), mat=mat)
    # diadem points
    for k in range(9):
        a = math.radians(-80 + 160 * k / 8)
        p = base + Vector((math.sin(a) * head_r * 1.06, -math.cos(a) * head_r * 1.06, head_r * 0.36))
        kit.cone_between(bm, p, p + Vector((0, 0, head_r * (0.5 if k == 4 else 0.32))), head_r * 0.12, 0.0, seg=4, mat=mat)
    z = base.z + head_r * 0.42
    prof = []
    for k in range(5):
        r = head_r * 0.9 * (1 - k / 5.6) ** 0.7
        prof += [(r, k * head_r * 0.3), (r * 1.15, k * head_r * 0.3 + head_r * 0.1), (r * 0.92, k * head_r * 0.3 + head_r * 0.24)]
    prof += [(head_r * 0.22, 5 * head_r * 0.3), (head_r * 0.3, 5 * head_r * 0.3 + head_r * 0.15),
             (head_r * 0.12, 5 * head_r * 0.3 + head_r * 0.42), (0.0, 5 * head_r * 0.3 + head_r * 0.62)]
    kit.lathe(bm, prof, seg=24, matrix=Matrix.Translation((base.x, base.y, z)), mat=mat)
    # ear flares
    for s in (-1, 1):
        kit.sphere(bm, base + Vector((s * head_r * 1.08, 0, -head_r * 0.15)), head_r * 0.28, scale=(0.3, 1, 1.6), mat=mat)


def collar(bm, center, r, mat=0, drop=0.09):
    """Broad gold collar with pendants, lying on the chest and shoulders."""
    for k in range(40):
        a = 2 * math.pi * k / 40
        front = max(0.0, -math.sin(a))  # deeper at the front (-Y)
        p = center + Vector((math.cos(a) * r, math.sin(a) * r * 0.8, -front * drop))
        kit.sphere(bm, p, r * 0.07, mat=mat)
        if front > 0.3 and k % 2 == 0:
            kit.cone_between(bm, p, p + Vector((0, -0.01, -r * 0.28 * front)), r * 0.045, 0.0, seg=5, mat=mat)


def bangle(bm, a, b, r, mat=0):
    d = (Vector(b) - Vector(a)).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    res = bmesh.ops.create_cone(bm, cap_ends=False, segments=20, radius1=r, radius2=r * 0.97, depth=(Vector(b) - Vector(a)).length,
                                matrix=Matrix.Translation((Vector(a) + Vector(b)) / 2) @ rot)
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mat


# --------------------------------------------------------------------------
# Takshaka
# --------------------------------------------------------------------------
TAKSHAKA_POSE = {
    # rotations are applied in armature space on top of MakeHuman's A-pose; the figure faces -Y
    "spine03": [((1, 0, 0), 7), ((0, 0, 1), 12)],
    "spine01": [((1, 0, 0), 5)],
    "neck01": [((0, 0, 1), -8)],
    "head": [((1, 0, 0), 6), ((0, 0, 1), -6)],
    # arms spread and raised, elbows forward, palms open: unleashing the nagas
    "clavicle.L": [((0, 1, 0), -10)],
    "clavicle.R": [((0, 1, 0), 10)],
    "upperarm01.L": [((0, 1, 0), -38), ((0, 0, 1), -18)],
    "upperarm01.R": [((0, 1, 0), 34), ((0, 0, 1), 22)],
    "lowerarm01.L": [((0, 0, 1), -30), ((0, 1, 0), -15)],
    "lowerarm01.R": [((0, 0, 1), 34), ((0, 1, 0), 10)],
    "wrist.L": [((0, 1, 0), -25)],
    "wrist.R": [((0, 1, 0), 25)],
}


def takshaka(name, mats, NB, loc=(0, 0, 0), rz=0.0, scale=1.25, tail_pts=None, hood_heads=7, collection=None, pose_rots=None, lift=1.0):
    """mats: dict(scales, gold, eye, fang, mouth, cloth, cloth2). Returns the root armature."""
    skin = naga_skin_mat(None, NB, waist_z=0.36)
    body, arm, J = build_human(name, drop_legs=True, collection=collection, mat=skin)
    arm.location.z = lift  # he rises on his coils
    bpy.context.view_layer.update()
    pose(arm, TAKSHAKA_POSE if pose_rots is None else pose_rots)

    bm = bmesh.new()
    G, E, CL, C2, SC, F, MO, HR = 0, 1, 2, 3, 4, 5, 6, 7
    head_c = bone_world(arm, "head")
    head_top = bone_world(arm, "head", tail=True)
    head_r = 0.105
    hc = (head_c + head_top) / 2 + Vector((0, 0.005, 0.0))
    khmer_crown(bm, hc + Vector((0, 0, 0.11)), head_r, mat=G)
    # eyes: amber, faintly lit
    for side in ("L", "R"):
        e = bone_world(arm, "eye." + side)
        kit.sphere(bm, e + Vector((0, -0.004, 0)), 0.0125, mat=E)
    # ornaments
    neck = bone_world(arm, "neck01")
    collar(bm, neck + Vector((0, 0.0, -0.05)), 0.17, mat=G)
    for side in ("L", "R"):
        ua, ua2 = bone_world(arm, "upperarm01." + side), bone_world(arm, "upperarm02." + side)
        mid = ua.lerp(ua2, 0.55)
        bangle(bm, mid - (ua2 - ua).normalized() * 0.02, mid + (ua2 - ua).normalized() * 0.02, 0.058, mat=G)
        w0, w1 = bone_world(arm, "lowerarm02." + side), bone_world(arm, "wrist." + side)
        for k in range(3):
            p = w0.lerp(w1, 0.55 + 0.12 * k)
            bangle(bm, p, p + (w1 - w0).normalized() * 0.012, 0.042, mat=G)
    # hip wrap: red sampot with gold belt, covering the join to the tail
    pel = bone_world(arm, "root")
    sp1 = bone_world(arm, "spine01")
    hip = pel.lerp(sp1, 0.2)
    wrap = bmesh.new()
    kit.lathe(wrap, [(0.196, -0.2), (0.2, -0.12), (0.185, -0.04), (0.168, 0.03), (0.155, 0.07)], seg=40,
              matrix=Matrix.Translation(hip), mat=CL, cap=False)
    for v in wrap.verts:  # flatten front and back so it hugs the pelvis instead of a drum
        dv = v.co - hip
        v.co = hip + Vector((dv.x, dv.y * 0.78, dv.z))
    me_w = bpy.data.meshes.new("tmp_wrap")
    wrap.to_mesh(me_w)
    wrap.free()
    bm.from_mesh(me_w)
    bpy.data.meshes.remove(me_w)
    for k in range(14):  # belt of gold plaques
        a = 2 * math.pi * k / 14
        kit.sphere(bm, hip + Vector((math.cos(a) * 0.162, math.sin(a) * 0.127, 0.05)), 0.026, scale=(1, 0.4, 1.3), mat=G)
    kit.box(bm, hip.x, hip.y - 0.152, hip.z - 0.32, 0.1, 0.015, 0.36, mat=C2)  # hanging front panel
    kit.box(bm, hip.x, hip.y - 0.158, hip.z - 0.335, 0.11, 0.012, 0.03, mat=G)
    # hair gathered under the crown, falling down the back
    kit.sphere(bm, hc + Vector((0, 0.012, 0.02)), head_r * 1.03, scale=(0.98, 1.05, 0.9), mat=HR)
    kit.cone_between(bm, hc + Vector((0, 0.09, 0.0)), hc + Vector((0, 0.16, -0.38)), 0.06, 0.03, seg=10, mat=HR)

    # tail: rises from inside the hip wrap and coils on the ground
    if tail_pts is None:
        # down out of the hip wrap, then a spiral of coils widening onto the ground, tip flicking out
        tail_pts = [hip + Vector((0, 0.02, -0.1)), hip + Vector((0, 0.08, -0.45))]
        cx, cy = hip.x, hip.y + 0.25
        for k in range(13):
            ang = math.radians(-60 + 62 * k)
            rad = 0.38 + 0.075 * k
            z = max(0.12, (hip.z - 0.7) * (1 - k / 7.0)) + 0.0
            tail_pts.append(Vector((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, z)))
        last = tail_pts[-1]
        tail_pts.append(last + Vector((0.6, -0.5, -0.04)))
    cu = bpy.data.curves.new(name + "_tail", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 8
    cu.resolution_u = 20
    cu.use_fill_caps = True
    spl = cu.splines.new("BEZIER")
    spl.bezier_points.add(len(tail_pts) - 1)
    n = len(tail_pts)
    for i, p in enumerate(tail_pts):
        bp = spl.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = (0.14 if i == 0 else 0.21) * (1 - 0.9 * (i / (n - 1)) ** 1.6)
    tail = bpy.data.objects.new(name + "_tail", cu)
    (collection or bpy.context.scene.collection).objects.link(tail)
    cu.materials.append(mats["scales_fine"])

    # canopy of cobra hoods rising from the upper back, fanned behind the crown
    # one broad hood fanned behind the crown, seven heads on its rim (the Khmer naga canopy)
    nk = bone_world(arm, "neck01")
    fan_c = hc + Vector((0, 0.17, 0.2))
    fb = bmesh.new()
    res = bmesh.ops.create_uvsphere(fb, u_segments=40, v_segments=24, radius=1.0)
    for v in res["verts"]:
        x, y, z = v.co
        X = x * 0.44
        Z = z * 0.42 if z > 0 else z * 0.62
        Y = y * 0.035 - 0.55 * (X ** 2 + max(0.0, Z) ** 2 * 0.5)  # cupped around the head
        v.co = fan_c + Vector((X, Y, Z))
    me_f = bpy.data.meshes.new("tmp_fan")
    fb.to_mesh(me_f)
    fb.free()
    i0 = len(bm.faces)
    bm.from_mesh(me_f)
    bpy.data.meshes.remove(me_f)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[i0:]:
        f.material_index = SC
    # the column of the hood running down the back to the spine
    kit.cone_between(bm, fan_c + Vector((0, 0.03, -0.2)), nk + Vector((0, 0.1, -0.25)), 0.13, 0.11, seg=16, mat=SC)
    heads = []
    for k in range(hood_heads):
        a = math.radians(-70 + 140 * k / (hood_heads - 1))
        rim = fan_c + Vector((math.sin(a) * 0.42, 0.0, math.cos(a) * 0.4))
        rim.y -= 0.55 * ((math.sin(a) * 0.42) ** 2 + (max(0.0, math.cos(a) * 0.4)) ** 2 * 0.5)
        out = rim + Vector((math.sin(a) * 0.05, -0.07, math.cos(a) * 0.05))
        hd = Vector((math.sin(a) * 0.35, -1.0, -0.45 + 0.15 * math.cos(a))).normalized()
        b_, h_ = kit.serpent(f"{name}_hood{k}", [rim - Vector((math.sin(a), 0, math.cos(a))) * 0.12, rim, out],
                             [0.07, 0.07, 0.068], hd,
                             (mats["scales_fine"], mats["gold"], mats["eye"], mats["fang"], mats["mouth"]),
                             collection, hood=False, mouth_open=0.3 + 0.15 * (k % 2))
        heads += [b_, h_]

    orn = kit.bm_obj(name + "_ornaments", bm, [mats["gold"], mats["eye"], mats["cloth"], mats["cloth2"], mats["scales_fine"],
                                              mats["fang"], mats["mouth"], mats["hair"]], collection, smooth=True)
    # gather everything under one root so the whole king can be placed and scaled
    root = bpy.data.objects.new(name, None)
    (collection or bpy.context.scene.collection).objects.link(root)
    for ob in [arm, tail, orn] + heads:
        if ob.parent is None:
            ob.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, rz)
    root.scale = (scale, scale, scale)
    return root
