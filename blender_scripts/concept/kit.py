"""
kit.py: procedural Khmer temple kit, jungle, Takshaka and guard blockouts.

Every builder writes into a bmesh or returns an object, so the same pieces can
feed both the concept renders (render_shots.py) and, later, glTF export for
Godot. Units are metres, Z up, east = +X (the temple faces west, like Angkor Wat).
"""
import math
import random

import bpy  # noqa: I001  (bpy must load before bmesh)
import bmesh
from mathutils import Euler, Matrix, Vector

RNG = random.Random(11)
UP = Vector((0, 0, 1))


# --------------------------------------------------------------------------
# scene / object helpers
# --------------------------------------------------------------------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in (parent or bpy.context.scene.collection).children:
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def bm_obj(name, bm, mat=None, collection=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if mat:
        mats = mat if isinstance(mat, (list, tuple)) else [mat]
        for m in mats:
            me.materials.append(m)
    return ob


def instance(src_coll, loc, rot_z=0.0, scale=1.0, collection=None, name="inst"):
    ob = bpy.data.objects.new(name, None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = src_coll
    ob.location = loc
    ob.rotation_euler = (0, 0, rot_z)
    ob.scale = (scale, scale, scale)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def hidden_coll(name):
    """A collection that is used only as an instance source (excluded from view layer)."""
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    bpy.context.view_layer.layer_collection.children[c.name].exclude = True
    return c


# --------------------------------------------------------------------------
# bmesh primitives
# --------------------------------------------------------------------------
def box(bm, cx, cy, z0, sx, sy, h, rz=0.0, mat=0):
    m = Matrix.LocRotScale(Vector((cx, cy, z0 + h / 2)), Euler((0, 0, rz)), Vector((sx, sy, h)))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    _setmat(r["verts"], mat)
    return r


def _setmat(verts, mat):
    if mat:
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mat


def cone_between(bm, a, b, r1, r2, seg=10, mat=0):
    a, b = Vector(a), Vector(b)
    d = b - a
    rot = UP.rotation_difference(d.normalized()).to_matrix().to_4x4()
    m = Matrix.Translation((a + b) / 2) @ rot
    r = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                              radius1=r1, radius2=r2, depth=d.length, matrix=m)
    _setmat(r["verts"], mat)
    return r


def sphere(bm, c, r, scale=(1, 1, 1), rot=(0, 0, 0), u=12, v=8, mat=0):
    m = Matrix.LocRotScale(Vector(c), Euler(rot), Vector(scale))
    res = bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r, matrix=m)
    _setmat(res["verts"], mat)
    return res


def lathe(bm, prof, seg=12, matrix=Matrix(), mat=0, cap=True):
    """prof = [(radius, z), ...] bottom to top."""
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new(matrix @ Vector((r * math.cos(2 * math.pi * i / seg),
                                                     r * math.sin(2 * math.pi * i / seg), z)))
                      for i in range(seg)])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    if cap:
        if prof[0][0] > 1e-4:
            faces.append(bm.faces.new(list(reversed(rings[0]))))
        if prof[-1][0] > 1e-4:
            faces.append(bm.faces.new(rings[-1]))
    for f in faces:
        f.material_index = mat
    return rings


# --------------------------------------------------------------------------
# Khmer architectural pieces
# --------------------------------------------------------------------------
def redent(bm, cx, cy, z0, a, h, d, n=2, b=None, mat=0):
    """Redented (stepped-corner) slab: union of n+1 overlapping boxes. a,b = half sizes."""
    b = a if b is None else b
    for k in range(n + 1):
        box(bm, cx, cy, z0, 2 * (a - k * d), 2 * (b - (n - k) * d), h, mat=mat)


BASE_MOULD = [(0.00, 0.22), (0.10, 0.12), (0.22, 0.10), (0.30, 0.55), (0.22, 0.10), (0.10, 0.12), (0.00, 0.22)]


def moulded_plinth(bm, cx, cy, z0, hx, hy, height, spec=BASE_MOULD, redents=0, mat=0):
    """A Khmer base moulding stretched to `height`. spec = (inset metres, relative height)."""
    tot = sum(h for _, h in spec)
    z = z0
    for inset, rh in spec:
        h = height * rh / tot
        if redents:
            redent(bm, cx, cy, z, hx - inset, h, 0.12 * min(hx, hy) / 3, redents, b=hy - inset, mat=mat)
        else:
            box(bm, cx, cy, z, 2 * (hx - inset), 2 * (hy - inset), h, mat=mat)
        z += h
    return z


def bud(t):
    return (math.cos(min(t, 0.999) * math.pi / 2) ** 0.6) * (1 + 0.08 * math.sin(math.pi * t))


def prasat(bm, cx, cy, z0, a, H, tiers=6, porch=True, ruin=1.0, mat=0):
    """Lotus-bud tower (Angkor quincunx type). a = half width of body, H = total height.
    ruin < 1 truncates the superstructure (for the broken west gopura towers)."""
    z = moulded_plinth(bm, cx, cy, z0, a * 1.08, a * 1.08, H * 0.07, redents=2, mat=mat)
    body_h = H * 0.27
    redent(bm, cx, cy, z, a * 0.8, body_h, a * 0.07, 3, mat=mat)
    # engaged pilasters and false doors
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if porch:
            px, py = cx + sx * a * 0.85, cy + sy * a * 0.85
            w = a * 0.62
            box(bm, px, py, z, w if sx == 0 else a * 0.5, w if sy == 0 else a * 0.5, body_h * 0.82, mat=mat)
            # stepped pediment over the porch
            pz = z + body_h * 0.82
            for k in range(5):
                f = 1 - k / 5
                box(bm, px, py, pz, (w * f if sx == 0 else a * 0.42), (w * f if sy == 0 else a * 0.42),
                    body_h * 0.09, mat=mat)
                pz += body_h * 0.09
            sphere(bm, (px, py, pz + 0.1 * a), a * 0.08, scale=(1, 1, 2.2), mat=mat)
    z += body_h
    z = moulded_plinth(bm, cx, cy, z, a * 0.92, a * 0.92, H * 0.05,
                       spec=[(0.1, .3), (0.0, .3), (-0.05, .4)], redents=2, mat=mat)
    sup_h = H * 0.56
    weights = [1 - 0.35 * i / tiers for i in range(tiers)]
    scale = sup_h / sum(weights)
    keep = max(1, int(round(tiers * ruin)))
    for i in range(keep):
        t = i / tiers
        w = a * 0.86 * bud(t)
        th = weights[i] * scale
        redent(bm, cx, cy, z, w, th * 0.22, w * 0.08, 2, mat=mat)
        redent(bm, cx, cy, z + th * 0.22, w * 0.88, th * 0.56, w * 0.08, 2, mat=mat)
        redent(bm, cx, cy, z + th * 0.78, w * 1.0, th * 0.22, w * 0.08, 2, mat=mat)
        # antefixes: little flame-shaped acroteria on every tier corner and edge
        top = z + th
        for ux, uy in ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1)):
            ax, ay = cx + ux * w * 0.92, cy + uy * w * 0.92
            hh = th * (0.75 if ux and uy else 0.55)
            cone_between(bm, (ax, ay, top - th * 0.05), (ax + ux * 0.04 * w, ay + uy * 0.04 * w, top + hh),
                         w * 0.13, w * 0.01, seg=4, mat=mat)
        z += th
    if ruin >= 0.999:
        # lotus finial
        lathe(bm, [(0.0, 0), (a * 0.28, a * 0.05), (a * 0.32, a * 0.25), (a * 0.22, a * 0.5),
                   (a * 0.1, a * 0.75), (0.0, a * 1.05)], seg=16,
              matrix=Matrix.Translation((cx, cy, z)), mat=mat)
    return z


def baluster(bm, x, y, z0, h, r=0.09, mat=0):
    """Lathe-turned Khmer window baluster."""
    prof = [(r * 0.9, 0)]
    rings = 6
    for k in range(1, rings * 2 + 1):
        t = k / (rings * 2)
        prof.append(((r if k % 2 else r * 0.7) * (1.0 - 0.1 * math.sin(math.pi * t)), h * t))
    lathe(bm, prof, seg=8, matrix=Matrix.Translation((x, y, z0)), mat=mat)


def gallery(name, L, W, plinth_h, outer="pillars", inner="relief", H=5.2, bay=3.0, aisle=0.0,
            mats=None, collection=None):
    """Straight gallery built in local space along +X (0..L); y=0 is the outer face, y=W inner.
    outer/inner: 'pillars' | 'windows' | 'relief'. aisle > 0 adds an outer half-gallery.
    Returns the object (caller positions/rotates it)."""
    bm = bmesh.new()
    S, R, F = 0, 1, 2  # material slots: stone, roof, relief
    z = moulded_plinth(bm, L / 2, W / 2 - aisle / 2, 0, L / 2 + 0.6, W / 2 + aisle / 2 + 0.6, plinth_h)
    box(bm, L / 2, W / 2, z, L, W, 0.15)
    zf = z + 0.15
    nb = max(1, int(L / bay))
    bay_l = L / nb

    def side(kind, y, face):  # face = +1 means the wall's show face looks to -y
        if kind == "pillars":
            for i in range(nb + 1):
                x = i * bay_l
                box(bm, x, y, zf, 0.7, 0.7, 0.35)
                box(bm, x, y, zf + 0.35, 0.56, 0.56, H - 0.95)
                for k, (s, hh) in enumerate([(0.66, 0.12), (0.76, 0.18), (0.9, 0.3)]):
                    box(bm, x, y, zf + H - 0.6 + sum(q for _, q in [(0.66, 0.12), (0.76, 0.18), (0.9, 0.3)][:k]),
                        s, s, hh)
            box(bm, L / 2, y, zf + H, L + 0.6, 0.9, 0.55)
        elif kind == "relief":
            box(bm, L / 2, y, zf, L, 0.8, H + 0.55)
            # the relief band itself (separate material, slightly proud)
            box(bm, L / 2, y - face * 0.42, zf + 0.9, L - 0.4, 0.06, H - 1.6, mat=F)
            box(bm, L / 2, y - face * 0.45, zf + H - 0.7, L, 0.18, 0.25)
            box(bm, L / 2, y - face * 0.45, zf + 0.6, L, 0.18, 0.3)
        elif kind == "windows":
            for i in range(nb):
                x0 = i * bay_l
                box(bm, x0 + bay_l * 0.2, y, zf, bay_l * 0.4, 0.8, H + 0.55)
                box(bm, x0 + bay_l * 0.6, y, zf, bay_l * 0.6, 0.8, 1.1)
                box(bm, x0 + bay_l * 0.6, y, zf + 3.2, bay_l * 0.6, 0.8, H + 0.55 - 3.2)
                box(bm, x0 + bay_l * 0.6, y, zf + 1.1, bay_l * 0.62, 0.9, 0.12)
                for k in range(5):
                    baluster(bm, x0 + bay_l * (0.36 + 0.12 * k), y, zf + 1.22, 1.98)
            box(bm, L - 0.01, y, zf, 0.8, 0.8, H + 0.55)

    side(outer, 0.45, -1)
    side(inner, W - 0.45, 1)
    # corbel vault + roof (curved, tiled via material)
    zr = zf + H + 0.55
    for k in range(3):
        box(bm, L / 2, W / 2, zr + k * 0.28, L + 0.4, W + 0.8 - k * 0.9, 0.28)
    zr += 0.84
    rf = bmesh.ops.create_cone(bm, cap_ends=True, segments=18, radius1=1, radius2=1, depth=L + 0.2,
                               matrix=Matrix.LocRotScale(Vector((L / 2, W / 2, zr)), Euler((0, math.pi / 2, 0)),
                                                         Vector((W * 0.36, W * 0.42, 1))))
    _setmat(rf["verts"], R)
    # trim the lower half of the vault cylinder into the slabs (it is hidden there anyway)
    box(bm, L / 2, W / 2, zr + W * 0.36 - 0.05, L + 0.3, 0.35, 0.3)
    if aisle > 0:
        ya = -aisle + 0.45
        for i in range(nb + 1):
            x = i * bay_l
            box(bm, x, ya, zf - 0.6, 0.55, 0.55, H * 0.6 + 0.6)
            box(bm, x, ya, zf + H * 0.6 - 0.25, 0.8, 0.8, 0.3)
        box(bm, L / 2, ya, zf + H * 0.6, L + 0.3, 0.8, 0.45)
        # lean-to half vault
        for k in range(5):
            box(bm, L / 2, -aisle / 2 + 0.1 + k * 0.05, zf + H * 0.6 + 0.45 + k * 0.32,
                L + 0.3, aisle + 0.9 - k * aisle / 5, 0.32, mat=R)
    ob = bm_obj(name, bm, mats, collection)
    return ob


def place(ob, x, y, z=0.0, rz=0.0):
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, rz)
    return ob


def gallery_ring(prefix, cx, cy, hx, hy, z0, W, plinth_h, outer, inner, mats, collection, aisle=0.0, gap=0.0):
    """Four galleries forming a rectangle. Local y=0 faces outward on every side."""
    obs = []
    sides = [  # (start x, start y, length, rz)
        (cx - hx, cy - hy, 2 * hx, 0.0),          # south: runs +X, outward is -Y
        (cx + hx, cy - hy, 2 * hy, math.pi / 2),  # east
        (cx + hx, cy + hy, 2 * hx, math.pi),      # north
        (cx - hx, cy + hy, 2 * hy, -math.pi / 2),  # west
    ]
    for i, (sx, sy, L, rz) in enumerate(sides):
        if gap > 0:
            # leave a central opening for the axial gopura
            half = (L - gap) / 2
            for j in range(2):
                ob = gallery(f"{prefix}_{i}{j}", half, W, plinth_h, outer, inner, aisle=aisle,
                             mats=mats, collection=collection)
                off = j * (half + gap)
                d = Vector((math.cos(rz), math.sin(rz), 0))
                place(ob, sx + d.x * off, sy + d.y * off, z0, rz)
                obs.append(ob)
        else:
            ob = gallery(f"{prefix}_{i}", L, W, plinth_h, outer, inner, aisle=aisle, mats=mats, collection=collection)
            place(ob, sx, sy, z0, rz)
            obs.append(ob)
    return obs


def stairs(bm, x0, y, z0, z1, width, depth_per_step=0.28, rise=0.3, direction=-1, mat=0):
    """Stair rising from z0 to z1 toward the temple; direction -1 means it descends toward -X."""
    n = max(1, int((z1 - z0) / rise))
    run = n * depth_per_step
    for k in range(n):
        x = x0 + direction * (run - k * depth_per_step) + direction * -depth_per_step / 2
        box(bm, x, y, z0, depth_per_step + 0.02, width, (k + 1) * rise, mat=mat)
    # cheek walls
    for s in (-1, 1):
        cone_between(bm, (x0 + direction * run, y + s * (width / 2 + 0.25), z0),
                     (x0, y + s * (width / 2 + 0.25), z1 + 0.4), 0.35, 0.35, seg=4, mat=mat)
    return run


def naga_head(bm, x, y, z, facing=math.pi, scale=1.0, heads=7, mat=0):
    """The seven-headed naga that ends every balustrade, rearing up with its hood fan."""
    s = scale
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(facing, 4, "Z")

    def P(px, py, pz):
        return M @ Vector((px * s, py * s, pz * s))

    # rising neck: from body height up to the hood
    pts = [P(-2.5, 0, 0), P(-1.2, 0, 0.1), P(-0.3, 0, 0.9), P(0.0, 0, 2.0)]
    for a, b in zip(pts, pts[1:]):
        cone_between(bm, a, b, 0.42 * s, 0.42 * s, seg=12, mat=mat)
    # hood plate
    sphere(bm, P(0.05, 0, 2.6), 1.0 * s, scale=(0.22, 1.55, 1.25), rot=(0, 0, facing), u=20, v=12, mat=mat)
    # the heads, fanned
    for k in range(heads):
        ang = math.radians(-62 + 124 * k / (heads - 1))
        hx, hy, hz = 0.35, math.sin(ang) * 1.35, 2.55 + math.cos(ang) * 1.15
        sphere(bm, P(hx, hy, hz), 0.34 * s, scale=(1.5, 0.75, 0.7), rot=(0, -0.15, facing), u=10, v=6, mat=mat)
    # beaded aureole arching over the fan
    for k in range(19):
        ang = math.radians(-80 + 160 * k / 18)
        sphere(bm, P(0.1, math.sin(ang) * 1.95, 2.4 + math.cos(ang) * 1.85), 0.17 * s, u=8, v=6, mat=mat)
    # plinth block
    box(bm, x, y, z - 1.0 * s, 1.6 * s, 1.6 * s, 1.0 * s, rz=facing, mat=mat)


def naga_balustrade(bm, x0, x1, y, deck_z, post=2.6, mat=0):
    """Serpent body carried on short posts, running x0 -> x1 at lateral position y."""
    n = max(2, int(abs(x1 - x0) / post))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        box(bm, x, y, deck_z, 0.36, 0.36, 0.85, mat=mat)
        box(bm, x, y, deck_z + 0.85, 0.5, 0.5, 0.12, mat=mat)
    cone_between(bm, (x0, y, deck_z + 1.25), (x1, y, deck_z + 1.25), 0.3, 0.3, seg=12, mat=mat)


# --------------------------------------------------------------------------
# vegetation
# --------------------------------------------------------------------------
def palm_fan(bm, base, direction, radius, droop, mat=0, seg=14):
    """One palmate (sugar palm) leaf: a pleated fan on a stalk."""
    d = Vector(direction).normalized()
    side = d.cross(UP)
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(d).normalized()
    stalk_end = Vector(base) + d * radius * 0.9 - UP * droop * 0.3
    cone_between(bm, base, stalk_end, 0.035, 0.03, seg=4, mat=mat)
    c = bm.verts.new(stalk_end)
    rim = []
    for k in range(seg + 1):
        a = math.radians(-95 + 190 * k / seg)
        pleat = 0.08 * radius * (1 if k % 2 else -1)
        p = stalk_end + (d * math.cos(a) + side * math.sin(a)) * radius + up * pleat - UP * droop * (0.4 + 0.6 * abs(math.sin(a)))
        rim.append(bm.verts.new(p))
    for a, b in zip(rim, rim[1:]):
        f = bm.faces.new((c, a, b))
        f.material_index = mat


def sugar_palm(name, h=14.0, seed=1, collection=None, mats=None):
    r = random.Random(seed)
    bm = bmesh.new()
    lean = Vector((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), 0))
    pts = [Vector((0, 0, 0)) + lean * (t ** 2) + UP * h * t for t in [i / 6 for i in range(7)]]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        cone_between(bm, a, b, 0.34 - 0.025 * i, 0.32 - 0.025 * i, seg=10)
    top = pts[-1]
    for k in range(30):
        az = r.uniform(0, 2 * math.pi)
        el = r.uniform(-0.2, 1.1)
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        palm_fan(bm, top, d, r.uniform(1.4, 1.9), r.uniform(0.1, 0.6), mat=1)
    for k in range(8):  # skirt of dead leaves
        az = r.uniform(0, 2 * math.pi)
        d = Vector((math.cos(az) * 0.4, math.sin(az) * 0.4, -1))
        palm_fan(bm, top - UP * 0.4, d, r.uniform(1.1, 1.5), 0.1, mat=2)
    return bm_obj(name, bm, mats, collection, smooth=False)


def leaf_clump(bm, c, rad, r, n=100, card=(0.35, 0.65)):
    """A clump of leaf cards around a dark core, so crowns read as foliage, not facets."""
    core = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad * 0.72,
                                      matrix=Matrix.LocRotScale(c, None, Vector((1, 1, 0.85))))
    for v in core["verts"]:
        v.co += (v.co - c).normalized() * r.uniform(-0.25, 0.25) * rad
    _setmat(core["verts"], 1)
    for _ in range(n):
        d = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 0.7))).normalized()
        p = c + Vector((d.x * rad, d.y * rad, d.z * rad * 0.85)) * r.uniform(0.55, 1.08)
        s = r.uniform(*card)
        nrm = (d + Vector((0, 0, 0.3)) + Vector((r.gauss(0, .7), r.gauss(0, .7), r.gauss(0, .7)))).normalized()
        t1 = nrm.orthogonal().normalized()
        t1.rotate(Matrix.Rotation(r.uniform(0, 6.28), 3, nrm))
        t2 = nrm.cross(t1)
        vs = [bm.verts.new(p + (t1 * a + t2 * b) * s) for a, b in ((-0.5, 0), (0, -0.3), (0.5, 0), (0, 0.3))]
        f = bm.faces.new(vs)
        f.material_index = 1


def blob_tree(name, h=24.0, crown=9.0, seed=2, collection=None, mats=None):
    """Tall straight-trunked forest tree (dipterocarp / silk-cotton) with a clumped crown."""
    r = random.Random(seed)
    bm = bmesh.new()
    cone_between(bm, (0, 0, 0), (0, 0, h), 0.9, 0.45, seg=12)
    for k in range(5):  # buttress roots
        a = 2 * math.pi * k / 5 + r.uniform(-.3, .3)
        cone_between(bm, (math.cos(a) * 2.2, math.sin(a) * 2.2, 0), (0, 0, 3.0), 0.25, 0.4, seg=5)
    for k in range(4):  # main branches
        a = 2 * math.pi * k / 4 + r.uniform(-.4, .4)
        cone_between(bm, (0, 0, h * 0.8), (math.cos(a) * crown * 0.5, math.sin(a) * crown * 0.5, h + 2), 0.3, 0.15, seg=6)
    for k in range(40):
        rad = r.uniform(2.4, 4.0)
        c = Vector((r.gauss(0, crown * 0.3), r.gauss(0, crown * 0.3), h + r.uniform(-2.5, 4.5)))
        cone_between(bm, (0, 0, h * 0.75), c, 0.18, 0.08, seg=5)
        leaf_clump(bm, c, rad, r, n=int(40 * rad))
    return bm_obj(name, bm, mats, collection, smooth=True)


def bush(name, seed=3, collection=None, mats=None):
    r = random.Random(seed)
    bm = bmesh.new()
    for k in range(4):
        c = Vector((r.gauss(0, 1.0), r.gauss(0, 1.0), r.uniform(0.7, 1.3)))
        leaf_clump(bm, c, r.uniform(0.8, 1.3), r, n=70, card=(0.2, 0.35))
    return bm_obj(name, bm, mats, collection, smooth=True)


def grass_patch(name, seed=4, size=3.0, n=500, collection=None, mats=None):
    """Clump of grass blades (thin bent triangles) for near-camera lawns."""
    r = random.Random(seed)
    bm = bmesh.new()
    for _ in range(n):
        x, y = r.uniform(-size / 2, size / 2), r.uniform(-size / 2, size / 2)
        h = r.uniform(0.12, 0.45)
        a = r.uniform(0, 6.28)
        lean = Vector((math.cos(a), math.sin(a), 0)) * h * r.uniform(0.1, 0.5)
        w = Vector((-math.sin(a), math.cos(a), 0)) * 0.012
        b0 = Vector((x, y, 0))
        v = [bm.verts.new(b0 - w), bm.verts.new(b0 + w), bm.verts.new(b0 + lean * 0.4 + Vector((0, 0, h * 0.6)) + w * 0.6),
             bm.verts.new(b0 + lean * 0.4 + Vector((0, 0, h * 0.6)) - w * 0.6), bm.verts.new(b0 + lean + Vector((0, 0, h)))]
        bm.faces.new((v[0], v[1], v[2], v[3]))
        f = bm.faces.new((v[3], v[2], v[4]))
    return bm_obj(name, bm, mats, collection)


def root_curve(name, pts, r0=0.5, collection=None, mat=None):
    """Strangler-fig root: a bevelled bezier tapering to its tip."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r0
    cu.bevel_resolution = 3
    cu.resolution_u = 10
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = 1.0 - 0.85 * i / (len(pts) - 1)
    ob = bpy.data.objects.new(name, cu)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if mat:
        cu.materials.append(mat)
    return ob


# --------------------------------------------------------------------------
# Takshaka, the serpent king
# --------------------------------------------------------------------------
def serpent(name, pts, radii, head_dir, mats, collection=None, hood=True, mouth_open=0.35):
    """Body: bezier tube through pts with per-point radius. Head + cobra hood at the last point.
    mats = (scales, gold, eye, fang, mouth)."""
    cu = bpy.data.curves.new(name + "_body", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 8
    cu.resolution_u = 24
    cu.use_fill_caps = True
    R = radii[-1]
    d = Vector(head_dir).normalized()
    # one extra point so the neck bends smoothly into the head instead of ending in a stump
    neck_end = Vector(pts[-1]) + d * 0.55 * R
    all_pts = [Vector(p) for p in pts] + [neck_end]
    all_r = list(radii) + [R * 0.9]
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(all_pts) - 1)
    for i, (p, r) in enumerate(zip(all_pts, all_r)):
        bp = sp.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = r
    body = bpy.data.objects.new(name + "_body", cu)
    (collection or bpy.context.scene.collection).objects.link(body)
    cu.materials.append(mats[0])

    # head, built along +Y (rear at y=0) then rotated to head_dir
    rot = Vector((0, 1, 0)).rotation_difference(d).to_matrix().to_4x4()
    M = Matrix.Translation(neck_end - d * 0.35 * R) @ rot
    bm = bmesh.new()
    S, G, E, F, MO = 0, 1, 2, 3, 4
    Lh = 2.8 * R

    def half_w(t):
        return R * (1.08 + 0.24 * math.sin(math.pi * t * 0.95)) * (1 - 0.5 * t ** 3)

    def shape(verts, up_h, lo_h, wscale=1.0, lscale=1.0):
        k = math.tanh(1.8)
        for v in verts:
            x, y, z = v.co
            t = (y + 1) / 2
            Y = t * Lh * lscale
            W = half_w(t) * wscale
            if z >= 0:
                Z = up_h(t) * math.tanh(1.8 * z) / k
            else:
                Z = lo_h(t) * z
            v.co = Vector((x * W, Y, Z))

    head = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=18, radius=1.0)
    shape(head["verts"], lambda t: R * (0.6 - 0.22 * t), lambda t: R * 0.18)
    _setmat(head["verts"], S)
    # lower jaw, hinged at the back of the head and dropped open
    jaw = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=12, radius=1.0)
    shape(jaw["verts"], lambda t: R * 0.12, lambda t: R * (0.32 - 0.12 * t), wscale=0.9, lscale=0.94)
    bmesh.ops.rotate(bm, verts=jaw["verts"], cent=(0, 0.2 * Lh, 0), matrix=Matrix.Rotation(-mouth_open, 3, "X"))
    bmesh.ops.translate(bm, verts=jaw["verts"], vec=(0, 0, -0.16 * R))
    _setmat(jaw["verts"], S)
    sphere(bm, (0, 0.5 * Lh, -0.22 * R), 0.5 * R, scale=(1.5, 2.0, 0.4), mat=MO)  # mouth interior
    for sx in (-1, 1):
        t = 0.66
        ex = half_w(t) * 0.86
        sphere(bm, (sx * ex, t * Lh, 0.2 * R), 0.17 * R, scale=(0.8, 1.1, 0.9), mat=E)               # eye
        sphere(bm, (sx * ex * 0.85, t * Lh, 0.42 * R), 0.24 * R, scale=(0.9, 1.6, 0.3), mat=S)       # brow plate
        cone_between(bm, (sx * 0.32 * R, 0.86 * Lh, -0.05 * R), (sx * 0.3 * R, 0.88 * Lh, -0.58 * R),
                     0.075 * R, 0.0, seg=6, mat=F)                                                      # fang
    # diadem: a gold band with small flame points across the back of the head
    for k in range(7):
        a = math.radians(-70 + 140 * k / 6)
        p0 = Vector((math.sin(a) * 0.85 * R, 0.3 * Lh + math.cos(a) * 0.25 * R, 0.5 * R))
        cone_between(bm, p0, p0 + Vector((0, -0.06 * R, (0.4 if k == 3 else 0.24) * R)), 0.1 * R, 0.0, seg=4, mat=G)
        sphere(bm, p0, 0.09 * R, mat=G)
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    if hood:
        # The hood spreads on the upright neck, facing where the head looks (horizontally),
        # independent of the head's pitch, the way a rearing cobra holds it.
        up = (Vector(pts[-1]) - Vector(pts[-2])).normalized()
        fwd = d - up * d.dot(up)
        fwd = fwd.normalized() if fwd.length > 1e-3 else Vector((1, 0, 0))
        lat = fwd.cross(up).normalized()
        H = Matrix((lat, fwd, up)).transposed().to_4x4()
        H.translation = Vector(pts[-1]) - up * 2.1 * R - fwd * 0.15 * R
        hb = bmesh.new()
        hood_res = bmesh.ops.create_uvsphere(hb, u_segments=32, v_segments=18, radius=1.0)
        for v in hood_res["verts"]:
            x, y, z = v.co
            nx = x * 2.7 * R * (1 - 0.25 * max(0.0, z))   # widest just below the head
            nz = z * 3.4 * R
            ny = y * 0.3 * R - 0.07 * (nx ** 2) / R       # cupped toward the front
            v.co = Vector((nx, ny, nz))
        _setmat(hood_res["verts"], S)
        # gold spectacle mark on the front of the hood, and a jewel
        for sx in (-1, 1):
            sphere(hb, (sx * 0.95 * R, 0.22 * R, 0.5 * R), 0.42 * R, scale=(1, 0.3, 1.25), mat=G)
            sphere(hb, (sx * 0.95 * R, 0.3 * R, 0.5 * R), 0.18 * R, scale=(1, 0.3, 1.25), mat=MO)
        sphere(hb, (0, 0.18 * R, -0.6 * R), 0.32 * R, scale=(1.6, 0.3, 0.5), mat=G)
        bmesh.ops.transform(hb, matrix=H, verts=hb.verts)
        me = bpy.data.meshes.new("tmp_hood")
        hb.to_mesh(me)
        hb.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    head = bm_obj(name + "_head", bm, list(mats), collection, smooth=True)
    sub = head.modifiers.new("sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    return body, head


# --------------------------------------------------------------------------
# Guards: skin-modifier blockouts dressed with props
# --------------------------------------------------------------------------
BASE_SKEL = {
    "pelvis": (0, 0, 0.98), "waist": (0, 0, 1.12), "chest": (0, 0, 1.34), "neck": (0, 0, 1.53),
    "head": (0, -0.01, 1.64), "crown": (0, 0.0, 1.76),
    "l_sh": (0.21, 0, 1.45), "l_el": (0.3, 0.02, 1.18), "l_wr": (0.33, -0.04, 0.96), "l_ha": (0.34, -0.06, 0.88),
    "r_sh": (-0.21, 0, 1.45), "r_el": (-0.3, 0.02, 1.18), "r_wr": (-0.33, -0.04, 0.96), "r_ha": (-0.34, -0.06, 0.88),
    "l_hip": (0.1, 0, 0.94), "l_kn": (0.11, -0.03, 0.52), "l_an": (0.11, 0.0, 0.09), "l_to": (0.12, -0.15, 0.03),
    "r_hip": (-0.1, 0, 0.94), "r_kn": (-0.11, -0.03, 0.52), "r_an": (-0.11, 0.0, 0.09), "r_to": (-0.12, -0.15, 0.03),
}
RADII = {
    "pelvis": (0.15, 0.11), "waist": (0.13, 0.1), "chest": (0.17, 0.12), "neck": (0.055, 0.055), "head": (0.095, 0.11),
    "crown": (0.08, 0.09), "l_sh": (0.065, 0.065), "l_el": (0.045, 0.045), "l_wr": (0.035, 0.03), "l_ha": (0.042, 0.03),
    "l_hip": (0.085, 0.085), "l_kn": (0.06, 0.06), "l_an": (0.04, 0.04), "l_to": (0.035, 0.025),
}
BONES = [("pelvis", "waist"), ("waist", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "crown"),
         ("chest", "l_sh"), ("l_sh", "l_el"), ("l_el", "l_wr"), ("l_wr", "l_ha"),
         ("chest", "r_sh"), ("r_sh", "r_el"), ("r_el", "r_wr"), ("r_wr", "r_ha"),
         ("pelvis", "l_hip"), ("l_hip", "l_kn"), ("l_kn", "l_an"), ("l_an", "l_to"),
         ("pelvis", "r_hip"), ("r_hip", "r_kn"), ("r_kn", "r_an"), ("r_an", "r_to")]

POSES = {
    "soldier": {"r_el": (-0.32, -0.12, 1.2), "r_wr": (-0.3, -0.3, 1.25), "r_ha": (-0.3, -0.36, 1.27),
                "l_el": (0.33, -0.1, 1.2), "l_wr": (0.3, -0.3, 1.18), "l_ha": (0.28, -0.36, 1.18),
                "l_kn": (0.13, -0.12, 0.52), "l_an": (0.13, -0.18, 0.09), "l_to": (0.14, -0.32, 0.03)},
    "adhvaryu": {"r_el": (-0.3, -0.15, 1.15), "r_wr": (-0.28, -0.38, 1.2), "r_ha": (-0.27, -0.46, 1.22),
                 "l_el": (0.28, -0.12, 1.12), "l_wr": (0.18, -0.3, 1.05), "l_ha": (0.12, -0.34, 1.05)},
    "hotri": {"r_el": (-0.36, 0.0, 1.72), "r_wr": (-0.3, -0.05, 1.98), "r_ha": (-0.27, -0.06, 2.06),
              "l_el": (0.36, 0.0, 1.72), "l_wr": (0.3, -0.05, 1.98), "l_ha": (0.27, -0.06, 2.06),
              "head": (0, 0.02, 1.64), "crown": (0, 0.05, 1.75)},
    "udgatri": {"r_el": (-0.26, -0.15, 1.28), "r_wr": (-0.08, -0.2, 1.5), "r_ha": (-0.04, -0.17, 1.56),
                "l_el": (0.3, -0.05, 1.15), "l_wr": (0.32, -0.2, 1.0), "l_ha": (0.32, -0.24, 0.95)},
    "brahman": {"pelvis": (0, 0, 0.32), "waist": (0, 0, 0.47), "chest": (0, 0, 0.68), "neck": (0, 0, 0.87),
                "head": (0, -0.01, 0.98), "crown": (0, 0, 1.1),
                "l_sh": (0.21, 0, 0.79), "l_el": (0.3, -0.08, 0.55), "l_wr": (0.22, -0.25, 0.42), "l_ha": (0.16, -0.28, 0.4),
                "r_sh": (-0.21, 0, 0.79), "r_el": (-0.32, -0.05, 0.56), "r_wr": (-0.4, -0.2, 0.7), "r_ha": (-0.42, -0.22, 0.76),
                "l_hip": (0.12, 0, 0.3), "l_kn": (0.42, -0.25, 0.18), "l_an": (-0.08, -0.36, 0.1), "l_to": (-0.2, -0.38, 0.08),
                "r_hip": (-0.12, 0, 0.3), "r_kn": (-0.42, -0.25, 0.18), "r_an": (0.08, -0.4, 0.13), "r_to": (0.2, -0.42, 0.12)},
}


def _skel(kind):
    p = dict(BASE_SKEL)
    p.update(POSES.get(kind, {}))
    return p


def figure(name, kind, mats, collection=None):
    """kind: soldier | adhvaryu | hotri | udgatri | brahman.
    mats = dict(skin, cloth, cloth2, gold, wood, metal, flame)"""
    P = _skel(kind)
    names = list(P.keys())
    idx = {n: i for i, n in enumerate(names)}
    me = bpy.data.meshes.new(name + "_body")
    me.from_pydata([P[n] for n in names], [(idx[a], idx[b]) for a, b in BONES], [])
    ob = bpy.data.objects.new(name + "_body", me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    ob.modifiers.new("skin", "SKIN")
    for n in names:
        key = n if n in RADII else "l_" + n[2:]
        me.skin_vertices[0].data[idx[n]].radius = RADII[key]
    me.skin_vertices[0].data[idx["pelvis"]].use_root = True
    s = ob.modifiers.new("sub", "SUBSURF")
    s.levels = 1
    s.render_levels = 2
    me.materials.append(mats["skin"])
    for poly in me.polygons:
        poly.use_smooth = True

    bm = bmesh.new()
    SK, CL, C2, GD, WD, MT, FL = range(7)
    pel, wa, ch, hd = Vector(P["pelvis"]), Vector(P["waist"]), Vector(P["chest"]), Vector(P["head"])
    seated = kind == "brahman"
    if kind == "soldier":
        # sampot wrap to the knee + front pleat
        lathe(bm, [(0.17, 1.12), (0.19, 0.98), (0.21, 0.8), (0.215, 0.6), (0.2, 0.56)], seg=14, mat=CL, cap=False)
        box(bm, 0, -0.19, 0.55, 0.13, 0.04, 0.5, mat=C2)
        # crossed chest straps, belt
        lathe(bm, [(0.155, 1.06), (0.16, 1.14)], seg=14, mat=GD, cap=False)
        cone_between(bm, P["l_sh"], (-0.12, -0.11, 1.12), 0.022, 0.022, seg=6, mat=C2)
        cone_between(bm, P["r_sh"], (0.12, -0.11, 1.12), 0.022, 0.022, seg=6, mat=C2)
        # conical tiered helmet (mukuta)
        lathe(bm, [(0.115, 0), (0.12, 0.05), (0.1, 0.1), (0.105, 0.13), (0.075, 0.2), (0.08, 0.23), (0.045, 0.32), (0.01, 0.42)],
              seg=14, matrix=Matrix.Translation(hd + Vector((0, 0.01, 0.06))), mat=GD)
        for sx in (-1, 1):
            sphere(bm, hd + Vector((sx * 0.1, 0, -0.05)), 0.025, scale=(0.6, 1, 1.6), mat=GD)  # ear ornaments
        # spear in right hand, shield on left arm
        ha = Vector(P["r_ha"])
        cone_between(bm, ha + Vector((0, 0, -1.2)), ha + Vector((0, 0, 1.45)), 0.018, 0.016, seg=6, mat=WD)
        cone_between(bm, ha + Vector((0, 0, 1.45)), ha + Vector((0, 0, 1.75)), 0.04, 0.0, seg=4, mat=MT)
        lh = Vector(P["l_ha"]) + Vector((0.02, -0.04, 0))
        sh = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.33, radius2=0.31, depth=0.05,
                                   matrix=Matrix.LocRotScale(lh, Euler((math.pi / 2 - 0.15, 0, 0.2)), Vector((1, 1, 1))))
        _setmat(sh["verts"], WD)
        sphere(bm, lh + Vector((0, -0.04, 0)), 0.07, scale=(1, 0.5, 1), mat=GD)
        tor = bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.335, radius2=0.335, depth=0.07,
                                    matrix=Matrix.LocRotScale(lh, Euler((math.pi / 2 - 0.15, 0, 0.2)), Vector((1, 1, 1))))
        _setmat(tor["verts"], GD)
    else:
        # priests: long dhoti to the ankle, upper cloth, sacred thread, hair in a topknot
        if seated:
            lathe(bm, [(0.14, 0.5), (0.2, 0.36), (0.42, 0.2), (0.48, 0.08), (0.44, 0.02)], seg=18, mat=CL)
        else:
            lathe(bm, [(0.16, 1.12), (0.2, 0.96), (0.23, 0.7), (0.25, 0.4), (0.27, 0.12), (0.26, 0.08)], seg=16, mat=CL, cap=False)
        # upper cloth draped over the left shoulder
        cone_between(bm, Vector(P["l_sh"]) + Vector((0, 0, 0.04)), wa + Vector((-0.14, -0.02, -0.05)), 0.085, 0.11, seg=10, mat=C2)
        # sacred thread
        cone_between(bm, Vector(P["l_sh"]) + Vector((-0.04, -0.06, 0.02)), wa + Vector((-0.12, -0.11, 0)), 0.006, 0.006, seg=4, mat=GD)
        sphere(bm, Vector(P["crown"]) + Vector((0, 0.04, 0.03)), 0.065, mat=SK)  # topknot
        if kind == "adhvaryu":
            ha = Vector(P["r_ha"])
            cone_between(bm, ha + Vector((0, 0.15, -0.05)), ha + Vector((0, -0.45, 0.02)), 0.014, 0.012, seg=6, mat=WD)
            sphere(bm, ha + Vector((0, -0.5, 0.03)), 0.06, scale=(1.3, 1.6, 0.5), mat=GD)  # sruk ladle
            lh = Vector(P["l_ha"])
            lathe(bm, [(0.0, 0), (0.1, 0.02), (0.14, 0.1), (0.12, 0.18), (0.07, 0.22), (0.08, 0.25)], seg=14,
                  matrix=Matrix.Translation(lh + Vector((0, -0.08, -0.12))), mat=GD)  # ghee pot
        if kind == "hotri":
            for k in range(3):  # prayer beads around the wrists
                lathe(bm, [(0.045, 0), (0.045, 0.02)], seg=10, matrix=Matrix.Translation(Vector(P["r_wr"]) + Vector((0, 0, -0.02 * k))), mat=GD, cap=False)
        if kind == "udgatri":
            lh = Vector(P["l_ha"])
            box(bm, lh.x, lh.y - 0.06, lh.z - 0.04, 0.05, 0.28, 0.2, mat=WD)  # palm-leaf manuscript bundle
        if kind == "brahman":
            ha = Vector(P["r_ha"])
            cone_between(bm, ha + Vector((0, 0, -0.75)), ha + Vector((0, 0, 1.0)), 0.022, 0.02, seg=8, mat=WD)
            sphere(bm, ha + Vector((0, 0, 1.03)), 0.05, mat=GD)
            # mat to sit on
            box(bm, 0, -0.1, 0, 1.3, 1.0, 0.04, mat=C2)
    props = bm_obj(name + "_dress", bm, [mats[k] for k in ("skin", "cloth", "cloth2", "gold", "wood", "metal", "flame")],
                   collection, smooth=True)
    return ob, props


def torch_bearer_flame(bm, at, mat=0):
    sphere(bm, at, 0.09, scale=(1, 1, 2.4), u=10, v=8, mat=mat)
    sphere(bm, Vector(at) + Vector((0.02, 0, 0.12)), 0.06, scale=(1, 1, 2.6), u=10, v=8, mat=mat)


def relief_figures(name, x0, x1, y, z0, height, face=1, rows=3, seed=21, collection=None, mat=None):
    """Low-relief carving: registers of marching warriors, chariots and standards, as real geometry.
    The wall plane is at y; figures project toward -face*y by a few centimetres."""
    r = random.Random(seed)
    bm = bmesh.new()
    rh = height / rows
    dep = 0.06
    for row in range(rows):
        zb = z0 + row * rh
        box(bm, (x0 + x1) / 2, y - face * 0.02, zb - 0.03, x1 - x0, 0.06, 0.06)  # register line
        x = x0 + r.uniform(0, 0.3)
        while x < x1 - 0.3:
            s = rh * r.uniform(0.78, 0.92)
            lean = r.uniform(-0.12, 0.12)
            if r.random() < 0.06:  # chariot or elephant: a big block with wheels / a rounded back
                w = s * 1.4
                sphere(bm, (x + w / 2, y - face * dep / 2, zb + s * 0.45), s * 0.38, scale=(1.6, 0.18, 1), u=10, v=6)
                for k in (0.2, 0.8):
                    box(bm, x + w * k, y - face * dep / 2, zb, s * 0.14, dep, s * 0.3)
                x += w + 0.15
                continue
            cx = x + s * 0.15
            yy = y - face * dep / 2
            box(bm, cx, yy, zb + s * 0.42, s * 0.16, dep, s * 0.34, rz=0)                 # torso
            sphere(bm, (cx + lean * s * 0.3, yy, zb + s * 0.86), s * 0.075, scale=(1, 0.45, 1.15), u=8, v=6)  # head
            for k in (-1, 1):                                                             # striding legs
                cone_between(bm, (cx, yy, zb + s * 0.42), (cx + k * s * 0.13 + lean * s * 0.2, yy, zb + 0.01), s * 0.04, s * 0.03, seg=4)
            cone_between(bm, (cx, yy, zb + s * 0.72), (cx + s * 0.22, yy, zb + s * (0.6 + r.uniform(0, .35))), s * 0.03, s * 0.025, seg=4)
            if r.random() < 0.6:  # spear
                cone_between(bm, (cx + s * 0.2, yy, zb + s * 0.1), (cx + s * 0.32 + lean * s, yy, zb + s * 1.05), 0.012, 0.012, seg=3)
            if r.random() < 0.3:  # shield
                sphere(bm, (cx - s * 0.1, yy - face * 0.01, zb + s * 0.55), s * 0.13, scale=(1, 0.2, 1.2), u=8, v=6)
            x += s * r.uniform(0.32, 0.42)
    return bm_obj(name, bm, mat, collection)
