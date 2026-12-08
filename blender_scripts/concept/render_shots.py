"""
render_shots.py: concept renders for the Takshaka temple.

    python render_shots.py <shot> <out.png> [--quick]

Needs the `bpy` module (pip install bpy==5.1.2 on Python 3.13) or run inside
Blender:  blender -b -P render_shots.py -- <shot> <out.png>

Shots: causeway, moat, gallery, satra, guards
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

import kit  # noqa: E402
import scene as S  # noqa: E402


FIRE = (-14.0, 0.0, 22.15)


def guard(kind, loc, rz, c, torch=False, name=None):
    name = name or f"{kind}_{len(c.objects)}"
    body, dress = kit.figure(name, kind, S.fig_mats(kind), c)
    for ob in (body, dress):
        ob.location = loc
        ob.rotation_euler = (0, 0, rz)
    if torch:
        bm = bmesh.new()
        # torch held up in the left hand (soldier pose has it forward)
        top = Vector((0.36, -0.2, 2.05))
        kit.cone_between(bm, (0.36, -0.2, 1.0), top, 0.025, 0.035, seg=6, mat=0)
        kit.torch_bearer_flame(bm, top + Vector((0, 0, 0.12)), mat=1)
        t = kit.bm_obj(name + "_torch", bm, [S.MAT["wood"], S.MAT["flame"]], c)
        t.location = loc
        t.rotation_euler = (0, 0, rz)
        w = t.matrix_world @ (top + Vector((0, 0, 0.35)))
        loc_v = Vector(loc)
        p = Vector((0.36, -0.2, 2.4))
        p.rotate(t.rotation_euler)
        S.point_light(name + "_tl", loc_v + p, 120, radius=0.15)
    return body


def serpent_on(c, pts, radii, head_dir, mouth=0.4):
    return kit.serpent("takshaka", [Vector(p) for p in pts], radii, head_dir,
                       (S.MAT["scales"], S.MAT["gold"], S.MAT["eye"], S.MAT["fang"], S.MAT["mouth"]), c, mouth_open=mouth)


def summit_fire(c, at, scale=1.0, smoke=True, light=1.0, glow=3.5):
    """The Sarpa Satra fire pit: a square stepped kunda with a column of flame."""
    x, y, z = at
    bm = bmesh.new()
    for k in range(3):
        kit.box(bm, x, y, z + k * 0.35, (5.2 - k * 1.1) * scale, (5.2 - k * 1.1) * scale, 0.35)
    kit.bm_obj("kunda", bm, S.MAT["stone"], c)
    bm = bmesh.new()
    r = random.Random(4)
    for k in range(26):
        a = r.uniform(0, 6.28)
        d = r.uniform(0, 1.3) * scale
        h = r.uniform(1.5, 4.5) * scale * (1.4 - d / (1.3 * scale))
        kit.sphere(bm, (x + math.cos(a) * d, y + math.sin(a) * d, z + 1.05 + h * 0.45), 0.45 * scale,
                   scale=(1, 1, h / (0.9 * scale)), u=12, v=10)
    kit.bm_obj("flames", bm, S.MAT["flame"], c)
    bc = bmesh.new()
    kit.box(bc, x, y, z + 1.0, 2.6 * scale, 2.6 * scale, 0.15)
    kit.bm_obj("coals", bc, S.MAT["coal"], c)
    S.point_light("fire_a", (x, y, z + 2.5 * scale), 9000 * scale, (1.0, 0.42, 0.1), radius=1.2 * scale)
    S.point_light("fire_b", (x, y, z + 5.5 * scale), 4000 * scale, (1.0, 0.55, 0.2), radius=2.0 * scale)
    # embers
    be = bmesh.new()
    for k in range(140):
        kit.sphere(be, (x + r.gauss(0, 3) * scale, y + r.gauss(0, 3) * scale, z + r.uniform(3, 28) * scale),
                   r.uniform(0.03, 0.07) * scale, u=4, v=3)
    kit.bm_obj("embers", be, S.MAT["eye"], c)
    if smoke:
        bs = bmesh.new()
        kit.cone_between(bs, (x, y, z + 3), (x + 14, y + 10, z + 90), 4.0 * scale, 22.0 * scale, seg=20)
        ob = kit.bm_obj("smoke", bs, S.smoke_mat(density=0.9 if glow > 1 else 0.3, top=z + 90, base=z + 2, glow_strength=glow), c)


def haze_box(c, center, size, mat):
    bm = bmesh.new()
    kit.box(bm, center[0], center[1], center[2], size[0], size[1], size[2])
    return kit.bm_obj("haze", bm, mat, c)


# --------------------------------------------------------------------------
def shot_causeway(quick):
    """Key art: late afternoon on the inner causeway, Takshaka on the balustrade, guards and torches ahead."""
    S.build_world_all()
    c = kit.coll("actors")
    S.world_sky(az_deg=205, el_deg=4.0, strength=0.5, aerosol=3.5, sun_strength=5.5, sun_color=(1.0, 0.6, 0.34))
    # Takshaka: tail coiled on the lawn, body draped over the south balustrade, rearing up beside the camera
    pts = [(-229, -22, 0.5), (-234, -18, 0.7), (-236, -12.5, 0.9), (-233, -8.5, 1.4), (-229, -6.0, 3.1), (-224.5, -5.4, 3.35),
           (-221.0, -5.8, 4.2), (-219.5, -6.6, 7.0), (-219.0, -7.2, 10.2), (-218.2, -7.0, 12.6)]
    radii = [0.3, 0.55, 0.8, 0.95, 1.05, 1.1, 1.1, 1.05, 0.98, 0.92]
    serpent_on(c, pts, radii, (-0.8, -0.5, -0.38), mouth=0.32)
    guard("soldier", (-209.5, -2.0, 1.5), math.pi * 0.62, c, torch=True)
    guard("soldier", (-208.0, 1.2, 1.5), math.pi * 0.75, c)
    # guards on the causeway, some with torches
    rr = random.Random(3)
    for i, (x, y) in enumerate([(-196, -2.2), (-195, 2.0), (-178, -1.5), (-176.5, 2.4), (-158, 0.2), (-140, -2), (-139, 2.2),
                                (-120, 0.0), (-105, -2.4), (-104, 2.0)]):
        kind = "soldier" if i % 4 != 3 else rr.choice(["adhvaryu", "hotri"])
        guard(kind, (x, y, 1.5), math.pi / 2 + rr.uniform(-0.5, 0.5) + (math.pi if i < 2 else 0), c, torch=(i % 3 == 0))
    # the sacrificial fire glowing on the summit
    summit_fire(c, FIRE, scale=0.9, smoke=True)
    haze_box(c, (-120, 0, -2), (700, 700, 40), S.haze_mat(density=0.0011, color=(1.0, 0.85, 0.7), height=36, base=-2))
    S.camera((-243.0, -19.5, 2.6), (-60, 8, 26), lens=24, dof=200.0, fstop=11)
    S.render_settings(res=(960, 540) if quick else (1600, 900), samples=24 if quick else 64, exposure=0.1)


def shot_moat(quick):
    """Dusk across the moat: Takshaka rises from the water by the naga causeway."""
    S.build_world_all()
    c = kit.coll("actors")
    S.world_sky(az_deg=95, el_deg=2.0, strength=0.6, aerosol=3.0, sun_strength=2.2, sun_color=(1.0, 0.55, 0.3))
    pts = [(-312, -52, -4), (-318, -46, -0.6), (-323, -41, 0.4), (-327, -36, -1.8), (-330, -31, -1.9), (-333, -27.5, -0.2),
           (-334.5, -26.5, 3.0), (-334.2, -26.8, 7.0), (-333.0, -27.6, 10.2)]
    radii = [0.6, 0.85, 1.0, 1.1, 1.15, 1.15, 1.1, 1.0, 0.95]
    serpent_on(c, pts, radii, (-0.85, -0.45, -0.3), mouth=0.45)
    rr = random.Random(8)
    for i, x in enumerate([-330, -318, -306, -292, -280]):
        guard("soldier", (x, rr.uniform(-2.5, 2.5), 0.8), rr.uniform(-1, 1) + math.pi * 0.5, c, torch=True)
    summit_fire(c, FIRE, scale=0.9)
    haze_box(c, (-250, 0, -1.5), (900, 900, 14), S.haze_mat(density=0.012, color=(0.8, 0.75, 0.85), height=6, base=-1.5))
    S.camera((-352.5, -44, 0.9), (-270, 2, 13), lens=26, dof=24, fstop=8)
    S.render_settings(res=(960, 540) if quick else (1600, 900), samples=24 if quick else 64, exposure=0.6)


def shot_gallery(quick):
    """Inside the south outer aisle of the third gallery: light shafts across the bas-reliefs."""
    S.build_world_all(jungle=True)
    c = kit.coll("actors")
    S.world_sky(az_deg=215, el_deg=18, strength=1.0, aerosol=1.5, sun_strength=6.0, sun_color=(1.0, 0.78, 0.55))
    # the south gallery runs along y = -50; outer aisle at y -53.4..-50, gallery floor z ~3.35
    # carved registers on the relief wall in front of the camera (inner wall face at y = -50 + 7.05)
    kit.relief_figures("relief_s", -48.5, -8.5, -43.39, 3.35 + 0.95, 3.4, face=1, rows=3, collection=c,
                       mat=S.MAT["relief"])
    guard("hotri", (-20, -45.4, 3.35), math.pi / 2 + 0.3, c)
    guard("soldier", (-14, -45.0, 3.35), math.pi / 2 + 2.6, c, torch=True)
    guard("soldier", (-31, -44.6, 3.35), -math.pi / 2 + 0.2, c, torch=True)
    pts = [(-40, -48.6, 3.4), (-37, -47.5, 3.45), (-34.5, -48.2, 3.6), (-32.5, -47.6, 4.6), (-31.6, -47.3, 5.6)]
    serpent_on(c, pts, [0.25, 0.42, 0.5, 0.5, 0.46], (-0.7, 0.55, -0.3))
    haze_box(c, (-30, -46, 3.3), (70, 14, 7), S.haze_mat(density=0.014, color=(1, 0.9, 0.8), height=12, base=3.0))
    S.camera((-45.5, -45.2, 4.9), (-10, -46.0, 5.6), lens=22, dof=10, fstop=5.6)
    S.render_settings(res=(960, 540) if quick else (1600, 900), samples=32 if quick else 80, exposure=0.4)


def shot_satra(quick):
    """Night on the Bakan: the priests' fire, Takshaka dragged toward it by the chant."""
    S.build_world_all(jungle=True)
    c = kit.coll("actors")
    S.world_sky(az_deg=300, el_deg=-6, strength=0.25, aerosol=1.0, add_sun=False)
    # moonlight
    S.world_sky  # noqa
    ld = bpy.data.lights.new("moon", "SUN")
    ld.energy = 0.9
    ld.color = (0.55, 0.65, 1.0)
    mo = bpy.data.objects.new("moon", ld)
    bpy.context.scene.collection.objects.link(mo)
    mo.rotation_euler = (-S.sun_vec(140, 35)).to_track_quat("-Z", "Y").to_euler()
    floor_z = 2.0
    fx, fy = -78.0, 0.0
    summit_fire(c, (fx, fy, floor_z), scale=0.9, smoke=False)
    ring = [("hotri", 0), ("adhvaryu", 1), ("udgatri", 2), ("hotri", 3), ("adhvaryu", 4), ("udgatri", 5), ("soldier", 6), ("soldier", 7)]
    for kind, k in ring:
        a = 2 * math.pi * k / len(ring) + 0.3
        p = (fx + math.cos(a) * 5.2, fy + math.sin(a) * 5.2, floor_z)
        guard(kind, p, a + math.pi / 2, c)
    guard("brahman", (fx + 7.5, fy + 0.5, floor_z), -math.pi / 2, c)
    # Takshaka in the air above the flames, coils trailing, head straining away from the fire
    pts = [(fx + 10, fy + 8, floor_z + 10.5), (fx + 6.5, fy + 5, floor_z + 9.5), (fx + 4.5, fy + 2.0, floor_z + 8.0), (fx + 5.6, fy - 0.4, floor_z + 6.6),
           (fx + 3.8, fy - 1.6, floor_z + 5.6), (fx + 2.2, fy - 0.2, floor_z + 5.2), (fx + 2.8, fy + 1.8, floor_z + 5.8),
           (fx + 1.6, fy + 1.2, floor_z + 7.2), (fx + 0.6, fy + 0.2, floor_z + 8.3)]
    serpent_on(c, pts, [0.3, 0.5, 0.7, 0.8, 0.85, 0.85, 0.82, 0.78, 0.74], (-0.8, -0.5, 0.25), mouth=0.6)
    S.camera((fx - 12.5, fy - 4.6, floor_z + 1.5), (fx + 6, fy + 2.5, floor_z + 6.5), lens=20, dof=15, fstop=11)
    S.MAT["flame"].node_tree.nodes["Emission"].inputs["Strength"].default_value = 14.0
    S.render_settings(res=(960, 540) if quick else (1600, 900), samples=32 if quick else 80, exposure=0.3, glare=0.45)


def shot_guards(quick):
    """Character line-up on a stone platform: proportion and costume blockouts."""
    kit.reset()
    S.build_materials()
    c = kit.coll("actors")
    bm = bmesh.new()
    S.moulded_plinth(bm, 0, 0, 0, 7.5, 3.0, 0.6)
    kit.bm_obj("plinth", bm, S.MAT["stone"], c)
    bm = bmesh.new()
    kit.box(bm, 0, 9, -1, 60, 2, 30)
    kit.box(bm, 0, 0, -1.01, 60, 60, 1)
    kit.bm_obj("backdrop", bm, S.simple("bd", (0.02, 0.012, 0.008), 0.9), c)
    for i, kind in enumerate(["soldier", "adhvaryu", "hotri", "udgatri", "brahman"]):
        x = -4.0 + i * 2.0
        guard(kind, (x, 0, 0.6), 0.25 if i < 2 else (-0.25 if i > 2 else 0), c, name=kind)
    S.world_sky(az_deg=200, el_deg=20, strength=0.05, add_sun=False)
    key = bpy.data.lights.new("key", "AREA")
    key.energy = 1600
    key.size = 4
    key.color = (1.0, 0.7, 0.45)
    ko = bpy.data.objects.new("key", key)
    bpy.context.scene.collection.objects.link(ko)
    ko.location = (-6, -7, 6)
    ko.rotation_euler = (Vector((0, 0, 1.5)) - ko.location).to_track_quat("-Z", "Y").to_euler()
    rim = bpy.data.lights.new("rim", "AREA")
    rim.energy = 1400
    rim.size = 6
    rim.color = (0.5, 0.65, 1.0)
    ro = bpy.data.objects.new("rim", rim)
    bpy.context.scene.collection.objects.link(ro)
    ro.location = (5, 6, 5)
    ro.rotation_euler = (Vector((0, 0, 1.5)) - ro.location).to_track_quat("-Z", "Y").to_euler()
    S.point_light("fire", (0, -3, 0.9), 400, radius=0.5)
    S.camera((0, -12.0, 1.7), (0, 0, 1.25), lens=42)
    S.render_settings(res=(960, 540) if quick else (1600, 900), samples=32 if quick else 64, exposure=0.0)


SHOTS = dict(causeway=shot_causeway, moat=shot_moat, gallery=shot_gallery, satra=shot_satra, guards=shot_guards)

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    shot, out = argv[0], os.path.abspath(argv[1])
    quick = "--quick" in argv
    SHOTS[shot](quick)
    if "--preview" in argv:
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = 640, 360
        sc.cycles.samples = 6
    if "--blend" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=out.replace(".png", ".blend"))
    bpy.context.scene.render.filepath = out
    bpy.context.scene.render.threads_mode = "AUTO"
    bpy.ops.render.render(write_still=True)
    print("WROTE", out)
