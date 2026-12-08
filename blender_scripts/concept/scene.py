"""
scene.py: materials, the temple layout, the jungle, lighting and render settings.

Layout is a compressed Angkor Wat (west-facing): moat, naga causeway, outer west
gopura, long inner causeway with libraries and pools, cruciform terrace, third
gallery (bas-reliefs, pillared aisle), second gallery, the Bakan with four corner
towers and the central tower (about 68 m).
"""
import math
import random

import bpy  # noqa: I001  (bpy must load before bmesh)
import bmesh
from mathutils import Euler, Matrix, Vector

import kit
from kit import box, cone_between, moulded_plinth, prasat, redent, sphere

# --------------------------------------------------------------------------
# materials
# --------------------------------------------------------------------------
MAT = {}


class NB:
    """Tiny node-building helper."""

    def __init__(self, nt):
        self.nt = nt
        self.n = nt.nodes

    def __call__(self, kind, **props):
        node = self.n.new(kind)
        for k, v in props.items():
            if k.startswith("i_"):
                key = k[2:].replace("_", " ")
                node.inputs[key].default_value = v
            else:
                setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def ramp(self, fac, stops, interp="LINEAR"):
        r = self.n.new("ShaderNodeValToRGB")
        r.color_ramp.interpolation = interp
        els = r.color_ramp.elements
        while len(els) > 2:
            els.remove(els[-1])
        for i, (pos, col) in enumerate(stops):
            e = els[i] if i < 2 else els.new(pos)
            e.position = pos
            e.color = (*col, 1) if len(col) == 3 else col
        self.link(fac, r.inputs[0])
        return r

    def mix(self, fac, a, b, blend="MIX"):
        m = self.n.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.blend_type = blend
        if isinstance(fac, float):
            m.inputs[0].default_value = fac
        else:
            self.link(fac, m.inputs[0])
        for sock, v in ((m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, tuple):
                sock.default_value = (*v, 1) if len(v) == 3 else v
            else:
                self.link(v, sock)
        return m.outputs[2]

    def bump(self, height, strength, distance=0.1, normal=None):
        b = self.n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(height, b.inputs["Height"])
        if normal is not None:
            self.link(normal, b.inputs["Normal"])
        return b.outputs[0]


def principled(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nb = NB(nt)
    bsdf = nt.nodes.get("Principled BSDF")
    return m, nb, bsdf


def stone_mat(name, base_light, base_dark, lichen=0.55, rough=0.82, relief=False, roof=False):
    m, nb, bsdf = principled(name)
    geo = nb("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    tc = nb("ShaderNodeTexCoord")
    n1 = nb("ShaderNodeTexNoise", i_Scale=0.45, i_Detail=8.0, i_Roughness=0.62)
    nb.link(pos, n1.inputs["Vector"])
    tone = nb.ramp(n1.outputs["Fac"], [(0.3, base_dark), (0.7, base_light)])
    # black and green lichen blotches
    n2 = nb("ShaderNodeTexNoise", i_Scale=0.11, i_Detail=5.0, i_Roughness=0.7)
    nb.link(pos, n2.inputs["Vector"])
    mask = nb.ramp(n2.outputs["Fac"], [(lichen - 0.06, (0, 0, 0)), (lichen + 0.06, (1, 1, 1))])
    n3 = nb("ShaderNodeTexNoise", i_Scale=2.2, i_Detail=4.0)
    nb.link(pos, n3.inputs["Vector"])
    lich = nb.ramp(n3.outputs["Fac"], [(0.35, (0.035, 0.036, 0.03)), (0.6, (0.075, 0.09, 0.045)), (0.75, (0.22, 0.12, 0.05))])
    col = nb.mix(mask.outputs[0], tone.outputs[0], lich.outputs[0])
    # water staining: darker toward the ground and in streaks running down
    sep = nb("ShaderNodeSeparateXYZ")
    nb.link(pos, sep.inputs[0])
    mr = nb("ShaderNodeMapRange", i_From_Min=0.0, i_From_Max=5.0, i_To_Min=0.55, i_To_Max=0.0)
    nb.link(sep.outputs[2], mr.inputs[0])
    streak = nb("ShaderNodeTexNoise", i_Scale=1.0, i_Detail=3.0)
    mp = nb("ShaderNodeMapping", i_Scale=(3.0, 3.0, 0.15))
    nb.link(pos, mp.inputs[0])
    nb.link(mp.outputs[0], streak.inputs["Vector"])
    st = nb.ramp(streak.outputs["Fac"], [(0.5, (0, 0, 0)), (0.75, (0.45, 0.45, 0.45))])
    mx = nb("ShaderNodeMath", operation="MAXIMUM")
    nb.link(mr.outputs[0], mx.inputs[0])
    nb.link(st.outputs[0], mx.inputs[1])
    col = nb.mix(mx.outputs[0], col, (0.04, 0.04, 0.032))
    nb.link(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    # bump: fine grain + weathered pits + block joints
    g = nb("ShaderNodeTexNoise", i_Scale=14.0, i_Detail=12.0, i_Roughness=0.7)
    nb.link(pos, g.inputs["Vector"])
    vor = nb("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", i_Scale=1.6)
    nb.link(pos, vor.inputs["Vector"])
    joints = nb("ShaderNodeMapRange", i_From_Min=0.0, i_From_Max=0.04, i_To_Min=0.0, i_To_Max=1.0)
    nb.link(vor.outputs["Distance"], joints.inputs[0])
    nrm = nb.bump(g.outputs["Fac"], 0.35, 0.03)
    nrm = nb.bump(joints.outputs[0], 0.5, 0.02, nrm)
    if relief:
        # dense carved registers: horizontal bands of crowded figures
        mp2 = nb("ShaderNodeMapping", i_Scale=(9.0, 9.0, 4.0))
        nb.link(pos, mp2.inputs[0])
        v2 = nb("ShaderNodeTexVoronoi", feature="SMOOTH_F1", i_Scale=1.0, i_Smoothness=0.6)
        nb.link(mp2.outputs[0], v2.inputs["Vector"])
        w = nb("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", i_Scale=0.55, i_Distortion=1.5)
        nb.link(pos, w.inputs["Vector"])
        h = nb("ShaderNodeMath", operation="MULTIPLY")
        nb.link(v2.outputs["Distance"], h.inputs[0])
        nb.link(w.outputs["Fac"], h.inputs[1])
        nrm = nb.bump(h.outputs[0], 0.9, 0.08, nrm)
        bsdf.inputs["Roughness"].default_value = 0.42  # polished by centuries of hands
    if roof:
        w = nb("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", i_Scale=1.4, i_Distortion=0.2)
        nb.link(tc.outputs["Object"], w.inputs["Vector"])
        nrm = nb.bump(w.outputs["Fac"], 0.8, 0.12, nrm)
    nb.link(nrm, bsdf.inputs["Normal"])
    return m


def simple(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0, sss=0.0, coat=0.0, sheen=0.0):  # noqa: E501
    m, nb, b = principled(name)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.18)
        b.inputs["Subsurface Scale"].default_value = 0.03
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.12
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


def foliage_mat(name, dark, light, translucent=0.35):
    m, nb, b = principled(name)
    oi = nb("ShaderNodeObjectInfo")
    geo = nb("ShaderNodeNewGeometry")
    n = nb("ShaderNodeTexNoise", i_Scale=1.5, i_Detail=3.0)
    nb.link(geo.outputs["Position"], n.inputs["Vector"])
    add = nb("ShaderNodeMath", operation="ADD")
    nb.link(oi.outputs["Random"], add.inputs[0])
    nb.link(n.outputs["Fac"], add.inputs[1])
    mul = nb("ShaderNodeMath", operation="MULTIPLY", i_Value=0.5)
    nb.link(add.outputs[0], mul.inputs[0])
    mul.inputs[1].default_value = 0.5
    r = nb.ramp(mul.outputs[0], [(0.2, dark), (0.8, light)])
    nb.link(r.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    tr = nb("ShaderNodeBsdfTranslucent")
    nb.link(r.outputs[0], tr.inputs["Color"])
    ms = nb("ShaderNodeMixShader")
    ms.inputs[0].default_value = translucent
    out = m.node_tree.nodes.get("Material Output")
    nb.link(b.outputs[0], ms.inputs[1])
    nb.link(tr.outputs[0], ms.inputs[2])
    nb.link(ms.outputs[0], out.inputs[0])
    nb.bump(n.outputs["Fac"], 0.4, 0.1)
    return m


def human_skin_mat(col=(0.085, 0.045, 0.028)):
    """Skin with subsurface, blotchy tone variation, pores and a faint sheen of sweat."""
    m, nb, b = principled("skin_real")
    tc = nb("ShaderNodeTexCoord")
    n = nb("ShaderNodeTexNoise", i_Scale=18.0, i_Detail=6.0)
    nb.link(tc.outputs["Object"], n.inputs["Vector"])
    r = nb.ramp(n.outputs["Fac"], [(0.3, (col[0] * 0.8, col[1] * 0.75, col[2] * 0.75)), (0.7, (col[0] * 1.2, col[1] * 1.05, col[2] * 1.0))])
    nb.link(r.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Subsurface Weight"].default_value = 0.3
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.2)
    b.inputs["Subsurface Scale"].default_value = 0.01
    b.inputs["Coat Weight"].default_value = 0.1
    b.inputs["Coat Roughness"].default_value = 0.3
    pores = nb("ShaderNodeTexNoise", i_Scale=900.0, i_Detail=4.0)
    nb.link(tc.outputs["Object"], pores.inputs["Vector"])
    nb.link(nb.bump(pores.outputs["Fac"], 0.15, 0.002), b.inputs["Normal"])
    return m


def lamellar_mat():
    """Rows of small black-lacquered plates laced with red cord."""
    m, nb, b = principled("lamellar")
    tc = nb("ShaderNodeTexCoord")
    mp = nb("ShaderNodeMapping", i_Rotation=(math.pi / 2, 0, 0))  # bricks run around the body, rows stack in z
    nb.link(tc.outputs["Object"], mp.inputs[0])
    br = nb("ShaderNodeTexBrick", i_Scale=12.5, i_Mortar_Size=0.025, i_Bias=0.0, offset=0.5, squash=1.0)
    br.inputs["Color1"].default_value = (0.018, 0.012, 0.009, 1)
    br.inputs["Color2"].default_value = (0.03, 0.016, 0.01, 1)
    br.inputs["Mortar"].default_value = (0.25, 0.015, 0.01, 1)
    br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Row Height"].default_value = 0.9
    nb.link(mp.outputs[0], br.inputs["Vector"])
    nb.link(br.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.32
    b.inputs["Coat Weight"].default_value = 0.5
    nb.link(nb.bump(br.outputs["Fac"], 0.6, 0.004), b.inputs["Normal"])
    return m


def water_mat():
    m, nb, b = principled("water")
    b.inputs["Base Color"].default_value = (0.006, 0.012, 0.01, 1)
    b.inputs["Roughness"].default_value = 0.035
    b.inputs["IOR"].default_value = 1.33
    geo = nb("ShaderNodeNewGeometry")
    mp = nb("ShaderNodeMapping", i_Scale=(0.6, 1.4, 1.0))
    nb.link(geo.outputs["Position"], mp.inputs[0])
    n = nb("ShaderNodeTexNoise", i_Scale=1.6, i_Detail=6.0)
    nb.link(mp.outputs[0], n.inputs["Vector"])
    nb.link(nb.bump(n.outputs["Fac"], 0.06, 0.1), b.inputs["Normal"])
    return m


def ground_mat():
    m, nb, b = principled("ground")
    geo = nb("ShaderNodeNewGeometry")
    n = nb("ShaderNodeTexNoise", i_Scale=0.08, i_Detail=8.0)
    nb.link(geo.outputs["Position"], n.inputs["Vector"])
    r = nb.ramp(n.outputs["Fac"], [(0.35, (0.03, 0.045, 0.012)), (0.55, (0.07, 0.075, 0.02)), (0.7, (0.11, 0.07, 0.035))])
    nb.link(r.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    g = nb("ShaderNodeTexNoise", i_Scale=6.0, i_Detail=10.0)
    nb.link(geo.outputs["Position"], g.inputs["Vector"])
    nb.link(nb.bump(g.outputs["Fac"], 0.6, 0.1), b.inputs["Normal"])
    return m


def scale_mat(name="scales", cell=14.0):
    """Takshaka's scales: emerald-black with bronze edges and a lacquered coat."""
    m, nb, b = principled(name)
    geo = nb("ShaderNodeNewGeometry")
    v = nb("ShaderNodeTexVoronoi", feature="F1", i_Scale=cell, i_Randomness=0.7)
    nb.link(geo.outputs["Position"], v.inputs["Vector"])
    ve = nb("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", i_Scale=cell, i_Randomness=0.7)
    nb.link(geo.outputs["Position"], ve.inputs["Vector"])
    edge = nb.ramp(ve.outputs["Distance"], [(0.0, (0.002, 0.003, 0.002)), (0.04, (0.014, 0.028, 0.012)), (0.3, (0.008, 0.018, 0.009))])
    n = nb("ShaderNodeTexNoise", i_Scale=0.25, i_Detail=3.0)
    nb.link(geo.outputs["Position"], n.inputs["Vector"])
    band = nb.ramp(n.outputs["Fac"], [(0.45, (1, 1, 1)), (0.62, (3.2, 2.4, 0.9))])
    col = nb.mix(0.6, edge.outputs[0], band.outputs[0], blend="MULTIPLY")
    nb.link(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.3
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Specular IOR Level"].default_value = 0.45
    b.inputs["Coat Weight"].default_value = 0.35
    b.inputs["Thin Film Thickness"].default_value = 380.0  # a little oil-slick iridescence on the scales
    b.inputs["Thin Film IOR"].default_value = 1.4
    b.inputs["Coat Roughness"].default_value = 0.08
    nb.link(nb.bump(ve.outputs["Distance"], 0.25, 0.01), b.inputs["Normal"])
    return m


def fire_mat(name="flame", strength=40.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    out = nb("ShaderNodeOutputMaterial")
    em = nb("ShaderNodeEmission", i_Strength=strength)
    lw = nb("ShaderNodeLayerWeight", i_Blend=0.35)
    r = nb.ramp(lw.outputs["Facing"], [(0.0, (1.0, 0.85, 0.45)), (0.6, (1.0, 0.35, 0.04)), (1.0, (0.6, 0.08, 0.0))])
    nb.link(r.outputs[0], em.inputs["Color"])
    tr = nb("ShaderNodeBsdfTransparent")
    mix = nb("ShaderNodeMixShader")
    nb.link(lw.outputs["Facing"], mix.inputs[0])
    nb.link(em.outputs[0], mix.inputs[1])
    nb.link(tr.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs[0])
    return m


def smoke_mat(name="smoke", density=0.06, glow=(1.0, 0.3, 0.05), glow_strength=1.5, top=60.0, base=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    out = nb("ShaderNodeOutputMaterial")
    vol = nb("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.08, 0.07, 0.065, 1)
    geo = nb("ShaderNodeNewGeometry")
    n = nb("ShaderNodeTexNoise", i_Scale=0.06, i_Detail=6.0, i_Distortion=0.8)
    nb.link(geo.outputs["Position"], n.inputs["Vector"])
    shape = nb.ramp(n.outputs["Fac"], [(0.42, (0, 0, 0)), (0.7, (1, 1, 1))])
    sep = nb("ShaderNodeSeparateXYZ")
    nb.link(geo.outputs["Position"], sep.inputs[0])
    fade = nb("ShaderNodeMapRange", i_From_Min=base, i_From_Max=top, i_To_Min=1.0, i_To_Max=0.0)
    nb.link(sep.outputs[2], fade.inputs[0])
    d = nb("ShaderNodeMath", operation="MULTIPLY")
    nb.link(shape.outputs[0], d.inputs[0])
    nb.link(fade.outputs[0], d.inputs[1])
    dd = nb("ShaderNodeMath", operation="MULTIPLY", )
    nb.link(d.outputs[0], dd.inputs[0])
    dd.inputs[1].default_value = density
    nb.link(dd.outputs[0], vol.inputs["Density"])
    glowr = nb("ShaderNodeMapRange", i_From_Min=base, i_From_Max=base + (top - base) * 0.35, i_To_Min=glow_strength, i_To_Max=0.0)
    nb.link(sep.outputs[2], glowr.inputs[0])
    ge = nb("ShaderNodeMath", operation="MULTIPLY")
    nb.link(glowr.outputs[0], ge.inputs[0])
    nb.link(shape.outputs[0], ge.inputs[1])
    nb.link(ge.outputs[0], vol.inputs["Emission Strength"])
    vol.inputs["Emission Color"].default_value = (*glow, 1)
    nb.link(vol.outputs[0], out.inputs["Volume"])
    return m


def haze_mat(name="haze", density=0.012, color=(0.8, 0.7, 0.6), height=6.0, base=-2.0):
    """Low-lying mist: density falls off with height."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    out = nb("ShaderNodeOutputMaterial")
    vol = nb("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*color, 1)
    vol.inputs["Anisotropy"].default_value = 0.55
    geo = nb("ShaderNodeNewGeometry")
    sep = nb("ShaderNodeSeparateXYZ")
    nb.link(geo.outputs["Position"], sep.inputs[0])
    f = nb("ShaderNodeMapRange", i_From_Min=base, i_From_Max=base + height, i_To_Min=density, i_To_Max=0.0)
    nb.link(sep.outputs[2], f.inputs[0])
    n = nb("ShaderNodeTexNoise", i_Scale=0.03, i_Detail=2.0)
    nb.link(geo.outputs["Position"], n.inputs["Vector"])
    m2 = nb("ShaderNodeMath", operation="MULTIPLY")
    nb.link(f.outputs[0], m2.inputs[0])
    nb.link(n.outputs["Fac"], m2.inputs[1])
    m3 = nb("ShaderNodeMath", operation="MULTIPLY")
    nb.link(m2.outputs[0], m3.inputs[0])
    m3.inputs[1].default_value = 2.0
    nb.link(m3.outputs[0], vol.inputs["Density"])
    nb.link(vol.outputs[0], out.inputs["Volume"])
    return m


def build_materials():
    MAT["stone"] = stone_mat("sandstone", (0.30, 0.26, 0.19), (0.17, 0.15, 0.115))
    MAT["roof"] = stone_mat("roof", (0.24, 0.21, 0.16), (0.12, 0.11, 0.085), lichen=0.48, roof=True)
    MAT["relief"] = stone_mat("relief", (0.16, 0.13, 0.095), (0.07, 0.06, 0.045), lichen=0.75, rough=0.5, relief=True)
    MAT["laterite"] = stone_mat("laterite", (0.26, 0.1, 0.045), (0.14, 0.055, 0.03), lichen=0.5, rough=0.95)
    MAT["water"] = water_mat()
    MAT["ground"] = ground_mat()
    MAT["leaf"] = foliage_mat("leaf", (0.012, 0.03, 0.008), (0.05, 0.085, 0.015))
    MAT["palm"] = foliage_mat("palm_leaf", (0.02, 0.045, 0.012), (0.075, 0.11, 0.025), 0.45)
    MAT["grass"] = foliage_mat("grass", (0.03, 0.05, 0.01), (0.11, 0.12, 0.03), 0.3)
    MAT["deadleaf"] = simple("dead_leaf", (0.16, 0.1, 0.045), 0.8)
    MAT["bark"] = stone_mat("bark", (0.11, 0.1, 0.085), (0.05, 0.045, 0.04), lichen=0.7, rough=0.9)
    MAT["root"] = stone_mat("root", (0.2, 0.18, 0.15), (0.11, 0.1, 0.085), lichen=0.65, rough=0.8)
    MAT["scales"] = scale_mat()
    MAT["scales_fine"] = scale_mat("scales_fine", 42.0)
    MAT["hair"] = simple("hair", (0.012, 0.009, 0.007), 0.35, coat=0.3)
    MAT["gold"] = simple("gold", (0.85, 0.55, 0.18), 0.22, 1.0)
    MAT["eye"] = simple("eye", (1.0, 0.6, 0.1), 0.2, emit=(1.0, 0.5, 0.04), strength=6.0)
    MAT["fang"] = simple("fang", (0.75, 0.7, 0.6), 0.3)
    MAT["mouth"] = simple("mouth", (0.05, 0.006, 0.01), 0.4, sss=0.3)
    MAT["skin"] = simple("skin", (0.22, 0.11, 0.06), 0.5, sss=0.2)
    MAT["skin_real"] = human_skin_mat()
    MAT["sclera"] = simple("sclera", (0.6, 0.55, 0.5), 0.15)
    MAT["iris"] = simple("iris", (0.02, 0.01, 0.005), 0.05, coat=1.0)
    MAT["lacquer"] = simple("lacquer", (0.012, 0.008, 0.006), 0.3, coat=0.5)
    MAT["lamellar"] = lamellar_mat()
    MAT["leather"] = simple("leather", (0.06, 0.03, 0.015), 0.6)
    MAT["saffron"] = simple("saffron", (0.55, 0.17, 0.015), 0.9, sheen=0.4)
    MAT["white"] = simple("white_cloth", (0.55, 0.5, 0.42), 0.9, sheen=0.4)
    MAT["red"] = simple("red_cloth", (0.1, 0.008, 0.007), 0.8, sheen=0.15)
    MAT["indigo"] = simple("indigo_cloth", (0.012, 0.016, 0.05), 0.85, sheen=0.15)
    MAT["wood"] = simple("wood", (0.1, 0.05, 0.025), 0.6)
    MAT["bronze"] = simple("bronze", (0.55, 0.35, 0.2), 0.3, 1.0)
    MAT["flame"] = fire_mat()
    MAT["coal"] = simple("coal", (0.02, 0.01, 0.005), 0.9, emit=(1.0, 0.2, 0.02), strength=3.0)
    MAT["lotus"] = simple("lotus_pad", (0.03, 0.08, 0.02), 0.4)
    MAT["lotus_flower"] = simple("lotus_flower", (0.8, 0.35, 0.45), 0.5, sss=0.3)
    return MAT


def fig_mats(kind):
    cloth = {"soldier": MAT["red"], "adhvaryu": MAT["saffron"], "hotri": MAT["saffron"],
             "udgatri": MAT["white"], "brahman": MAT["white"]}[kind]
    cloth2 = {"soldier": MAT["indigo"], "adhvaryu": MAT["white"], "hotri": MAT["white"],
              "udgatri": MAT["saffron"], "brahman": MAT["saffron"]}[kind]
    return dict(skin=MAT["skin"], cloth=cloth, cloth2=cloth2, gold=MAT["gold"], wood=MAT["wood"],
                metal=MAT["bronze"], flame=MAT["flame"])


# --------------------------------------------------------------------------
# layout
# --------------------------------------------------------------------------
STONE = None
SM = None  # [stone, roof, relief] material list for galleries

L3 = dict(hx=58, hy=50, W=7.5, plinth=3.2)
L2 = dict(hx=34, hy=30, W=6.5, z=9.0)
LB = dict(h=21.0, hx=21.0)
CAUSE_X0, CAUSE_X1 = -240.0, -80.0
WALL_X = -250.0
MOAT_X0, MOAT_X1 = -350.0, -262.0


def build_temple(c):
    global SM
    SM = [MAT["stone"], MAT["roof"], MAT["relief"]]
    S = MAT["stone"]

    # --- third gallery: pillared outer aisle, bas-relief inner wall
    kit.gallery_ring("g3", 0, 0, L3["hx"], L3["hy"], 0.0, L3["W"], L3["plinth"], "pillars", "relief", SM, c,
                     aisle=3.4, gap=16)
    bm = bmesh.new()
    # courtyard floor inside the third gallery
    box(bm, 0, 0, 0, 2 * L3["hx"], 2 * L3["hy"], L3["plinth"])
    for (x, y) in ((-L3["hx"], -L3["hy"]), (L3["hx"], -L3["hy"]), (L3["hx"], L3["hy"]), (-L3["hx"], L3["hy"])):
        prasat(bm, x + (3.75 if x < 0 else -3.75), y + (3.75 if y < 0 else -3.75),
               L3["plinth"], 5.0, 13.0, tiers=4, porch=True)
    # axial entrance pavilions (gopuras) of the third gallery
    for (x, y, rz) in ((-L3["hx"] + 3.75, 0, 0), (L3["hx"] - 3.75, 0, 0), (0, -L3["hy"] + 3.75, 0), (0, L3["hy"] - 3.75, 0)):
        prasat(bm, x, y, 0.0, 7.2, 19.0, tiers=4, porch=True, ruin=0.75)
    # west cruciform cloister (Preah Poan) between third and second galleries: four basins
    cx = -46.0
    for (dx, dy, sx, sy) in ((0, 0, 4.0, 40.0), (0, 0, 16.0, 4.0)):
        box(bm, cx + dx, dy, L3["plinth"], sx, sy, 5.2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(bm, cx + sx * 4.5, sy * 10.0, L3["plinth"] - 1.6, 6.0, 16.0, 0.3)

    # --- second level: plinth + gallery ring with windows + corner towers
    moulded_plinth(bm, 0, 0, L3["plinth"], L2["hx"] + 1.2, L2["hy"] + 1.2, L2["z"] - L3["plinth"], redents=0)
    for (x, y) in ((-L2["hx"], -L2["hy"]), (L2["hx"], -L2["hy"]), (L2["hx"], L2["hy"]), (-L2["hx"], L2["hy"])):
        prasat(bm, x + (3.25 if x < 0 else -3.25), y + (3.25 if y < 0 else -3.25), L2["z"], 4.2, 17.0, tiers=5)
    prasat(bm, -L2["hx"] + 3.25, 0, L2["z"], 5.0, 19.0, tiers=5, ruin=0.8)
    kit.stairs(bm, -L2["hx"] - 1.2, 0, L3["plinth"], L2["z"], 6.0, depth_per_step=0.32, rise=0.26)

    # --- the Bakan: three stepped plinths, steep stairs on each axis
    z = L2["z"]
    for hx, h in ((27.0, 4.0), (25.0, 4.0), (23.0, 4.0)):
        z = moulded_plinth(bm, 0, 0, z, hx, hx, h, redents=3)
    for rz in range(4):
        a = rz * math.pi / 2
        bs = bmesh.new()
        kit.stairs(bs, -23.0, 0, L2["z"], LB["h"], 5.0, depth_per_step=0.16, rise=0.3)
        bmesh.ops.rotate(bs, verts=bs.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(a, 3, "Z"))
        me = bpy.data.meshes.new("tmp")
        bs.to_mesh(me)
        bs.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    # corner towers and the central tower
    for (x, y) in ((-LB["hx"], -LB["hx"]), (LB["hx"], -LB["hx"]), (LB["hx"], LB["hx"]), (-LB["hx"], LB["hx"])):
        prasat(bm, x, y, LB["h"] + 0.6, 5.4, 33.0, tiers=7)
    z = moulded_plinth(bm, 0, 0, LB["h"] + 0.6, 10.5, 10.5, 4.0, redents=3)
    prasat(bm, 0, 0, z, 8.2, 44.0, tiers=9)
    kit.bm_obj("temple_core", bm, S, c)
    # galleries on the second level and the Bakan
    kit.gallery_ring("g2", 0, 0, L2["hx"], L2["hy"], L2["z"], L2["W"], 0.5, "windows", "windows", SM, c, gap=10)
    kit.gallery_ring("gb", 0, 0, LB["hx"], LB["hx"], LB["h"] + 0.6, 5.0, 0.4, "windows", "pillars", SM, c, gap=10)
    for a in range(4):  # cross galleries linking the corner towers to the centre
        ob = kit.gallery(f"gbx{a}", 9.0, 4.6, 0.4, "pillars", "pillars", mats=SM, collection=c)
        r = a * math.pi / 2
        d = Vector((math.cos(r), math.sin(r), 0))
        p = d * 19.0 + Vector((-d.y, d.x, 0)) * -2.3
        kit.place(ob, p.x, p.y, LB["h"] + 0.6, r + math.pi)


def build_approach(c):
    S = MAT["stone"]
    bm = bmesh.new()
    # cruciform terrace before the third gallery
    for sx, sy in ((34, 12), (12, 34)):
        moulded_plinth(bm, -76, 0, 0, sx / 2, sy / 2, 2.0)
    for y in (-6.0, 6.0):
        kit.naga_balustrade(bm, -93, -59, y, 2.0)
    # long inner causeway, naga balustrades both sides
    moulded_plinth(bm, (CAUSE_X0 + CAUSE_X1) / 2, 0, 0, (CAUSE_X1 - CAUSE_X0) / 2, 5.5, 1.5)
    for y in (-5.2, 5.2):
        kit.naga_balustrade(bm, CAUSE_X0 + 3, CAUSE_X1, y, 1.5)
        kit.naga_head(bm, CAUSE_X0 + 2.0, y, 1.5 + 1.0, facing=math.pi, scale=0.9)
    # stair landings along the causeway (as at Angkor)
    for x in (-200, -150):
        for s in (-1, 1):
            moulded_plinth(bm, x, s * 8.5, 0, 3.0, 3.0, 1.2)
    # libraries
    for s in (-1, 1):
        moulded_plinth(bm, -160, s * 36, 0, 12, 7, 2.2, redents=2)
        box(bm, -160, s * 36, 2.2, 18, 9, 5.5)
        for k in range(4):
            box(bm, -160, s * 36, 7.7 + k * 0.6, 18.6 - k * 1.2, 9.6 - k * 1.6, 0.6)
        for dx in (-9.5, 9.5):
            box(bm, -160 + dx, s * 36, 2.2, 3, 5, 6.0)
            for k in range(5):
                box(bm, -160 + dx * (1 + 0.02 * k), s * 36, 8.2 + k * 0.5, 2.2, 5 - k * 0.9, 0.5)
    # pool edges
    kit.bm_obj("approach", bm, S, c)

    # outer enclosure: laterite wall
    bl = bmesh.new()
    for (x, y, sx, sy) in ((WALL_X, -140, 1.4, 140), (WALL_X, 140, 1.4, 140), (240, 0, 1.4, 420),
                           (-5, -210, 490, 1.4), (-5, 210, 490, 1.4)):
        box(bl, x, y, 0, sx, sy, 4.6)
        box(bl, x, y, 4.6, sx + 0.5, sy + 0.5, 0.4)
    kit.bm_obj("enclosure", bl, MAT["laterite"], c)

    # the outer west gopura: long gate gallery + three ruined towers
    g = kit.gallery("gopura_w", 140, 8.0, 1.4, "windows", "pillars", mats=SM, collection=c)
    kit.place(g, WALL_X + 4.0, -70, 0, math.pi / 2)
    bm = bmesh.new()
    prasat(bm, WALL_X, 0, 0.0, 8.0, 34.0, tiers=6, ruin=0.55)
    for y in (-30, 30):
        prasat(bm, WALL_X, y, 0.0, 5.5, 24.0, tiers=5, ruin=0.5)
    for y in (-68, 68):
        prasat(bm, WALL_X, y, 0.0, 4.5, 16.0, tiers=4, ruin=0.7)
    # outer causeway across the moat
    moulded_plinth(bm, (MOAT_X0 + WALL_X) / 2 - 6, 0, -3.0, (WALL_X - MOAT_X0) / 2 + 8, 6.5, 3.8)
    for y in (-6.0, 6.0):
        kit.naga_balustrade(bm, MOAT_X0 - 6, WALL_X - 6, y, 0.8)
        kit.naga_head(bm, MOAT_X0 - 8.0, y, 0.8 + 1.0, facing=math.pi, scale=1.1)
    kit.bm_obj("gopura_outer", bm, S, c)


def build_ground(c):
    bm = bmesh.new()
    # island inside the moat ring, then land beyond the 88 m moat on all four sides
    box(bm, (MOAT_X1 + 330) / 2, 0, -8, 330 - MOAT_X1, 524, 8.0)
    box(bm, (-2500 + MOAT_X0) / 2, 0, -8, 2500 + MOAT_X0, 5000, 8.0)        # west bank
    box(bm, (MOAT_X0 + 2500) / 2, 2500 - 1075, -8, 2500 - MOAT_X0, 2150, 8.0)   # north bank (y > 350)
    box(bm, (MOAT_X0 + 2500) / 2, -2500 + 1075, -8, 2500 - MOAT_X0, 2150, 8.0)  # south bank
    box(bm, (418 + 2500) / 2, 0, -8, 2500 - 418, 700, 8.0)                    # east bank
    kit.bm_obj("ground", bm, MAT["ground"], c)
    # water
    bw = bmesh.new()
    box(bw, 0, 0, -9, 4000, 4000, 7.8)
    kit.bm_obj("water", bw, MAT["water"], c)
    # pools inside the enclosure
    bp = bmesh.new()
    for s in (-1, 1):
        box(bp, -120, s * 44, -0.6, 44, 26, 0.3)
    kit.bm_obj("pools", bp, MAT["water"], c)
    bs = bmesh.new()
    for s in (-1, 1):
        for (cx_, cy_, sx, sy) in ((-120, s * 30.4, 47, 1.2), (-120, s * 57.6, 47, 1.2), (-143, s * 44, 1.2, 28.4), (-97, s * 44, 1.2, 28.4)):
            box(bs, cx_, cy_, -0.9, sx, sy, 1.0)
    kit.bm_obj("pool_edges", bs, MAT["stone"], c)


def _free(x, y):
    """True where vegetation may grow."""
    if abs(y) < 16 and x < -60:  # causeway corridor
        return False
    if -70 < x < 70 and -62 < y < 62:  # temple
        return False
    in_outer = MOAT_X0 - 4 < x < 422 and abs(y) < 354
    in_island = MOAT_X1 + 4 < x < 326 and abs(y) < 258
    if in_outer and not in_island:  # the moat ring
        return False
    if MOAT_X1 + 4 <= x < WALL_X + 6:  # strip between moat and wall
        return False
    if (-148 < x < -92 and 28 < abs(y) < 60) or (-176 < x < -144 and 26 < abs(y) < 46):
        return False
    if abs(x - WALL_X) < 8 and abs(y) < 80:
        return False
    return True


def build_jungle(c, n_trees=240, n_palms=110, n_bushes=160, seed=5, grass_regions=((-249, -150, -40, 40, 1500),)):
    r = random.Random(seed)
    src_t = kit.hidden_coll("src_trees")
    src_p = kit.hidden_coll("src_palms")
    src_b = kit.hidden_coll("src_bush")
    trees, palms, bushes = [], [], []
    for i in range(6):
        cc = bpy.data.collections.new(f"tree{i}")
        src_t.children.link(cc)
        kit.blob_tree(f"tree{i}", h=r.uniform(20, 34), crown=r.uniform(7, 11), seed=i + 20, collection=cc,
                      mats=[MAT["bark"], MAT["leaf"]])
        trees.append(cc)
    for i in range(5):
        cc = bpy.data.collections.new(f"palm{i}")
        src_p.children.link(cc)
        kit.sugar_palm(f"palm{i}", h=r.uniform(11, 17), seed=i + 40, collection=cc,
                       mats=[MAT["bark"], MAT["palm"], MAT["deadleaf"]])
        palms.append(cc)
    for i in range(3):
        cc = bpy.data.collections.new(f"bush{i}")
        src_b.children.link(cc)
        kit.bush(f"bush{i}", seed=i + 60, collection=cc, mats=[MAT["bark"], MAT["leaf"]])
        bushes.append(cc)

    def scatter(n, pool, xr, yr, sc):
        k = 0
        tries = 0
        while k < n and tries < n * 30:
            tries += 1
            x, y = r.uniform(*xr), r.uniform(*yr)
            if not _free(x, y):
                continue
            kit.instance(r.choice(pool), (x, y, 0), r.uniform(0, 6.28), r.uniform(*sc), c)
            k += 1

    # dense forest outside the moat and around the enclosure
    scatter(n_trees, trees, (-700, 500), (-520, 520), (0.8, 1.25))
    # palms: inside the enclosure (the iconic sugar palms) and along the banks
    scatter(n_palms, palms, (WALL_X + 6, 230), (-205, 205), (0.85, 1.15))
    scatter(n_palms // 3, palms, (-460, MOAT_X0 - 6), (-300, 300), (0.85, 1.2))
    scatter(n_bushes, bushes, (-480, 240), (-260, 260), (0.6, 1.4))
    # grass on the lawns either side of the causeway
    src_g = kit.hidden_coll("src_grass")
    grass = []
    for i in range(3):
        cc = bpy.data.collections.new(f"grass{i}")
        src_g.children.link(cc)
        kit.grass_patch(f"grass{i}", seed=i + 80, collection=cc, mats=[MAT["grass"]])
        grass.append(cc)
    for gx0, gx1, gy0, gy1, n in grass_regions:
        k = 0
        while k < n:
            x, y = r.uniform(gx0, gx1), r.uniform(gy0, gy1)
            if not _free(x, y) or abs(y) < 7.5:
                continue
            kit.instance(r.choice(grass), (x, y, 0), r.uniform(0, 6.28), r.uniform(0.8, 1.3), c)
            k += 1
    # lotus pads on the pools and moat
    bm = bmesh.new()
    for k in range(260):
        if k < 160:
            x, y = r.uniform(MOAT_X0 + 2, MOAT_X1 - 2), r.uniform(-150, 150)
            z = -1.18
            if abs(y) < 9:
                continue
        else:
            s = r.choice((-1, 1))
            x, y, z = r.uniform(-140, -100), s * r.uniform(33, 55), -0.28
        rad = r.uniform(0.25, 0.6)
        res = bmesh.ops.create_circle(bm, cap_ends=True, segments=10, radius=rad,
                                      matrix=Matrix.Translation((x, y, z)))
        if r.random() < 0.15:
            sphere(bm, (x + 0.1, y, z + 0.25), 0.12, scale=(1, 1, 1.4), mat=1)
    kit.bm_obj("lotus", bm, [MAT["lotus"], MAT["lotus_flower"]], c)


def overgrowth(c, seed=9):
    """Strangler-fig roots spilling over the north-east of the third gallery (Ta Prohm look)."""
    r = random.Random(seed)
    for k in range(26):
        x = r.uniform(10, 56)
        y = L3["hy"] + r.uniform(-8, 1)
        top = Vector((x, y, 9.5 + r.uniform(0, 4)))
        pts = [top]
        p = top.copy()
        for j in range(5):
            p = p + Vector((r.uniform(-2, 2), r.uniform(0.5, 2.0), -r.uniform(1.5, 3.0)))
            p.z = max(p.z, 0.2)
            pts.append(p.copy())
        kit.root_curve(f"root{k}", pts, r.uniform(0.25, 0.7), c, MAT["root"])
    src = bpy.data.collections.get("tree0")
    for k in range(5):
        kit.instance(src, (r.uniform(15, 55), L3["hy"] - r.uniform(-4, 3), 9.0), r.uniform(0, 6), 0.8, c)


# --------------------------------------------------------------------------
# lighting, world, render
# --------------------------------------------------------------------------
def sun_vec(az_deg, el_deg):
    az, el = math.radians(az_deg), math.radians(el_deg)
    return Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))


def world_sky(az_deg, el_deg, strength=1.0, air=1.0, aerosol=1.5, ozone=1.0, sun_strength=4.0, sun_color=(1, 0.7, 0.45),
              sun_angle=1.0, add_sun=True):
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_direction = sun_vec(az_deg, el_deg)
    sky.sun_elevation = math.radians(el_deg)
    sky.sun_rotation = (math.radians(90 - az_deg)) % (2 * math.pi)
    sky.air_density = air
    sky.aerosol_density = aerosol
    sky.ozone_density = ozone
    sky.sun_disc = True
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    if add_sun:
        ld = bpy.data.lights.new("sun", "SUN")
        ld.energy = sun_strength
        ld.color = sun_color
        ld.angle = math.radians(sun_angle)
        lo = bpy.data.objects.new("sun", ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.rotation_euler = (-sun_vec(az_deg, el_deg)).to_track_quat("-Z", "Y").to_euler()
    return w, sky


def point_light(name, loc, energy, color=(1.0, 0.45, 0.12), radius=0.2):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    return ob


def camera(loc, target, lens=35.0, name="cam", dof=None, fstop=4.0, shift_y=0.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36
    cd.shift_y = shift_y
    cd.clip_end = 5000
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if dof:
        cd.dof.use_dof = True
        cd.dof.focus_distance = dof
        cd.dof.aperture_fstop = fstop
    bpy.context.scene.camera = cam
    return cam


def render_settings(res=(1920, 1080), samples=96, exposure=0.0, look="AgX - Medium High Contrast", glare=0.6):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.cycles.use_denoising = True
    try:
        s.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    s.cycles.max_bounces = 6
    s.cycles.diffuse_bounces = 3
    s.cycles.glossy_bounces = 3
    s.cycles.transmission_bounces = 4
    s.cycles.volume_bounces = 1
    s.cycles.transparent_max_bounces = 8
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.volume_step_rate = 4.0
    s.cycles.volume_max_steps = 256
    s.cycles.sample_clamp_indirect = 8.0
    s.render.resolution_x, s.render.resolution_y = res
    s.render.resolution_percentage = 100
    s.render.film_transparent = False
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = look
    except Exception:
        pass
    s.view_settings.exposure = exposure
    s.render.image_settings.file_format = "PNG"
    # compositor: bloom + gentle vignette
    ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    s.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Bloom"
    gl.inputs["Threshold"].default_value = 1.0
    gl.inputs["Strength"].default_value = glare
    gl.inputs["Size"].default_value = 0.6
    ld = ng.nodes.new("CompositorNodeLensdist")
    ld.inputs["Dispersion"].default_value = 0.012
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], ld.inputs["Image"])
    ng.links.new(ld.outputs["Image"], out.inputs[0])


def build_world_all(jungle=True):
    kit.reset()
    build_materials()
    c = kit.coll("temple")
    build_temple(c)
    build_approach(c)
    build_ground(c)
    if jungle:
        build_jungle(kit.coll("jungle"))
        overgrowth(kit.coll("overgrowth"))
    return c


def guard_mats(cloth="indigo"):
    return dict(lamellar=MAT["lamellar"], sclera=MAT["sclera"], iris=MAT["iris"], skin=MAT["skin_real"], armour=MAT["lacquer"], cloth=MAT[cloth], gold=MAT["gold"], wood=MAT["wood"],
                metal=MAT["bronze"], flame=MAT["flame"], leather=MAT["leather"])
