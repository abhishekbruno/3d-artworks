"""Stage 3 — White Pearl Crystal Garden Rose (Rosa) Prototypes (~32 Individual Petals).

Outputs:
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\pearl_garden_rose.blend
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\garden_rose_front.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\garden_rose_side.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\garden_rose_three_quarter.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\garden_rose_macro.png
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
    add_prototype_studio_lights,
    build_curved_tube_bmesh,
    build_pearl_rose_materials,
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
OUT_BLEND = PROTO_DIR / "pearl_garden_rose.blend"
PROTO_DIR.mkdir(parents=True, exist_ok=True)
REND_DIR.mkdir(parents=True, exist_ok=True)


def _make_rose_petal_funcs(
    height: float,
    width: float,
    tilt_deg: float,
    cup_depth: float,
    lip_curl: float,
    edge_wave: float,
    phase: float,
    base_thick: float,
    tip_thick: float,
    asym: float,
):
    tilt = math.radians(tilt_deg)
    st, ct = math.sin(tilt), math.cos(tilt)

    def eval_mid(u: float, v: float) -> Vector:
        # Smooth, silky rounded garden-rose petal — zero square corners, zero notches!
        base_to_mid = math.sin(min(1.0, u * 0.78 + 0.06) * math.pi * 0.5) ** 0.72
        # Soft elliptical rounding across upper 40% of petal height
        t_top = max(0.0, (u - 0.58) / 0.42)
        top_round = math.sqrt(max(0.08, 1.0 - 0.88 * (t_top ** 2.0)))
        w_prof = 0.20 + 0.80 * base_to_mid * top_round
        # Gentle vertical crown arc across width v so tip is softly domed
        lip_arch = 0.090 * height * (1.0 - 0.90 * (v * v)) * (u ** 1.15)
        y_lat = v * 0.5 * width * w_prof * (1.0 + asym * v * 0.06)

        # Wrap around a generous natural radius so petals embrace smoothly instead of X-crossing
        wrap_r = max(0.0095, 0.0125 + 0.014 * (tilt_deg / 55.0))
        theta_wrap = y_lat / wrap_r
        # Graceful vertical cup rising tall along +Z, softly curling outward at the lip
        flare = u * st + lip_curl * (u ** 2.7) * (0.55 + 0.45 * math.cos(v * 1.15))
        r_radial = height * flare
        z_height = height * (u * ct - 0.14 * lip_curl * (u ** 3.0)) + lip_arch

        # Soft inward belly cupping + delicate organic margin wave
        belly = -cup_depth * math.sin(u * math.pi * 0.88) * (1.0 - 0.82 * (v * v))
        ruffle = edge_wave * 0.35 * math.sin(v * 2.2 + phase) * (u ** 2.2)
        rad_cur = wrap_r + r_radial + belly + ruffle
        return Vector((rad_cur * math.cos(theta_wrap) - wrap_r, rad_cur * math.sin(theta_wrap), z_height))

    def eval_ht(u: float, v: float) -> float:
        t_len = base_thick * (1.0 - u) + tip_thick * u
        edge = math.sqrt(max(0.22, 1.0 - 0.65 * (v * v)))
        return 0.5 * t_len * edge

    return eval_mid, eval_ht


def _add_rose_center_bud(bm: bmesh.types.BMesh, radius: float, mat_idx: int) -> None:
    # Subtle sculpted conical core so zero gap ever appears down the center of the spiral
    pts = [Vector((0.0, 0.0, -radius * 0.25)), Vector((0.0, 0.0, radius * 0.15)), Vector((0.0, 0.0, radius * 0.60))]
    rads = [radius * 0.72, radius * 0.52, radius * 0.16]
    build_curved_tube_bmesh(bm, pts, rads, radial_segs=10, mat_index=mat_idx)


def build_rose_variant(
    name: str,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int,
    rings_spec: list[tuple[int, float, float, float, float, float, int]],
    outer_scale: float = 1.0,
) -> bpy.types.Object:
    """rings_spec tuples: (count, base_r, height, width, tilt_deg, lip_curl, mat_idx)."""
    rng = random.Random(seed)
    mat_list = [
        mats["MAT_PearlCrystal_Ivory"],     # 0
        mats["MAT_CrystalWhite_Clear"],     # 1
        mats["MAT_FrostedCrystal_Silver"],  # 2
        mats["MAT_PearlCore_Shadow"],       # 3
    ]
    bm = bmesh.new()
    _add_rose_center_bud(bm, radius=0.0055 * outer_scale, mat_idx=3)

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
                cup_depth=(0.0055 + 0.0022 * r_i) * outer_scale,
                lip_curl=lcurl * rng.uniform(0.85, 1.18),
                edge_wave=(0.0005 + 0.0006 * r_i) * outer_scale,
                phase=ph,
                base_thick=0.00125 * outer_scale,
                tip_thick=0.00042 * outer_scale,
                asym=rng.uniform(-0.85, 0.85),
            )
            # True Archimedean phyllotaxis spiral radial step prevents inner petals crossing through each other!
            rb = (base_r + 0.0018 + 0.0024 * (k / max(1, cnt))) * outer_scale * rng.uniform(0.96, 1.04)
            zb = -0.0020 * r_i * outer_scale + rng.uniform(-0.0003, 0.0003)
            roll = math.radians(rng.uniform(-3.0, 3.0))
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((rb, 0.0, zb)) @ Matrix.Rotation(roll, 4, "X")
            # Slight per-petal material nuance on outer rings
            chosen_m = m_idx
            if r_i >= 2 and rng.random() < 0.22:
                chosen_m = 1 if m_idx == 0 else 0
            build_thick_petal_bmesh(bm, 13, 11, em, eh, mat_index=chosen_m, xform=xf)
            petal_idx += 1

    return finalize_bmesh_object(name, bm, mat_list, col)


def build_master_individual_parts(
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int = 202,
) -> bpy.types.Object:
    """32 independently addressable named child petal objects under SM_PearlRose_Master_Root."""
    rng = random.Random(seed)
    root = bpy.data.objects.new("SM_PearlRose_Master_Root", None)
    col.objects.link(root)

    bm_c = bmesh.new()
    _add_rose_center_bud(bm_c, 0.0055, 0)
    core = finalize_bmesh_object("Rose_CenterCore", bm_c, [mats["MAT_PearlCore_Shadow"]], col)
    core.parent = root

    rings = [
        (5, 0.0028, 0.0190, 0.0155, 8.0, 0.14, "MAT_PearlCore_Shadow"),
        (7, 0.0058, 0.0225, 0.0215, 19.0, 0.24, "MAT_PearlCrystal_Ivory"),
        (9, 0.0095, 0.0255, 0.0270, 34.0, 0.34, "MAT_PearlCrystal_Ivory"),
        (10, 0.0138, 0.0275, 0.0315, 50.0, 0.44, "MAT_CrystalWhite_Clear"),
    ]
    golden = math.radians(137.508)
    pidx = 0
    for r_i, (cnt, br, h, w, tilt, lcurl, mname) in enumerate(rings):
        for k in range(cnt):
            ang = pidx * golden + rng.uniform(-0.12, 0.12)
            em, eh = _make_rose_petal_funcs(
                height=h * rng.uniform(0.94, 1.07), width=w * rng.uniform(0.93, 1.08),
                tilt_deg=tilt + rng.uniform(-4.0, 5.0), cup_depth=0.0058 + 0.0020 * r_i,
                lip_curl=lcurl, edge_wave=0.00055 + 0.00055 * r_i, phase=rng.uniform(0.0, math.tau),
                base_thick=0.00125, tip_thick=0.00042, asym=rng.uniform(-0.8, 0.8),
            )
            bm_p = bmesh.new()
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((br, 0.0, -0.0022 * r_i))
            build_thick_petal_bmesh(bm_p, 13, 11, em, eh, mat_index=0, xform=xf)
            po = finalize_bmesh_object(f"Petal_R{r_i}_{k:02d}", bm_p, [mats[mname]], col)
            po.parent = root
            pidx += 1
    return root


def main() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=96, width=960, height=960)
    mats = build_pearl_rose_materials()

    col_proto = new_collection("COL_PEARL_GARDEN_ROSES")
    col_parts = new_collection("COL_PEARL_ROSE_MASTER_PARTS")
    col_studio = new_collection("STUDIO_LIGHTING_AND_CAMERAS")

    full_a = build_rose_variant(
        "SM_PearlGardenRose_Full_A", mats, col_proto, seed=17,
        rings_spec=[
            (5, 0.0028, 0.0190, 0.0155, 8.0, 0.14, 3),
            (7, 0.0058, 0.0225, 0.0215, 19.0, 0.24, 0),
            (9, 0.0095, 0.0255, 0.0270, 34.0, 0.34, 0),
            (10, 0.0138, 0.0275, 0.0315, 50.0, 0.44, 1),
        ],
    )
    full_b = build_rose_variant(
        "SM_PearlGardenRose_Full_B", mats, col_proto, seed=29,
        rings_spec=[
            (5, 0.0026, 0.0198, 0.0160, 9.0, 0.18, 3),
            (8, 0.0058, 0.0230, 0.0220, 22.0, 0.28, 0),
            (10, 0.0098, 0.0260, 0.0275, 37.0, 0.38, 2),
            (10, 0.0142, 0.0282, 0.0310, 54.0, 0.48, 0),
        ],
    )
    cupped_c = build_rose_variant(
        "SM_PearlGardenRose_Cupped_C", mats, col_proto, seed=41,
        rings_spec=[
            (5, 0.0025, 0.0188, 0.0145, 7.0, 0.10, 3),
            (7, 0.0052, 0.0222, 0.0205, 16.0, 0.18, 2),
            (8, 0.0086, 0.0250, 0.0258, 28.0, 0.28, 0),
            (8, 0.0124, 0.0268, 0.0298, 42.0, 0.36, 2),
        ],
    )
    crystal_d = build_rose_variant(
        "SM_PearlGardenRose_Crystal_D", mats, col_proto, seed=59,
        rings_spec=[
            (6, 0.0028, 0.0188, 0.0150, 10.0, 0.16, 3),
            (7, 0.0058, 0.0224, 0.0210, 21.0, 0.25, 1),
            (8, 0.0094, 0.0252, 0.0266, 36.0, 0.36, 0),
            (9, 0.0134, 0.0272, 0.0308, 52.0, 0.44, 1),
        ],
    )
    bud_small = build_rose_variant(
        "SM_PearlGardenRose_Bud_Small", mats, col_proto, seed=73,
        rings_spec=[
            (5, 0.0025, 0.0178, 0.0135, 8.0, 0.10, 3),
            (6, 0.0050, 0.0210, 0.0180, 18.0, 0.18, 0),
            (7, 0.0078, 0.0230, 0.0218, 30.0, 0.26, 1),
        ],
        outer_scale=0.80,
    )

    layout = [
        (full_a, (0.0, 0.0, 0.0)),
        (full_b, (0.095, 0.0, 0.0)),
        (cupped_c, (-0.095, 0.0, 0.0)),
        (crystal_d, (0.0, -0.095, 0.0)),
        (bud_small, (0.095, -0.095, 0.0)),
    ]
    for obj, pos in layout:
        obj.location = Vector(pos)

    parts_root = build_master_individual_parts(mats, col_parts, seed=202)
    parts_root.location = Vector((-0.095, -0.095, 0.0))

    # Isolate Full_A for clean prototype renders
    for obj in list(col_proto.objects) + list(col_parts.objects):
        if obj is not full_a:
            obj.hide_render = True

    add_prototype_studio_lights(col_studio, radius=0.045, power_scale=0.72)

    cam_front = make_camera_y_up("CAM_Front", (0.0, 0.0, 0.22), (0.0, 0.0, 0.010), ortho=0.108, col=col_studio)
    cam_side = make_camera_y_up("CAM_Side", (-0.22, 0.0, 0.009), (0.0, 0.0, 0.009), ortho=0.098, col=col_studio)
    cam_tq = make_camera_y_up("CAM_ThreeQuarter", (0.125, 0.092, 0.155), (0.0, 0.0, 0.010), lens=68.0, col=col_studio)
    cam_macro = make_camera_y_up("CAM_Macro", (0.036, 0.026, 0.082), (0.002, 0.002, 0.012), lens=88.0, col=col_studio)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    for cam, fname in [
        (cam_front, "garden_rose_front.png"),
        (cam_side, "garden_rose_side.png"),
        (cam_tq, "garden_rose_three_quarter.png"),
        (cam_macro, "garden_rose_macro.png"),
    ]:
        scene.camera = cam
        scene.render.filepath = str(REND_DIR / fname)
        bpy.ops.render.render(write_still=True)

    for obj in list(col_proto.objects) + list(col_parts.objects):
        obj.hide_render = False
    scene.camera = cam_tq
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"GARDEN_ROSE_DONE: {OUT_BLEND}")


if __name__ == "__main__":
    main()
