"""Stage 2 — Ruby Red Spider Lily (Lycoris radiata) Glass Prototypes.

Outputs:
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\ruby_spider_lily.blend
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\spider_lily_front.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\spider_lily_side.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\spider_lily_three_quarter.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\spider_lily_macro.png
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
    add_prototype_studio_lights,
    build_curved_tube_bmesh,
    build_ruby_materials,
    build_thick_petal_bmesh,
    clear_scene,
    finalize_bmesh_object,
    make_camera_y_up,
    new_collection,
    setup_cycles_optix,
)

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
REND_DIR = PROTO_DIR / "prototype_renders"
OUT_BLEND = PROTO_DIR / "ruby_spider_lily.blend"
PROTO_DIR.mkdir(parents=True, exist_ok=True)
REND_DIR.mkdir(parents=True, exist_ok=True)


def _add_receptacle(bm: bmesh.types.BMesh, radius: float, height: float, mat_idx: int) -> None:
    pts = [
        Vector((0.0, 0.0, -height * 0.85)),
        Vector((0.0, 0.0, -height * 0.35)),
        Vector((0.0, 0.0, 0.0)),
        Vector((0.0, 0.0, height * 0.30)),
    ]
    rads = [radius * 0.45, radius * 0.82, radius * 1.0, radius * 0.62]
    build_curved_tube_bmesh(bm, pts, rads, radial_segs=12, mat_index=mat_idx)


def _make_spider_petal_funcs(
    length: float,
    max_width: float,
    recurve_deg: float,
    lift_z: float,
    wave_amp: float,
    wave_freq: float,
    twist_deg: float,
    base_thick: float,
    tip_thick: float,
    phase: float,
    roll_bias: float = 0.0,
):
    recurve = math.radians(recurve_deg)
    twist = math.radians(twist_deg)
    # Pre-integrate graceful recurved centerline in local (r, z)
    steps = 32
    cr, cz = [0.0], [0.0]
    seg = length / steps
    for i in range(1, steps + 1):
        u = i / steps
        # Starts arching outward/upward, then strongly curls backward like Lycoris radiata
        ang = math.radians(26.0) - recurve * (u ** 1.48)
        cr.append(cr[-1] + math.cos(ang) * seg)
        cz.append(cz[-1] + math.sin(ang) * seg + lift_z * (1.0 - u) * seg * 2.2)

    def eval_mid(u: float, v: float) -> Vector:
        f = u * steps
        i0 = min(steps - 1, int(f))
        t = f - i0
        r = cr[i0] * (1.0 - t) + cr[i0 + 1] * t
        z = cz[i0] * (1.0 - t) + cz[i0 + 1] * t
        # Approximate centerline tangent for normal offset
        dr = cr[i0 + 1] - cr[i0]
        dz = cz[i0 + 1] - cz[i0]
        dlen = max(1e-6, math.hypot(dr, dz))
        nr, nz = -dz / dlen, dr / dlen

        # Classic narrow-strap lanceolate spider-lily profile tapering cleanly to a graceful pointed tip
        w_env = (math.sin(math.pi * (u ** 0.74)) ** 0.88) * (1.0 - 0.18 * u)
        if u > 0.72:
            t_tip = (u - 0.72) / 0.28
            w_env *= max(0.03, (1.0 - t_tip) ** 1.15)
        hw = 0.5 * max_width * (0.04 + 0.96 * w_env)

        # Crisped wavy margin strongest toward outer edges & middle-tip
        ruffle = wave_amp * math.sin(u * wave_freq * math.pi + phase) * (abs(v) ** 1.35) * math.sin(u * math.pi)
        # Concave inner keel tapering to convex recurved margin
        cup = max_width * 0.16 * (1.0 - v * v) * (1.0 - 1.7 * u)

        # Local helical twist along petal length
        tw = twist * (u ** 1.25) + roll_bias * u
        y_local = v * hw
        n_off = cup + ruffle
        # Apply twist in (y, normal) plane
        yt = y_local * math.cos(tw) - n_off * math.sin(tw)
        nt = y_local * math.sin(tw) + n_off * math.cos(tw)
        return Vector((r + nr * nt, yt, z + nz * nt))

    def eval_ht(u: float, v: float) -> float:
        # Thicker along central midrib, delicate thinner edges, tapers toward tip
        base_to_tip = base_thick * (1.0 - u) + tip_thick * u
        midrib = 1.0 + 0.38 * (1.0 - min(1.0, abs(v)) ** 1.6)
        edge_round = math.sqrt(max(0.18, 1.0 - 0.72 * (v * v)))
        return 0.5 * base_to_tip * midrib * edge_round

    return eval_mid, eval_ht


def _add_stamen_with_anther(
    bm: bmesh.types.BMesh,
    angle: float,
    length: float,
    spread_r: float,
    arch_height: float,
    base_rad: float,
    tip_rad: float,
    curl_tip: float,
    lat_jitter: float,
    fil_mat_idx: int,
    anther_mat_idx: int,
    anther_len: float = 0.0052,
    anther_rad: float = 0.00145,
) -> Vector:
    segs = 18
    pts: list[Vector] = []
    rads: list[float] = []
    ca, sa = math.cos(angle), math.sin(angle)
    tx, ty = -sa, ca
    for i in range(segs + 1):
        u = i / segs
        r = 0.0020 + spread_r * (u ** 1.12)
        z = 0.0015 + length * (u ** 0.90) + arch_height * math.sin(u * math.pi)
        # Elegant upward hook near stamen tip
        if u > 0.65:
            hk = (u - 0.65) / 0.35
            z += curl_tip * (hk ** 1.8)
            r += curl_tip * 0.45 * (hk ** 1.5)
        lat = lat_jitter * math.sin(u * math.pi * 1.15)
        pts.append(Vector((ca * r + tx * lat, sa * r + ty * lat, z)))
        rads.append(base_rad * (1.0 - u) + tip_rad * u)

    build_curved_tube_bmesh(bm, pts, rads, radial_segs=7, mat_index=fil_mat_idx)

    # Bilobed sculpted anther perched transversely on the curved tip
    tip_pt = pts[-1]
    tip_dir = (pts[-1] - pts[-2]).normalized()
    side_axis = tip_dir.cross(Vector((ca, sa, 0.0)))
    if side_axis.length < 1e-4:
        side_axis = Vector((tx, ty, 0.0))
    else:
        side_axis.normalize()
    for lobe_off in (-0.00075, 0.00075):
        center = tip_pt + tip_dir * (anther_rad * 0.55) + Vector((tx, ty, 0.0)) * lobe_off
        apts = [
            center - side_axis * (anther_len * 0.5),
            center - side_axis * (anther_len * 0.2),
            center + side_axis * (anther_len * 0.2),
            center + side_axis * (anther_len * 0.5),
        ]
        arads = [anther_rad * 0.45, anther_rad * 1.0, anther_rad * 0.98, anther_rad * 0.42]
        build_curved_tube_bmesh(bm, apts, arads, radial_segs=7, mat_index=anther_mat_idx)
    return tip_pt


def build_spider_lily_variant(
    name: str,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int,
    n_petals: int = 6,
    petal_len: float = 0.044,
    petal_w: float = 0.0095,
    recurve_deg: float = 135.0,
    lift_z: float = 0.14,
    wave_amp: float = 0.0022,
    wave_freq: float = 4.6,
    twist_deg: float = 24.0,
    stamen_count: int = 6,
    stamen_len: float = 0.040,
    stamen_spread: float = 0.030,
    petal_tiers: int = 1,
    primary_mat: str = "MAT_RubyGlass_Deep",
    secondary_mat: str = "MAT_RubyGlass_Scarlet",
) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [
        mats[primary_mat],
        mats[secondary_mat],
        mats["MAT_RubyGlass_BurgundySatin"],
        mats["MAT_RubyStamen_Filament"],
        mats["MAT_RubyAnther_Tip"],
    ]
    bm = bmesh.new()
    _add_receptacle(bm, radius=petal_w * 0.62, height=0.011, mat_idx=2)

    if petal_tiers == 1:
        for i in range(n_petals):
            ang = 2.0 * math.pi * i / n_petals + rng.uniform(-0.11, 0.11)
            pl = petal_len * rng.uniform(0.90, 1.12)
            pw = petal_w * rng.uniform(0.88, 1.14)
            rc = recurve_deg + rng.uniform(-16.0, 18.0)
            tw = twist_deg * rng.choice((-1.0, 1.0)) * rng.uniform(0.55, 1.25)
            ph = rng.uniform(0.0, math.tau)
            em, eh = _make_spider_petal_funcs(
                length=pl, max_width=pw, recurve_deg=rc, lift_z=lift_z + rng.uniform(-0.04, 0.05),
                wave_amp=wave_amp * rng.uniform(0.85, 1.25), wave_freq=wave_freq + rng.uniform(-0.5, 0.7),
                twist_deg=tw, base_thick=0.0020, tip_thick=0.00050, phase=ph,
                roll_bias=rng.uniform(-0.22, 0.22),
            )
            pitch = math.radians(rng.uniform(-6.0, 8.0))
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0032, 0.0, 0.0012)) @ Matrix.Rotation(pitch, 4, "Y")
            build_thick_petal_bmesh(bm, 26, 9, em, eh, mat_index=(0 if i % 2 == 0 else 1), xform=xf)
    else:
        # Compact 2-tier sculpted rosette (for dense crimson eyelid folds)
        for tier_idx, (cnt, r_scale, l_scale, w_scale, rc_base, z_off, mat_i) in enumerate([
            (n_petals // 2, 0.0022, 0.72, 0.92, recurve_deg * 0.62, 0.0032, 1),
            (n_petals - n_petals // 2, 0.0040, 1.00, 1.08, recurve_deg, 0.0008, 0),
        ]):
            for i in range(cnt):
                ang = 2.0 * math.pi * (i + 0.5 * tier_idx) / cnt + rng.uniform(-0.14, 0.14)
                em, eh = _make_spider_petal_funcs(
                    length=petal_len * l_scale * rng.uniform(0.90, 1.12),
                    max_width=petal_w * w_scale * rng.uniform(0.90, 1.12),
                    recurve_deg=rc_base + rng.uniform(-12.0, 14.0),
                    lift_z=lift_z + rng.uniform(-0.04, 0.06),
                    wave_amp=wave_amp * rng.uniform(0.85, 1.2),
                    wave_freq=wave_freq + rng.uniform(-0.5, 0.6),
                    twist_deg=twist_deg * rng.choice((-1.0, 1.0)) * rng.uniform(0.5, 1.1),
                    base_thick=0.0019, tip_thick=0.00048,
                    phase=rng.uniform(0.0, math.tau),
                )
                xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((r_scale, 0.0, z_off)) @ Matrix.Rotation(math.radians(-16 + tier_idx * 10), 4, "Y")
                build_thick_petal_bmesh(bm, 20, 8, em, eh, mat_index=mat_i, xform=xf)

    # Graceful projecting stamens with bilobed anthers
    for s in range(stamen_count):
        ang = 2.0 * math.pi * s / max(1, stamen_count) + rng.uniform(-0.22, 0.22)
        _add_stamen_with_anther(
            bm, angle=ang,
            length=stamen_len * rng.uniform(0.82, 1.18),
            spread_r=stamen_spread * rng.uniform(0.75, 1.25),
            arch_height=stamen_len * rng.uniform(0.08, 0.18),
            base_rad=0.00095, tip_rad=0.00038,
            curl_tip=stamen_len * rng.uniform(0.10, 0.20),
            lat_jitter=rng.uniform(-0.0055, 0.0055),
            fil_mat_idx=3, anther_mat_idx=4,
            anther_len=0.0046 if stamen_len > 0.025 else 0.0032,
            anther_rad=0.00125 if stamen_len > 0.025 else 0.00092,
        )

    # Slightly longer central pistil filament
    if stamen_count >= 5:
        _add_stamen_with_anther(
            bm, angle=rng.uniform(0.0, math.tau),
            length=stamen_len * 1.18,
            spread_r=stamen_spread * 0.42,
            arch_height=stamen_len * 0.10,
            base_rad=0.00105, tip_rad=0.00048,
            curl_tip=stamen_len * 0.12,
            lat_jitter=rng.uniform(-0.003, 0.003),
            fil_mat_idx=3, anther_mat_idx=4,
            anther_len=0.0026, anther_rad=0.0010,
        )

    return finalize_bmesh_object(name, bm, mat_list, col)


def build_hero_individual_parts(
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int = 101,
) -> bpy.types.Object:
    """Separately addressable petals, stamens, anthers, and receptacle for editing."""
    rng = random.Random(seed)
    root = bpy.data.objects.new("SM_RubySpiderLily_Hero_IndividualParts", None)
    col.objects.link(root)

    bm_rec = bmesh.new()
    _add_receptacle(bm_rec, 0.0062, 0.011, 0)
    rec = finalize_bmesh_object("SpiderLily_Receptacle", bm_rec, [mats["MAT_RubyGlass_BurgundySatin"]], col)
    rec.parent = root

    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0 + rng.uniform(-0.08, 0.08)
        em, eh = _make_spider_petal_funcs(
            length=0.045 * rng.uniform(0.93, 1.09), max_width=0.0098 * rng.uniform(0.90, 1.12),
            recurve_deg=136.0 + rng.uniform(-14.0, 16.0), lift_z=0.14,
            wave_amp=0.0023, wave_freq=4.7, twist_deg=24.0 * rng.choice((-1.0, 1.0)),
            base_thick=0.0020, tip_thick=0.00050, phase=rng.uniform(0.0, math.tau),
        )
        bm_p = bmesh.new()
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0032, 0.0, 0.0012))
        build_thick_petal_bmesh(bm_p, 26, 9, em, eh, mat_index=0, xform=xf)
        p_obj = finalize_bmesh_object(f"SpiderLily_Petal_{i+1:02d}", bm_p,
                                      [mats["MAT_RubyGlass_Deep" if i % 2 == 0 else "MAT_RubyGlass_Scarlet"]], col)
        p_obj.parent = root

    for s in range(6):
        ang = 2.0 * math.pi * s / 6.0 + rng.uniform(-0.18, 0.18)
        bm_s = bmesh.new()
        _add_stamen_with_anther(
            bm_s, angle=ang, length=0.041 * rng.uniform(0.86, 1.15),
            spread_r=0.031 * rng.uniform(0.78, 1.22), arch_height=0.0055,
            base_rad=0.00095, tip_rad=0.00038, curl_tip=0.0065,
            lat_jitter=rng.uniform(-0.0048, 0.0048), fil_mat_idx=0, anther_mat_idx=1,
        )
        s_obj = finalize_bmesh_object(f"SpiderLily_Stamen_{s+1:02d}", bm_s,
                                      [mats["MAT_RubyStamen_Filament"], mats["MAT_RubyAnther_Tip"]], col)
        s_obj.parent = root

    return root


def main() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=96, width=960, height=960)
    mats = build_ruby_materials()

    col_proto = new_collection("COL_RUBY_SPIDER_LILIES")
    col_parts = new_collection("COL_RUBY_SPIDER_LILY_PARTS")
    col_studio = new_collection("STUDIO_LIGHTING_AND_CAMERAS")

    # Build 5 distinct instancing prototypes
    hero_open = build_spider_lily_variant(
        "SM_RubySpiderLily_Hero_Open", mats, col_proto, seed=11,
        n_petals=6, petal_len=0.048, petal_w=0.0076, recurve_deg=138.0,
        stamen_count=6, stamen_len=0.044, stamen_spread=0.033,
        primary_mat="MAT_RubyGlass_Deep", secondary_mat="MAT_RubyGlass_Scarlet",
    )
    hero_curled = build_spider_lily_variant(
        "SM_RubySpiderLily_Hero_Curled", mats, col_proto, seed=23,
        n_petals=6, petal_len=0.050, petal_w=0.0072, recurve_deg=162.0,
        twist_deg=34.0, wave_amp=0.0026, wave_freq=5.4,
        stamen_count=6, stamen_len=0.046, stamen_spread=0.037,
        primary_mat="MAT_RubyGlass_Scarlet", secondary_mat="MAT_RubyGlass_BurgundySatin",
    )
    med_arch = build_spider_lily_variant(
        "SM_RubySpiderLily_Medium_Arch", mats, col_proto, seed=37,
        n_petals=6, petal_len=0.036, petal_w=0.0068, recurve_deg=122.0,
        stamen_count=6, stamen_len=0.032, stamen_spread=0.024,
        primary_mat="MAT_RubyGlass_Deep", secondary_mat="MAT_RubyGlass_Scarlet",
    )
    compact_ros = build_spider_lily_variant(
        "SM_RubySpiderLily_Compact_Rosette", mats, col_proto, seed=51,
        n_petals=10, petal_len=0.026, petal_w=0.0086, recurve_deg=96.0,
        lift_z=0.26, wave_amp=0.0016, wave_freq=3.8, twist_deg=18.0,
        stamen_count=5, stamen_len=0.017, stamen_spread=0.012, petal_tiers=2,
        primary_mat="MAT_RubyGlass_Scarlet", secondary_mat="MAT_RubyGlass_Deep",
    )
    delicate_bud = build_spider_lily_variant(
        "SM_RubySpiderLily_Delicate_Bud", mats, col_proto, seed=67,
        n_petals=6, petal_len=0.023, petal_w=0.0048, recurve_deg=108.0,
        stamen_count=4, stamen_len=0.020, stamen_spread=0.014,
        primary_mat="MAT_RubyGlass_Scarlet", secondary_mat="MAT_RubyGlass_BurgundySatin",
    )

    # Space prototypes apart in the library scene so nothing overlaps when opened directly
    layout = [
        (hero_open, (0.0, 0.0, 0.0)),
        (hero_curled, (0.12, 0.0, 0.0)),
        (med_arch, (-0.12, 0.0, 0.0)),
        (compact_ros, (0.0, -0.11, 0.0)),
        (delicate_bud, (0.11, -0.11, 0.0)),
    ]
    for obj, pos in layout:
        obj.location = Vector(pos)

    parts_root = build_hero_individual_parts(mats, col_parts, seed=101)
    parts_root.location = Vector((-0.12, -0.11, 0.0))

    # Isolate Hero_Open for crisp prototype verification renders
    for obj in list(col_proto.objects) + list(col_parts.objects):
        if obj is not hero_open:
            obj.hide_render = True

    add_prototype_studio_lights(col_studio, radius=0.055, power_scale=0.90)

    cam_front = make_camera_y_up("CAM_Front", (0.0, 0.0, 0.24), (0.0, 0.0, 0.012), ortho=0.115, col=col_studio)
    cam_side = make_camera_y_up("CAM_Side", (-0.24, 0.0, 0.016), (0.0, 0.0, 0.016), ortho=0.105, col=col_studio)
    cam_tq = make_camera_y_up("CAM_ThreeQuarter", (0.14, 0.09, 0.16), (0.0, 0.0, 0.018), lens=65.0, col=col_studio)
    cam_macro = make_camera_y_up("CAM_Macro", (0.045, 0.032, 0.088), (0.004, 0.003, 0.014), lens=85.0, col=col_studio)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    for cam, fname in [
        (cam_front, "spider_lily_front.png"),
        (cam_side, "spider_lily_side.png"),
        (cam_tq, "spider_lily_three_quarter.png"),
        (cam_macro, "spider_lily_macro.png"),
    ]:
        scene.camera = cam
        scene.render.filepath = str(REND_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # Restore full prototype visibility inside saved .blend for interactive inspection
    for obj in list(col_proto.objects) + list(col_parts.objects):
        obj.hide_render = False
    scene.camera = cam_tq
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"SPIDER_LILY_DONE: {OUT_BLEND}")


if __name__ == "__main__":
    main()
