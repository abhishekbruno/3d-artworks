"""V6 Phase 1: Museum-Grade Hero Botanical Prototypes (Blender 5.3.1 / Cycles OptiX).

Preserves V5 and V1/V2 prototype libraries untouched. Saves:
  02_BOTANICAL_PROTOTYPES\\Ruby_Spider_Lily\\ruby_spider_lily_v6.blend
  02_BOTANICAL_PROTOTYPES\\Pearl_Garden_Rose\\pearl_garden_rose_v6.blend
  02_BOTANICAL_PROTOTYPES\\Amber_Ornamental_Flower\\amber_iris_v6.blend
  09_VALIDATION\\v6_prototypes\\*.png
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

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
TEX_NORMAL = ROOT / "05_MATERIALS" / "T_PetalVein_N.png"
REND_DIR = ROOT / "09_VALIDATION" / "v6_prototypes"
REND_DIR.mkdir(parents=True, exist_ok=True)


def _load_normal_img() -> bpy.types.Image | None:
    if not TEX_NORMAL.exists():
        return None
    img = bpy.data.images.load(str(TEX_NORMAL), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def make_v6_mat(
    name: str,
    base_hex: str,
    crease_hex: str,
    rough: float,
    spec: float,
    metal: float,
    sheen: float,
    sheen_hex: str,
    sss: float,
    sss_scale: float,
    ao_mix: float = 0.44,
    norm_str: float = 0.16,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (640, 0)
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

    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.54
    if "Sheen Tint" in bsdf.inputs:
        bsdf.inputs["Sheen Tint"].default_value = hex_rgba(sheen_hex)
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = sss_scale

    n_img = _load_normal_img()
    if n_img is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-740, -220)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-560, -220)
        mp.inputs["Scale"].default_value = (3.0, 3.0, 1.0)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-320, -220)
        tex.image = n_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.location = (-20, -220)
        nm.inputs["Strength"].default_value = norm_str
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_v6_materials() -> dict[str, bpy.types.Material]:
    return {
        # Ruby Spider Lily: velvety deep crimson with subtle translucent scarlet tips
        "MAT_Ruby_Deep": make_v6_mat("MAT_Ruby_Deep", "#840E16", "#2B0306", 0.72, 0.22, 0.0, 0.36, "#D0343C", 0.16, 0.008, 0.52, 0.16),
        "MAT_Ruby_ScarletTip": make_v6_mat("MAT_Ruby_ScarletTip", "#B61B21", "#44070B", 0.68, 0.24, 0.0, 0.38, "#E24946", 0.18, 0.009, 0.44, 0.16),
        "MAT_Ruby_CenterMaroon": make_v6_mat("MAT_Ruby_CenterMaroon", "#3A060A", "#140102", 0.84, 0.14, 0.0, 0.20, "#6E1017", 0.06, 0.005, 0.56, 0.12),
        "MAT_Ruby_Stamen": make_v6_mat("MAT_Ruby_Stamen", "#A1161D", "#3A0508", 0.66, 0.24, 0.0, 0.30, "#D4313A", 0.16, 0.004, 0.40, 0.10),
        "MAT_Ruby_Anther": make_v6_mat("MAT_Ruby_Anther", "#AD742A", "#462809", 0.82, 0.16, 0.0, 0.26, "#DDA85E", 0.06, 0.003, 0.42, 0.12),

        # Pearl Garden Rose: warm champagne-ivory inner blush -> creamy pearl outer (ZERO dark holes!)
        "MAT_Rose_Ivory": make_v6_mat("MAT_Rose_Ivory", "#E2DCD2", "#9D958A", 0.74, 0.18, 0.0, 0.28, "#F2ECE2", 0.16, 0.007, 0.42, 0.10),
        "MAT_Rose_OuterCream": make_v6_mat("MAT_Rose_OuterCream", "#E6E0D6", "#A79F93", 0.72, 0.19, 0.0, 0.28, "#F6F1E8", 0.18, 0.007, 0.38, 0.10),
        "MAT_Rose_InnerBlush": make_v6_mat("MAT_Rose_InnerBlush", "#D2C9BC", "#91897D", 0.78, 0.16, 0.0, 0.24, "#E4DDD2", 0.12, 0.006, 0.42, 0.09),
        "MAT_Rose_CoreShadow": make_v6_mat("MAT_Rose_CoreShadow", "#C2B8AA", "#857D72", 0.80, 0.14, 0.0, 0.20, "#D6CEC2", 0.08, 0.005, 0.40, 0.08),

        # Golden Botanical Iris: 3 DISTINCT roughness tiers (satin gold 0.44, honey amber 0.58, velvet bronze 0.74!)
        "MAT_Iris_SatinGold": make_v6_mat("MAT_Iris_SatinGold", "#BE7D1D", "#472906", 0.44, 0.34, 0.18, 0.22, "#F0C258", 0.08, 0.004, 0.50, 0.14),
        "MAT_Iris_HoneyAmber": make_v6_mat("MAT_Iris_HoneyAmber", "#964E0C", "#301603", 0.58, 0.24, 0.05, 0.26, "#D68A2A", 0.12, 0.005, 0.56, 0.16),
        "MAT_Iris_VelvetBronze": make_v6_mat("MAT_Iris_VelvetBronze", "#622B0D", "#1E0B02", 0.74, 0.18, 0.04, 0.22, "#A85B2D", 0.08, 0.004, 0.62, 0.16),
        "MAT_Iris_Espresso": make_v6_mat("MAT_Iris_Espresso", "#220E04", "#0A0301", 0.84, 0.12, 0.0, 0.12, "#472312", 0.03, 0.003, 0.64, 0.12),
    }


def bake_v6_vertex_colors(obj: bpy.types.Object, fam: str, fam_amp: float, root_lock: bool = False) -> None:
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
            ao = (0.48 + 0.52 * (r_xy ** 0.72)) * (0.74 + 0.26 * (z_n ** 0.6)) * (0.78 + 0.22 * expose_n)
            ao_vert[i] = max(0.44, min(1.0, ao))
        elif fam == "ruby":
            ao = (0.34 + 0.66 * (r_xy ** 0.65)) * (0.64 + 0.36 * expose_n)
            ao_vert[i] = max(0.28, min(1.0, ao))
        else:
            ao = (0.30 + 0.70 * (r_xy ** 0.68)) * (0.66 + 0.34 * expose_n)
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
            tier = 0.44
        else:
            tier = 0.56
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            r_norm = max(0.0, min(1.0, verts[vi].co.length / d_max))
            if root_lock:
                flex = (r_norm ** 2.2) * 0.30
            elif tier <= 0.14:
                flex = 0.04 * (r_norm ** 2.0)
            elif tier >= 0.80:
                flex = r_norm ** 1.15
            else:
                flex = r_norm ** 1.50
            o = li * 4
            vals[o] = max(0.0, min(1.0, flex))
            vals[o + 1] = tier
            vals[o + 2] = ao_vert[vi]
            vals[o + 3] = fam_amp
    ca.data.foreach_set("color", vals)


def add_curved_stem(bm: bmesh.types.BMesh, length: float, rad: float, mat_idx: int, cx: float = 0.003) -> None:
    build_curved_tube_bmesh(
        bm,
        [Vector((0.0, 0.0, -0.002)), Vector((cx * 0.4, 0.0, -length * 0.45)), Vector((cx, 0.0, -length))],
        [rad * 1.10, rad * 0.90, rad * 0.68],
        radial_segs=8,
        mat_index=mat_idx,
    )


def _add_smooth_bilobed_anther(bm: bmesh.types.BMesh, tip: Vector, tang: Vector, perp: Vector, anther_len: float, anther_rad: float, mat_idx: int) -> None:
    # Smooth bilobed anther perched transversely on the curved stamen tip
    for side in (-1.0, 1.0):
        off = perp * (anther_rad * 0.48 * side)
        xf = Matrix.Translation(tip + off) @ tang.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Scale(anther_len / (2.0 * anther_rad), 4, (0, 0, 1))
        ret = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=anther_rad, matrix=xf)
        vset = set(ret["verts"])
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx


def _add_v6_stamen(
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
    anther_len: float,
    anther_rad: float,
) -> None:
    segs = 20
    pts: list[Vector] = []
    rads: list[float] = []
    ca, sa = math.cos(angle), math.sin(angle)
    tx, ty = -sa, ca
    for i in range(segs + 1):
        u = i / segs
        r = 0.0018 + spread_r * (u ** 1.15)
        z = 0.0015 + length * (u ** 0.90) + arch_height * math.sin(u * math.pi)
        if u > 0.62:
            hk = (u - 0.62) / 0.38
            z += curl_tip * (hk ** 1.85)
            r += curl_tip * 0.38 * (hk ** 1.55)
        lat = lat_jitter * math.sin(u * math.pi * 1.2)
        pts.append(Vector((ca * r + tx * lat, sa * r + ty * lat, z)))
        rads.append(base_rad * (1.0 - u) + tip_rad * u)

    build_curved_tube_bmesh(bm, pts, rads, radial_segs=8, mat_index=fil_mat_idx)
    tang = (pts[-1] - pts[-2]).normalized()
    perp = Vector((-sa, ca, 0.0)).normalized()
    _add_smooth_bilobed_anther(bm, pts[-1], tang, perp, anther_len, anther_rad, anther_mat_idx)


def _soft_organic_petal(length: float, max_width: float, arch_deg: float, cup_depth: float, tip_point: float, base_t: float, tip_t: float, wave: float = 0.0, phase: float = 0.0):
    arch = math.radians(arch_deg)
    steps = 18
    cr, cz = [0.0], [0.0]
    seg = length / steps
    for i in range(1, steps + 1):
        u = i / steps
        ang = math.radians(24.0) - arch * (u ** 1.26)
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
        w_env = math.sin(math.pi * (u ** (0.62 + 0.14 * tip_point))) ** (0.66 + 0.24 * tip_point)
        hw = 0.5 * max_width * (0.10 + 0.90 * w_env)
        cup = cup_depth * (1.0 - v * v) * math.sin(u * math.pi)
        wavy = wave * math.sin(u * 9.5 + phase) * (v * v) * math.sin(u * math.pi)
        return Vector((r + nr * (cup + wavy), v * hw, z + nz * (cup + wavy)))

    def eval_ht(u: float, v: float) -> float:
        t = base_t * (1.0 - u) + tip_t * u
        return 0.5 * t * (0.72 + 0.28 * (1.0 - v * v))

    return eval_mid, eval_ht


def _smooth_rose_petal_funcs(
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
    """Extra-smooth elliptical rounded garden rose petal — zero outer polygon corners!"""
    tilt = math.radians(tilt_deg)
    st, ct = math.sin(tilt), math.cos(tilt)

    def eval_mid(u: float, v: float) -> Vector:
        # Smooth teardrop-to-rounded-orb contour (C1 continuous everywhere)
        uu = max(0.0, min(1.0, u))
        w_rise = math.sin(uu * math.pi * 0.5) ** 0.58
        w_cap = math.cos(max(0.0, (uu - 0.52) / 0.48) * math.pi * 0.46) ** 0.72
        w_prof = 0.18 + 0.82 * w_rise * w_cap
        # Continuous cosine rim arch across width v (no sharp lip corner!)
        lip_arch = 0.082 * height * math.cos(v * math.pi * 0.48) * (uu ** 1.1)
        y_lat = v * 0.5 * width * w_prof * (1.0 + asym * v * 0.05)

        wrap_r = max(0.010, 0.013 + 0.015 * (tilt_deg / 58.0))
        theta_wrap = y_lat / wrap_r
        flare = uu * st + lip_curl * (uu ** 2.65) * (0.58 + 0.42 * math.cos(v * 1.18))
        r_radial = height * flare
        z_height = height * (uu * ct - 0.12 * lip_curl * (uu ** 3.0)) + lip_arch
        belly = -cup_depth * math.sin(uu * math.pi * 0.90) * math.cos(v * math.pi * 0.45)
        ruffle = edge_wave * 0.34 * math.sin(v * 2.4 + phase) * (uu ** 2.3)
        rad_cur = wrap_r + r_radial + belly + ruffle
        return Vector((rad_cur * math.cos(theta_wrap) - wrap_r, rad_cur * math.sin(theta_wrap), z_height))

    def eval_ht(u: float, v: float) -> float:
        t_len = base_thick * (1.0 - u) + tip_thick * u
        edge = math.sqrt(max(0.24, 1.0 - 0.62 * (v * v)))
        return 0.5 * t_len * edge

    return eval_mid, eval_ht


def build_ruby_spider_lily_v6(
    name: str,
    mats: dict,
    col: bpy.types.Collection,
    seed: int,
    D: float,
    petal_len_ratio: float,
    petal_w_ratio: float,
    recurve: float,
    wave_amp: float,
    stamen_len_ratio: float,
    stamen_spread_ratio: float,
    stem_len: float,
    hero_detail: bool = True,
) -> bpy.types.Object:
    """Lycoris radiata matching Phase 1.2 proportions relative to diameter D."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    _add_receptacle(bm, radius=0.056 * D, height=0.115 * D, mat_idx=2)
    add_curved_stem(bm, stem_len, 0.022 * D, mat_idx=2, cx=rng.uniform(-0.04, 0.04) * D)

    u_seg, v_seg = (24, 10) if hero_detail else (18, 8)
    for k in range(6):
        ang = (2.0 * math.pi * k / 6.0) + rng.uniform(-0.14, 0.14)
        plen = D * petal_len_ratio * rng.uniform(0.90, 1.12)
        pw = D * petal_w_ratio * rng.uniform(0.90, 1.12)
        em, eh = _make_spider_petal_funcs(
            length=plen,
            max_width=pw,
            recurve_deg=recurve + rng.uniform(-16.0, 18.0),
            lift_z=rng.uniform(0.05, 0.13),
            wave_amp=D * wave_amp * rng.uniform(0.85, 1.25),
            wave_freq=rng.uniform(3.4, 4.8),
            twist_deg=rng.uniform(-18.0, 18.0),
            base_thick=D * 0.013,
            tip_thick=D * 0.006,
            phase=rng.uniform(0.0, math.tau),
        )
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.024 * D, 0.0, 0.006 * D))
        build_thick_petal_bmesh(bm, u_seg, v_seg, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)

    for s in range(6):
        ang = (2.0 * math.pi * (s + 0.36) / 6.0) + rng.uniform(-0.18, 0.18)
        _add_v6_stamen(
            bm,
            angle=ang,
            length=D * stamen_len_ratio * rng.uniform(0.86, 1.16),
            spread_r=D * stamen_spread_ratio * rng.uniform(0.84, 1.18),
            arch_height=D * rng.uniform(0.05, 0.11),
            base_rad=D * 0.0072,
            tip_rad=D * 0.0034,
            curl_tip=D * rng.uniform(0.075, 0.135),
            lat_jitter=D * rng.uniform(-0.045, 0.045),
            fil_mat_idx=3,
            anther_mat_idx=4,
            anther_len=D * rng.uniform(0.044, 0.058),
            anther_rad=D * 0.0145,
        )
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "ruby", 1.00 if hero_detail else 0.85)
    return obj


def build_ruby_support_cluster_v6(name: str, mats: dict, col: bpy.types.Collection, seed: int = 801) -> bpy.types.Object:
    """Delicate 2-blossom asymmetric crimson supporting cluster (grounds eyelid without forming a hedge!)."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    specs = [
        (Vector((-0.005, -0.002, 0.002)), 0.018, 6, 0.10, -0.08),
        (Vector((0.011, 0.006, -0.002)),  0.013, 5, -0.16, 0.12),
    ]
    for off, plen, pcnt, rx, ry in specs:
        xf_root = Matrix.Translation(off) @ Euler((rx, ry, rng.uniform(0.0, math.tau)), "XYZ").to_matrix().to_4x4()
        build_curved_tube_bmesh(bm, [xf_root @ Vector((0, 0, -0.005)), xf_root @ Vector((0, 0, 0.002))], [0.0022, 0.0034], radial_segs=8, mat_index=2)
        for k in range(pcnt):
            ang = 2 * math.pi * k / pcnt + rng.uniform(-0.16, 0.16)
            em, eh = _soft_organic_petal(
                plen * rng.uniform(0.88, 1.14), plen * rng.uniform(0.28, 0.36),
                arch_deg=rng.uniform(72.0, 106.0), cup_depth=0.0018, tip_point=0.70,
                base_t=0.0012, tip_t=0.00042, wave=0.0009, phase=rng.uniform(0.0, math.tau),
            )
            xf = xf_root @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0016, 0.0, 0.0007))
            build_thick_petal_bmesh(bm, 16, 7, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)
        for s in range(3):
            sa = 2 * math.pi * s / 3.0 + rng.uniform(-0.25, 0.25)
            sp = [xf_root @ Vector((0, 0, 0.001)), xf_root @ Vector((math.cos(sa) * 0.006, math.sin(sa) * 0.006, 0.008))]
            build_curved_tube_bmesh(bm, sp, [0.00048, 0.00028], radial_segs=6, mat_index=3)
            tang = (sp[-1] - sp[0]).normalized()
            perp = Vector((-math.sin(sa), math.cos(sa), 0.0))
            _add_smooth_bilobed_anther(bm, sp[-1], tang, perp, 0.0018, 0.00062, 4)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "ruby", 0.65)
    return obj


def build_rose_v6(name: str, mats: dict, col: bpy.types.Collection, seed: int, rings_spec: list, outer_scale: float = 1.0) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Rose_Ivory"], mats["MAT_Rose_OuterCream"], mats["MAT_Rose_InnerBlush"], mats["MAT_Rose_CoreShadow"]]
    bm = bmesh.new()
    # Smooth sculpted spiral bud core (zero holes!)
    pts = [Vector((0, 0, -0.002 * outer_scale)), Vector((0, 0, 0.003 * outer_scale)), Vector((0, 0, 0.007 * outer_scale))]
    build_curved_tube_bmesh(bm, pts, [0.0068 * outer_scale, 0.0052 * outer_scale, 0.0018 * outer_scale], radial_segs=12, mat_index=3)
    add_curved_stem(bm, 0.011 * outer_scale, 0.0019 * outer_scale, mat_idx=3)

    golden = math.radians(137.508)
    pidx = 0
    for r_i, (cnt, base_r, h, w, tilt, lcurl, m_idx) in enumerate(rings_spec):
        for k in range(cnt):
            ang = pidx * golden + rng.uniform(-0.12, 0.12)
            em, eh = _smooth_rose_petal_funcs(
                height=h * outer_scale * rng.uniform(0.93, 1.08),
                width=w * outer_scale * rng.uniform(0.93, 1.08),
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
            build_thick_petal_bmesh(bm, 24, 14, em, eh, mat_index=chosen_m, xform=xf)
            pidx += 1
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "rose", 0.18)
    return obj


def build_iris_inner_wisp(name: str, mats: dict, col: bpy.types.Collection, seed: int, alt: bool = False) -> bpy.types.Object:
    """Asymmetric delicate golden-amber wisps framing pupil organically (ZERO repeating clamshells/comb teeth!)."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_SatinGold"], mats["MAT_Iris_HoneyAmber"], mats["MAT_Iris_VelvetBronze"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    # Irregular organic lengths & widths fanning loosely outward (+X)
    blade_cfg = (
        [(rng.uniform(-6, 6), 0.026, 0.0030, 18.0, 0.0020, 0),
         (rng.uniform(-32, -16), 0.021, 0.0026, 28.0, 0.0008, 1),
         (rng.uniform(18, 34), 0.017, 0.0025, 32.0, 0.0006, 2)]
        if not alt else
        [(rng.uniform(-10, 8), 0.023, 0.0028, 22.0, 0.0018, 1),
         (rng.uniform(12, 26), 0.028, 0.0032, 26.0, 0.0012, 0),
         (rng.uniform(-28, -14), 0.015, 0.0024, 30.0, 0.0002, 2),
         (rng.uniform(28, 40), 0.014, 0.0022, 34.0, -0.0002, 3)]
    )
    for adeg, plen, pw, arch, zoff, midx in blade_cfg:
        em, eh = _soft_organic_petal(plen * rng.uniform(0.84, 1.18), pw * rng.uniform(0.82, 1.16), arch, pw * 0.16, 0.80, 0.00085, 0.00024, wave=0.00035, phase=rng.uniform(0, math.tau))
        xf = Matrix.Rotation(math.radians(adeg), 4, "Z") @ Matrix.Translation((0.0005, 0.0, zoff))
        build_thick_petal_bmesh(bm, 14, 6, em, eh, mat_index=midx, xform=xf)
    for s in (-1.0, 1.0):
        _add_gold_filament_with_bead(bm, angle=math.radians(s * rng.uniform(10.0, 22.0)), length=rng.uniform(0.009, 0.014), spread=rng.uniform(0.019, 0.029), mat_idx=0, tip_idx=1)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "iris", 0.04, root_lock=True)
    return obj


def build_iris_hero_gold_blossom(name: str, mats: dict, col: bpy.types.Collection, seed: int, scale: float = 1.0) -> bpy.types.Object:
    """Focal antique satin-gold & honey-amber miniature blossom (3 roughness tiers, unmistakable at macro!)."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_SatinGold"], mats["MAT_Iris_HoneyAmber"], mats["MAT_Iris_VelvetBronze"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, 0.0038 * scale, mat_idx=3, gold_idx=0)
    tiers = [
        (6, 0.0018, 0.0115, 0.0046, 18.0, 0.0024, 0),  # Satin antique gold inner cup
        (9, 0.0032, 0.0175, 0.0054, 32.0, 0.0008, 1),  # Honey amber sculpted mid petals
        (9, 0.0040, 0.0205, 0.0048, 46.0, -0.0006, 2), # Velvet bronze outer framing ring
    ]
    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2 * math.pi * (k + 0.42 * (ti % 2)) / cnt + rng.uniform(-0.18, 0.18)
            em, eh = _soft_organic_petal(
                plen * scale * rng.uniform(0.80, 1.22),
                pw * scale * rng.uniform(0.86, 1.16),
                adeg + rng.uniform(-8.0, 9.0),
                pw * scale * 0.20, 0.62, 0.0011 * scale, 0.00032 * scale,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro * scale, 0.0, zoff * scale))
            build_thick_petal_bmesh(bm, 14, 6, em, eh, mat_index=midx, xform=xf)
    for f in range(5):
        ang = 2 * math.pi * f / 5.0 + rng.uniform(-0.22, 0.22)
        _add_gold_filament_with_bead(bm, angle=ang, length=0.011 * scale * rng.uniform(0.85, 1.2), spread=0.009 * scale, mat_idx=0, tip_idx=1)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "iris", 0.09, root_lock=True)
    return obj


def build_iris_amber_spray(name: str, mats: dict, col: bpy.types.Collection, seed: int, scale: float = 1.0) -> bpy.types.Object:
    """Elongated sculpted amber-copper radial florets weaving organic botanical depth between hero gold blossoms."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_SatinGold"], mats["MAT_Iris_HoneyAmber"], mats["MAT_Iris_VelvetBronze"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, 0.0028 * scale, mat_idx=3, gold_idx=1)
    for k in range(7):
        ang = 2 * math.pi * k / 7.0 + rng.uniform(-0.22, 0.22)
        em, eh = _soft_organic_petal(
            0.018 * scale * rng.uniform(0.75, 1.28),
            0.0038 * scale * rng.uniform(0.82, 1.18),
            rng.uniform(22.0, 44.0), 0.0008 * scale, 0.78, 0.00095 * scale, 0.00028 * scale,
            wave=0.0003 * scale, phase=rng.uniform(0, math.tau),
        )
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0022 * scale, 0.0, 0.0008 * scale))
        build_thick_petal_bmesh(bm, 14, 5, em, eh, mat_index=(0 if k % 3 == 0 else (1 if k % 2 == 0 else 2)), xform=xf)
    for f in range(3):
        _add_gold_filament_with_bead(bm, angle=2 * math.pi * f / 3.0 + rng.uniform(-0.3, 0.3), length=0.012 * scale, spread=0.011 * scale, mat_idx=0, tip_idx=1)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "iris", 0.10, root_lock=True)
    return obj


def build_iris_limbal_bronze(name: str, mats: dict, col: bpy.types.Collection, seed: int, scale: float = 1.0) -> bpy.types.Object:
    """Deep velvet bronze & espresso outer transition buds bridging iris -> pearl sclera roses."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_SatinGold"], mats["MAT_Iris_HoneyAmber"], mats["MAT_Iris_VelvetBronze"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, 0.0032 * scale, mat_idx=3, gold_idx=2)
    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate([
        (6, 0.0018, 0.010, 0.0044, 20.0, 0.0018, 1),
        (9, 0.0030, 0.014, 0.0048, 34.0, 0.0004, 2),
        (10, 0.0038, 0.016, 0.0044, 48.0, -0.0006, 3),
    ]):
        for k in range(cnt):
            ang = 2 * math.pi * (k + 0.4 * ti) / cnt + rng.uniform(-0.2, 0.2)
            em, eh = _soft_organic_petal(plen * scale * rng.uniform(0.84, 1.2), pw * scale, adeg, pw * scale * 0.18, 0.58, 0.0010 * scale, 0.0003 * scale)
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro * scale, 0.0, zoff * scale))
            build_thick_petal_bmesh(bm, 12, 5, em, eh, mat_index=midx, xform=xf)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v6_vertex_colors(obj, "iris", 0.06, root_lock=True)
    return obj


def render_proto(scene: bpy.types.Scene, col_l: bpy.types.Collection, col_c: bpy.types.Collection, prefix: str, target_pt: Vector, dist: float, include_front: bool = False) -> None:
    make_area_light("KEY", (0.14, -0.10, 0.18), target_pt, energy=0.95, color=hex_rgba("#FFF5E8")[:3], size=0.14, col=col_l)
    make_area_light("FILL", (-0.15, 0.08, 0.09), target_pt, energy=0.30, color=hex_rgba("#DCE8FF")[:3], size=0.18, col=col_l)
    make_area_light("RIM", (0.02, 0.14, -0.11), target_pt, energy=1.10, color=hex_rgba("#FFD2BC")[:3], size=0.16, col=col_l)
    views = [
        ("3q", (target_pt.x + dist * 0.62, target_pt.y - dist * 0.44, target_pt.z + dist * 0.65), 58.0),
        ("macro", (target_pt.x + dist * 0.12, target_pt.y - dist * 0.08, target_pt.z + dist * 0.48), 96.0),
    ]
    if include_front:
        views.insert(0, ("front", (target_pt.x, target_pt.y, target_pt.z + dist * 1.15), 55.0))
    for vname, loc, lens in views:
        scene.camera = make_camera_y_up(f"CAM_{prefix}_{vname}", loc, target_pt, lens=lens, col=col_c)
        scene.render.filepath = str(REND_DIR / f"{prefix}_{vname}.png")
        bpy.ops.render.render(write_still=True)


def save_ruby_v6() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=36, width=640, height=640)
    col, cl, cc = new_collection("Ruby_V6"), new_collection("L"), new_collection("C")
    mats = build_v6_materials()
    # Hero D=0.072m: petal 0.50-0.55D, width 0.088-0.102D, stamen 0.85-1.02D
    hero_a = build_ruby_spider_lily_v6("SM_Ruby_Hero_A", mats, col, 601, D=0.072, petal_len_ratio=0.52, petal_w_ratio=0.095, recurve=128.0, wave_amp=0.018, stamen_len_ratio=0.88, stamen_spread_ratio=0.62, stem_len=0.022, hero_detail=True)
    hero_b = build_ruby_spider_lily_v6("SM_Ruby_Hero_B", mats, col, 602, D=0.070, petal_len_ratio=0.55, petal_w_ratio=0.088, recurve=148.0, wave_amp=0.020, stamen_len_ratio=0.98, stamen_spread_ratio=0.68, stem_len=0.024, hero_detail=True)
    med_a = build_ruby_spider_lily_v6("SM_Ruby_Medium_A", mats, col, 603, D=0.050, petal_len_ratio=0.50, petal_w_ratio=0.104, recurve=112.0, wave_amp=0.016, stamen_len_ratio=0.68, stamen_spread_ratio=0.50, stem_len=0.016, hero_detail=False)
    med_b = build_ruby_spider_lily_v6("SM_Ruby_Medium_B", mats, col, 604, D=0.048, petal_len_ratio=0.48, petal_w_ratio=0.108, recurve=124.0, wave_amp=0.017, stamen_len_ratio=0.72, stamen_spread_ratio=0.54, stem_len=0.016, hero_detail=False)
    sup = build_ruby_support_cluster_v6("SM_Ruby_Support_Cluster", mats, col, 605)
    for o in (hero_b, med_a, med_b, sup):
        o.hide_render = True
    render_proto(scene, cl, cc, "v6_hero_spider_lily", Vector((0, 0, 0.016)), 0.145, include_front=True)
    for o in (hero_b, med_a, med_b, sup):
        o.hide_render = False
    out = PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v6.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"SAVED {out}")


def save_rose_v6() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=36, width=640, height=640)
    col, cl, cc = new_collection("Rose_V6"), new_collection("L"), new_collection("C")
    mats = build_v6_materials()
    # Ring diameters: inner 0.18-0.24D, mid 0.40-0.62D, outer 0.70-1.00D
    r_hero_a = build_rose_v6("SM_PearlRose_Hero_A", mats, col, 611, [(5, 0.0020, 0.019, 0.017, 13, 0.08, 3), (7, 0.0044, 0.024, 0.024, 24, 0.22, 2), (9, 0.0076, 0.029, 0.032, 39, 0.36, 0), (11, 0.0110, 0.033, 0.039, 56, 0.48, 1)], 1.00)
    r_hero_b = build_rose_v6("SM_PearlRose_Hero_B", mats, col, 612, [(5, 0.0022, 0.019, 0.018, 14, 0.10, 3), (8, 0.0048, 0.025, 0.025, 28, 0.24, 2), (9, 0.0080, 0.030, 0.033, 44, 0.38, 0), (10, 0.0114, 0.034, 0.040, 58, 0.50, 1)], 0.96)
    r_med_c = build_rose_v6("SM_PearlRose_Medium_C", mats, col, 613, [(5, 0.0020, 0.018, 0.016, 12, 0.06, 3), (7, 0.0042, 0.023, 0.023, 22, 0.18, 2), (8, 0.0072, 0.027, 0.029, 36, 0.30, 0), (9, 0.0102, 0.030, 0.034, 48, 0.38, 1)], 0.80)
    r_small = build_rose_v6("SM_PearlRose_Small_Bud", mats, col, 614, [(4, 0.0018, 0.016, 0.014, 10, 0.06, 3), (6, 0.0038, 0.021, 0.020, 20, 0.16, 2), (7, 0.0062, 0.024, 0.025, 34, 0.26, 0)], 0.62)
    for o in (r_hero_b, r_med_c, r_small):
        o.hide_render = True
    render_proto(scene, cl, cc, "v6_pearl_rose", Vector((0, 0, 0.012)), 0.088)
    for o in (r_hero_b, r_med_c, r_small):
        o.hide_render = False
    out = PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v6.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"SAVED {out}")


def save_iris_v6() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=36, width=640, height=640)
    col, cl, cc = new_collection("Iris_V6"), new_collection("L"), new_collection("C")
    mats = build_v6_materials()
    wa = build_iris_inner_wisp("SM_Iris_InnerWisp_A", mats, col, 621, alt=False)
    wb = build_iris_inner_wisp("SM_Iris_InnerWisp_B", mats, col, 622, alt=True)
    ha = build_iris_hero_gold_blossom("SM_Iris_HeroGold_A", mats, col, 623, 1.00)
    hb = build_iris_hero_gold_blossom("SM_Iris_HeroGold_B", mats, col, 624, 0.90)
    sp = build_iris_amber_spray("SM_Iris_AmberSpray_C", mats, col, 625, 1.00)
    lb = build_iris_limbal_bronze("SM_Iris_LimbalBronze_D", mats, col, 626, 0.95)
    for o in (wa, wb, hb, sp, lb):
        o.hide_render = True
    render_proto(scene, cl, cc, "v6_iris_hero_gold", Vector((0, 0, 0.004)), 0.056)
    ha.hide_render = True
    sp.hide_render = False
    render_proto(scene, cl, cc, "v6_iris_amber_spray", Vector((0, 0, 0.004)), 0.052)
    for o in (wa, wb, ha, hb, sp, lb):
        o.hide_render = False
    out = PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v6.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"SAVED {out}")


def main() -> None:
    save_ruby_v6()
    save_rose_v6()
    save_iris_v6()
    print("=== V6 PHASE 1 PROTOTYPES COMPLETE ===")


if __name__ == "__main__":
    main()
