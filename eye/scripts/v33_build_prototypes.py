"""V3.3 Stage 1: Refined Botanical Prototypes — Zero Jagged Iris Spikes, Zero Dark Rose Holes, Disciplined Eyelid Lilies.

Saves new V3.3 libraries (preserving V3.2 & original prototypes untouched):
  02_BOTANICAL_PROTOTYPES\\Ruby_Spider_Lily\\ruby_spider_lily_v33.blend
  02_BOTANICAL_PROTOTYPES\\Pearl_Garden_Rose\\pearl_garden_rose_v33.blend
  02_BOTANICAL_PROTOTYPES\\Amber_Ornamental_Flower\\amber_iris_v33.blend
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
    new_collection,
    setup_cycles_optix,
)
from build_proto_spider_lily import _add_receptacle, _add_stamen_with_anther, _make_spider_petal_funcs
from build_proto_garden_rose import _add_rose_center_bud, _make_rose_petal_funcs
from build_proto_amber_iris import _add_gold_filament_with_bead, _add_jewel_center

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
TEX_NORMAL = ROOT / "05_MATERIALS" / "T_PetalVein_N.png"


def _load_normal_img() -> bpy.types.Image | None:
    if not TEX_NORMAL.exists():
        return None
    img = bpy.data.images.load(str(TEX_NORMAL), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def make_v33_velvet_mat(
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
    ao_mix: float = 0.44,
    normal_strength: float = 0.16,
    normal_scale: float = 3.0,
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

    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Color"
    vc.location = (-560, 180)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-360, 180)
    nt.links.new(vc.outputs["Color"], sep.inputs["Color"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-160, 180)
    mr.inputs["From Min"].default_value = 0.24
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
        bsdf.inputs["Sheen Roughness"].default_value = 0.56
    if "Sheen Tint" in bsdf.inputs:
        bsdf.inputs["Sheen Tint"].default_value = hex_rgba(sheen_tint_hex)
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss_weight
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = sss_scale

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


def build_v33_materials() -> dict[str, bpy.types.Material]:
    return {
        # Ruby Spider Lily — rich velvety deep crimson
        "MAT_Ruby_Deep": make_v33_velvet_mat("MAT_Ruby_Deep", "#780D14", "#2E0407", 0.76, 0.20, 0.0, 0.34, "#C22C34", 0.14, 0.008, 0.52, 0.18),
        "MAT_Ruby_ScarletTip": make_v33_velvet_mat("MAT_Ruby_ScarletTip", "#A6181E", "#42070A", 0.72, 0.22, 0.0, 0.34, "#D63F3E", 0.16, 0.009, 0.46, 0.18),
        "MAT_Ruby_CenterMaroon": make_v33_velvet_mat("MAT_Ruby_CenterMaroon", "#40070B", "#1A0203", 0.84, 0.14, 0.0, 0.20, "#741218", 0.06, 0.005, 0.56, 0.14),
        "MAT_Ruby_Stamen": make_v33_velvet_mat("MAT_Ruby_Stamen", "#96141A", "#380508", 0.70, 0.22, 0.0, 0.28, "#CC2D36", 0.14, 0.004, 0.40, 0.12),
        "MAT_Ruby_Anther": make_v33_velvet_mat("MAT_Ruby_Anther", "#9A6628", "#42270A", 0.84, 0.14, 0.0, 0.24, "#D4A25E", 0.06, 0.003, 0.44, 0.14),

        # Pearl-White Garden Rose — WARM CHAMPAGNE-IVORY centers (ZERO dark brown holes!)
        "MAT_Rose_Ivory": make_v33_velvet_mat("MAT_Rose_Ivory", "#DCD5CA", "#9A9288", 0.76, 0.18, 0.0, 0.28, "#ECE6DC", 0.16, 0.007, 0.42, 0.14),
        "MAT_Rose_OuterCream": make_v33_velvet_mat("MAT_Rose_OuterCream", "#E2DBD0", "#A69E92", 0.74, 0.19, 0.0, 0.28, "#F2ECE2", 0.18, 0.007, 0.38, 0.14),
        "MAT_Rose_InnerBlush": make_v33_velvet_mat("MAT_Rose_InnerBlush", "#C6BEB2", "#8D857A", 0.79, 0.16, 0.0, 0.24, "#DCD5CA", 0.12, 0.006, 0.44, 0.12),
        "MAT_Rose_CoreShadow": make_v33_velvet_mat("MAT_Rose_CoreShadow", "#B5ACA0", "#7F776D", 0.82, 0.14, 0.0, 0.18, "#CEC5B8", 0.08, 0.005, 0.42, 0.10),

        # Amber / Honey-Gold / Bronze Iris — lush organic floral warmth
        "MAT_Iris_Amber": make_v33_velvet_mat("MAT_Iris_Amber", "#A66216", "#422207", 0.62, 0.26, 0.04, 0.28, "#DB9838", 0.14, 0.006, 0.50, 0.18),
        "MAT_Iris_OchreGold": make_v33_velvet_mat("MAT_Iris_OchreGold", "#C2862A", "#56340C", 0.58, 0.28, 0.08, 0.26, "#EBBF60", 0.10, 0.005, 0.46, 0.16),
        "MAT_Iris_CopperPetal": make_v33_velvet_mat("MAT_Iris_CopperPetal", "#8A461C", "#321607", 0.66, 0.24, 0.05, 0.24, "#C67A46", 0.12, 0.005, 0.52, 0.18),
        "MAT_Iris_Espresso": make_v33_velvet_mat("MAT_Iris_Espresso", "#3D1F0F", "#160A04", 0.78, 0.16, 0.0, 0.16, "#6A3B22", 0.04, 0.003, 0.54, 0.14),
    }


def bake_v33_vertex_colors(obj: bpy.types.Object, fam: str, fam_amp: float) -> None:
    me = obj.data
    while len(me.color_attributes) > 0:
        me.color_attributes.remove(me.color_attributes[0])
    ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    verts = me.vertices
    if not verts:
        return

    d_max = max(1e-5, max(v.co.length for v in verts))
    xy_max = max(1e-5, max(math.hypot(v.co.x, v.co.y) for v in verts))
    zs = [v.co.z for v in verts]
    z_min, z_max = min(zs), max(zs)
    z_span = max(1e-5, z_max - z_min)

    ao_vert = [1.0] * len(verts)
    for i, v in enumerate(verts):
        r_xy = math.hypot(v.co.x, v.co.y) / xy_max
        z_n = (v.co.z - z_min) / z_span
        expose_n = max(0.0, min(1.0, 0.5 + 0.5 * v.normal.dot(Vector((0.0, 0.0, 1.0)))))
        if fam == "rose":
            # Soft warm-ivory fold gradient — NEVER black center holes!
            ao = (0.42 + 0.58 * (r_xy ** 0.72)) * (0.68 + 0.32 * (z_n ** 0.6)) * (0.72 + 0.28 * expose_n)
            ao_vert[i] = max(0.38, min(1.0, ao))
        elif fam == "ruby":
            ao = (0.32 + 0.68 * (r_xy ** 0.65)) * (0.64 + 0.36 * expose_n)
            ao_vert[i] = max(0.26, min(1.0, ao))
        else:
            ao = (0.30 + 0.70 * (r_xy ** 0.70)) * (0.66 + 0.34 * expose_n)
            ao_vert[i] = max(0.26, min(1.0, ao))

    mat_names = [m.name if m else "" for m in me.materials]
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
        elif fam == "iris":
            tier = 0.48
        else:
            tier = 0.54
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            r_norm = max(0.0, min(1.0, verts[vi].co.length / d_max))
            flex = 0.06 * (r_norm ** 2.0) if tier <= 0.14 else (r_norm ** 1.15 if tier >= 0.80 else r_norm ** 1.50)
            o = li * 4
            vals[o] = max(0.0, min(1.0, flex))
            vals[o + 1] = tier
            vals[o + 2] = ao_vert[vi]
            vals[o + 3] = fam_amp
    ca.data.foreach_set("color", vals)


def add_curved_stem(bm: bmesh.types.BMesh, length: float, rad: float, mat_idx: int, curve_x: float = 0.003) -> None:
    build_curved_tube_bmesh(
        bm,
        [Vector((0.0, 0.0, -0.002)), Vector((curve_x * 0.4, 0.0, -length * 0.45)), Vector((curve_x, 0.0, -length))],
        [rad * 1.12, rad * 0.90, rad * 0.70],
        radial_segs=7,
        mat_index=mat_idx,
    )


def _make_soft_iris_petal_funcs(length: float, max_width: float, arch_deg: float, cup_depth: float, base_thick: float, tip_thick: float):
    """Graceful softly-rounded botanical iris petal (ZERO harsh gear spikes!)."""
    arch = math.radians(arch_deg)
    steps = 16
    cr, cz = [0.0], [0.0]
    seg = length / steps
    for i in range(1, steps + 1):
        u = i / steps
        ang = math.radians(22.0) - arch * (u ** 1.25)
        cr.append(cr[-1] + math.cos(ang) * seg)
        cz.append(cz[-1] + math.sin(ang) * seg)

    def eval_mid(u: float, v: float) -> Vector:
        f = u * steps
        i0 = min(steps - 1, int(f))
        t = f - i0
        r = cr[i0] * (1.0 - t) + cr[i0 + 1] * t
        z = cz[i0] * (1.0 - t) + cz[i0 + 1] * t
        dr, dz = cr[i0 + 1] - cr[i0], cz[i0 + 1] - cz[i0]
        dl = max(1e-6, math.hypot(dr, dz))
        nr, nz = -dz / dl, dr / dl
        # Rounded teardrop / spatulate petal profile — lush & organic!
        w_env = math.sin(math.pi * (u ** 0.66)) ** 0.72
        hw = 0.5 * max_width * (0.18 + 0.82 * w_env)
        cup = cup_depth * (1.0 - v * v) * math.sin(u * math.pi)
        return Vector((r + nr * cup, v * hw, z + nz * cup))

    def eval_ht(u: float, v: float) -> float:
        t = base_thick * (1.0 - u) + tip_thick * u
        return 0.5 * t * (0.7 + 0.3 * (1.0 - v * v))

    return eval_mid, eval_ht


def build_ruby_variant(
    name: str,
    mats: dict,
    col: bpy.types.Collection,
    seed: int,
    petal_len: float,
    petal_w: float,
    recurve: float,
    wave_amp: float,
    stamen_len: float,
    stamen_spread: float,
    stem_len: float = 0.018,
    petal_count: int = 6,
    stamen_count: int = 6,
) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    _add_receptacle(bm, radius=0.0052, height=0.010, mat_idx=2)
    add_curved_stem(bm, stem_len, 0.0018, mat_idx=2, curve_x=rng.uniform(-0.003, 0.003))

    for k in range(petal_count):
        ang = (2.0 * math.pi * k / petal_count) + rng.uniform(-0.10, 0.10)
        em, eh = _make_spider_petal_funcs(
            length=petal_len * rng.uniform(0.92, 1.10),
            max_width=petal_w * rng.uniform(0.92, 1.10),
            recurve_deg=recurve + rng.uniform(-12.0, 14.0),
            lift_z=rng.uniform(0.05, 0.13),
            wave_amp=wave_amp * rng.uniform(0.85, 1.20),
            wave_freq=rng.uniform(3.0, 4.4),
            twist_deg=rng.uniform(-16.0, 16.0),
            base_thick=0.00145,
            tip_thick=0.00048,
            phase=rng.uniform(0.0, math.tau),
        )
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0022, 0.0, 0.0006))
        build_thick_petal_bmesh(bm, 20, 8, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)

    for s in range(stamen_count):
        ang = (2.0 * math.pi * (s + 0.35) / stamen_count) + rng.uniform(-0.16, 0.16)
        _add_stamen_with_anther(
            bm, angle=ang,
            length=stamen_len * rng.uniform(0.86, 1.15),
            spread_r=stamen_spread * rng.uniform(0.85, 1.16),
            arch_height=rng.uniform(0.003, 0.008),
            base_rad=0.00058, tip_rad=0.00028,
            curl_tip=rng.uniform(0.004, 0.009),
            lat_jitter=rng.uniform(-0.003, 0.003),
            fil_mat_idx=3, anther_mat_idx=4,
            anther_len=0.0044, anther_rad=0.0012,
        )

    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v33_vertex_colors(obj, "ruby", 1.00)
    return obj


def build_rose_v33(name: str, mats: dict, col: bpy.types.Collection, seed: int, rings_spec: list, outer_scale: float = 1.0) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Rose_Ivory"], mats["MAT_Rose_OuterCream"], mats["MAT_Rose_InnerBlush"], mats["MAT_Rose_CoreShadow"]]
    bm = bmesh.new()
    # Sculpted warm ivory center bud so zero dark hole ever shows inside the spiral!
    _add_rose_center_bud(bm, radius=0.0068 * outer_scale, mat_idx=3)
    add_curved_stem(bm, 0.012 * outer_scale, 0.0020 * outer_scale, mat_idx=3)

    golden = math.radians(137.508)
    pidx = 0
    for r_i, (cnt, base_r, h, w, tilt, lcurl, m_idx) in enumerate(rings_spec):
        for k in range(cnt):
            ang = pidx * golden + rng.uniform(-0.12, 0.12)
            em, eh = _make_rose_petal_funcs(
                height=h * outer_scale * rng.uniform(0.94, 1.07),
                width=w * outer_scale * rng.uniform(0.94, 1.08),
                tilt_deg=tilt + rng.uniform(-4.0, 5.0),
                cup_depth=(0.0054 + 0.0022 * r_i) * outer_scale,
                lip_curl=lcurl * rng.uniform(0.86, 1.18),
                edge_wave=(0.0005 + 0.0006 * r_i) * outer_scale,
                phase=rng.uniform(0.0, math.tau),
                base_thick=0.0013 * outer_scale,
                tip_thick=0.00046 * outer_scale,
                asym=rng.uniform(-0.75, 0.75),
            )
            rb = (base_r + 0.0016 + 0.0022 * (k / max(1, cnt))) * outer_scale
            zb = -0.0018 * r_i * outer_scale
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((rb, 0.0, zb)) @ Matrix.Rotation(math.radians(rng.uniform(-2.8, 2.8)), 4, "X")
            chosen_m = m_idx
            if r_i >= 2 and rng.random() < 0.28:
                chosen_m = 1 if m_idx == 0 else 0
            build_thick_petal_bmesh(bm, 13, 10, em, eh, mat_index=chosen_m, xform=xf)
            pidx += 1

    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v33_vertex_colors(obj, "rose", 0.20)
    return obj


def build_iris_collarette_petal(name: str, mats: dict, col: bpy.types.Collection) -> bpy.types.Object:
    """Soft rounded overlapping antique-gold/honey collarette petal cluster (ZERO harsh spikes!)."""
    mat_list = [mats["MAT_Iris_Amber"], mats["MAT_Iris_OchreGold"], mats["MAT_Iris_CopperPetal"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    specs = [
        (0.0,  0.022, 0.0115, 22.0, 0.0022, 1),
        (-22.0, 0.018, 0.0095, 30.0, 0.0012, 0),
        (22.0,  0.018, 0.0095, 30.0, 0.0012, 0),
        (0.0,  0.013, 0.0085, 14.0, 0.0030, 2),
    ]
    for adeg, plen, pw, arch, zoff, midx in specs:
        em, eh = _make_soft_iris_petal_funcs(plen, pw, arch, pw * 0.16, 0.0012, 0.0004)
        xf = Matrix.Rotation(math.radians(adeg), 4, "Z") @ Matrix.Translation((0.0, 0.0, zoff))
        build_thick_petal_bmesh(bm, 14, 7, em, eh, mat_index=midx, xform=xf)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v33_vertex_colors(obj, "iris", 0.30)
    return obj


def build_iris_floral_rosette(name: str, mats: dict, col: bpy.types.Collection, seed: int, tiers: list, n_fil: int = 8, fil_len: float = 0.011, center_r: float = 0.0044) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_Amber"], mats["MAT_Iris_OchreGold"], mats["MAT_Iris_CopperPetal"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, center_r, mat_idx=3, gold_idx=1)
    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2.0 * math.pi * (k + 0.5 * (ti % 2)) / cnt + rng.uniform(-0.08, 0.08)
            em, eh = _make_soft_iris_petal_funcs(
                plen * rng.uniform(0.92, 1.09),
                pw * rng.uniform(0.92, 1.09),
                adeg + rng.uniform(-5.0, 5.0),
                pw * 0.16, 0.0012, 0.00038,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro, 0.0, zoff))
            build_thick_petal_bmesh(bm, 13, 6, em, eh, mat_index=midx, xform=xf)
    for f in range(n_fil):
        ang = 2.0 * math.pi * f / max(1, n_fil) + rng.uniform(-0.15, 0.15)
        _add_gold_filament_with_bead(bm, angle=ang, length=fil_len * rng.uniform(0.85, 1.15), spread=fil_len * 0.65, mat_idx=1, tip_idx=0)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v33_vertex_colors(obj, "iris", 0.30)
    return obj


def main() -> None:
    # 1. Ruby Spider Lily V3.3
    sc = clear_scene()
    setup_cycles_optix(sc, samples=32, width=512, height=512)
    col = new_collection("PROTOTYPES_RUBY_V33")
    mats = build_v33_materials()
    build_ruby_variant("SM_RubySpiderLily_LidFold_Compact", mats, col, 401, 0.025, 0.0068, 92.0, 0.0012, 0.015, 0.011, 0.012, 6, 4)
    build_ruby_variant("SM_RubySpiderLily_Medium_Arch",     mats, col, 402, 0.033, 0.0062, 118.0, 0.0017, 0.028, 0.020, 0.016, 6, 6)
    build_ruby_variant("SM_RubySpiderLily_Hero_Open",       mats, col, 403, 0.044, 0.0074, 126.0, 0.0022, 0.048, 0.032, 0.022, 6, 6)
    build_ruby_variant("SM_RubySpiderLily_Hero_Curled",     mats, col, 404, 0.040, 0.0070, 148.0, 0.0024, 0.044, 0.029, 0.020, 6, 6)
    out_r = PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v33.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_r))
    print(f"SAVED {out_r}")

    # 2. Pearl Garden Rose V3.3 (warm champagne-ivory centers!)
    sc = clear_scene()
    setup_cycles_optix(sc, samples=32, width=512, height=512)
    col = new_collection("PROTOTYPES_ROSE_V33")
    mats = build_v33_materials()
    build_rose_v33("SM_PearlGardenRose_Full_A", mats, col, 501, [
        (5, 0.0026, 0.019, 0.0160, 8.0, 0.14, 3),
        (7, 0.0054, 0.022, 0.0220, 19.0, 0.24, 2),
        (9, 0.0092, 0.025, 0.0275, 34.0, 0.36, 0),
        (11, 0.0136, 0.028, 0.0325, 50.0, 0.46, 1),
    ], 1.00)
    build_rose_v33("SM_PearlGardenRose_Full_B", mats, col, 502, [
        (6, 0.0028, 0.020, 0.0165, 9.0, 0.16, 3),
        (8, 0.0060, 0.023, 0.0225, 22.0, 0.26, 2),
        (10, 0.0100, 0.026, 0.0280, 38.0, 0.38, 0),
        (12, 0.0144, 0.029, 0.0330, 53.0, 0.48, 1),
    ], 1.04)
    build_rose_v33("SM_PearlGardenRose_Cupped_C", mats, col, 503, [
        (5, 0.0024, 0.018, 0.0155, 7.0, 0.12, 3),
        (7, 0.0052, 0.021, 0.0210, 16.0, 0.20, 2),
        (8, 0.0088, 0.024, 0.0260, 29.0, 0.30, 0),
        (10, 0.0126, 0.026, 0.0300, 42.0, 0.38, 1),
    ], 0.94)
    build_rose_v33("SM_PearlGardenRose_Medium_D", mats, col, 504, [
        (5, 0.0024, 0.018, 0.0155, 10.0, 0.16, 3),
        (7, 0.0054, 0.021, 0.0215, 24.0, 0.28, 0),
        (9, 0.0094, 0.025, 0.0280, 41.0, 0.40, 1),
    ], 0.88)
    build_rose_v33("SM_PearlGardenRose_Bud_Small", mats, col, 505, [
        (5, 0.0018, 0.015, 0.0130, 6.0, 0.08, 3),
        (6, 0.0038, 0.017, 0.0165, 14.0, 0.14, 2),
        (7, 0.0062, 0.019, 0.0195, 23.0, 0.20, 0),
    ], 0.72)
    out_w = PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v33.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_w))
    print(f"SAVED {out_w}")

    # 3. Amber / Golden Iris V3.3 (rounded continuous botanical rosettes — ZERO spikes!)
    sc = clear_scene()
    setup_cycles_optix(sc, samples=32, width=512, height=512)
    col = new_collection("PROTOTYPES_IRIS_V33")
    mats = build_v33_materials()
    build_iris_collarette_petal("SM_Iris_Collarette_Petal", mats, col)
    build_iris_floral_rosette("SM_Iris_AmberChrysanthemum_A", mats, col, 601, [
        (8, 0.0026, 0.013, 0.0062, 18.0, 0.0022, 1),
        (12, 0.0038, 0.018, 0.0074, 30.0, 0.0008, 0),
        (14, 0.0048, 0.021, 0.0068, 42.0, -0.0005, 2),
    ], n_fil=8, fil_len=0.012)
    build_iris_floral_rosette("SM_Iris_AmberOrnamental_B", mats, col, 602, [
        (7, 0.0024, 0.012, 0.0058, 20.0, 0.0018, 1),
        (10, 0.0036, 0.017, 0.0068, 32.0, 0.0005, 0),
        (12, 0.0046, 0.019, 0.0064, 44.0, -0.0006, 2),
    ], n_fil=6, fil_len=0.011)
    build_iris_floral_rosette("SM_Iris_BronzeRosette_Outer", mats, col, 603, [
        (6, 0.0022, 0.011, 0.0056, 22.0, 0.0016, 0),
        (9, 0.0032, 0.015, 0.0064, 34.0, 0.0004, 2),
        (11, 0.0042, 0.018, 0.0060, 46.0, -0.0006, 3),
    ], n_fil=5, fil_len=0.009)
    out_i = PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v33.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_i))
    print(f"SAVED {out_i}")
    print("=== V3.3 PROTOTYPE LIBRARY COMPLETE ===")


if __name__ == "__main__":
    main()
