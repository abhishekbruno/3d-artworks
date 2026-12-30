"""V3.2 Stages 2–4: Photorealistic Velvety Botanical Prototype Laboratory & Approval Gate Renders.

Reuses high-craft parametric anatomy builders (non-destructively!) and upgrades:
- Real velvety botanical shaders (NO glass/ClearCoat on petals!), T_PetalVein_N.png normal relief,
  subtle botanical SSS, sheen, and 50-55% baked geometric crevice AO (vertex Color.B).
- Unified V3.2 vertex color encoding on Color (BYTE_COLOR, CORNER domain):
    R = root-locked movement weight (0 root -> 1 tips)
    G = component tier / phase (0.10-0.32 rose, 0.36-0.65 lily/iris petals, 0.78-1.00 stamens/anthers)
    B = geometric crevice AO (0.22 deep folds/centers -> 1.0 exposed outer petal rims)
    A = family wind amplitude (1.00 ruby lily, 0.22 pearl rose, 0.34 amber iris)
- Saves new V3.2 libraries into 02_BOTANICAL_PROTOTYPES\\<Family>\\*_v32.blend
- Renders 15 Prototype Approval Gate images (front, side, 3/4, macro, backlit) to 09_VALIDATION\\prototypes\\
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from botanical_utils import (
    build_curved_tube_bmesh,
    build_thick_petal_bmesh,
    clear_scene,
    finalize_bmesh_object,
    hex_rgba,
    make_area_light,
    make_camera_y_up,
    new_collection,
    setup_cycles_optix,
)
from build_proto_spider_lily import _add_receptacle, _add_stamen_with_anther, _make_spider_petal_funcs
from build_proto_garden_rose import _add_rose_center_bud, _make_rose_petal_funcs
from build_proto_amber_iris import (
    _add_gold_filament_with_bead,
    _add_jewel_center,
    _make_fluted_lance_funcs,
)

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
TEX_NORMAL = ROOT / "05_MATERIALS" / "T_PetalVein_N.png"
REND_DIR = ROOT / "09_VALIDATION" / "prototypes"
REND_DIR.mkdir(parents=True, exist_ok=True)


def _load_normal_img() -> bpy.types.Image | None:
    if not TEX_NORMAL.exists():
        return None
    img = bpy.data.images.load(str(TEX_NORMAL), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def make_velvet_botanical_mat(
    name: str,
    base_hex: str,
    crease_hex: str,
    roughness: float,
    spec_ior: float,
    metallic: float,
    sheen_weight: float,
    sheen_tint_hex: str,
    sss_weight: float,
    sss_scale: float,
    ao_mix: float = 0.55,
    normal_strength: float = 0.28,
    normal_scale: float = 3.5,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (620, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Read vertex Color.B (geometric crevice AO) to separate folds cleanly even in greyscale!
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Color"
    vc.location = (-560, 180)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-360, 180)
    nt.links.new(vc.outputs["Color"], sep.inputs["Color"])

    # Mix crease color and base color driven by AO (remapped by ao_mix)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-160, 180)
    mr.inputs["From Min"].default_value = 0.20
    mr.inputs["From Max"].default_value = 0.96
    mr.inputs["To Min"].default_value = max(0.0, 1.0 - ao_mix)
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Blue"], mr.inputs["Value"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.location = (40, 180)
    mix.inputs["A"].default_value = hex_rgba(crease_hex)
    mix.inputs["B"].default_value = hex_rgba(base_hex)
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec_ior
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen_weight
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.58
    if "Sheen Tint" in bsdf.inputs:
        bsdf.inputs["Sheen Tint"].default_value = hex_rgba(sheen_tint_hex)
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss_weight
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = sss_scale

    # Fine longitudinal petal vein normal relief
    n_img = _load_normal_img()
    if n_img is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-740, -220)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-560, -220)
        mp.inputs["Scale"].default_value = (normal_scale, normal_scale, 1.0)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-320, -220)
        tex.image = n_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.location = (-20, -220)
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_v32_materials() -> dict[str, bpy.types.Material]:
    return {
        # Ruby Spider Lily — deep velvety crimson, NO coral plastic sheen!
        "MAT_Ruby_Deep": make_velvet_botanical_mat(
            "MAT_Ruby_Deep", "#6E0B11", "#260306", roughness=0.76, spec_ior=0.20,
            metallic=0.0, sheen_weight=0.38, sheen_tint_hex="#B82930", sss_weight=0.14, sss_scale=0.008, ao_mix=0.58, normal_strength=0.32,
        ),
        "MAT_Ruby_ScarletTip": make_velvet_botanical_mat(
            "MAT_Ruby_ScarletTip", "#9E1418", "#3B0609", roughness=0.72, spec_ior=0.22,
            metallic=0.0, sheen_weight=0.36, sheen_tint_hex="#D23C3A", sss_weight=0.18, sss_scale=0.009, ao_mix=0.52, normal_strength=0.30,
        ),
        "MAT_Ruby_CenterMaroon": make_velvet_botanical_mat(
            "MAT_Ruby_CenterMaroon", "#380508", "#150102", roughness=0.84, spec_ior=0.15,
            metallic=0.0, sheen_weight=0.22, sheen_tint_hex="#6A1016", sss_weight=0.06, sss_scale=0.005, ao_mix=0.60, normal_strength=0.22,
        ),
        "MAT_Ruby_Stamen": make_velvet_botanical_mat(
            "MAT_Ruby_Stamen", "#8A1016", "#300407", roughness=0.70, spec_ior=0.22,
            metallic=0.0, sheen_weight=0.30, sheen_tint_hex="#C42830", sss_weight=0.16, sss_scale=0.004, ao_mix=0.45, normal_strength=0.18,
        ),
        "MAT_Ruby_Anther": make_velvet_botanical_mat(
            "MAT_Ruby_Anther", "#8C5B22", "#3A2209", roughness=0.86, spec_ior=0.14,
            metallic=0.0, sheen_weight=0.28, sheen_tint_hex="#C99A58", sss_weight=0.06, sss_scale=0.003, ao_mix=0.50, normal_strength=0.24,
        ),
        # Pearl-White Garden Rose — warm ivory max ~0.76 luminance, 55% crease AO, velvety petals!
        "MAT_Rose_Ivory": make_velvet_botanical_mat(
            "MAT_Rose_Ivory", "#C8C0B4", "#6E675E", roughness=0.78, spec_ior=0.18,
            metallic=0.0, sheen_weight=0.28, sheen_tint_hex="#E2DAD0", sss_weight=0.14, sss_scale=0.007, ao_mix=0.58, normal_strength=0.26,
        ),
        "MAT_Rose_OuterCream": make_velvet_botanical_mat(
            "MAT_Rose_OuterCream", "#CFC8BC", "#787066", roughness=0.75, spec_ior=0.19,
            metallic=0.0, sheen_weight=0.26, sheen_tint_hex="#E8E1D6", sss_weight=0.16, sss_scale=0.007, ao_mix=0.54, normal_strength=0.26,
        ),
        "MAT_Rose_InnerBlush": make_velvet_botanical_mat(
            "MAT_Rose_InnerBlush", "#B2A89C", "#595249", roughness=0.82, spec_ior=0.16,
            metallic=0.0, sheen_weight=0.24, sheen_tint_hex="#CFC6BA", sss_weight=0.10, sss_scale=0.006, ao_mix=0.62, normal_strength=0.22,
        ),
        "MAT_Rose_CoreShadow": make_velvet_botanical_mat(
            "MAT_Rose_CoreShadow", "#7D746A", "#38322D", roughness=0.88, spec_ior=0.12,
            metallic=0.0, sheen_weight=0.16, sheen_tint_hex="#9E9489", sss_weight=0.05, sss_scale=0.004, ao_mix=0.65, normal_strength=0.18,
        ),
        # Amber / Golden Iris — organic botanical ochre & espresso, NO chrome rings!
        "MAT_Iris_Amber": make_velvet_botanical_mat(
            "MAT_Iris_Amber", "#A86618", "#3D1F06", roughness=0.62, spec_ior=0.28,
            metallic=0.04, sheen_weight=0.28, sheen_tint_hex="#D9983A", sss_weight=0.14, sss_scale=0.006, ao_mix=0.56, normal_strength=0.30,
        ),
        "MAT_Iris_OchreGold": make_velvet_botanical_mat(
            "MAT_Iris_OchreGold", "#C48A2E", "#52320B", roughness=0.58, spec_ior=0.30,
            metallic=0.10, sheen_weight=0.26, sheen_tint_hex="#E8BE64", sss_weight=0.10, sss_scale=0.005, ao_mix=0.52, normal_strength=0.28,
        ),
        "MAT_Iris_CopperPetal": make_velvet_botanical_mat(
            "MAT_Iris_CopperPetal", "#8A471E", "#301507", roughness=0.66, spec_ior=0.26,
            metallic=0.06, sheen_weight=0.26, sheen_tint_hex="#C47846", sss_weight=0.12, sss_scale=0.005, ao_mix=0.58, normal_strength=0.30,
        ),
        "MAT_Iris_Espresso": make_velvet_botanical_mat(
            "MAT_Iris_Espresso", "#2D160B", "#110703", roughness=0.80, spec_ior=0.16,
            metallic=0.0, sheen_weight=0.16, sheen_tint_hex="#5A331C", sss_weight=0.03, sss_scale=0.003, ao_mix=0.62, normal_strength=0.20,
        ),
    }


def bake_v32_vertex_colors(obj: bpy.types.Object, fam: str, fam_amp: float) -> None:
    """Pack V3.2 Color (RGBA): R=flex, G=tier/phase, B=geometric crevice AO, A=family amp."""
    me = obj.data
    while len(me.color_attributes) > 0:
        me.color_attributes.remove(me.color_attributes[0])
    ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")

    verts = me.vertices
    n_verts = len(verts)
    if n_verts == 0:
        return

    dists = [v.co.length for v in verts]
    d_max = max(1e-5, max(dists))
    xy_max = max(1e-5, max(math.hypot(v.co.x, v.co.y) for v in verts))
    zs = [v.co.z for v in verts]
    z_min, z_max = min(zs), max(zs)
    z_span = max(1e-5, z_max - z_min)

    # Compute fast, clean per-vertex geometric crevice AO proxy:
    # Inner lower pockets / downward-or-inward-facing folds are occluded -> darker AO (0.22..1.0)
    ao_vert = [1.0] * n_verts
    for i, v in enumerate(verts):
        r_xy = math.hypot(v.co.x, v.co.y) / xy_max
        z_n = (v.co.z - z_min) / z_span
        out_dir = v.co.normalized() if v.co.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        expose_n = max(0.0, min(1.0, 0.5 + 0.5 * v.normal.dot(Vector((0.0, 0.0, 1.0)))))
        expose_rad = max(0.0, min(1.0, 0.5 + 0.5 * v.normal.dot(out_dir)))

        if fam == "rose":
            # Strong fold separation inside layered rose spiral!
            ring_ao = 0.24 + 0.76 * (r_xy ** 0.78)
            cup_ao = 0.55 + 0.45 * (z_n ** 0.65)
            ao = ring_ao * cup_ao * (0.58 + 0.42 * expose_n)
        elif fam == "ruby":
            # Maroon recessed center fading softly to open scarlet tips
            ao = (0.30 + 0.70 * (r_xy ** 0.65)) * (0.62 + 0.38 * max(expose_n, expose_rad))
        else:
            # Amber iris: dark espresso center -> radiant outer ochre petals
            ao = (0.26 + 0.74 * (r_xy ** 0.72)) * (0.60 + 0.40 * expose_n)
        ao_vert[i] = max(0.20, min(1.0, ao))

    mat_names = [m.name if m else "" for m in me.materials]
    is_filigree = "Filigree" in obj.name or "Starburst" in obj.name
    vals = [0.0] * (len(me.loops) * 4)

    for poly in me.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        if "Anther" in mname:
            tier = 1.00
        elif "Stamen" in mname:
            tier = 0.86
        elif "CoreShadow" in mname or "CenterMaroon" in mname or "Espresso" in mname:
            tier = 0.12
        elif fam == "rose":
            tier = 0.26
        elif is_filigree:
            tier = 0.68
        elif fam == "iris":
            tier = 0.46
        else:
            tier = 0.54

        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            v = verts[vi].co
            r_norm = max(0.0, min(1.0, v.length / d_max))
            if tier <= 0.14:
                flex = 0.08 * (r_norm ** 2.0)
            elif tier >= 0.80:
                flex = r_norm ** 1.15
            else:
                flex = r_norm ** 1.48
            o = li * 4
            vals[o] = max(0.0, min(1.0, flex))
            vals[o + 1] = tier
            vals[o + 2] = ao_vert[vi]
            vals[o + 3] = fam_amp

    ca.data.foreach_set("color", vals)


def add_curved_stem(bm: bmesh.types.BMesh, length: float, rad: float, mat_idx: int, curve_x: float = 0.004) -> None:
    pts = [
        Vector((0.0, 0.0, -0.002)),
        Vector((curve_x * 0.4, 0.0, -length * 0.42)),
        Vector((curve_x, 0.0, -length)),
    ]
    rads = [rad * 1.15, rad * 0.92, rad * 0.72]
    build_curved_tube_bmesh(bm, pts, rads, radial_segs=8, mat_index=mat_idx)


def build_spider_lily_variant(
    name: str,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int,
    petal_len: float,
    petal_w: float,
    recurve: float,
    wave_amp: float,
    stamen_len: float,
    stamen_spread: float,
    stem_len: float = 0.022,
    petal_count: int = 6,
    stamen_count: int = 6,
) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [
        mats["MAT_Ruby_Deep"],         # 0
        mats["MAT_Ruby_ScarletTip"],   # 1
        mats["MAT_Ruby_CenterMaroon"], # 2
        mats["MAT_Ruby_Stamen"],       # 3
        mats["MAT_Ruby_Anther"],       # 4
    ]
    bm = bmesh.new()
    _add_receptacle(bm, radius=0.0052, height=0.011, mat_idx=2)
    add_curved_stem(bm, stem_len, 0.0018, mat_idx=2, curve_x=rng.uniform(-0.004, 0.004))

    for k in range(petal_count):
        ang = (2.0 * math.pi * k / petal_count) + rng.uniform(-0.11, 0.11)
        ph = rng.uniform(0.0, math.tau)
        em, eh = _make_spider_petal_funcs(
            length=petal_len * rng.uniform(0.90, 1.12),
            max_width=petal_w * rng.uniform(0.90, 1.10),
            recurve_deg=recurve + rng.uniform(-14.0, 16.0),
            lift_z=rng.uniform(0.06, 0.16),
            wave_amp=wave_amp * rng.uniform(0.85, 1.25),
            wave_freq=rng.uniform(3.2, 4.8),
            twist_deg=rng.uniform(-22.0, 22.0),
            base_thick=0.0014,
            tip_thick=0.00046,
            phase=ph,
        )
        m_idx = 1 if (k % 2 == 0) else 0
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0022, 0.0, 0.0005))
        build_thick_petal_bmesh(bm, 24, 9, em, eh, mat_index=m_idx, xform=xf)

    for s in range(stamen_count):
        ang = (2.0 * math.pi * (s + 0.35) / stamen_count) + rng.uniform(-0.18, 0.18)
        _add_stamen_with_anther(
            bm,
            angle=ang,
            length=stamen_len * rng.uniform(0.84, 1.18),
            spread_r=stamen_spread * rng.uniform(0.82, 1.20),
            arch_height=rng.uniform(0.004, 0.011),
            base_rad=0.00062,
            tip_rad=0.00030,
            curl_tip=rng.uniform(0.006, 0.013),
            lat_jitter=rng.uniform(-0.005, 0.005),
            fil_mat_idx=3,
            anther_mat_idx=4,
            anther_len=0.0050,
            anther_rad=0.00135,
        )

    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v32_vertex_colors(obj, "ruby", 1.00)
    return obj


def build_rose_v32(
    name: str,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int,
    rings_spec: list[tuple[int, float, float, float, float, float, int]],
    outer_scale: float = 1.0,
) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [
        mats["MAT_Rose_Ivory"],       # 0
        mats["MAT_Rose_OuterCream"],  # 1
        mats["MAT_Rose_InnerBlush"],  # 2
        mats["MAT_Rose_CoreShadow"],  # 3
    ]
    bm = bmesh.new()
    _add_rose_center_bud(bm, radius=0.0055 * outer_scale, mat_idx=3)
    add_curved_stem(bm, 0.014 * outer_scale, 0.0022 * outer_scale, mat_idx=3, curve_x=rng.uniform(-0.002, 0.002))

    golden = math.radians(137.508)
    petal_idx = 0
    for r_i, (cnt, base_r, h, w, tilt, lcurl, m_idx) in enumerate(rings_spec):
        for k in range(cnt):
            ang = petal_idx * golden + rng.uniform(-0.14, 0.14)
            ph = rng.uniform(0.0, math.tau)
            em, eh = _make_rose_petal_funcs(
                height=h * outer_scale * rng.uniform(0.93, 1.08),
                width=w * outer_scale * rng.uniform(0.92, 1.09),
                tilt_deg=tilt + rng.uniform(-4.5, 5.5),
                cup_depth=(0.0058 + 0.0024 * r_i) * outer_scale,
                lip_curl=lcurl * rng.uniform(0.85, 1.22),
                edge_wave=(0.0006 + 0.0007 * r_i) * outer_scale,
                phase=ph,
                base_thick=0.0013 * outer_scale,
                tip_thick=0.00044 * outer_scale,
                asym=rng.uniform(-0.85, 0.85),
            )
            rb = (base_r + 0.0018 + 0.0024 * (k / max(1, cnt))) * outer_scale * rng.uniform(0.96, 1.04)
            zb = -0.0020 * r_i * outer_scale + rng.uniform(-0.0003, 0.0003)
            roll = math.radians(rng.uniform(-3.2, 3.2))
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((rb, 0.0, zb)) @ Matrix.Rotation(roll, 4, "X")
            chosen_m = m_idx
            if r_i >= 2 and rng.random() < 0.25:
                chosen_m = 1 if m_idx == 0 else 0
            build_thick_petal_bmesh(bm, 14, 12, em, eh, mat_index=chosen_m, xform=xf)
            petal_idx += 1

    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v32_vertex_colors(obj, "rose", 0.22)
    return obj


def build_iris_variant(
    name: str,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int,
    tiers: list[tuple[int, float, float, float, float, float, int]],
    n_filaments: int = 10,
    fil_len: float = 0.014,
    center_r: float = 0.0046,
) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [
        mats["MAT_Iris_Amber"],       # 0
        mats["MAT_Iris_OchreGold"],   # 1
        mats["MAT_Iris_CopperPetal"], # 2
        mats["MAT_Iris_Espresso"],    # 3
    ]
    bm = bmesh.new()
    _add_jewel_center(bm, center_r, mat_idx=3, gold_idx=1)

    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2.0 * math.pi * (k + 0.5 * (ti % 2)) / cnt + rng.uniform(-0.09, 0.09)
            em, eh = _make_fluted_lance_funcs(
                length=plen * rng.uniform(0.90, 1.12),
                max_width=pw * rng.uniform(0.90, 1.10),
                arch_deg=adeg + rng.uniform(-7.0, 7.0),
                lift_z=0.06, flute_depth=pw * 0.24,
                base_thick=0.00145, tip_thick=0.00040,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro, 0.0, zoff))
            build_thick_petal_bmesh(bm, 16, 7, em, eh, mat_index=midx, xform=xf)

    for f in range(n_filaments):
        ang = 2.0 * math.pi * f / max(1, n_filaments) + rng.uniform(-0.18, 0.18)
        _add_gold_filament_with_bead(
            bm, angle=ang, length=fil_len * rng.uniform(0.82, 1.20),
            spread=fil_len * rng.uniform(0.55, 0.85), mat_idx=1, tip_idx=0,
        )
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v32_vertex_colors(obj, "iris", 0.34)
    return obj


def build_iris_starburst_v32(name: str, mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    mat_list = [mats["MAT_Iris_Amber"], mats["MAT_Iris_OchreGold"], mats["MAT_Iris_CopperPetal"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    em_c, eh_c = _make_fluted_lance_funcs(0.036, 0.0072, arch_deg=34.0, lift_z=0.05, flute_depth=0.0020, base_thick=0.0015, tip_thick=0.00034)
    build_thick_petal_bmesh(bm, 18, 7, em_c, eh_c, mat_index=1, xform=Matrix.Translation((0.0, 0.0, 0.0022)))
    for side in (-1.0, 1.0):
        em_s, eh_s = _make_fluted_lance_funcs(0.029, 0.0064, arch_deg=44.0, lift_z=0.03, flute_depth=0.0017, base_thick=0.00135, tip_thick=0.00036)
        xf = Matrix.Rotation(math.radians(side * 16.5), 4, "Z") @ Matrix.Translation((0.0015, 0.0, 0.0008))
        build_thick_petal_bmesh(bm, 16, 7, em_s, eh_s, mat_index=0, xform=xf)
        _add_gold_filament_with_bead(bm, angle=math.radians(side * 9.5), length=0.015, spread=0.026, mat_idx=1, tip_idx=0)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v32_vertex_colors(obj, "iris", 0.34)
    return obj


def build_iris_filigree_v32(name: str, mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    mat_list = [mats["MAT_Iris_Amber"], mats["MAT_Iris_OchreGold"], mats["MAT_Iris_CopperPetal"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    for s in (-1.0, 0.0, 1.0):
        ang = math.radians(s * 12.0)
        _add_gold_filament_with_bead(bm, angle=ang, length=0.022 if s == 0 else 0.018, spread=0.034 if s == 0 else 0.027, mat_idx=1 if s != 0 else 2, tip_idx=0)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v32_vertex_colors(obj, "iris", 0.34)
    return obj


def setup_proto_render_rig(col: bpy.types.Collection) -> None:
    # 5500 K warm-neutral key (~45° off axis), 8200 K subtle cool fill, warm rim backlight
    make_area_light("KEY_Warm", (0.14, -0.10, 0.16), (0.0, 0.0, 0.015), energy=0.95, color=hex_rgba("#FFF4E6")[:3], size=0.14, col=col)
    make_area_light("FILL_Cool", (-0.15, 0.06, 0.08), (0.0, 0.0, 0.015), energy=0.28, color=hex_rgba("#DCE8FF")[:3], size=0.18, col=col)
    make_area_light("RIM_BackWarm", (0.02, 0.14, -0.11), (0.0, 0.0, 0.015), energy=1.10, color=hex_rgba("#FFD2BC")[:3], size=0.16, col=col)


def render_approval_suite(scene: bpy.types.Scene, prefix: str, target_pt: Vector, dist: float, cam_col: bpy.types.Collection) -> None:
    views = [
        ("front",        (target_pt.x, target_pt.y, target_pt.z + dist),                   target_pt, 55.0),
        ("side",         (target_pt.x + dist * 1.05, target_pt.y, target_pt.z + 0.01),     target_pt, 55.0),
        ("three_quarter",(target_pt.x + dist * 0.65, target_pt.y - dist * 0.45, target_pt.z + dist * 0.65), target_pt, 55.0),
        ("macro",        (target_pt.x + dist * 0.18, target_pt.y - dist * 0.14, target_pt.z + dist * 0.56), target_pt + Vector((0.0, 0.0, 0.004)), 85.0),
        ("backlit",      (target_pt.x - dist * 0.35, target_pt.y - dist * 0.68, target_pt.z + dist * 0.52), target_pt, 60.0),
    ]
    for vname, loc, tgt, lens in views:
        cam = make_camera_y_up(f"CAM_{prefix}_{vname}", loc, tgt, lens=lens, col=cam_col)
        scene.camera = cam
        scene.render.filepath = str(REND_DIR / f"{prefix}_{vname}.png")
        bpy.ops.render.render(write_still=True)


def build_and_save_ruby() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=48, width=768, height=768)
    col = new_collection("PROTOTYPES_RUBY_V32")
    light_col = new_collection("LIGHTS")
    cam_col = new_collection("CAMERAS")
    mats = build_v32_materials()

    hero_open = build_spider_lily_variant("SM_RubySpiderLily_Hero_Open", mats, col, 101, 0.044, 0.0076, 125.0, 0.0022, 0.056, 0.036, 0.024)
    build_spider_lily_variant("SM_RubySpiderLily_Hero_Curled", mats, col, 102, 0.041, 0.0070, 152.0, 0.0026, 0.052, 0.033, 0.022)
    build_spider_lily_variant("SM_RubySpiderLily_Medium_Arch", mats, col, 103, 0.031, 0.0058, 118.0, 0.0018, 0.038, 0.025, 0.018)
    build_spider_lily_variant("SM_RubySpiderLily_Compact_Rosette", mats, col, 104, 0.024, 0.0054, 96.0, 0.0014, 0.026, 0.018, 0.014)
    build_spider_lily_variant("SM_RubySpiderLily_Delicate_Bud", mats, col, 105, 0.020, 0.0046, 72.0, 0.0011, 0.024, 0.013, 0.014, petal_count=5, stamen_count=4)

    for obj in col.objects:
        obj.hide_render = (obj != hero_open)
    setup_proto_render_rig(light_col)
    render_approval_suite(scene, "v32_ruby_lily", Vector((0.0, 0.0, 0.022)), 0.145, cam_col)
    for obj in col.objects:
        obj.hide_render = False
    out_blend = PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v32.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"SAVED {out_blend}")


def build_and_save_rose() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=48, width=768, height=768)
    col = new_collection("PROTOTYPES_ROSE_V32")
    light_col = new_collection("LIGHTS")
    cam_col = new_collection("CAMERAS")
    mats = build_v32_materials()

    hero_a = build_rose_v32("SM_PearlGardenRose_Full_A", mats, col, 201, [
        (5, 0.0028, 0.019, 0.0155, 8.0, 0.14, 3),
        (7, 0.0056, 0.022, 0.0215, 19.0, 0.24, 2),
        (9, 0.0094, 0.025, 0.0270, 34.0, 0.36, 0),
        (11, 0.0138, 0.028, 0.0320, 50.0, 0.46, 1),
    ], 1.00)
    build_rose_v32("SM_PearlGardenRose_Full_B", mats, col, 202, [
        (6, 0.0030, 0.020, 0.0160, 9.0, 0.16, 3),
        (8, 0.0062, 0.023, 0.0220, 22.0, 0.26, 2),
        (10, 0.0102, 0.026, 0.0275, 38.0, 0.38, 0),
        (12, 0.0146, 0.029, 0.0325, 53.0, 0.48, 1),
    ], 1.04)
    build_rose_v32("SM_PearlGardenRose_Cupped_C", mats, col, 203, [
        (5, 0.0026, 0.018, 0.0150, 7.0, 0.12, 3),
        (7, 0.0054, 0.021, 0.0205, 16.0, 0.20, 2),
        (8, 0.0090, 0.024, 0.0255, 29.0, 0.30, 0),
        (10, 0.0128, 0.026, 0.0295, 42.0, 0.38, 1),
    ], 0.94)
    build_rose_v32("SM_PearlGardenRose_Crystal_D", mats, col, 204, [
        (5, 0.0028, 0.019, 0.0155, 10.0, 0.16, 3),
        (7, 0.0058, 0.022, 0.0210, 24.0, 0.28, 0),
        (9, 0.0098, 0.026, 0.0280, 41.0, 0.40, 1),
        (11, 0.0140, 0.028, 0.0315, 55.0, 0.50, 0),
    ], 0.98)
    build_rose_v32("SM_PearlGardenRose_Bud_Small", mats, col, 205, [
        (5, 0.0020, 0.015, 0.0125, 6.0, 0.08, 3),
        (6, 0.0040, 0.017, 0.0160, 14.0, 0.14, 2),
        (7, 0.0064, 0.019, 0.0195, 23.0, 0.20, 0),
    ], 0.72)

    for obj in col.objects:
        obj.hide_render = (obj != hero_a)
    setup_proto_render_rig(light_col)
    render_approval_suite(scene, "v32_pearl_rose", Vector((0.0, 0.0, 0.013)), 0.125, cam_col)
    for obj in col.objects:
        obj.hide_render = False
    out_blend = PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v32.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"SAVED {out_blend}")


def build_and_save_iris() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=48, width=768, height=768)
    col = new_collection("PROTOTYPES_IRIS_V32")
    light_col = new_collection("LIGHTS")
    cam_col = new_collection("CAMERAS")
    mats = build_v32_materials()

    hero_a = build_iris_variant("SM_Iris_AmberChrysanthemum_A", mats, col, 301, [
        (8, 0.0030, 0.014, 0.0048, 22.0, 0.0025, 1),
        (12, 0.0042, 0.020, 0.0056, 36.0, 0.0010, 0),
        (14, 0.0054, 0.023, 0.0052, 48.0, -0.0005, 2),
    ], n_filaments=10, fil_len=0.016)
    build_iris_variant("SM_Iris_AmberOrnamental_B", mats, col, 302, [
        (7, 0.0028, 0.013, 0.0044, 24.0, 0.0020, 1),
        (10, 0.0040, 0.018, 0.0052, 38.0, 0.0005, 0),
        (12, 0.0050, 0.021, 0.0048, 50.0, -0.0006, 2),
    ], n_filaments=8, fil_len=0.014)
    build_iris_variant("SM_Iris_BronzeRosette_Outer", mats, col, 303, [
        (6, 0.0025, 0.012, 0.0045, 26.0, 0.0018, 0),
        (9, 0.0036, 0.016, 0.0052, 40.0, 0.0004, 2),
        (11, 0.0046, 0.019, 0.0048, 52.0, -0.0006, 3),
    ], n_filaments=6, fil_len=0.012)
    build_iris_starburst_v32("SM_Iris_GoldenStarburst_Cluster", mats, col)
    build_iris_filigree_v32("SM_Iris_RadialFiligree_Sprig", mats, col)

    for obj in col.objects:
        obj.hide_render = (obj != hero_a)
    setup_proto_render_rig(light_col)
    render_approval_suite(scene, "v32_amber_iris", Vector((0.0, 0.0, 0.008)), 0.088, cam_col)
    for obj in col.objects:
        obj.hide_render = False
    out_blend = PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v32.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"SAVED {out_blend}")


def main() -> None:
    build_and_save_ruby()
    build_and_save_rose()
    build_and_save_iris()
    print("=== V3.2 PROTOTYPE LABORATORY COMPLETE ===")


if __name__ == "__main__":
    main()
