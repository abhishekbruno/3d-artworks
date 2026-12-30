"""Stage 4 — Amber, Bronze & Gold Ornamental Iris Flower Prototypes.

Outputs:
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\amber_ornamental_flower.blend
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\amber_flower_front.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\amber_flower_side.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\amber_flower_three_quarter.png
  D:\\3d-artworks\\eye\\02_BOTANICAL_PROTOTYPES\\prototype_renders\\amber_flower_macro.png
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
    build_amber_iris_materials,
    build_curved_tube_bmesh,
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
OUT_BLEND = PROTO_DIR / "amber_ornamental_flower.blend"
PROTO_DIR.mkdir(parents=True, exist_ok=True)
REND_DIR.mkdir(parents=True, exist_ok=True)


def _make_fluted_lance_funcs(
    length: float,
    max_width: float,
    arch_deg: float,
    lift_z: float,
    flute_depth: float,
    base_thick: float,
    tip_thick: float,
):
    arch = math.radians(arch_deg)
    steps = 20
    cr, cz = [0.0], [0.0]
    seg = length / steps
    for i in range(1, steps + 1):
        u = i / steps
        ang = math.radians(32.0) - arch * (u ** 1.32)
        cr.append(cr[-1] + math.cos(ang) * seg)
        cz.append(cz[-1] + math.sin(ang) * seg + lift_z * (1.0 - u) * seg)

    def eval_mid(u: float, v: float) -> Vector:
        f = u * steps
        i0 = min(steps - 1, int(f))
        t = f - i0
        r = cr[i0] * (1.0 - t) + cr[i0 + 1] * t
        z = cz[i0] * (1.0 - t) + cz[i0 + 1] * t
        dr, dz = cr[i0 + 1] - cr[i0], cz[i0 + 1] - cz[i0]
        dl = max(1e-6, math.hypot(dr, dz))
        nr, nz = -dz / dl, dr / dl
        # Sharp jewel-like botanical lance profile
        w_env = (u ** 0.45) * ((1.0 - u) ** 0.72) * 2.15
        hw = 0.5 * max_width * (0.14 + 0.86 * min(1.0, w_env))
        # Crisp V-fluted ridge down the center for catching gleaming gold & amber highlights
        flute = flute_depth * (1.0 - abs(v)) * math.sin(u * math.pi)
        return Vector((r + nr * flute, v * hw, z + nz * flute))

    def eval_ht(u: float, v: float) -> float:
        t = base_thick * (1.0 - u) + tip_thick * u
        ridge = 1.0 + 0.45 * (1.0 - abs(v))
        return 0.5 * t * ridge

    return eval_mid, eval_ht


def _add_jewel_center(bm: bmesh.types.BMesh, radius: float, mat_idx: int, gold_idx: int) -> None:
    # Sculpted domed metallic jewel heart surrounded by fine raised beads
    pts = [Vector((0.0, 0.0, -radius * 0.4)), Vector((0.0, 0.0, radius * 0.15)), Vector((0.0, 0.0, radius * 0.55))]
    rads = [radius * 0.92, radius * 0.82, radius * 0.35]
    build_curved_tube_bmesh(bm, pts, rads, radial_segs=12, mat_index=mat_idx)
    for k in range(8):
        a = 2.0 * math.pi * k / 8.0
        px, py = math.cos(a) * radius * 0.82, math.sin(a) * radius * 0.82
        bpts = [Vector((px, py, 0.0)), Vector((px, py, radius * 0.36))]
        brads = [radius * 0.24, radius * 0.14]
        build_curved_tube_bmesh(bm, bpts, brads, radial_segs=7, mat_index=gold_idx)


def _add_gold_filament_with_bead(bm: bmesh.types.BMesh, angle: float, length: float, spread: float, mat_idx: int, tip_idx: int) -> None:
    segs = 14
    pts, rads = [], []
    ca, sa = math.cos(angle), math.sin(angle)
    for i in range(segs + 1):
        u = i / segs
        r = 0.0015 + spread * (u ** 1.08)
        z = 0.001 + length * (u ** 0.92) + 0.003 * math.sin(u * math.pi)
        pts.append(Vector((ca * r, sa * r, z)))
        rads.append(0.00072 * (1.0 - u) + 0.00032 * u)
    build_curved_tube_bmesh(bm, pts, rads, radial_segs=6, mat_index=mat_idx)
    tip = pts[-1]
    tdir = (pts[-1] - pts[-2]).normalized()
    bpts = [tip - tdir * 0.0004, tip + tdir * 0.0008, tip + tdir * 0.0018, tip + tdir * 0.0028]
    brads = [0.00050, 0.00112, 0.00110, 0.00038]
    build_curved_tube_bmesh(bm, bpts, brads, radial_segs=10, mat_index=tip_idx)


def build_amber_chrysanthemum(
    name: str,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    seed: int,
    tiers: list[tuple[int, float, float, float, float, float, int]],
    n_filaments: int = 10,
    fil_len: float = 0.014,
    center_r: float = 0.0046,
) -> bpy.types.Object:
    """tiers: (count, r_off, length, width, arch_deg, z_off, mat_idx)."""
    rng = random.Random(seed)
    mat_list = [
        mats["MAT_HoneyAmber_Glass"],     # 0
        mats["MAT_AntiqueGold_Metal"],    # 1
        mats["MAT_PolishedCopper_Crystal"],  # 2
        mats["MAT_DeepBronze_Glass"],     # 3
    ]
    bm = bmesh.new()
    _add_jewel_center(bm, center_r, mat_idx=3, gold_idx=1)

    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2.0 * math.pi * (k + 0.5 * (ti % 2)) / cnt + rng.uniform(-0.08, 0.08)
            em, eh = _make_fluted_lance_funcs(
                length=plen * rng.uniform(0.92, 1.09),
                max_width=pw * rng.uniform(0.90, 1.10),
                arch_deg=adeg + rng.uniform(-6.0, 6.0),
                lift_z=0.06, flute_depth=pw * 0.22,
                base_thick=0.00145, tip_thick=0.00038,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro, 0.0, zoff))
            build_thick_petal_bmesh(bm, 16, 7, em, eh, mat_index=midx, xform=xf)

    for f in range(n_filaments):
        ang = 2.0 * math.pi * f / max(1, n_filaments) + rng.uniform(-0.18, 0.18)
        _add_gold_filament_with_bead(
            bm, angle=ang, length=fil_len * rng.uniform(0.84, 1.18),
            spread=fil_len * rng.uniform(0.55, 0.85), mat_idx=1, tip_idx=0,
        )
    return finalize_bmesh_object(name, bm, mat_list, col)


def build_golden_starburst_cluster(name: str, mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """Directional jagged antique-gold & amber starburst spike + filaments (arrayed radially around pupil!)."""
    mat_list = [
        mats["MAT_HoneyAmber_Glass"],
        mats["MAT_AntiqueGold_Metal"],
        mats["MAT_PolishedCopper_Crystal"],
        mats["MAT_DeepBronze_Glass"],
    ]
    bm = bmesh.new()
    # Center spear (+X points radially outward away from pupil)
    em_c, eh_c = _make_fluted_lance_funcs(0.036, 0.0072, arch_deg=34.0, lift_z=0.05, flute_depth=0.0020, base_thick=0.0016, tip_thick=0.00032)
    build_thick_petal_bmesh(bm, 18, 7, em_c, eh_c, mat_index=1, xform=Matrix.Translation((0.0, 0.0, 0.0022)))
    # Flanking honey-amber lancets
    for side in (-1.0, 1.0):
        em_s, eh_s = _make_fluted_lance_funcs(0.029, 0.0064, arch_deg=44.0, lift_z=0.03, flute_depth=0.0017, base_thick=0.0014, tip_thick=0.00035)
        xf = Matrix.Rotation(math.radians(side * 16.5), 4, "Z") @ Matrix.Translation((0.0015, 0.0, 0.0008))
        build_thick_petal_bmesh(bm, 16, 7, em_s, eh_s, mat_index=0, xform=xf)
        # Flanking fine gold filigree filament
        _add_gold_filament_with_bead(bm, angle=math.radians(side * 9.5), length=0.015, spread=0.026, mat_idx=1, tip_idx=0)
    # Rear dark-bronze accent wedge for deep layered contrast
    em_b, eh_b = _make_fluted_lance_funcs(0.022, 0.0092, arch_deg=48.0, lift_z=0.01, flute_depth=0.0016, base_thick=0.0015, tip_thick=0.00042)
    build_thick_petal_bmesh(bm, 14, 7, em_b, eh_b, mat_index=3, xform=Matrix.Translation((-0.001, 0.0, -0.0015)))
    return finalize_bmesh_object(name, bm, mat_list, col)


def build_radial_filigree_sprig(name: str, mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """Delicate 3-branch curved antique-gold & honey-amber filament sprig for iris radial texture."""
    mat_list = [
        mats["MAT_HoneyAmber_Glass"],
        mats["MAT_AntiqueGold_Metal"],
        mats["MAT_PolishedCopper_Crystal"],
        mats["MAT_DeepBronze_Glass"],
    ]
    bm = bmesh.new()
    for ang_d, flen, fspd in ((-11.0, 0.011, 0.027), (0.0, 0.014, 0.032), (11.0, 0.011, 0.027)):
        _add_gold_filament_with_bead(bm, angle=math.radians(ang_d), length=flen, spread=fspd, mat_idx=1, tip_idx=0)
    return finalize_bmesh_object(name, bm, mat_list, col)


def build_amber_individual_parts(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """Separately addressable petals, stamens, and jewel heart for editing."""
    root = bpy.data.objects.new("SM_Iris_AmberChrysanthemum_IndividualParts", None)
    col.objects.link(root)

    bm_c = bmesh.new()
    _add_jewel_center(bm_c, 0.0046, 0, 1)
    core = finalize_bmesh_object("AmberFlower_JewelHeart", bm_c, [mats["MAT_DeepBronze_Glass"], mats["MAT_AntiqueGold_Metal"]], col)
    core.parent = root

    for k in range(10):
        ang = 2.0 * math.pi * k / 10.0
        em, eh = _make_fluted_lance_funcs(0.024, 0.0068, 52.0, 0.05, 0.0016, 0.0014, 0.00038)
        bm_p = bmesh.new()
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0034, 0.0, 0.0))
        build_thick_petal_bmesh(bm_p, 16, 7, em, eh, mat_index=0, xform=xf)
        po = finalize_bmesh_object(f"AmberFlower_OuterPetal_{k+1:02d}", bm_p, [mats["MAT_HoneyAmber_Glass"]], col)
        po.parent = root

    for k in range(8):
        ang = 2.0 * math.pi * (k + 0.5) / 8.0
        em, eh = _make_fluted_lance_funcs(0.017, 0.0056, 36.0, 0.07, 0.0014, 0.0013, 0.00036)
        bm_p = bmesh.new()
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0024, 0.0, 0.0022))
        build_thick_petal_bmesh(bm_p, 14, 7, em, eh, mat_index=0, xform=xf)
        po = finalize_bmesh_object(f"AmberFlower_InnerPetal_{k+1:02d}", bm_p, [mats["MAT_AntiqueGold_Metal"]], col)
        po.parent = root
    return root


def main() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=96, width=960, height=960)
    mats = build_amber_iris_materials()

    col_proto = new_collection("COL_AMBER_IRIS_FLOWERS")
    col_parts = new_collection("COL_AMBER_IRIS_PARTS")
    col_studio = new_collection("STUDIO_LIGHTING_AND_CAMERAS")

    chrys_a = build_amber_chrysanthemum(
        "SM_Iris_AmberChrysanthemum_A", mats, col_proto, seed=19,
        tiers=[
            (8, 0.0024, 0.0165, 0.0054, 34.0, 0.0028, 1),   # antique gold inner crown
            (10, 0.0036, 0.0235, 0.0068, 52.0, 0.0006, 0),  # honey amber outer chrysanthemum
        ],
        n_filaments=10, fil_len=0.013, center_r=0.0046,
    )
    orn_b = build_amber_chrysanthemum(
        "SM_Iris_AmberOrnamental_B", mats, col_proto, seed=31,
        tiers=[
            (6, 0.0022, 0.0145, 0.0062, 32.0, 0.0024, 2),   # copper inner
            (8, 0.0034, 0.0210, 0.0074, 54.0, 0.0002, 0),   # honey amber outer
        ],
        n_filaments=8, fil_len=0.012, center_r=0.0044,
    )
    bronze_out = build_amber_chrysanthemum(
        "SM_Iris_BronzeRosette_Outer", mats, col_proto, seed=47,
        tiers=[
            (7, 0.0022, 0.0135, 0.0058, 30.0, 0.0024, 2),   # copper inner
            (9, 0.0032, 0.0185, 0.0068, 50.0, 0.0002, 3),   # deep bronze outer
        ],
        n_filaments=6, fil_len=0.0095, center_r=0.0044,
    )
    starburst = build_golden_starburst_cluster("SM_Iris_GoldenStarburst_Cluster", mats, col_proto)
    filigree = build_radial_filigree_sprig("SM_Iris_RadialFiligree_Sprig", mats, col_proto)

    layout = [
        (chrys_a, (0.0, 0.0, 0.0)),
        (orn_b, (0.085, 0.0, 0.0)),
        (bronze_out, (-0.085, 0.0, 0.0)),
        (starburst, (0.0, -0.075, 0.0)),
        (filigree, (0.085, -0.075, 0.0)),
    ]
    for obj, pos in layout:
        obj.location = Vector(pos)

    parts_root = build_amber_individual_parts(mats, col_parts)
    parts_root.location = Vector((-0.085, -0.075, 0.0))

    # Isolate AmberChrysanthemum_A for crisp prototype verification renders
    for obj in list(col_proto.objects) + list(col_parts.objects):
        if obj is not chrys_a:
            obj.hide_render = True

    add_prototype_studio_lights(col_studio, radius=0.042, power_scale=0.82)

    cam_front = make_camera_y_up("CAM_Front", (0.0, 0.0, 0.19), (0.0, 0.0, 0.006), ortho=0.072, col=col_studio)
    cam_side = make_camera_y_up("CAM_Side", (-0.19, 0.0, 0.007), (0.0, 0.0, 0.007), ortho=0.068, col=col_studio)
    cam_tq = make_camera_y_up("CAM_ThreeQuarter", (0.10, 0.072, 0.125), (0.0, 0.0, 0.008), lens=72.0, col=col_studio)
    cam_macro = make_camera_y_up("CAM_Macro", (0.032, 0.024, 0.062), (0.002, 0.002, 0.008), lens=92.0, col=col_studio)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    for cam, fname in [
        (cam_front, "amber_flower_front.png"),
        (cam_side, "amber_flower_side.png"),
        (cam_tq, "amber_flower_three_quarter.png"),
        (cam_macro, "amber_flower_macro.png"),
    ]:
        scene.camera = cam
        scene.render.filepath = str(REND_DIR / fname)
        bpy.ops.render.render(write_still=True)

    for obj in list(col_proto.objects) + list(col_parts.objects):
        obj.hide_render = False
    scene.camera = cam_tq
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"AMBER_FLOWER_DONE: {OUT_BLEND}")


if __name__ == "__main__":
    main()
