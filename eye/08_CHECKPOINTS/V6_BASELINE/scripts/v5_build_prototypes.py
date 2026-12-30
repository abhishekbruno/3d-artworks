"""V5 Gate B: Hero-Quality Organic Botanical Prototypes.

Upgrades over V3.3:
- Ruby Spider Lily (5 variants):
  * SM_Ruby_LidCrease_Cluster (asymmetric 3-blossom velvet crimson micro-cluster — zero X-grid repetition!)
  * SM_Ruby_SpiderLily_Mid_A & Mid_B (two distinct asymmetric 6-petal Lycoris radiata)
  * SM_Ruby_SpiderLily_Hero_Open & Hero_Curled (expressive recurved outer contour & rear lilies)
- Pearl Garden Rose (5 variants):
  * Full_A, Full_B, Cupped_C, Medium_D, MiniFiller_Bud (warm champagne-ivory inner spiral #BDB4A8, zero dark holes)
- Amber / Honey-Gold / Bronze Iris (5 organic miniature variants — ZERO sunflower/gear teeth, ZERO brown polka-dots!):
  * SM_Iris_InnerFiligree_A & InnerFiligree_B (delicate asymmetric micro-florets w/ fine curved radial filaments, famAmp=0.05!)
  * SM_Iris_HoneyFloret_A & HoneyFloret_B (lush miniature honey-gold layered blossoms, asymmetric petal lengths, espresso hearts)
  * SM_Iris_BronzeBud_Outer (compact antique-bronze & copper cluster bridging iris -> sclera roses)

Saves (preserving V3.3 & prior checkpoints untouched):
  02_BOTANICAL_PROTOTYPES\\Ruby_Spider_Lily\\ruby_spider_lily_v5.blend
  02_BOTANICAL_PROTOTYPES\\Pearl_Garden_Rose\\pearl_garden_rose_v5.blend
  02_BOTANICAL_PROTOTYPES\\Amber_Ornamental_Flower\\amber_iris_v5.blend
  09_VALIDATION\\v5_prototypes\\*.png  (Gate B visual proof!)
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
from build_proto_spider_lily import _add_receptacle, _add_stamen_with_anther, _make_spider_petal_funcs
from build_proto_garden_rose import _add_rose_center_bud, _make_rose_petal_funcs
from build_proto_amber_iris import _add_gold_filament_with_bead, _add_jewel_center

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
TEX_NORMAL = ROOT / "05_MATERIALS" / "T_PetalVein_N.png"
REND_DIR = ROOT / "09_VALIDATION" / "v5_prototypes"
REND_DIR.mkdir(parents=True, exist_ok=True)


def _load_normal_img() -> bpy.types.Image | None:
    if not TEX_NORMAL.exists():
        return None
    img = bpy.data.images.load(str(TEX_NORMAL), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def make_v5_mat(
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

    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.56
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


def build_v5_materials() -> dict[str, bpy.types.Material]:
    return {
        # Rich velvety deep crimson spider lilies
        "MAT_Ruby_Deep": make_v5_mat("MAT_Ruby_Deep", "#7B0D14", "#2D0407", 0.76, 0.20, 0.0, 0.34, "#C42E36", 0.14, 0.008, 0.52, 0.18),
        "MAT_Ruby_ScarletTip": make_v5_mat("MAT_Ruby_ScarletTip", "#A8191F", "#42070A", 0.72, 0.22, 0.0, 0.34, "#D84140", 0.16, 0.009, 0.46, 0.18),
        "MAT_Ruby_CenterMaroon": make_v5_mat("MAT_Ruby_CenterMaroon", "#3D060A", "#180203", 0.84, 0.14, 0.0, 0.20, "#721117", 0.06, 0.005, 0.56, 0.14),
        "MAT_Ruby_Stamen": make_v5_mat("MAT_Ruby_Stamen", "#98151B", "#3A0508", 0.70, 0.22, 0.0, 0.28, "#CC2D36", 0.14, 0.004, 0.40, 0.12),
        "MAT_Ruby_Anther": make_v5_mat("MAT_Ruby_Anther", "#9C6828", "#42270A", 0.84, 0.14, 0.0, 0.24, "#D4A25E", 0.06, 0.003, 0.44, 0.14),

        # Warm champagne-ivory velvety garden roses (ZERO dark brown holes!)
        "MAT_Rose_Ivory": make_v5_mat("MAT_Rose_Ivory", "#DAD3C7", "#958D82", 0.78, 0.16, 0.0, 0.26, "#ECE6DC", 0.14, 0.007, 0.44, 0.12),
        "MAT_Rose_OuterCream": make_v5_mat("MAT_Rose_OuterCream", "#E0DAD0", "#9E968A", 0.76, 0.17, 0.0, 0.26, "#F2ECE2", 0.16, 0.007, 0.40, 0.12),
        "MAT_Rose_InnerBlush": make_v5_mat("MAT_Rose_InnerBlush", "#C6BEB2", "#888075", 0.80, 0.15, 0.0, 0.22, "#DCD5CA", 0.10, 0.006, 0.46, 0.10),
        "MAT_Rose_CoreShadow": make_v5_mat("MAT_Rose_CoreShadow", "#B6ADA0", "#7C746A", 0.82, 0.14, 0.0, 0.18, "#CEC5B8", 0.08, 0.005, 0.44, 0.10),

        # Deep burnished honey-amber, antique-gold, dark bronze & espresso iris (ZERO pale peach!)
        "MAT_Iris_Amber": make_v5_mat("MAT_Iris_Amber", "#7C3E08", "#261102", 0.60, 0.24, 0.06, 0.24, "#C27920", 0.10, 0.005, 0.56, 0.16),
        "MAT_Iris_HoneyGold": make_v5_mat("MAT_Iris_HoneyGold", "#A46514", "#361C04", 0.56, 0.26, 0.10, 0.24, "#DC9F38", 0.09, 0.005, 0.52, 0.15),
        "MAT_Iris_BronzeCopper": make_v5_mat("MAT_Iris_BronzeCopper", "#58270B", "#1A0902", 0.64, 0.22, 0.08, 0.20, "#995328", 0.08, 0.004, 0.60, 0.16),
        "MAT_Iris_Espresso": make_v5_mat("MAT_Iris_Espresso", "#220E04", "#0A0301", 0.82, 0.12, 0.0, 0.12, "#462312", 0.03, 0.003, 0.62, 0.12),
    }


def bake_v5_vertex_colors(obj: bpy.types.Object, fam: str, fam_amp: float, root_lock: bool = False) -> None:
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
            ao = (0.46 + 0.54 * (r_xy ** 0.72)) * (0.72 + 0.28 * (z_n ** 0.6)) * (0.76 + 0.24 * expose_n)
            ao_vert[i] = max(0.42, min(1.0, ao))
        elif fam == "ruby":
            ao = (0.34 + 0.66 * (r_xy ** 0.65)) * (0.64 + 0.36 * expose_n)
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
            if root_lock:
                # Zero displacement at inner base -> zero iris intrusion over black pupil!
                flex = (r_norm ** 2.2) * 0.35
            elif tier <= 0.14:
                flex = 0.05 * (r_norm ** 2.0)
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
        [rad * 1.10, rad * 0.90, rad * 0.70],
        radial_segs=7,
        mat_index=mat_idx,
    )


def _soft_organic_petal(length: float, max_width: float, arch_deg: float, cup_depth: float, tip_point: float, base_t: float, tip_t: float, wave: float = 0.0, phase: float = 0.0):
    arch = math.radians(arch_deg)
    steps = 16
    cr, cz = [0.0], [0.0]
    seg = length / steps
    for i in range(1, steps + 1):
        u = i / steps
        ang = math.radians(24.0) - arch * (u ** 1.28)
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
        w_env = math.sin(math.pi * (u ** (0.62 + 0.14 * tip_point))) ** (0.68 + 0.25 * tip_point)
        hw = 0.5 * max_width * (0.12 + 0.88 * w_env)
        cup = cup_depth * (1.0 - v * v) * math.sin(u * math.pi)
        wavy = wave * math.sin(u * 9.0 + phase) * (v * v) * math.sin(u * math.pi)
        return Vector((r + nr * (cup + wavy), v * hw, z + nz * (cup + wavy)))

    def eval_ht(u: float, v: float) -> float:
        t = base_t * (1.0 - u) + tip_t * u
        return 0.5 * t * (0.72 + 0.28 * (1.0 - v * v))

    return eval_mid, eval_ht


def build_ruby_lid_crease_cluster(name: str, mats: dict, col: bpy.types.Collection, seed: int = 701) -> bpy.types.Object:
    """Asymmetric 3-blossom velvet crimson micro-cluster for seamless organic eyelid folds (ZERO X-grid!)."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    offsets = [
        (Vector((0.0, 0.0, 0.002)),       0.017, 6, 0.0, 0.0),
        (Vector((0.013, 0.008, -0.002)),  0.013, 5, 0.18, -0.10),
        (Vector((-0.012, 0.007, -0.002)), 0.012, 5, -0.16, -0.10),
    ]
    for off, plen, pcnt, rx, ry in offsets:
        xf_root = Matrix.Translation(off) @ Euler((rx, ry, rng.uniform(0.0, math.tau)), "XYZ").to_matrix().to_4x4()
        b_pts = [xf_root @ Vector((0.0, 0.0, -0.006)), xf_root @ Vector((0.0, 0.0, 0.002))]
        build_curved_tube_bmesh(bm, b_pts, [0.0024, 0.0036], radial_segs=7, mat_index=2)
        for k in range(pcnt):
            ang = 2 * math.pi * k / pcnt + rng.uniform(-0.14, 0.14)
            em, eh = _soft_organic_petal(
                plen * rng.uniform(0.88, 1.14), plen * rng.uniform(0.32, 0.42),
                arch_deg=rng.uniform(76.0, 108.0), cup_depth=0.0018, tip_point=0.65,
                base_t=0.0013, tip_t=0.00044, wave=0.0009, phase=rng.uniform(0.0, math.tau),
            )
            xf = xf_root @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0018, 0.0, 0.0008))
            build_thick_petal_bmesh(bm, 14, 6, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)
        # Tiny tucked crimson-gold center stamens (smooth rounded anthers!)
        for s in range(3):
            sa = 2 * math.pi * s / 3.0 + rng.uniform(-0.25, 0.25)
            sp = [xf_root @ Vector((0.0, 0.0, 0.001)), xf_root @ Vector((math.cos(sa) * 0.006, math.sin(sa) * 0.006, 0.008))]
            build_curved_tube_bmesh(bm, sp, [0.0005, 0.0003], radial_segs=6, mat_index=3)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0009, matrix=Matrix.Translation(sp[-1]))
            vset = set(ret["verts"])
            for f in bm.faces:
                if all(v in vset for v in f.verts):
                    f.material_index = 4
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v5_vertex_colors(obj, "ruby", 0.72)
    return obj


def build_ruby_spider_lily(name: str, mats: dict, col: bpy.types.Collection, seed: int, petal_len: float, petal_w: float, recurve: float, wave_amp: float, stamen_len: float, stamen_spread: float, stem_len: float) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Ruby_Deep"], mats["MAT_Ruby_ScarletTip"], mats["MAT_Ruby_CenterMaroon"], mats["MAT_Ruby_Stamen"], mats["MAT_Ruby_Anther"]]
    bm = bmesh.new()
    _add_receptacle(bm, radius=0.0052, height=0.010, mat_idx=2)
    add_curved_stem(bm, stem_len, 0.0018, mat_idx=2, cx=rng.uniform(-0.004, 0.004))

    for k in range(6):
        ang = (2.0 * math.pi * k / 6.0) + rng.uniform(-0.14, 0.14)
        em, eh = _make_spider_petal_funcs(
            length=petal_len * rng.uniform(0.88, 1.14),
            max_width=petal_w * rng.uniform(0.90, 1.12),
            recurve_deg=recurve + rng.uniform(-16.0, 18.0),
            lift_z=rng.uniform(0.05, 0.14),
            wave_amp=wave_amp * rng.uniform(0.85, 1.25),
            wave_freq=rng.uniform(3.2, 4.6),
            twist_deg=rng.uniform(-20.0, 20.0),
            base_thick=0.00145, tip_thick=0.00046, phase=rng.uniform(0.0, math.tau),
        )
        xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.0022, 0.0, 0.0006))
        build_thick_petal_bmesh(bm, 20, 8, em, eh, mat_index=(1 if k % 2 == 0 else 0), xform=xf)

    for s in range(6):
        ang = (2.0 * math.pi * (s + 0.35) / 6.0) + rng.uniform(-0.18, 0.18)
        _add_stamen_with_anther(
            bm, angle=ang, length=stamen_len * rng.uniform(0.84, 1.18),
            spread_r=stamen_spread * rng.uniform(0.82, 1.20), arch_height=rng.uniform(0.003, 0.009),
            base_rad=0.00058, tip_rad=0.00028, curl_tip=rng.uniform(0.005, 0.011),
            lat_jitter=rng.uniform(-0.004, 0.004), fil_mat_idx=3, anther_mat_idx=4,
            anther_len=0.0046, anther_rad=0.00125,
        )
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v5_vertex_colors(obj, "ruby", 1.00)
    return obj


def build_rose_v5(name: str, mats: dict, col: bpy.types.Collection, seed: int, rings_spec: list, outer_scale: float = 1.0) -> bpy.types.Object:
    rng = random.Random(seed)
    mat_list = [mats["MAT_Rose_Ivory"], mats["MAT_Rose_OuterCream"], mats["MAT_Rose_InnerBlush"], mats["MAT_Rose_CoreShadow"]]
    bm = bmesh.new()
    _add_rose_center_bud(bm, radius=0.0070 * outer_scale, mat_idx=3)
    add_curved_stem(bm, 0.012 * outer_scale, 0.0020 * outer_scale, mat_idx=3)

    golden = math.radians(137.508)
    pidx = 0
    for r_i, (cnt, base_r, h, w, tilt, lcurl, m_idx) in enumerate(rings_spec):
        for k in range(cnt):
            ang = pidx * golden + rng.uniform(-0.13, 0.13)
            em, eh = _make_rose_petal_funcs(
                height=h * outer_scale * rng.uniform(0.93, 1.08),
                width=w * outer_scale * rng.uniform(0.93, 1.09),
                tilt_deg=tilt + rng.uniform(-4.5, 5.5),
                cup_depth=(0.0055 + 0.0022 * r_i) * outer_scale,
                lip_curl=lcurl * rng.uniform(0.86, 1.20),
                edge_wave=(0.0005 + 0.0006 * r_i) * outer_scale,
                phase=rng.uniform(0.0, math.tau),
                base_thick=0.0013 * outer_scale, tip_thick=0.00046 * outer_scale,
                asym=rng.uniform(-0.80, 0.80),
            )
            rb = (base_r + 0.0016 + 0.0022 * (k / max(1, cnt))) * outer_scale
            zb = -0.0018 * r_i * outer_scale
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((rb, 0.0, zb)) @ Matrix.Rotation(math.radians(rng.uniform(-3.0, 3.0)), 4, "X")
            chosen_m = (1 if m_idx == 0 else 0) if (r_i >= 2 and rng.random() < 0.28) else m_idx
            build_thick_petal_bmesh(bm, 20, 14, em, eh, mat_index=chosen_m, xform=xf)
            pidx += 1
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v5_vertex_colors(obj, "rose", 0.18)
    return obj


def build_iris_inner_filigree(name: str, mats: dict, col: bpy.types.Collection, seed: int) -> bpy.types.Object:
    """Delicate overlapping organic bronze-gold botanical spray fanning OUTWARD (+X) from pupil edge (ZERO shell wedges or polka-dots!)."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_Amber"], mats["MAT_Iris_HoneyGold"], mats["MAT_Iris_BronzeCopper"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    # Wide organic fan of slender petals of unequal lengths & deep bronze/amber variation
    for adeg, plen, pw, arch, zoff, midx in [
        (rng.uniform(-4, 4),   rng.uniform(0.025, 0.032), 0.0036, 22.0, 0.0020, 1),
        (rng.uniform(-29,-21), rng.uniform(0.020, 0.027), 0.0033, 28.0, 0.0008, 0),
        (rng.uniform(21, 30),  rng.uniform(0.019, 0.027), 0.0033, 30.0, 0.0008, 2),
        (rng.uniform(-14,-8),  rng.uniform(0.015, 0.021), 0.0030, 16.0, 0.0026, 2),
        (rng.uniform(9, 15),   rng.uniform(0.015, 0.022), 0.0030, 18.0, 0.0024, 0),
        (rng.uniform(-38,-31), rng.uniform(0.014, 0.019), 0.0028, 34.0, -0.0002, 3),
        (rng.uniform(31, 39),  rng.uniform(0.013, 0.019), 0.0028, 34.0, -0.0002, 3),
    ]:
        em, eh = _soft_organic_petal(plen, pw, arch, pw * 0.16, 0.78, 0.0009, 0.00026, wave=0.00035, phase=rng.uniform(0.0, math.tau))
        xf = Matrix.Rotation(math.radians(adeg), 4, "Z") @ Matrix.Translation((0.0005, 0.0, zoff))
        build_thick_petal_bmesh(bm, 14, 6, em, eh, mat_index=midx, xform=xf)
    # Fine radiating golden-bronze filaments with tiny rounded tips
    for s in (-1.0, -0.35, 0.35, 1.0):
        ang = math.radians(s * rng.uniform(12.0, 24.0))
        _add_gold_filament_with_bead(bm, angle=ang, length=rng.uniform(0.010, 0.016), spread=rng.uniform(0.018, 0.028), mat_idx=1, tip_idx=0)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v5_vertex_colors(obj, "iris", 0.04, root_lock=True)
    return obj


def build_iris_honey_floret(name: str, mats: dict, col: bpy.types.Collection, seed: int, scale: float = 1.0, outer_bronze: bool = False) -> bpy.types.Object:
    """Intricate miniature asymmetric honey-gold/bronze botanical floret (ZERO repetitive sunflower/gear teeth!)."""
    rng = random.Random(seed)
    mat_list = [mats["MAT_Iris_Amber"], mats["MAT_Iris_HoneyGold"], mats["MAT_Iris_BronzeCopper"], mats["MAT_Iris_Espresso"]]
    bm = bmesh.new()
    _add_jewel_center(bm, 0.0038 * scale, mat_idx=3, gold_idx=(2 if outer_bronze else 1))
    tiers = (
        [(6, 0.0020, 0.011, 0.0046, 22.0, 0.0020, 2), (9, 0.0030, 0.015, 0.0052, 34.0, 0.0006, 0), (11, 0.0038, 0.018, 0.0048, 46.0, -0.0005, 3)]
        if outer_bronze else
        [(7, 0.0022, 0.012, 0.0050, 20.0, 0.0022, 1), (10, 0.0034, 0.017, 0.0056, 32.0, 0.0008, 0), (12, 0.0042, 0.020, 0.0052, 44.0, -0.0005, 2)]
    )
    for ti, (cnt, ro, plen, pw, adeg, zoff, midx) in enumerate(tiers):
        for k in range(cnt):
            ang = 2 * math.pi * (k + 0.45 * (ti % 2)) / cnt + rng.uniform(-0.18, 0.18)
            em, eh = _soft_organic_petal(
                plen * scale * rng.uniform(0.78, 1.24),
                pw * scale * rng.uniform(0.84, 1.18),
                adeg + rng.uniform(-9.0, 9.0),
                pw * scale * 0.18, 0.55, 0.0011 * scale, 0.00034 * scale,
            )
            xf = Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((ro * scale, 0.0, zoff * scale))
            build_thick_petal_bmesh(bm, 12, 5, em, eh, mat_index=midx, xform=xf)
    for f in range(5 if outer_bronze else 7):
        ang = 2 * math.pi * f / (5 if outer_bronze else 7) + rng.uniform(-0.22, 0.22)
        _add_gold_filament_with_bead(bm, angle=ang, length=0.011 * scale * rng.uniform(0.8, 1.2), spread=0.009 * scale, mat_idx=1, tip_idx=0)
    obj = finalize_bmesh_object(name, bm, mat_list, col)
    bake_v5_vertex_colors(obj, "iris", 0.14 if outer_bronze else 0.10, root_lock=True)
    return obj


def render_gate_b(scene: bpy.types.Scene, col_l: bpy.types.Collection, col_c: bpy.types.Collection, prefix: str, target_pt: Vector, dist: float) -> None:
    make_area_light("KEY", (0.14, -0.10, 0.16), target_pt, energy=0.90, color=hex_rgba("#FFF4E6")[:3], size=0.14, col=col_l)
    make_area_light("FILL", (-0.15, 0.06, 0.08), target_pt, energy=0.28, color=hex_rgba("#DCE8FF")[:3], size=0.18, col=col_l)
    make_area_light("RIM", (0.02, 0.14, -0.11), target_pt, energy=1.05, color=hex_rgba("#FFD2BC")[:3], size=0.16, col=col_l)
    for vname, loc, lens in [
        ("3q", (target_pt.x + dist * 0.62, target_pt.y - dist * 0.44, target_pt.z + dist * 0.65), 58.0),
        ("macro", (target_pt.x + dist * 0.15, target_pt.y - dist * 0.12, target_pt.z + dist * 0.56), 85.0),
    ]:
        scene.camera = make_camera_y_up(f"CAM_{prefix}_{vname}", loc, target_pt, lens=lens, col=col_c)
        scene.render.filepath = str(REND_DIR / f"{prefix}_{vname}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    # 1. Ruby Spider Lily V5
    sc = clear_scene()
    setup_cycles_optix(sc, samples=40, width=640, height=640)
    col, cl, cc = new_collection("PROTOTYPES_RUBY_V5"), new_collection("L"), new_collection("C")
    mats = build_v5_materials()
    lid_cl = build_ruby_lid_crease_cluster("SM_Ruby_LidCrease_Cluster", mats, col, 701)
    build_ruby_spider_lily("SM_Ruby_SpiderLily_Mid_A", mats, col, 702, 0.032, 0.0062, 118.0, 0.0017, 0.030, 0.022, 0.016)
    build_ruby_spider_lily("SM_Ruby_SpiderLily_Mid_B", mats, col, 703, 0.029, 0.0058, 134.0, 0.0020, 0.026, 0.019, 0.015)
    build_ruby_spider_lily("SM_Ruby_SpiderLily_Hero_Open", mats, col, 704, 0.044, 0.0074, 126.0, 0.0022, 0.048, 0.032, 0.022)
    build_ruby_spider_lily("SM_Ruby_SpiderLily_Hero_Curled", mats, col, 705, 0.040, 0.0070, 150.0, 0.0025, 0.044, 0.029, 0.020)
    for o in col.objects:
        o.hide_render = (o != lid_cl)
    render_gate_b(sc, cl, cc, "v5_ruby_cluster", Vector((0.0, 0.004, 0.006)), 0.095)
    for o in col.objects:
        o.hide_render = False
    out_r = PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v5.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_r))
    print(f"SAVED {out_r}")

    # 2. Pearl Garden Rose V5
    sc = clear_scene()
    setup_cycles_optix(sc, samples=40, width=640, height=640)
    col, cl, cc = new_collection("PROTOTYPES_ROSE_V5"), new_collection("L"), new_collection("C")
    mats = build_v5_materials()
    r_hero = build_rose_v5("SM_PearlGardenRose_Full_A", mats, col, 801, [
        (5, 0.0026, 0.019, 0.0160, 8.0, 0.14, 3),
        (7, 0.0054, 0.022, 0.0220, 19.0, 0.24, 2),
        (9, 0.0092, 0.025, 0.0275, 34.0, 0.36, 0),
        (11, 0.0136, 0.028, 0.0325, 50.0, 0.46, 1),
    ], 1.00)
    build_rose_v5("SM_PearlGardenRose_Full_B", mats, col, 802, [
        (6, 0.0028, 0.020, 0.0165, 9.0, 0.16, 3),
        (8, 0.0060, 0.023, 0.0225, 22.0, 0.26, 2),
        (10, 0.0100, 0.026, 0.0280, 38.0, 0.38, 0),
        (12, 0.0144, 0.029, 0.0330, 53.0, 0.48, 1),
    ], 1.04)
    build_rose_v5("SM_PearlGardenRose_Cupped_C", mats, col, 803, [
        (5, 0.0024, 0.018, 0.0155, 7.0, 0.12, 3),
        (7, 0.0052, 0.021, 0.0210, 16.0, 0.20, 2),
        (8, 0.0088, 0.024, 0.0260, 29.0, 0.30, 0),
        (10, 0.0126, 0.026, 0.0300, 42.0, 0.38, 1),
    ], 0.94)
    build_rose_v5("SM_PearlGardenRose_Medium_D", mats, col, 804, [
        (5, 0.0024, 0.018, 0.0155, 10.0, 0.16, 3),
        (7, 0.0054, 0.021, 0.0215, 24.0, 0.28, 0),
        (9, 0.0094, 0.025, 0.0280, 41.0, 0.40, 1),
    ], 0.88)
    build_rose_v5("SM_PearlGardenRose_MiniFiller_Bud", mats, col, 805, [
        (5, 0.0018, 0.015, 0.0130, 6.0, 0.08, 3),
        (6, 0.0038, 0.017, 0.0165, 14.0, 0.14, 2),
        (7, 0.0062, 0.019, 0.0195, 23.0, 0.20, 0),
    ], 0.70)
    for o in col.objects:
        o.hide_render = (o != r_hero)
    render_gate_b(sc, cl, cc, "v5_pearl_rose", Vector((0.0, 0.0, 0.013)), 0.12)
    for o in col.objects:
        o.hide_render = False
    out_w = PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v5.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_w))
    print(f"SAVED {out_w}")

    # 3. Amber / Honey-Gold / Bronze Iris V5 (ZERO gear teeth, ZERO polka-dots!)
    sc = clear_scene()
    setup_cycles_optix(sc, samples=40, width=640, height=640)
    col, cl, cc = new_collection("PROTOTYPES_IRIS_V5"), new_collection("L"), new_collection("C")
    mats = build_v5_materials()
    build_iris_inner_filigree("SM_Iris_InnerFiligree_A", mats, col, 901)
    build_iris_inner_filigree("SM_Iris_InnerFiligree_B", mats, col, 902)
    i_hero = build_iris_honey_floret("SM_Iris_HoneyFloret_A", mats, col, 903, scale=1.0, outer_bronze=False)
    build_iris_honey_floret("SM_Iris_HoneyFloret_B", mats, col, 904, scale=0.92, outer_bronze=False)
    build_iris_honey_floret("SM_Iris_BronzeBud_Outer", mats, col, 905, scale=0.88, outer_bronze=True)
    for o in col.objects:
        o.hide_render = (o != i_hero)
    render_gate_b(sc, cl, cc, "v5_amber_iris", Vector((0.0, 0.0, 0.008)), 0.075)
    for o in col.objects:
        o.hide_render = False
    out_i = PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v5.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_i))
    print(f"SAVED {out_i}")
    print("=== V5 GATE B PROTOTYPES COMPLETE ===")


if __name__ == "__main__":
    main()
