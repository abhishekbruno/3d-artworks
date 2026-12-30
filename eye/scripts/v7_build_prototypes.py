"""V7 Steps 3–6: 26 Genuinely Distinct Botanical Prototypes (Blender 5.3.1 / Cycles OptiX).

  13 Ruby Spider Lily variants: 3 Hero + 5 Medium + 5 Supporting (02_BOTANICAL_PROTOTYPES\\Ruby_Spider_Lily\\ruby_spider_lily_v7.blend)
   4 Pearl Garden Rose variants: 24–34 individual petals each (02_BOTANICAL_PROTOTYPES\\Pearl_Garden_Rose\\pearl_garden_rose_v7.blend)
   9 Golden Botanical Iris variants across 3 organic depth layers — ZERO spiky V-sawtooth teeth!
     (02_BOTANICAL_PROTOTYPES\\Amber_Ornamental_Flower\\amber_iris_v7.blend)
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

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
from build_proto_spider_lily import _add_receptacle, _make_spider_petal_funcs
from build_proto_amber_iris import _add_gold_filament_with_bead, _add_jewel_center
from v6_build_prototypes import (
    _add_smooth_bilobed_anther,
    _add_v6_stamen,
    _smooth_rose_petal_funcs,
    _soft_organic_petal,
    add_curved_stem,
    bake_v6_vertex_colors,
    make_v6_mat,
)

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
REND_DIR = ROOT / "09_VALIDATION" / "v7_prototypes"
REND_DIR.mkdir(parents=True, exist_ok=True)


def build_v7_materials() -> dict[str, bpy.types.Material]:
    return {
        # Ruby Spider Lily: deep ruby-crimson velvet + rich scarlet tips (zero coral-pink blowout!)
        "MAT_Ruby_Deep": make_v6_mat("MAT_Ruby_Deep", "#6C0910", "#210205", 0.76, 0.18, 0.0, 0.34, "#B8242C", 0.12, 0.008, 0.56, 0.14),
        "MAT_Ruby_ScarletTip": make_v6_mat("MAT_Ruby_ScarletTip", "#961218", "#340508", 0.72, 0.20, 0.0, 0.34, "#CC3230", 0.14, 0.009, 0.48, 0.14),
        "MAT_Ruby_CenterMaroon": make_v6_mat("MAT_Ruby_CenterMaroon", "#300407", "#0F0102", 0.86, 0.12, 0.0, 0.18, "#5C0C12", 0.05, 0.005, 0.58, 0.10),
        "MAT_Ruby_Stamen": make_v6_mat("MAT_Ruby_Stamen", "#8A1016", "#2E0306", 0.68, 0.22, 0.0, 0.28, "#BA242C", 0.14, 0.004, 0.42, 0.09),
        "MAT_Ruby_Anther": make_v6_mat("MAT_Ruby_Anther", "#9C6622", "#3E2207", 0.84, 0.14, 0.0, 0.24, "#C8944C", 0.05, 0.003, 0.44, 0.10),

        # Pearl Garden Rose: champagne-ivory inner blush -> luminous creamy pearl outer
        "MAT_Rose_Ivory": make_v6_mat("MAT_Rose_Ivory", "#E0DAD0", "#9A9288", 0.74, 0.18, 0.0, 0.28, "#F0EAE0", 0.16, 0.007, 0.42, 0.10),
        "MAT_Rose_OuterCream": make_v6_mat("MAT_Rose_OuterCream", "#E4DED4", "#A49C90", 0.72, 0.19, 0.0, 0.28, "#F4EFE6", 0.18, 0.007, 0.38, 0.10),
        "MAT_Rose_InnerBlush": make_v6_mat("MAT_Rose_InnerBlush", "#CEC5B8", "#8D857A", 0.78, 0.16, 0.0, 0.24, "#E0D9CE", 0.12, 0.006, 0.42, 0.09),
        "MAT_Rose_CoreShadow": make_v6_mat("MAT_Rose_CoreShadow", "#BEB4A6", "#80786E", 0.80, 0.14, 0.0, 0.20, "#D2CAC0", 0.08, 0.005, 0.40, 0.08),

        # Golden Botanical Iris: rich burnished gold (0.42), deep honey amber (0.56), dark velvet bronze (0.72) — zero pale peach!
        "MAT_Iris_SatinGold": make_v6_mat("MAT_Iris_SatinGold", "#9E6210", "#381E04", 0.42, 0.34, 0.24, 0.20, "#D8A438", 0.06, 0.004, 0.54, 0.14),
        "MAT_Iris_HoneyAmber": make_v6_mat("MAT_Iris_HoneyAmber", "#743606", "#240F02", 0.56, 0.24, 0.06, 0.24, "#B86E1E", 0.08, 0.005, 0.58, 0.16),
        "MAT_Iris_VelvetBronze": make_v6_mat("MAT_Iris_VelvetBronze", "#441B07", "#140601", 0.72, 0.18, 0.05, 0.20, "#84441F", 0.06, 0.004, 0.64, 0.16),
        "MAT_Iris_Espresso": make_v6_mat("MAT_Iris_Espresso", "#1B0B03", "#070201", 0.86, 0.10, 0.0, 0.10, "#3A1C0E", 0.02, 0.003, 0.66, 0.10),
    }


def _build_lily(
    name: str, mats: dict, col: bpy.types.Collection, seed: int, D: float,
    plen_r: float, pw_r: float, recurve: float, lift_z: float, wave_amp: float,
    twist_rng: float, stamen_r: float, spread_r: float, stamen_cnt: int,
    u_seg: int, v_seg: int, fam_amp: float,
) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    _add_receptacle(bm, radius=0.056 * D, height=0.11 * D, mat_idx=2)
    add_curved_stem(bm, 0.28 * D, 0.022 * D, mat_idx=2, cx=rng.uniform(-0.04, 0.04) * D)
    for k in range(6):
        ang = (2.0 * math.pi * k / 6.0) + rng.uniform(-0.15, 0.15)
        em, eh = _make_spider_petal_funcs(
            length=D * plen_r * rng.uniform(0.88, 1.13),
            max_width=D * pw_r * rng.uniform(0.88, 1.14),
            recurve_deg=recurve + rng.uniform(-16.0, 18.0),
            lift_z=lift_z + rng.uniform(-0.03, 0.04),
            wave_amp=D * wave_amp * rng.uniform(0.82, 1.25),
            wave_freq=rng.uniform(3.2, 4.8),
            twist_deg=rng.uniform(-twist_rng, twist_rng),
            base_thick=D * 0.013, tip_thick=D * 0.006, phase=rng.uniform(0.0, math.tau),
        )
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.024 * D, 0.0, 0.006 * D))
        build_thick_petal_bmesh(bm, u_seg, v_seg, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)
    for s in range(stamen_cnt):
        ang = (2.0 * math.pi * (s + 0.35) / max(1, stamen_cnt)) + rng.uniform(-0.20, 0.20)
        _add_v6_stamen(
            bm, angle=ang,
            length=D * stamen_r * rng.uniform(0.84, 1.16),
            spread_r=D * spread_r * rng.uniform(0.82, 1.18),
            arch_height=D * rng.uniform(0.09, 0.16),
            base_rad=D * 0.0070, tip_rad=D * 0.0032,
            curl_tip=D * rng.uniform(0.085, 0.155),
            lat_jitter=D * rng.uniform(-0.065, 0.065),
            fil_mat_idx=3, anther_mat_idx=4,
            anther_len=D * rng.uniform(0.042, 0.056), anther_rad=D * 0.014,
        )
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "ruby", fam_amp)
    return obj


def _build_support_lily(name: str, mats: dict, col: bpy.types.Collection, seed: int, mode: str) -> bpy.types.Object:
    """5 genuinely distinct supporting variants (buds, 2-blossom sprig, cup, micro) w/ tucked short stamens."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    if mode == "sprig2":
        blossoms = [(Vector((-0.006, -0.002, 0.002)), 0.019, 6, 0.10, -0.08, 92.0), (Vector((0.011, 0.006, -0.002)), 0.014, 5, -0.16, 0.12, 78.0)]
    elif mode == "bud_tight":
        blossoms = [(Vector((0, 0, 0.002)), 0.017, 5, 0.0, 0.0, 56.0)]
    elif mode == "bud_half":
        blossoms = [(Vector((0, 0, 0.002)), 0.019, 6, 0.06, -0.04, 72.0)]
    elif mode == "cup_wide":
        blossoms = [(Vector((0, 0, 0.001)), 0.021, 6, 0.0, 0.0, 88.0)]
    else:  # micro
        blossoms = [(Vector((0, 0, 0.001)), 0.015, 5, 0.05, 0.05, 102.0)]

    for off, plen, pcnt, rx, ry, arch in blossoms:
        xf_root = Matrix.Translation(off) @ Euler((rx, ry, rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
        build_curved_tube_bmesh(bm, [xf_root @ Vector((0, 0, -0.005)), xf_root @ Vector((0, 0, 0.002))], [0.0022, 0.0034], radial_segs=7, mat_index=2)
        for k in range(pcnt):
            ang = 2 * math.pi * k / pcnt + rng.uniform(-0.18, 0.18)
            em, eh = _soft_organic_petal(
                plen * rng.uniform(0.86, 1.16), plen * rng.uniform(0.30, 0.40),
                arch_deg=arch + rng.uniform(-12.0, 14.0), cup_depth=0.0020, tip_point=0.68,
                base_t=0.0012, tip_t=0.00042, wave=0.0008, phase=rng.uniform(0, math.tau),
            )
            xf = xf_root @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0016, 0.0, 0.0007))
            build_thick_petal_bmesh(bm, 14, 6, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)
        for s in range(3):
            sa = 2 * math.pi * s / 3.0 + rng.uniform(-0.28, 0.28)
            sp = [xf_root @ Vector((0, 0, 0.001)), xf_root @ Vector((math.cos(sa) * 0.0055, math.sin(sa) * 0.0055, 0.0072))]
            build_curved_tube_bmesh(bm, sp, [0.00046, 0.00026], radial_segs=6, mat_index=3)
            tang = (sp[-1] - sp[0]).normalized()
            perp = Vector((-math.sin(sa), math.cos(sa), 0.0))
            _add_smooth_bilobed_anther(bm, sp[-1], tang, perp, 0.0017, 0.00058, 4)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "ruby", 0.58)
    return obj


def _build_rose_v7(name: str, mats: dict, col: bpy.types.Collection, seed: int, rings_spec: list, outer_scale: float) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Rose_Ivory"], mats["MAT_Rose_OuterCream"], mats["MAT_Rose_InnerBlush"], mats["MAT_Rose_CoreShadow"]]
    bm = bmesh.new()
    pts = [Vector((0, 0, -0.002 * outer_scale)), Vector((0, 0, 0.003 * outer_scale)), Vector((0, 0, 0.007 * outer_scale))]
    build_curved_tube_bmesh(bm, pts, [0.0068 * outer_scale, 0.0052 * outer_scale, 0.0018 * outer_scale], radial_segs=10, mat_index=3)
    add_curved_stem(bm, 0.011 * outer_scale, 0.0019 * outer_scale, mat_idx=3)
    golden = math.radians(137.508)
    pidx = 0
    for r_i, (cnt, base_r, h, w, tilt, lcurl, m_idx) in enumerate(rings_spec):
        for k in range(cnt):
            ang = pidx * golden + rng.uniform(-0.12, 0.12)
            em, eh = _smooth_rose_petal_funcs(
                height=h * outer_scale * rng.uniform(0.92, 1.09),
                width=w * outer_scale * rng.uniform(0.92, 1.09),
                tilt_deg=tilt + rng.uniform(-4.5, 5.5),
                cup_depth=(0.0056 + 0.0022 * r_i) * outer_scale,
                lip_curl=lcurl * rng.uniform(0.86, 1.18),
                edge_wave=(0.0005 + 0.0006 * r_i) * outer_scale,
                phase=rng.uniform(0.0, math.tau),
                base_thick=0.00125 * outer_scale, tip_thick=0.00046 * outer_scale,
                asym=rng.uniform(-0.75, 0.75),
            )
            rb = (base_r + 0.0016 + 0.0022 * (k / max(1, cnt))) * outer_scale
            zb = -0.0018 * r_i * outer_scale
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((rb, 0.0, zb)) @ Matrix.Rotation(math.radians(rng.uniform(-3.0, 3.0)), 4, "X")
            chosen_m = (1 if m_idx == 0 else 0) if (r_i >= 2 and rng.random() < 0.30) else m_idx
            build_thick_petal_bmesh(bm, 22, 12, em, eh, mat_index=chosen_m, xform=xf)
            pidx += 1
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "rose", 0.18)
    return obj


def _build_iris_rounded_cup(name: str, mats: dict, col: bpy.types.Collection, seed: int, petals: int, scale: float, rosette: bool = False) -> bpy.types.Object:
    """Layer 1 (0.40-0.55R): Rounded miniature golden/amber cup & rosette florets — ZERO spiky V-sawtooth teeth!"""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_SatinGold"], mats["MAT_Iris_HoneyAmber"], mats["MAT_Iris_VelvetBronze"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, 0.0032 * scale, mat_idx=3, gold_idx=0)
    tiers = (
        [(5, 0.0016, 0.0085, 0.0046, 22.0, 0.0022, 0), (8, 0.0026, 0.0115, 0.0052, 36.0, 0.0008, 1)]
        if rosette else
        [(petals, 0.0018, 0.0095, 0.0048, 28.0, 0.0018, 0), (petals + 2, 0.0026, 0.0125, 0.0046, 42.0, 0.0005, 1)]
    )
    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2 * math.pi * (k + 0.45 * ti) / cnt + rng.uniform(-0.20, 0.20)
            em, eh = _soft_organic_petal(
                plen * scale * rng.uniform(0.84, 1.18),
                pw * scale * rng.uniform(0.88, 1.16),
                adeg + rng.uniform(-8, 8), pw * scale * 0.28, 0.22,  # Truly rounded scalloped cup tip!
                0.0010 * scale, 0.00032 * scale,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro * scale, 0.0, zoff * scale))
            build_thick_petal_bmesh(bm, 12, 5, em, eh, mat_index=midx, xform=xf)
    for f in range(3):
        _add_gold_filament_with_bead(bm, angle=2 * math.pi * f / 3.0 + rng.uniform(-0.3, 0.3), length=0.008 * scale, spread=0.006 * scale, mat_idx=0, tip_idx=1)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "iris", 0.04, root_lock=True)
    return obj


def _build_iris_main(name: str, mats: dict, col: bpy.types.Collection, seed: int, scale: float, style: str) -> bpy.types.Object:
    """Layer 2 (0.55-0.88R) & Layer 3 (0.88-1.00R) rich 3-roughness-tier botanical iris blossoms."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_SatinGold"], mats["MAT_Iris_HoneyAmber"], mats["MAT_Iris_VelvetBronze"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, 0.0036 * scale, mat_idx=3, gold_idx=(0 if style in ("hero_a", "hero_b") else 2))
    if style == "hero_a":
        tiers = [(6, 0.0018, 0.0115, 0.0046, 18.0, 0.0024, 0), (9, 0.0032, 0.0175, 0.0054, 32.0, 0.0008, 1), (9, 0.0040, 0.0205, 0.0048, 46.0, -0.0006, 2)]
        fils = 5
    elif style == "hero_b":
        tiers = [(7, 0.0020, 0.0125, 0.0048, 22.0, 0.0022, 0), (10, 0.0034, 0.0185, 0.0052, 36.0, 0.0006, 1), (8, 0.0042, 0.0215, 0.0045, 50.0, -0.0006, 2)]
        fils = 4
    elif style == "elongated":
        tiers = [(7, 0.0020, 0.0195, 0.0038, 30.0, 0.0012, 1), (7, 0.0028, 0.0155, 0.0035, 22.0, 0.0020, 0)]
        fils = 3
    elif style == "bronze_heart":
        tiers = [(6, 0.0018, 0.0110, 0.0046, 20.0, 0.0020, 2), (9, 0.0030, 0.0165, 0.0050, 34.0, 0.0006, 1), (10, 0.0038, 0.0185, 0.0045, 48.0, -0.0006, 3)]
        fils = 4
    elif style == "limbal_e":
        tiers = [(6, 0.0018, 0.0105, 0.0044, 22.0, 0.0016, 1), (9, 0.0030, 0.0145, 0.0048, 36.0, 0.0004, 2), (10, 0.0038, 0.0165, 0.0044, 50.0, -0.0006, 3)]
        fils = 2
    else:  # limbal_f
        tiers = [(7, 0.0016, 0.0095, 0.0040, 24.0, 0.0014, 2), (9, 0.0028, 0.0135, 0.0044, 42.0, 0.0002, 3)]
        fils = 3
    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2 * math.pi * (k + 0.42 * (ti % 2)) / cnt + rng.uniform(-0.18, 0.18)
            em, eh = _soft_organic_petal(
                plen * scale * rng.uniform(0.82, 1.22), pw * scale * rng.uniform(0.86, 1.16),
                adeg + rng.uniform(-8, 9), pw * scale * 0.20, 0.62,
                0.00105 * scale, 0.00030 * scale,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro * scale, 0.0, zoff * scale))
            build_thick_petal_bmesh(bm, 12, 5, em, eh, mat_index=midx, xform=xf)
    for f in range(fils):
        _add_gold_filament_with_bead(bm, angle=2 * math.pi * f / max(1, fils) + rng.uniform(-0.26, 0.26), length=0.010 * scale, spread=0.008 * scale, mat_idx=0, tip_idx=1)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "iris", 0.08 if "hero" in style else 0.06, root_lock=True)
    return obj


def render_proto(scene, cl, cc, prefix: str, target_pt: Vector, dist: float, include_front: bool = False) -> None:
    make_area_light("KEY", (0.14, -0.10, 0.18), target_pt, energy=0.95, color=hex_rgba("#FFF5E8")[:3], size=0.14, col=cl)
    make_area_light("FILL", (-0.15, 0.08, 0.09), target_pt, energy=0.30, color=hex_rgba("#DCE8FF")[:3], size=0.18, col=cl)
    make_area_light("RIM", (0.02, 0.14, -0.11), target_pt, energy=1.10, color=hex_rgba("#FFD2BC")[:3], size=0.16, col=cl)
    views = [("3q", (target_pt.x + dist * 0.62, target_pt.y - dist * 0.44, target_pt.z + dist * 0.65), 58.0), ("macro", (target_pt.x + dist * 0.12, target_pt.y - dist * 0.08, target_pt.z + dist * 0.48), 96.0)]
    if include_front:
        views.insert(0, ("front", (target_pt.x, target_pt.y, target_pt.z + dist * 1.15), 55.0))
    for vname, loc, lens in views:
        scene.camera = make_camera_y_up(f"CAM_{prefix}_{vname}", loc, target_pt, lens=lens, col=cc)
        scene.render.filepath = str(REND_DIR / f"{prefix}_{vname}.png")
        bpy.ops.render.render(write_still=True)


def save_ruby_v7() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=32, width=640, height=640)
    col, cl, cc = new_collection("Ruby_V7"), new_collection("L"), new_collection("C")
    mats = build_v7_materials()
    # 3 Hero variations (gracefully arched stamens + fuller ruby petals!)
    h1 = _build_lily("SM_Ruby_Hero_Open", mats, col, 701, 0.074, 0.52, 0.112, 126, 0.09, 0.018, 18, 0.66, 0.44, 6, 24, 10, 1.00)
    h2 = _build_lily("SM_Ruby_Hero_Recurved", mats, col, 702, 0.072, 0.55, 0.106, 150, 0.08, 0.020, 22, 0.72, 0.48, 6, 24, 10, 1.00)
    h3 = _build_lily("SM_Ruby_Hero_Graceful", mats, col, 703, 0.076, 0.49, 0.126, 112, 0.12, 0.016, 14, 0.54, 0.36, 6, 24, 10, 0.95)
    # 5 Medium variations (compact graceful stamens — zero porcupine quills!)
    meds = [
        _build_lily("SM_Ruby_Med_A", mats, col, 711, 0.050, 0.50, 0.118, 108, 0.09, 0.015, 16, 0.42, 0.32, 5, 18, 7, 0.80),
        _build_lily("SM_Ruby_Med_B", mats, col, 712, 0.048, 0.48, 0.128, 122, 0.08, 0.018, 18, 0.45, 0.34, 5, 18, 7, 0.80),
        _build_lily("SM_Ruby_Med_C", mats, col, 713, 0.052, 0.52, 0.108, 132, 0.10, 0.017, 22, 0.46, 0.36, 5, 18, 7, 0.85),
        _build_lily("SM_Ruby_Med_D", mats, col, 714, 0.048, 0.46, 0.126, 98, 0.11, 0.014, 12, 0.34, 0.26, 4, 18, 7, 0.75),
        _build_lily("SM_Ruby_Med_E", mats, col, 715, 0.050, 0.50, 0.116, 138, 0.07, 0.019, 20, 0.38, 0.30, 5, 18, 7, 0.80),
    ]
    # 5 Supporting variations
    sups = [
        _build_support_lily("SM_Ruby_Sup_BudA", mats, col, 721, "bud_tight"),
        _build_support_lily("SM_Ruby_Sup_BudB", mats, col, 722, "bud_half"),
        _build_support_lily("SM_Ruby_Sup_SprigC", mats, col, 723, "sprig2"),
        _build_support_lily("SM_Ruby_Sup_CupD", mats, col, 724, "cup_wide"),
        _build_support_lily("SM_Ruby_Sup_MicroE", mats, col, 725, "micro"),
    ]
    for o in (h2, h3, *meds, *sups):
        o.hide_render = True
    render_proto(scene, cl, cc, "v7_ruby_hero", Vector((0, 0, 0.016)), 0.145, include_front=True)
    # Render 3-hero lineup
    h1.hide_render = False
    h2.hide_render = False
    h3.hide_render = False
    h1.location = Vector((-0.09, 0, 0))
    h2.location = Vector((0, 0, 0))
    h3.location = Vector((0.09, 0, 0))
    scene.render.resolution_x, scene.render.resolution_y = 960, 480
    scene.camera = make_camera_y_up("CAM_LINEUP", (0, -0.18, 0.30), (0, 0, 0.015), lens=50.0, col=cc)
    scene.render.filepath = str(REND_DIR / "v7_ruby_variants_lineup.png")
    bpy.ops.render.render(write_still=True)
    for o in (h1, h2, h3):
        o.location = Vector((0, 0, 0))
    for o in (h2, h3, *meds, *sups):
        o.hide_render = False
    out = PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v7.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"SAVED {out} (13 variants)")


def save_rose_v7() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=32, width=640, height=640)
    col, cl, cc = new_collection("Rose_V7"), new_collection("L"), new_collection("C")
    mats = build_v7_materials()
    # 34, 32, 28, 24 individual petals (exact Section 5 24-36 range!)
    ra = _build_rose_v7("SM_PearlRose_Hero_A", mats, col, 731, [(5, 0.0020, 0.019, 0.017, 13, 0.08, 3), (7, 0.0044, 0.024, 0.024, 24, 0.22, 2), (10, 0.0076, 0.029, 0.032, 39, 0.36, 0), (12, 0.0110, 0.033, 0.039, 56, 0.48, 1)], 1.00)
    rb = _build_rose_v7("SM_PearlRose_Hero_B", mats, col, 732, [(5, 0.0022, 0.019, 0.018, 14, 0.10, 3), (8, 0.0048, 0.025, 0.025, 28, 0.24, 2), (9, 0.0080, 0.030, 0.033, 44, 0.38, 0), (10, 0.0114, 0.034, 0.040, 58, 0.50, 1)], 0.95)
    rc = _build_rose_v7("SM_PearlRose_Medium_C", mats, col, 733, [(5, 0.0020, 0.018, 0.016, 12, 0.06, 3), (7, 0.0042, 0.023, 0.023, 22, 0.18, 2), (8, 0.0072, 0.027, 0.029, 36, 0.30, 0), (8, 0.0102, 0.030, 0.034, 48, 0.38, 1)], 0.80)
    rd = _build_rose_v7("SM_PearlRose_Small_D", mats, col, 734, [(4, 0.0018, 0.016, 0.014, 10, 0.06, 3), (6, 0.0038, 0.021, 0.020, 20, 0.16, 2), (7, 0.0062, 0.024, 0.025, 34, 0.26, 0), (7, 0.0088, 0.026, 0.028, 44, 0.34, 1)], 0.62)
    for o in (rb, rc, rd):
        o.hide_render = True
    render_proto(scene, cl, cc, "v7_rose_hero", Vector((0, 0, 0.012)), 0.088)
    for o in (rb, rc, rd):
        o.hide_render = False
    out = PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v7.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"SAVED {out} (4 variants, 24-34 petals)")


def save_iris_v7() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=32, width=640, height=640)
    col, cl, cc = new_collection("Iris_V7"), new_collection("L"), new_collection("C")
    mats = build_v7_materials()
    i1 = _build_iris_rounded_cup("SM_Iris_InnerCup_A", mats, col, 741, 6, 0.92, rosette=False)
    i2 = _build_iris_rounded_cup("SM_Iris_InnerCup_B", mats, col, 742, 7, 0.85, rosette=False)
    i3 = _build_iris_rounded_cup("SM_Iris_InnerRosette_C", mats, col, 743, 6, 0.96, rosette=True)
    i4 = _build_iris_main("SM_Iris_HeroGold_A", mats, col, 744, 1.00, "hero_a")
    i5 = _build_iris_main("SM_Iris_HeroGold_B", mats, col, 745, 0.92, "hero_b")
    i6 = _build_iris_main("SM_Iris_ElongatedAmber_C", mats, col, 746, 0.96, "elongated")
    i7 = _build_iris_main("SM_Iris_BronzeHeart_D", mats, col, 747, 0.94, "bronze_heart")
    i8 = _build_iris_main("SM_Iris_LimbalTrans_E", mats, col, 748, 0.92, "limbal_e")
    i9 = _build_iris_main("SM_Iris_LimbalTrans_F", mats, col, 749, 0.86, "limbal_f")
    all_i = [i1, i2, i3, i4, i5, i6, i7, i8, i9]
    for o in all_i:
        o.hide_render = True
    i1.hide_render = False
    render_proto(scene, cl, cc, "v7_iris_inner_cup", Vector((0, 0, 0.003)), 0.042)
    i1.hide_render = True
    i4.hide_render = False
    render_proto(scene, cl, cc, "v7_iris_hero_gold", Vector((0, 0, 0.004)), 0.056)
    for o in all_i:
        o.hide_render = False
    out = PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v7.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"SAVED {out} (9 variants, 3 depth layers)")


def main() -> None:
    save_ruby_v7()
    save_rose_v7()
    save_iris_v7()
    print("=== V7 PROTOTYPES COMPLETE (26 DISTINCT VARIANTS) ===")


if __name__ == "__main__":
    main()
