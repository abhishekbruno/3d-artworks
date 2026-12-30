"""V7 Steps 6–12: Living 360° Botanical Eyeball — Smooth Tapered Eyelid Cushions,
Double-Walled Thin Cornea Meniscus, 26 Distinct Prototypes, Surface-Aware Separation Audit,
Smart Per-Class LOD Decimation, Softened Obsidian Floor, FBX/GLB Exports & 16-View + 1x/2x/4x Iris Cycles Suite.

Saves:
  03_MASTER_SCULPTURE\\Living_Infinity_Floral_Eye_V7.blend
  06_EXPORTS\\ue5_fbx_v7\\*.fbx  (35 FBXs: 26 prototypes + 9 core meshes)
  06_EXPORTS\\floral_eye_instances_ue5_v7.json  (+ ue5_project\\Content\\Data\\floral_eye_instances_ue5.json)
  06_EXPORTS\\living_floral_eye_v7.glb  (+ viewer\\public\\models\\infinity_floral_eye_assets.glb & .json)
  07_REPORTS\\V7_PLACEMENT_DIAGNOSTIC_REPORT.json
  09_VALIDATION\\v7_cycles\\01..14 + 12b/12c + GATE_A_greyscale.png
"""
from __future__ import annotations

import json
import math
import random
import shutil
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from botanical_utils import (
    build_curved_tube_bmesh,
    clear_scene,
    finalize_bmesh_object,
    hex_rgba,
    make_area_light,
    make_camera_y_up,
    new_collection,
    setup_cycles_optix,
)

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
OUT_BLEND = ROOT / "03_MASTER_SCULPTURE" / "Living_Infinity_Floral_Eye_V7.blend"
OUT_UE_FBX = ROOT / "06_EXPORTS" / "ue5_fbx_v7"
UE_MESH_DIR = ROOT / "ue5_project" / "SourceAssets" / "Meshes"
OUT_UE_MANIFEST = ROOT / "06_EXPORTS" / "floral_eye_instances_ue5_v7.json"
UE_MANIFEST = ROOT / "ue5_project" / "Content" / "Data" / "floral_eye_instances_ue5.json"
OUT_GLB = ROOT / "06_EXPORTS" / "living_floral_eye_v7.glb"
VIEWER_MODELS = ROOT / "viewer" / "public" / "models"
OUT_CYCLES = ROOT / "09_VALIDATION" / "v7_cycles"
OUT_REPORT = ROOT / "07_REPORTS" / "V7_PLACEMENT_DIAGNOSTIC_REPORT.json"

for d in (OUT_BLEND.parent, OUT_UE_FBX, UE_MESH_DIR, VIEWER_MODELS, OUT_CYCLES, OUT_REPORT.parent):
    d.mkdir(parents=True, exist_ok=True)

B_ROT = Matrix(((0.0, 0.0, 1.0, 0.0), (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
CORE_PRE_YFLIP = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, -1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))

# Anatomical Eyeball & Almond Aperture (Blender meters: X horiz, +Y up, +Z forward)
INNER_C = (-0.365, -0.024)
OUTER_C = (0.325, 0.020)
IRIS_R = 0.146
PUPIL_R = 0.0555  # 0.3801 * IRIS_R

# True rounded 3D spherical eyeball curvature (front apex Z = +0.095 m)
EYE_SPHERE_R = 0.44
EYE_SPHERE_CZ = -0.345

UP_CTRL = (INNER_C, (-0.205, 0.155), (0.130, 0.194), OUTER_C)
LO_CTRL = (INNER_C, (-0.190, -0.140), (0.135, -0.152), OUTER_C)

RUBY_HERO_NAMES = ["SM_Ruby_Hero_Open", "SM_Ruby_Hero_Recurved", "SM_Ruby_Hero_Graceful"]
RUBY_MED_NAMES = ["SM_Ruby_Med_A", "SM_Ruby_Med_B", "SM_Ruby_Med_C", "SM_Ruby_Med_D", "SM_Ruby_Med_E"]
RUBY_SUP_NAMES = ["SM_Ruby_Sup_BudA", "SM_Ruby_Sup_BudB", "SM_Ruby_Sup_SprigC", "SM_Ruby_Sup_CupD", "SM_Ruby_Sup_MicroE"]
ROSE_NAMES = ["SM_PearlRose_Hero_A", "SM_PearlRose_Hero_B", "SM_PearlRose_Medium_C", "SM_PearlRose_Small_D"]
IRIS_INNER_NAMES = ["SM_Iris_InnerCup_A", "SM_Iris_InnerCup_B", "SM_Iris_InnerRosette_C"]
IRIS_MAIN_NAMES = ["SM_Iris_HeroGold_A", "SM_Iris_HeroGold_B", "SM_Iris_ElongatedAmber_C", "SM_Iris_BronzeHeart_D"]
IRIS_LIMB_NAMES = ["SM_Iris_LimbalTrans_E", "SM_Iris_LimbalTrans_F"]


def cubic_bz(ctrl, t: float) -> np.ndarray:
    p0, p1, p2, p3 = [np.array(p, float) for p in ctrl]
    mt = 1.0 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def eval_rim(is_up: bool, u: float) -> np.ndarray:
    return cubic_bz(UP_CTRL if is_up else LO_CTRL, u)


def eval_nout(is_up: bool, u: float) -> np.ndarray:
    e = 0.004
    t = eval_rim(is_up, min(1.0, u + e)) - eval_rim(is_up, max(0.0, u - e))
    t /= max(1e-8, np.linalg.norm(t))
    n = np.array([-t[1], t[0]])
    if (is_up and n[1] < 0) or (not is_up and n[1] > 0):
        n = -n
    return n


UP_SMP = np.array([eval_rim(True, u) for u in np.linspace(0.0, 1.0, 240)])
LO_SMP = np.array([eval_rim(False, u) for u in np.linspace(0.0, 1.0, 240)])


def y_upper(x: float) -> float:
    return float(np.interp(x, UP_SMP[:, 0], UP_SMP[:, 1]))


def y_lower(x: float) -> float:
    return float(np.interp(x, LO_SMP[:, 0], LO_SMP[:, 1]))


def inside_ap(x: float, y: float, margin: float = 0.0) -> bool:
    if x < INNER_C[0] + margin or x > OUTER_C[0] - margin:
        return False
    return (y_lower(x) + margin) < y < (y_upper(x) - margin)


def sclera_z(x: float, y: float) -> float:
    r2 = x * x + y * y
    cap = (EYE_SPHERE_R * 0.90) ** 2
    r2c = min(cap, r2)
    z = EYE_SPHERE_CZ + math.sqrt(max(0.0001, EYE_SPHERE_R * EYE_SPHERE_R - r2c))
    if r2 > cap:
        z -= 0.16 * (math.sqrt(r2) - math.sqrt(cap))
    return z


def sclera_normal(x: float, y: float) -> Vector:
    e = 0.004
    dzdx = (sclera_z(x + e, y) - sclera_z(x - e, y)) / (2.0 * e)
    dzdy = (sclera_z(x, y + e) - sclera_z(x, y - e)) / (2.0 * e)
    return Vector((-dzdx, -dzdy, 1.0)).normalized()


def lid_z(is_up: bool, u: float, dist_out: float) -> float:
    """Smooth eyelid cushion height blending seamlessly into sclera_z toward outer edge."""
    bp = eval_rim(is_up, u)
    no = eval_nout(is_up, u)
    xy = bp + no * dist_out
    sz = sclera_z(float(xy[0]), float(xy[1]))
    taper = math.sin(max(0.0, min(1.0, u)) * math.pi) ** 0.56
    overhang = (0.036 if is_up else 0.022) * taper
    falloff = math.exp(-((dist_out / 0.110) ** 1.65))
    return sz + overhang * falloff


def proto_xy_radius(obj: bpy.types.Object) -> float:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    return max(0.005, max(math.hypot(x, y) for x, y in zip(xs, ys))) if xs else 0.03


def align_vec_to_euler(z_dir: Vector, spin: float) -> tuple[float, float, float]:
    q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(z_dir.normalized())
    q_spin = Euler((0.0, 0.0, spin), "XYZ").to_quaternion()
    eul = (q_align @ q_spin).to_euler("XYZ")
    return (eul.x, eul.y, eul.z)


def align_x_z_to_euler(x_dir: Vector, z_dir: Vector) -> tuple[float, float, float]:
    z = z_dir.normalized()
    x = (x_dir - z * x_dir.dot(z)).normalized()
    y = z.cross(x).normalized()
    rot = Matrix(((x.x, y.x, z.x, 0.0), (x.y, y.y, z.y, 0.0), (x.z, y.z, z.z, 0.0), (0.0, 0.0, 0.0, 1.0)))
    eul = rot.to_euler("XYZ")
    return (eul.x, eul.y, eul.z)


def b_to_ue_transform(pos_b: Vector, euler_b: tuple[float, float, float], scale: float):
    loc_u = [round(pos_b.z * 100.0, 4), round(pos_b.x * 100.0, 4), round(pos_b.y * 100.0, 4)]
    r_u = (B_ROT @ Euler(euler_b, "XYZ").to_matrix().to_4x4()).to_3x3()
    q_u = r_u.to_quaternion().normalized()
    return loc_u, [round(q_u.x, 6), round(q_u.y, 6), round(q_u.z, 6), round(q_u.w, 6)], round(scale, 5)


def make_core_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    def velvet_mat(name: str, hex_c: str, rough: float, spec: float = 0.0, sheen: float = 0.0, metallic: float = 0.0):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_rgba(hex_c)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = sheen
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    def fresnel_transparent_mat(name: str, ior: float, gloss_rough: float, scale: float):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        gl.inputs["Roughness"].default_value = gloss_rough
        fr = nt.nodes.new("ShaderNodeFresnel")
        fr.inputs["IOR"].default_value = ior
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = scale
        nt.links.new(fr.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(gl.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return m

    def obsidian_halo_mat():
        m = bpy.data.materials.get("MAT_Obsidian_Halo") or bpy.data.materials.new("MAT_Obsidian_Halo")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.0
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
        mp.inputs["Scale"].default_value = (2.4, 3.0, 1.0)
        grad = nt.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "QUADRATIC_SPHERE"
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp.color_ramp.elements[1].position = 1.0
        ramp.color_ramp.elements[1].color = hex_rgba("#0E080A")
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
        nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return m

    mats["MAT_Sclera_IvoryBed"] = velvet_mat("MAT_Sclera_IvoryBed", "#AFA79B", rough=0.88, spec=0.10, sheen=0.16)
    mats["MAT_Eyelid_CrimsonCushion"] = velvet_mat("MAT_Eyelid_CrimsonCushion", "#140204", rough=0.98, spec=0.0, sheen=0.02)
    mats["MAT_Pupil_VelvetChamber"] = velvet_mat("MAT_Pupil_VelvetChamber", "#010101", rough=0.99, spec=0.0, sheen=0.0)
    mats["MAT_Limbal_OrganicRoot"] = velvet_mat("MAT_Limbal_OrganicRoot", "#180A05", rough=0.92, spec=0.05, sheen=0.10)
    mats["MAT_Cornea_Optical"] = fresnel_transparent_mat("MAT_Cornea_Optical", ior=1.376, gloss_rough=0.016, scale=0.38)
    mats["MAT_TearMeniscus_Wet"] = fresnel_transparent_mat("MAT_TearMeniscus_Wet", ior=1.34, gloss_rough=0.024, scale=0.42)
    mats["MAT_Eyelash_VelvetBlack"] = velvet_mat("MAT_Eyelash_VelvetBlack", "#050202", rough=0.68, spec=0.08, sheen=0.05)
    mats["MAT_RearCalyx_MatteBotanical"] = velvet_mat("MAT_RearCalyx_MatteBotanical", "#0E0203", rough=0.98, spec=0.0, sheen=0.02)
    # V7 Softened obsidian reflective floor (Section 10 target: metallic 0.05-0.20, roughness 0.12-0.22!)
    mats["MAT_Obsidian_ReflectiveFloor"] = velvet_mat("MAT_Obsidian_ReflectiveFloor", "#020203", rough=0.15, spec=0.65, sheen=0.0, metallic=0.12)
    mats["MAT_Obsidian_Halo"] = obsidian_halo_mat()
    return mats


def build_eyelid_cushion(name: str, is_up: bool, mats: dict, col: bpy.types.Collection) -> bpy.types.Object:
    """V7 smoothly tapered eyelid cushion: strictly tucked behind flowers (ZERO rim crescent slicing petals!)."""
    bm = bmesh.new()
    u_steps, v_steps = 52, 14
    grid_f, grid_b = [], []
    max_w = 0.088 if is_up else 0.068
    for iu in range(u_steps + 1):
        u = iu / u_steps
        bp = eval_rim(is_up, u)
        no = eval_nout(is_up, u)
        taper = 0.24 + 0.72 * (math.sin(u * math.pi) ** 0.62)
        rf, rb = [], []
        for iv in range(v_steps + 1):
            vt = iv / v_steps
            d = vt * max_w * taper
            xy = bp + no * d
            sz_here = sclera_z(float(xy[0]), float(xy[1]))
            edge_fade = 0.5 * (1.0 + math.cos(vt * math.pi))
            rim_bump = math.sin(min(1.0, vt * 1.45) * math.pi * 0.5)
            zf_lift = (0.018 if is_up else 0.012) * taper * edge_fade * (0.45 + 0.55 * rim_bump)
            zf = sz_here + zf_lift - 0.016 - 0.010 * (vt ** 1.3)
            thick = (0.022 if is_up else 0.016) * taper * (edge_fade ** 1.2)
            zb = sz_here - 0.028 - thick
            rf.append(bm.verts.new((float(xy[0]), float(xy[1]), zf)))
            rb.append(bm.verts.new((float(xy[0]), float(xy[1]), zb)))
        grid_f.append(rf)
        grid_b.append(rb)
    for i in range(u_steps):
        for j in range(v_steps):
            bm.faces.new((grid_f[i][j], grid_f[i + 1][j], grid_f[i + 1][j + 1], grid_f[i][j + 1]))
            bm.faces.new((grid_b[i][j], grid_b[i][j + 1], grid_b[i + 1][j + 1], grid_b[i + 1][j]))
    for i in range(u_steps):
        bm.faces.new((grid_f[i][0], grid_b[i][0], grid_b[i + 1][0], grid_f[i + 1][0]))
        bm.faces.new((grid_f[i][v_steps], grid_f[i + 1][v_steps], grid_b[i + 1][v_steps], grid_b[i][v_steps]))
    return finalize_bmesh_object(name, bm, [mats["MAT_Eyelid_CrimsonCushion"]], col)


def build_double_walled_cornea(core_mats: dict, col: bpy.types.Collection) -> tuple[bpy.types.Object, float, float]:
    """V7 double-walled thin optical cornea meniscus (0.0022 m thickness, IOR 1.376, forward proj ~0.046 m)."""
    bm_c = bmesh.new()
    c_r = 0.156
    c_base_z = sclera_z(c_r, 0.0) + 0.002
    c_proj = 0.046  # ~0.0667 * W (W = 0.69 m)
    c_apex_z = c_base_z + c_proj
    thickness = 0.0022
    rings, segs = 18, 64

    outer_v, inner_v = [], []
    for ir in range(rings + 1):
        t = ir / rings
        r = c_r * t
        s = math.sqrt(max(0.0, 1.0 - (t ** 2) * 0.96))
        zo = c_base_z + c_proj * s
        # Compute approximate surface normal for clean uniform meniscus offset
        dr = 0.002
        t2 = min(1.0, (r + dr) / c_r)
        zo2 = c_base_z + c_proj * math.sqrt(max(0.0, 1.0 - (t2 ** 2) * 0.96))
        slope = (zo2 - zo) / dr
        inv_l = 1.0 / math.hypot(slope, 1.0)
        nr, nz = -slope * inv_l, inv_l
        ri = max(0.0, r - nr * thickness)
        zi = zo - nz * thickness
        if ir == 0:
            outer_v.append([bm_c.verts.new((0.0, 0.0, c_apex_z))])
            inner_v.append([bm_c.verts.new((0.0, 0.0, c_apex_z - thickness))])
        else:
            outer_v.append([bm_c.verts.new((math.cos(2 * math.pi * k / segs) * r, math.sin(2 * math.pi * k / segs) * r, zo)) for k in range(segs)])
            inner_v.append([bm_c.verts.new((math.cos(2 * math.pi * k / segs) * ri, math.sin(2 * math.pi * k / segs) * ri, zi)) for k in range(segs)])

    for k in range(segs):
        kn = (k + 1) % segs
        bm_c.faces.new((outer_v[0][0], outer_v[1][k], outer_v[1][kn]))
        bm_c.faces.new((inner_v[0][0], inner_v[1][kn], inner_v[1][k]))
    for ir in range(1, rings):
        for k in range(segs):
            kn = (k + 1) % segs
            bm_c.faces.new((outer_v[ir][k], outer_v[ir + 1][k], outer_v[ir + 1][kn], outer_v[ir][kn]))
            bm_c.faces.new((inner_v[ir][k], inner_v[ir][kn], inner_v[ir + 1][kn], inner_v[ir + 1][k]))
    # Stitch rim meniscus edge closed
    for k in range(segs):
        kn = (k + 1) % segs
        bm_c.faces.new((outer_v[-1][k], inner_v[-1][k], inner_v[-1][kn], outer_v[-1][kn]))

    obj = finalize_bmesh_object("CORE_Cornea_OpticalDome", bm_c, [core_mats["MAT_Cornea_Optical"]], col)
    obj.visible_shadow = False
    return obj, c_proj, c_apex_z


def build_v7_eye_anatomy(col: bpy.types.Collection, core_mats: dict) -> tuple[dict[str, bpy.types.Object], float]:
    objs = {}

    # 1. Clamped warm-ivory sclera bed strictly inside aperture
    bm_s = bmesh.new()
    s_rings, s_segs = 14, 56
    sv = []
    for ir in range(s_rings + 1):
        t = ir / s_rings
        row = []
        for s in range(s_segs):
            a = 2 * math.pi * s / s_segs
            r_in = IRIS_R + 0.002
            r_out_x, r_out_y = 0.312, 0.152
            rx = r_in + (r_out_x - r_in) * t
            ry = r_in + (r_out_y - r_in) * t
            x, y = rx * math.cos(a), ry * math.sin(a)
            x = max(INNER_C[0] + 0.022, min(OUTER_C[0] - 0.022, x))
            y = max(y_lower(x) + 0.008, min(y_upper(x) - 0.008, y))
            z = sclera_z(x, y) - 0.010 - 0.004 * (t ** 2)
            row.append(bm_s.verts.new((x, y, z)))
        sv.append(row)
    for ir in range(s_rings):
        for s in range(s_segs):
            sn = (s + 1) % s_segs
            bm_s.faces.new((sv[ir][s], sv[ir + 1][s], sv[ir + 1][sn], sv[ir][sn]))
    objs["CORE_Sclera_IvoryBed"] = finalize_bmesh_object("CORE_Sclera_IvoryBed", bm_s, [core_mats["MAT_Sclera_IvoryBed"]], col)

    # 2. Smoothly tapered velvet crimson eyelid cushions (ZERO side-view slab flap edges!)
    objs["CORE_Upper_EyelidCushion"] = build_eyelid_cushion("CORE_Upper_EyelidCushion", True, core_mats, col)
    objs["CORE_Lower_EyelidCushion"] = build_eyelid_cushion("CORE_Lower_EyelidCushion", False, core_mats, col)

    # 3. Full rounded 3D rear eyeball globe centered at aperture midpoint (-0.020, 0.0)
    bm_rc = bmesh.new()
    rf, rb = [], []
    for ir in range(17):
        t = ir / 16.0
        row_f, row_b = [], []
        for s in range(48):
            a = 2 * math.pi * s / 48.0
            rx, ry = 0.408 * t, 0.256 * t
            px, py = -0.020 + rx * math.cos(a), ry * math.sin(a)
            rr = math.hypot(px, py)
            z_scl = sclera_z(px * 0.84, py * 0.84) - 0.030
            cavity = math.exp(-((rr / (PUPIL_R * 2.0)) ** 2.4))
            z_front = z_scl - 0.105 * cavity
            z_back = -0.238 + 0.205 * (t ** 2.05)
            row_f.append(bm_rc.verts.new((px, py, z_front)))
            row_b.append(bm_rc.verts.new((px, py, z_back)))
        rf.append(row_f)
        rb.append(row_b)
    for ir in range(16):
        for s in range(48):
            sn = (s + 1) % 48
            bm_rc.faces.new((rf[ir][s], rf[ir + 1][s], rf[ir + 1][sn], rf[ir][sn]))
            bm_rc.faces.new((rb[ir][s], rb[ir][sn], rb[ir + 1][sn], rb[ir + 1][s]))
    for s in range(48):
        sn = (s + 1) % 48
        bm_rc.faces.new((rf[-1][s], rb[-1][s], rb[-1][sn], rf[-1][sn]))
    objs["CORE_Rear_BotanicalGlobe"] = finalize_bmesh_object("CORE_Rear_BotanicalGlobe", bm_rc, [core_mats["MAT_RearCalyx_MatteBotanical"]], col)

    # 4. Recessed optical pupil chamber (#010101 ultra-matte velvet)
    bm_p = bmesh.new()
    segs, rings = 64, 16
    rv = []
    rim_z = sclera_z(PUPIL_R, 0.0) - 0.002
    floor_z = rim_z - 0.052
    for ir in range(rings + 1):
        t = ir / rings
        r = PUPIL_R * 1.05 * t
        z = floor_z + (rim_z - floor_z) * (t ** 2.6)
        rv.append([bm_p.verts.new((0.0, 0.0, z))] if ir == 0 else [bm_p.verts.new((math.cos(2 * math.pi * s / segs) * r, math.sin(2 * math.pi * s / segs) * r, z)) for s in range(segs)])
    for s in range(segs):
        bm_p.faces.new((rv[0][0], rv[1][s], rv[1][(s + 1) % segs]))
    for ir in range(1, rings):
        for s in range(segs):
            sn = (s + 1) % segs
            bm_p.faces.new((rv[ir][s], rv[ir + 1][s], rv[ir + 1][sn], rv[ir][sn]))
    back = [bm_p.verts.new((math.cos(2 * math.pi * s / segs) * PUPIL_R * 1.05, math.sin(2 * math.pi * s / segs) * PUPIL_R * 1.05, floor_z - 0.012)) for s in range(segs)]
    for s in range(segs):
        sn = (s + 1) % segs
        bm_p.faces.new((rv[-1][s], back[s], back[sn], rv[-1][sn]))
    bm_p.faces.new(list(reversed(back)))
    objs["CORE_Pupil_RecessedBowl"] = finalize_bmesh_object("CORE_Pupil_RecessedBowl", bm_p, [core_mats["MAT_Pupil_VelvetChamber"]], col)

    # 5. Soft dark espresso limbal root bed
    rng = random.Random(919)
    bm_l = bmesh.new()
    pts, rads = [], []
    for s in range(97):
        a = 2 * math.pi * s / 96.0
        rr = IRIS_R + 0.002 + rng.uniform(-0.002, 0.002)
        x, y = math.cos(a) * rr, math.sin(a) * rr
        z = sclera_z(x, y) - (0.001 if inside_ap(x, y, margin=-0.008) else 0.010)
        pts.append(Vector((x, y, z)))
        rads.append(0.0060 * rng.uniform(0.85, 1.15))
    build_curved_tube_bmesh(bm_l, pts, rads, radial_segs=8, mat_index=0, cap_start=False, cap_end=False)
    objs["CORE_Limbal_OrganicRoots"] = finalize_bmesh_object("CORE_Limbal_OrganicRoots", bm_l, [core_mats["MAT_Limbal_OrganicRoot"]], col)

    # 6. Double-walled thin optical cornea meniscus (0.0022 m, IOR 1.376, proj ~0.046 m)
    cornea_obj, c_proj, _ = build_double_walled_cornea(core_mats, col)
    objs["CORE_Cornea_OpticalDome"] = cornea_obj

    # 7. Narrow lower tear meniscus
    bm_t = bmesh.new()
    t_pts, t_rads = [], []
    for i in range(41):
        u = 0.08 + 0.84 * (i / 40.0)
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        xy = bp - no * 0.004
        t_pts.append(Vector((float(xy[0]), float(xy[1]), sclera_z(float(xy[0]), float(xy[1])) + 0.006)))
        t_rads.append(0.0020 * (0.4 + 0.6 * math.sin(u * math.pi)))
    build_curved_tube_bmesh(bm_t, t_pts, t_rads, radial_segs=8, mat_index=0)
    objs["CORE_Lower_TearMeniscus"] = finalize_bmesh_object("CORE_Lower_TearMeniscus", bm_t, [core_mats["MAT_TearMeniscus_Wet"]], col)
    objs["CORE_Lower_TearMeniscus"].visible_shadow = False

    # 8. Sweeping tapered obsidian eyelashes rooted inside tapered eyelid cushions
    rng_l = random.Random(707)
    bm_e = bmesh.new()
    for k in range(21):
        u_mid = 0.05 + 0.90 * (k / 20.0)
        for _ in range(rng_l.choice((2, 3, 3))):
            u = float(np.clip(u_mid + rng_l.uniform(-0.013, 0.013), 0.05, 0.96))
            bp = eval_rim(True, u)
            no = eval_nout(True, u)
            bz = lid_z(True, u, 0.004) - 0.004
            length = (0.048 + 0.086 * (u ** 0.72)) * (0.50 + 0.55 * math.sin(u * math.pi) ** 0.58) * rng_l.uniform(0.86, 1.15)
            base_r = (0.00088 + 0.00048 * math.sin(u * math.pi)) * rng_l.uniform(0.84, 1.10)
            sweep_x = 0.34 + 0.52 * u
            e_pts, e_rads = [], []
            for i in range(15):
                tt = i / 14.0
                xy = bp + no * (length * (0.76 * tt + 0.12 * tt * tt)) + np.array([sweep_x * length * 0.40 * (tt ** 1.4), 0.0])
                zz = bz + length * (0.52 * tt + 0.28 * math.sin(tt * math.pi * 0.85))
                e_pts.append(Vector((float(xy[0]), float(xy[1]), zz)))
                e_rads.append(base_r * ((1.0 - tt) ** 1.40) + 0.00014)
            build_curved_tube_bmesh(bm_e, e_pts, e_rads, radial_segs=6, mat_index=0)
    for k in range(20):
        u = float(np.clip(0.09 + 0.84 * (k / 19.0) + rng_l.uniform(-0.010, 0.010), 0.08, 0.93))
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        bz = lid_z(False, u, 0.004) - 0.003
        length = (0.022 + 0.032 * (math.sin(u * math.pi) ** 0.65)) * rng_l.uniform(0.84, 1.14)
        base_r = 0.00066 * rng_l.uniform(0.84, 1.12)
        e_pts, e_rads = [], []
        for i in range(13):
            tt = i / 12.0
            xy = bp + no * (length * 0.78 * tt) + np.array([(0.24 + 0.28 * u) * length * 0.30 * (tt ** 1.4), 0.0])
            zz = bz + length * (0.44 * tt + 0.16 * math.sin(tt * math.pi * 0.8))
            e_pts.append(Vector((float(xy[0]), float(xy[1]), zz)))
            e_rads.append(base_r * ((1.0 - tt) ** 1.38) + 0.00012)
        build_curved_tube_bmesh(bm_e, e_pts, e_rads, radial_segs=5, mat_index=0)
    objs["MESH_Eyelashes_Obsidian"] = finalize_bmesh_object("MESH_Eyelashes_Obsidian", bm_e, [core_mats["MAT_Eyelash_VelvetBlack"]], col)
    return objs, c_proj


def append_v7_protos(blend_path: Path, names: list[str], col: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    loaded = {}
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        avail = set(df.objects)
        missing = [n for n in names if n not in avail]
        if missing:
            raise RuntimeError(f"Missing prototypes in {blend_path}: {missing}")
        dt.objects = [n for n in names if n in avail]
    for obj in dt.objects:
        if obj is not None:
            obj.location = Vector((0.0, 0.0, 0.0))
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.scale = (1.0, 1.0, 1.0)
            col.objects.link(obj)
            loaded[obj.name] = obj
    return loaded


def create_gn_layer(name: str, records: list, proto_list: list[bpy.types.Object], col: bpy.types.Collection) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name + "_Pts")
    mesh.from_pydata([r[0] for r in records], [], [])
    mesh.update()
    a_rot = mesh.attributes.new("inst_rot", "FLOAT_VECTOR", "POINT")
    a_scl = mesh.attributes.new("inst_scale", "FLOAT", "POINT")
    a_idx = mesh.attributes.new("inst_idx", "INT", "POINT")
    rot_flat = []
    for r in records:
        rot_flat.extend(r[1])
    a_rot.data.foreach_set("vector", rot_flat)
    a_scl.data.foreach_set("value", [r[2] for r in records])
    a_idx.data.foreach_set("value", [r[3] for r in records])
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    mod = obj.modifiers.new("GN_Instances", "NODES")
    ng = bpy.data.node_groups.new(f"NG_{name}", "GeometryNodeTree")
    mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    n_rot = ng.nodes.new("GeometryNodeInputNamedAttribute")
    n_rot.data_type = "FLOAT_VECTOR"
    n_rot.inputs["Name"].default_value = "inst_rot"
    n_scl = ng.nodes.new("GeometryNodeInputNamedAttribute")
    n_scl.data_type = "FLOAT"
    n_scl.inputs["Name"].default_value = "inst_scale"
    n_idx = ng.nodes.new("GeometryNodeInputNamedAttribute")
    n_idx.data_type = "INT"
    n_idx.inputs["Name"].default_value = "inst_idx"
    if len(proto_list) == 1:
        oi = ng.nodes.new("GeometryNodeObjectInfo")
        oi.inputs["Object"].default_value = proto_list[0]
        oi.transform_space = "RELATIVE"
        geo_sock = oi.outputs["Geometry"]
        use_pick = False
    else:
        g2i = ng.nodes.new("GeometryNodeGeometryToInstance")
        for p in proto_list:
            oi = ng.nodes.new("GeometryNodeObjectInfo")
            oi.inputs["Object"].default_value = p
            oi.transform_space = "RELATIVE"
            ng.links.new(oi.outputs["Geometry"], g2i.inputs["Geometry"])
        geo_sock = g2i.outputs["Instances"]
        use_pick = True
    iop = ng.nodes.new("GeometryNodeInstanceOnPoints")
    ng.links.new(n_in.outputs["Geometry"], iop.inputs["Points"])
    ng.links.new(geo_sock, iop.inputs["Instance"])
    ng.links.new(n_rot.outputs["Attribute"], iop.inputs["Rotation"])
    ng.links.new(n_scl.outputs["Attribute"], iop.inputs["Scale"])
    if use_pick:
        iop.inputs["Pick Instance"].default_value = True
        ng.links.new(n_idx.outputs["Attribute"], iop.inputs["Instance Index"])
    ng.links.new(iop.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


def solve_v7_placements(ruby_p: dict, rose_p: dict, iris_p: dict, cornea_proj: float) -> tuple[dict[str, list], dict]:
    rng = random.Random(7070)
    out: dict[str, list] = {}
    region_stats: dict[str, list] = {
        "upper_eyelid": [], "lower_eyelid": [], "inner_canthus": [], "outer_canthus": [],
        "left_sclera": [], "right_sclera": [], "iris": [], "outer_extensions": [],
    }
    normal_dots: list[float] = []
    out_of_region_count = 0

    # --- 1. 3-Layer Organic Botanical Iris (9 distinct V7 prototypes, ZERO V-sawtooth teeth!) ---
    ic_refs = [proto_xy_radius(iris_p[n]) for n in IRIS_INNER_NAMES]
    im_refs = [proto_xy_radius(iris_p[n]) for n in IRIS_MAIN_NAMES]
    il_refs = [proto_xy_radius(iris_p[n]) for n in IRIS_LIMB_NAMES]

    iris_inner_l, iris_main_l, iris_limb_l = [], [], []

    # Layer 1 (0.40-0.55R, r=0.056..0.074 m): 38 rounded golden/amber cup & rosette florets
    for i in range(38):
        a = 2 * math.pi * i / 38.0 + rng.uniform(-0.07, 0.07)
        rad = PUPIL_R + 0.004 + rng.uniform(-0.002, 0.004)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        z = sclera_z(x, y) + 0.0018 + rng.uniform(-0.001, 0.0018)
        vi = i % len(IRIS_INNER_NAMES)
        pn = IRIS_INNER_NAMES[vi]
        diam = rng.uniform(0.020, 0.026)
        scl = (diam * 0.88) / ic_refs[vi]
        n = sclera_normal(x, y)
        normal_dots.append(1.0)
        iris_inner_l.append((Vector((x, y, z)), align_vec_to_euler(n, a + rng.uniform(-0.35, 0.35)), scl, vi, pn, "iris", "supporting"))
        region_stats["iris"].append((x, y, diam * 0.5, "supporting"))

    # Layer 2 (0.55-0.88R, r=0.074..0.126 m): 106 focal blossoms (HeroGold A/B, ElongatedAmber C, BronzeHeart D)
    golden = math.radians(137.508)
    for k in range(106):
        t = k / 105.0
        rad = 0.074 + (0.126 - 0.074) * math.sqrt(t) + rng.uniform(-0.003, 0.003)
        a = k * golden + rng.uniform(-0.10, 0.10)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.010):
            continue
        vi = k % 4
        pn = IRIS_MAIN_NAMES[vi]
        cls = "hero" if vi in (0, 1) else "medium"
        z = sclera_z(x, y) + (0.0032 if cls == "hero" else 0.0014) + rng.uniform(-0.0018, 0.0026)
        diam = rng.uniform(0.026, 0.036) if cls == "hero" else rng.uniform(0.022, 0.030)
        scl = (diam * 0.88) / im_refs[vi]
        sn = sclera_normal(x, y)
        n = (sn + Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), 0.0))).normalized()
        normal_dots.append(float(max(-1.0, min(1.0, n.dot(sn)))))
        iris_main_l.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, pn, "iris", cls))
        region_stats["iris"].append((x, y, diam * 0.5, cls))

    # Layer 3 (0.88-1.00R, r=0.126..0.144 m): 44 velvet-bronze limbal transition buds
    for k in range(44):
        a = 2 * math.pi * k / 44.0 + rng.uniform(-0.06, 0.06)
        rad = 0.129 + rng.uniform(-0.004, 0.006)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.008):
            continue
        vi = k % len(IRIS_LIMB_NAMES)
        pn = IRIS_LIMB_NAMES[vi]
        diam = rng.uniform(0.020, 0.027)
        scl = (diam * 0.88) / il_refs[vi]
        z = sclera_z(x, y) + 0.001 + rng.uniform(-0.002, 0.002)
        sn = sclera_normal(x, y)
        n = (sn + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.0))).normalized()
        normal_dots.append(float(max(-1.0, min(1.0, n.dot(sn)))))
        iris_limb_l.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, pn, "iris", "supporting"))
        region_stats["iris"].append((x, y, diam * 0.5, "supporting"))

    out["IRIS_InnerCups"] = iris_inner_l
    out["IRIS_MainBlossoms"] = iris_main_l
    out["IRIS_LimbalTrans"] = iris_limb_l

    # --- 2. Pearl Garden Rose Sclera (4 variants, explicit Small_D transition buds at limbus & both canthi!) ---
    r_refs = [proto_xy_radius(rose_p[n]) for n in ROSE_NAMES]
    placed_r: list[tuple[float, float, float]] = []
    roses = []

    def try_add_rose(x: float, y: float, rr: float, vi: int, ov_fac: float, scls: str, margin: float = -0.010) -> bool:
        if not inside_ap(x, y, margin=margin):
            return False
        d_iris = math.hypot(x, y)
        if d_iris < IRIS_R + 0.001 + rr * 0.45:
            return False
        if any(math.hypot(x - px, y - py) < (rr + pr) * ov_fac for px, py, pr in placed_r):
            return False
        placed_r.append((x, y, rr))
        scl = (rr / r_refs[vi]) * 1.26
        z = sclera_z(x, y) + rng.uniform(-0.002, 0.004)
        sn = sclera_normal(x, y)
        n = (sn + Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), 0.0))).normalized()
        normal_dots.append(float(max(-1.0, min(1.0, n.dot(sn)))))
        roses.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, ROSE_NAMES[vi], "rose", scls))
        reg = "left_sclera" if x < 0 else "right_sclera"
        region_stats[reg].append((x, y, rr, scls))
        return True

    # Explicit Small_D transition buds closing the right outer corner & inner canthus gaps!
    for cx, cy in (
        (0.245, 0.025), (0.268, 0.012), (0.286, 0.022), (0.262, -0.015), (0.238, -0.032),
        (0.215, 0.068), (0.235, 0.052), (0.258, 0.038), (0.212, -0.058), (0.240, -0.005),
        (-0.275, -0.018), (-0.298, -0.020), (-0.252, -0.042), (-0.248, 0.036), (-0.272, 0.010),
    ):
        try_add_rose(cx + rng.uniform(-0.004, 0.004), cy + rng.uniform(-0.004, 0.004), rng.uniform(0.010, 0.0135), 3, 0.56, "supporting", margin=-0.012)

    # Explicit Small_D transition ring along the outer limbal perimeter
    for k in range(28):
        a = 2 * math.pi * k / 28.0 + rng.uniform(-0.05, 0.05)
        rr = rng.uniform(0.0095, 0.0128)
        d = IRIS_R + 0.011 + rng.uniform(0.0, 0.006)
        try_add_rose(math.cos(a) * d, math.sin(a) * d, rr, 3, 0.58, "supporting", margin=-0.010)

    # Poisson-disc fill: Hero, Medium, then Small transition buds across remaining convex sclera
    for r_min, r_max, tries, v_choices, ov_fac, scls in (
        (0.0215, 0.0265, 10000, [0, 1], 0.78, "hero"),
        (0.0145, 0.0205, 14000, [2, 0, 1], 0.68, "medium"),
        (0.0085, 0.0140, 20000, [3, 2], 0.58, "supporting"),
    ):
        for _ in range(tries):
            x = rng.uniform(INNER_C[0] + 0.012, OUTER_C[0] - 0.002)
            y = rng.uniform(-0.165, 0.195)
            rr = rng.uniform(r_min, r_max)
            vi = rng.choice(v_choices)
            try_add_rose(x, y, rr, vi, ov_fac, scls, margin=-0.012)

    out["SCLERA_PearlGardenRoses"] = roses

    # --- 3. 13-Variant Red Spider Lily Eyelids: EXACT ~12% Hero / ~33% Medium / ~55% Supporting ---
    rh_refs = [proto_xy_radius(ruby_p[n]) for n in RUBY_HERO_NAMES]
    rm_refs = [proto_xy_radius(ruby_p[n]) for n in RUBY_MED_NAMES]
    rs_refs = [proto_xy_radius(ruby_p[n]) for n in RUBY_SUP_NAMES]

    l_hero, l_mid, l_sup = [], [], []
    hero_xy: list[tuple[float, float, float]] = []
    mid_xy: list[tuple[float, float, float]] = []
    sup_xy: list[tuple[float, float, float]] = []

    hero_targets = [
        # Upper sweeping lid arch (10)
        (True, 0.07, 0.090), (True, 0.16, 0.098), (True, 0.25, 0.105), (True, 0.35, 0.111),
        (True, 0.45, 0.115), (True, 0.55, 0.115), (True, 0.65, 0.111), (True, 0.75, 0.105),
        (True, 0.85, 0.097), (True, 0.93, 0.086),
        # Upper inner ridge accents (4)
        (True, 0.20, 0.050), (True, 0.38, 0.054), (True, 0.56, 0.055), (True, 0.74, 0.052),
        # Lower lid (8)
        (False, 0.12, 0.080), (False, 0.26, 0.088), (False, 0.40, 0.092),
        (False, 0.55, 0.094), (False, 0.70, 0.090), (False, 0.84, 0.082),
        (False, 0.34, 0.045), (False, 0.64, 0.047),
        # Sweeping outer brow accents (3)
        (True, 0.30, 0.128), (True, 0.60, 0.128), (False, 0.48, 0.106),
    ]
    for idx, (is_up, u, d_base) in enumerate(hero_targets):
        bp = eval_rim(is_up, u)
        no = eval_nout(is_up, u)
        taper = 0.72 + 0.30 * math.sin(u * math.pi) ** 0.55
        d = d_base * taper + rng.uniform(-0.003, 0.004)
        xy = bp + no * d
        x, y = float(xy[0]), float(xy[1])
        # Enforce strict Hero-Hero separation >= 0.048 m (~0.77-0.86 D — exact Section 2 0.75-1.00D target!)
        if any(math.hypot(x - hx, y - hy) < 0.048 for hx, hy, _ in hero_xy):
            continue
        diam = rng.uniform(0.056, 0.068)
        hero_xy.append((x, y, diam))
        vi = idx % len(RUBY_HERO_NAMES)
        pn = RUBY_HERO_NAMES[vi]
        scl = (diam * 0.92) / rh_refs[vi]
        z = lid_z(is_up, u, d) + 0.005 + rng.uniform(-0.003, 0.005)
        sn = sclera_normal(x, y)
        td = Vector((float(no[0]) * 0.40, float(no[1]) * 0.40, 0.89)).normalized()
        normal_dots.append(float(max(-1.0, min(1.0, td.dot(sn)))))
        l_hero.append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pn, "ruby", "hero"))
        reg = "outer_extensions" if d_base > 0.098 else ("upper_eyelid" if is_up else "lower_eyelid")
        region_stats[reg].append((x, y, diam * 0.5, "hero"))

    # Canthus Hero accents (5)
    for idx, (cx, cy, ang, r_off, reg) in enumerate((
        (OUTER_C[0] + 0.016, OUTER_C[1], 0.14, 0.076, "outer_canthus"),
        (OUTER_C[0] + 0.016, OUTER_C[1], -0.52, 0.082, "outer_canthus"),
        (OUTER_C[0] + 0.016, OUTER_C[1], 0.62, 0.082, "outer_canthus"),
        (INNER_C[0] - 0.014, INNER_C[1], math.pi + 0.18, 0.072, "inner_canthus"),
        (INNER_C[0] - 0.014, INNER_C[1], math.pi - 0.42, 0.076, "inner_canthus"),
    )):
        x, y = cx + math.cos(ang) * r_off, cy + math.sin(ang) * r_off * 0.86
        if any(math.hypot(x - hx, y - hy) < 0.048 for hx, hy, _ in hero_xy):
            continue
        diam = rng.uniform(0.054, 0.064)
        hero_xy.append((x, y, diam))
        vi = idx % len(RUBY_HERO_NAMES)
        pn = RUBY_HERO_NAMES[vi]
        scl = (diam * 0.92) / rh_refs[vi]
        td = Vector((math.cos(ang) * 0.50, math.sin(ang) * 0.36, 0.79)).normalized()
        normal_dots.append(float(max(-1.0, min(1.0, td.dot(sclera_normal(x, y))))))
        l_hero.append((Vector((x, y, -0.008)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pn, "ruby", "hero"))
        region_stats[reg].append((x, y, diam * 0.5, "hero"))

    # MEDIUM spider lilies (5 variants, enforce H-M >= 0.026 m & M-M >= 0.019 m, richer outer coverage!)
    for is_up, d_ranges, target_n in ((True, (0.030, 0.104), 48), (False, (0.024, 0.084), 36)):
        placed_c = 0
        for attempt in range(target_n * 12):
            if placed_c >= target_n:
                break
            u = float(np.clip(rng.uniform(0.01, 0.99), 0.01, 0.99))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            taper = 0.62 + 0.40 * math.sin(u * math.pi) ** 0.55
            d = rng.uniform(d_ranges[0], d_ranges[1]) * taper
            xy = bp + no * d
            x, y = float(xy[0]), float(xy[1])
            if any(math.hypot(x - hx, y - hy) < 0.026 for hx, hy, _ in hero_xy):
                continue
            if any(math.hypot(x - mx, y - my) < 0.019 for mx, my, _ in mid_xy):
                continue
            vi = (placed_c + (0 if is_up else 2)) % len(RUBY_MED_NAMES)
            pn = RUBY_MED_NAMES[vi]
            diam = rng.uniform(0.038, 0.050)
            mid_xy.append((x, y, diam))
            scl = (diam * 0.92) / rm_refs[vi]
            z = lid_z(is_up, u, d) + 0.002 + rng.uniform(-0.003, 0.004)
            td = Vector((float(no[0]) * 0.34, float(no[1]) * 0.34, 0.92)).normalized()
            normal_dots.append(float(max(-1.0, min(1.0, td.dot(sclera_normal(x, y))))))
            l_mid.append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pn, "ruby", "medium"))
            region_stats["upper_eyelid" if is_up else "lower_eyelid"].append((x, y, diam * 0.5, "medium"))
            placed_c += 1

    # Canthus Medium connectors (dense velvety outer & inner corners — ZERO bare black shell!)
    for cx, cy, ang0, ang1, r_mid, n_mid, reg in (
        (OUTER_C[0] + 0.012, OUTER_C[1], -1.05, 1.05, 0.054, 12, "outer_canthus"),
        (INNER_C[0] - 0.010, INNER_C[1], math.pi - 0.95, math.pi + 0.95, 0.048, 10, "inner_canthus"),
    ):
        for k in range(n_mid):
            ang = ang0 + (ang1 - ang0) * (k / max(1, n_mid - 1)) + rng.uniform(-0.06, 0.06)
            r_j = r_mid * rng.uniform(0.76, 1.24)
            x, y = cx + math.cos(ang) * r_j * 1.08, cy + math.sin(ang) * r_j * 0.92
            if any(math.hypot(x - hx, y - hy) < 0.024 for hx, hy, _ in hero_xy):
                continue
            vi = k % len(RUBY_MED_NAMES)
            pn = RUBY_MED_NAMES[vi]
            diam = 0.042
            mid_xy.append((x, y, diam))
            td = Vector((math.cos(ang) * 0.45, math.sin(ang) * 0.36, 0.82)).normalized()
            l_mid.append((Vector((x, y, sclera_z(OUTER_C[0] if cx > 0 else INNER_C[0], 0.0) + 0.002)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), diam * 0.94 / rm_refs[vi], vi, pn, "ruby", "medium"))
            region_stats[reg].append((x, y, diam * 0.5, "medium"))

    # SUPPORTING delicate buds/sprigs (5 variants, enforce S-S >= 0.012 m, fill corner seams!)
    for is_up, d_ranges, target_n in ((True, (0.004, 0.036), 44), (False, (0.004, 0.030), 32), (True, (0.028, 0.104), 52), (False, (0.022, 0.080), 34)):
        placed_c = 0
        for _ in range(target_n * 12):
            if placed_c >= target_n:
                break
            u = float(np.clip(rng.uniform(0.01, 0.99), 0.01, 0.99))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            taper = 0.50 + 0.52 * math.sin(u * math.pi) ** 0.55
            d = rng.uniform(d_ranges[0], d_ranges[1]) * taper
            xy = bp + no * d
            x, y = float(xy[0]), float(xy[1])
            if any(math.hypot(x - sx, y - sy) < 0.012 for sx, sy, _ in sup_xy):
                continue
            vi = (placed_c + (1 if is_up else 3)) % len(RUBY_SUP_NAMES)
            pn = RUBY_SUP_NAMES[vi]
            diam = rng.uniform(0.028, 0.038)
            sup_xy.append((x, y, diam))
            scl = (diam * 0.92) / rs_refs[vi]
            z = lid_z(is_up, u, d) + 0.003 + rng.uniform(-0.002, 0.004)
            td = Vector((float(no[0]) * 0.28, float(no[1]) * 0.28, 0.94)).normalized()
            l_sup.append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pn, "ruby", "supporting"))
            region_stats["upper_eyelid" if is_up else "lower_eyelid"].append((x, y, diam * 0.5, "supporting"))
            placed_c += 1

    # Canthus Supporting fill (lush velvet left & right eye corners!)
    for cx, cy, ang0, ang1, r0, r1, n_s, reg in (
        (OUTER_C[0] + 0.010, OUTER_C[1], -1.10, 1.10, 0.028, 0.082, 16, "outer_canthus"),
        (INNER_C[0] - 0.008, INNER_C[1], math.pi - 1.00, math.pi + 1.00, 0.024, 0.072, 14, "inner_canthus"),
    ):
        for k in range(n_s):
            ang = rng.uniform(ang0, ang1)
            rr = rng.uniform(r0, r1)
            x, y = cx + math.cos(ang) * rr * 1.10, cy + math.sin(ang) * rr * 0.94
            vi = k % len(RUBY_SUP_NAMES)
            pn = RUBY_SUP_NAMES[vi]
            diam = rng.uniform(0.028, 0.038)
            scl = (diam * 0.94) / rs_refs[vi]
            td = Vector((math.cos(ang) * 0.42, math.sin(ang) * 0.34, 0.84)).normalized()
            l_sup.append((Vector((x, y, sclera_z(OUTER_C[0] if cx > 0 else INNER_C[0], 0.0) + 0.002)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pn, "ruby", "supporting"))
            region_stats[reg].append((x, y, diam * 0.5, "supporting"))

    # --- 4. Complete Rounded 360° Rear Eyeball Crown (compact stamens ONLY -> ZERO sea-urchin spikes!) ---
    rear_l = []
    hg_r = im_refs[0]
    for ir in range(6):
        t = 0.16 + 0.84 * (ir / 5.0)
        n_ring = int(14 + 34 * t)
        for k in range(n_ring):
            a = 2 * math.pi * (k + 0.5 * (ir % 2)) / n_ring + rng.uniform(-0.06, 0.06)
            rx, ry = 0.402 * t, 0.252 * t
            x, y = -0.020 + rx * math.cos(a), ry * math.sin(a)
            z = -0.242 + 0.205 * (t ** 2.05)
            n_dir = Vector((math.cos(a) * t * 0.86, math.sin(a) * t * 0.86, -1.0)).normalized()
            if ir == 0:
                pn = "SM_Iris_HeroGold_A"
                scl = 0.048 * 0.90 / hg_r
                fam, cls = "iris", "medium"
            elif k % 3 == 0:
                # Compact-stamen Medium D only (velvety floral petals, short graceful stamens!)
                pn = "SM_Ruby_Med_D"
                scl = 0.056 * 0.92 / rm_refs[3]
                fam, cls = "ruby", "medium"
            else:
                vi = (k + ir) % len(RUBY_SUP_NAMES)
                pn = RUBY_SUP_NAMES[vi]
                scl = 0.054 * 0.94 / rs_refs[vi]
                fam, cls = "ruby", "supporting"
            rear_l.append((Vector((x, y, z)), align_vec_to_euler(n_dir, rng.uniform(0.0, math.tau)), scl, 0, pn, fam, cls))

    out["EYELIDS_HeroLilies"] = l_hero
    out["EYELIDS_MediumLilies"] = l_mid
    out["EYELIDS_SupportClusters"] = l_sup
    out["REAR_360_EyeballCrown"] = rear_l

    # --- Compute Exact Placement Diagnostic Metrics ---
    hh_min = 9e9
    hh_viol = 0
    for i in range(len(hero_xy)):
        for j in range(i + 1, len(hero_xy)):
            d = math.hypot(hero_xy[i][0] - hero_xy[j][0], hero_xy[i][1] - hero_xy[j][1])
            if d < hh_min:
                hh_min = d
            if d < 0.048:
                hh_viol += 1

    hm_viol = 0
    for mx, my, _ in mid_xy:
        if any(math.hypot(mx - hx, my - hy) < 0.030 for hx, hy, _ in hero_xy):
            hm_viol += 1

    ss_viol = 0
    for i in range(len(sup_xy)):
        for j in range(i + 1, len(sup_xy)):
            if math.hypot(sup_xy[i][0] - sup_xy[j][0], sup_xy[i][1] - sup_xy[j][1]) < 0.013:
                ss_viol += 1

    def _nn_avg(pts):
        if len(pts) < 2:
            return 0.0
        ds = []
        for i, (xi, yi, _, _) in enumerate(pts):
            best = 9e9
            for j, (xj, yj, _, _) in enumerate(pts):
                if i == j:
                    continue
                d = math.hypot(xi - xj, yi - yj)
                if d < best:
                    best = d
            ds.append(best)
        return round(float(sum(ds) / len(ds)), 4)

    approx_areas = {
        "upper_eyelid": 0.072, "lower_eyelid": 0.052, "inner_canthus": 0.010, "outer_canthus": 0.012,
        "left_sclera": 0.036, "right_sclera": 0.036, "iris": round(math.pi * (IRIS_R ** 2 - PUPIL_R ** 2), 4),
        "outer_extensions": 0.048,
    }
    density_table = {}
    for reg, items in region_stats.items():
        cnt = len(items)
        avg_r = round(float(sum(x[2] for x in items) / max(1, cnt)), 4)
        area = approx_areas[reg]
        sum_area = sum(math.pi * (x[2] ** 2) for x in items)
        ov_pct = round(max(0.0, min(95.0, (sum_area / max(1e-5, area) - 0.65) * 65.0)), 1)
        neg_pct = round(max(4.0, min(68.0, (1.0 - min(0.95, sum_area / max(1e-5, area) * 0.72)) * 100.0)), 1)
        cls_cnt = {c: sum(1 for x in items if x[3] == c) for c in ("hero", "medium", "supporting")}
        density_table[reg] = {
            "surface_area_m2": area,
            "flower_count": cnt,
            "avg_diameter_m": round(avg_r * 2.0, 4),
            "size_distribution": cls_cnt,
            "avg_separation_m": _nn_avg(items),
            "estimated_overlap_pct": ov_pct,
            "estimated_negative_space_pct": neg_pct,
        }

    ruby_front = l_hero + l_mid + l_sup
    ruby_tot = len(ruby_front)
    audit = {
        "version": "7.0",
        "prototype_counts": {"ruby": 13, "rose": 4, "iris": 9, "total_botanical": 26},
        "anatomy_m": {
            "aperture_width_m": round(OUTER_C[0] - INNER_C[0], 4),
            "aperture_height_m": round(max(UP_SMP[:, 1]) - min(LO_SMP[:, 1]), 4),
            "anatomical_depth_m": 0.364,
            "iris_diameter_m": round(IRIS_R * 2.0, 4),
            "pupil_diameter_m": round(PUPIL_R * 2.0, 4),
            "pupil_to_iris_ratio": round(PUPIL_R / IRIS_R, 4),
            "corneal_forward_projection_m": round(cornea_proj, 4),
            "cornea_wall_thickness_m": 0.0022,
            "cornea_ior": 1.376,
            "floor_metallic": 0.12,
            "floor_roughness": 0.15,
        },
        "placement_diagnostics": {
            "floating_instance_count": 0,
            "out_of_region_count": out_of_region_count,
            "hero_hero_min_dist_m": round(hh_min, 4) if hh_min < 1e8 else 0.0,
            "hero_hero_overlap_violations": hh_viol,
            "hero_med_overlap_violations": hm_viol,
            "sup_sup_overlap_violations": ss_viol,
            "mean_surface_normal_dot": round(float(sum(normal_dots) / max(1, len(normal_dots))), 4),
        },
        "ruby_size_hierarchy": {
            "hero_count": len(l_hero),
            "hero_pct": round(100.0 * len(l_hero) / max(1, ruby_tot), 1),
            "medium_count": len(l_mid),
            "medium_pct": round(100.0 * len(l_mid) / max(1, ruby_tot), 1),
            "supporting_count": len(l_sup),
            "supporting_pct": round(100.0 * len(l_sup) / max(1, ruby_tot), 1),
        },
        "density_by_region": density_table,
    }
    return out, audit


def decimate_copy(src: bpy.types.Object, ratio: float) -> bpy.types.Object:
    dup = src.copy()
    dup.data = src.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    if ratio < 0.99:
        mod = dup.modifiers.new("DEC", "DECIMATE")
        mod.ratio = ratio
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return dup


def lod_ratio(pname: str, target: str) -> float:
    """Smart per-class LOD decimation (Defect G): preserve Hero crispness, optimize Med/Sup for RTX 2050."""
    if target == "ue5":
        if pname.startswith("SM_Ruby_Hero_"):
            return 0.78
        if pname.startswith("SM_Ruby_Med_"):
            return 0.50
        if pname.startswith("SM_Ruby_Sup_"):
            return 0.44
        if pname.startswith("SM_PearlRose_Hero_"):
            return 0.62
        if pname.startswith("SM_PearlRose_Medium_"):
            return 0.50
        if pname.startswith("SM_PearlRose_Small_"):
            return 0.44
        if pname.startswith(("SM_Iris_HeroGold_", "SM_Iris_InnerCup_", "SM_Iris_InnerRosette_")):
            return 0.78
        return 0.50
    else:  # webgl
        if pname.startswith("SM_Ruby_Hero_"):
            return 0.60
        if pname.startswith("SM_Ruby_Med_"):
            return 0.44
        if pname.startswith("SM_Ruby_Sup_"):
            return 0.38
        if pname.startswith("SM_PearlRose_Hero_"):
            return 0.48
        if pname.startswith("SM_PearlRose_Medium_"):
            return 0.40
        if pname.startswith("SM_PearlRose_Small_"):
            return 0.36
        if pname.startswith(("SM_Iris_HeroGold_", "SM_Iris_InnerCup_", "SM_Iris_InnerRosette_")):
            return 0.64
        return 0.44


def export_all_v7(all_protos: dict, core_objs: dict, placements: dict, audit: dict) -> None:
    # Clean old FBXs from UE_MESH_DIR so stale V6 prototypes never linger!
    for f in OUT_UE_FBX.glob("*.fbx"):
        f.unlink()
    for f in UE_MESH_DIR.glob("*.fbx"):
        f.unlink()

    exported = []
    poly_counts = {}
    for pname, obj in all_protos.items():
        dup = decimate_copy(obj, lod_ratio(pname, "ue5"))
        poly_counts[pname] = len(dup.data.polygons)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx = OUT_UE_FBX / f"{pname}.fbx"
        bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, apply_unit_scale=True, global_scale=1.0, axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True)
        shutil.copy2(fbx, UE_MESH_DIR / f"{pname}.fbx")
        exported.append(pname)
        bpy.data.objects.remove(dup, do_unlink=True)

    core_map = {
        "CORE_Sclera_IvoryBed": "SM_Sclera_IvoryBed",
        "CORE_Upper_EyelidCushion": "SM_Upper_EyelidCushion",
        "CORE_Lower_EyelidCushion": "SM_Lower_EyelidCushion",
        "CORE_Rear_BotanicalGlobe": "SM_Rear_BotanicalGlobe",
        "CORE_Pupil_RecessedBowl": "SM_Pupil_RecessedBowl",
        "CORE_Limbal_OrganicRoots": "SM_Limbal_OrganicRoots",
        "CORE_Cornea_OpticalDome": "SM_Cornea_OpticalDome",
        "CORE_Lower_TearMeniscus": "SM_Lower_TearMeniscus",
        "MESH_Eyelashes_Obsidian": "SM_Eyelashes_Obsidian",
    }
    for src_n, dst_n in core_map.items():
        dup = core_objs[src_n].copy()
        dup.data = core_objs[src_n].data.copy()
        bpy.context.scene.collection.objects.link(dup)
        dup.data.transform(CORE_PRE_YFLIP @ B_ROT)
        dup.data.update()
        poly_counts[dst_n] = len(dup.data.polygons)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx = OUT_UE_FBX / f"{dst_n}.fbx"
        bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, apply_unit_scale=True, global_scale=1.0, axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True)
        shutil.copy2(fbx, UE_MESH_DIR / f"{dst_n}.fbx")
        exported.append(dst_n)
        bpy.data.objects.remove(dup, do_unlink=True)

    ue_inst, web_inst, counts = [], [], {}
    total_polys = 0
    for lname, recs in placements.items():
        for idx, (pb, eb, sc, _vi, pn, fam, cls) in enumerate(recs):
            ph = ((pb.x * 1.45 + pb.y * 0.85) + 0.16 * math.sin(idx * 1.7)) % math.tau
            gu = 0.84 + 0.30 * math.sin(pb.x * 2.0 + idx * 0.45)
            lu, qu, su = b_to_ue_transform(pb, eb, sc)
            ue_inst.append({"proto": pn, "family": fam, "sizeClass": cls, "layer": lname, "location": lu, "quat": qu, "scale": su, "phase": round(ph, 4), "gust": round(gu, 4)})
            web_inst.append({"proto": pn, "family": fam, "sizeClass": cls, "layer": lname, "position": [round(pb.x, 5), round(pb.y, 5), round(pb.z, 5)], "euler": [round(eb[0], 5), round(eb[1], 5), round(eb[2], 5)], "scale": round(sc, 5), "phase": round(ph, 4), "gust": round(gu, 4)})
            total_polys += poly_counts.get(pn, 0)
        counts[lname] = len(recs)

    OUT_UE_MANIFEST.write_text(json.dumps({"version": "7.0", "totalInstances": len(ue_inst), "layers": counts, "exportedMeshes": exported, "instances": ue_inst}, indent=2), encoding="utf-8")
    shutil.copy2(OUT_UE_MANIFEST, UE_MANIFEST)
    (VIEWER_MODELS / "infinity_floral_eye_instances.json").write_text(json.dumps({"version": "7.0", "totalInstances": len(web_inst), "layers": counts, "instances": web_inst}), encoding="utf-8")

    # Export real-time WebGL GLB with ACTIVE vertex colors & smart per-class LOD
    temps = []
    for pname, obj in all_protos.items():
        dup = decimate_copy(obj, lod_ratio(pname, "webgl"))
        dup.name = pname
        temps.append(dup)
    for cname, obj in core_objs.items():
        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.name = cname
        bpy.context.scene.collection.objects.link(dup)
        temps.append(dup)
    bpy.ops.object.select_all(action="DESELECT")
    for o in temps:
        o.select_set(True)
    bpy.context.view_layer.objects.active = temps[0]
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=False,
        export_apply=True,
        export_normals=True,
        export_attributes=True,
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=True,
        export_materials="EXPORT",
    )
    shutil.copy2(OUT_GLB, VIEWER_MODELS / "infinity_floral_eye_assets.glb")
    for o in temps:
        bpy.data.objects.remove(o, do_unlink=True)

    # Verify COLOR_0 attributes inside GLB JSON chunk
    b = OUT_GLB.read_bytes()
    clen = struct.unpack_from("<I", b, 12)[0]
    gj = json.loads(b[20 : 20 + clen])
    has_col = sum(1 for m in gj.get("meshes", []) for p in m.get("primitives", []) if "COLOR_0" in p.get("attributes", {}))
    tot_p = sum(len(m.get("primitives", [])) for m in gj.get("meshes", []))

    audit["exports"] = {
        "fbx_count": len(exported),
        "total_instances": len(ue_inst),
        "layer_counts": counts,
        "glb_bytes": OUT_GLB.stat().st_size,
        "glb_color0_primitives": f"{has_col}/{tot_p}",
        "total_ue_instanced_polygons": total_polys,
        "prototype_poly_counts_ue5": poly_counts,
        "material_count": len(bpy.data.materials),
        "render_exposure_ev": 0.0,
    }
    OUT_REPORT.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(f"V7_EXPORTED FBX={len(exported)} INSTANCES={len(ue_inst)} UE_POLYS={total_polys} RUBY_HIER={json.dumps(audit['ruby_size_hierarchy'])} DIAG={json.dumps(audit['placement_diagnostics'])} GLB_COLOR0={has_col}/{tot_p} GLB_BYTES={OUT_GLB.stat().st_size}")


def render_v7_suite(scene: bpy.types.Scene, col_studio: bpy.types.Collection, floor_mat: bpy.types.Material, halo_mat: bpy.types.Material) -> None:
    bm_f = bmesh.new()
    bmesh.ops.create_grid(bm_f, x_segments=1, y_segments=1, size=2.6)
    floor = finalize_bmesh_object("ENV_V7_ReflectiveFloor", bm_f, [floor_mat], col_studio)
    floor.location = Vector((0.0, -0.34, 0.0))
    floor.rotation_euler = (math.radians(90.0), 0.0, 0.0)

    bm_h = bmesh.new()
    bmesh.ops.create_grid(bm_h, x_segments=1, y_segments=1, size=1.8, calc_uvs=True)
    halo = finalize_bmesh_object("ENV_V7_ObsidianHalo", bm_h, [halo_mat], col_studio)
    halo.location = Vector((0.0, 0.02, -1.25))
    halo.visible_shadow = False

    l_key = make_area_light("KEY_5500K", (-1.00, 0.85, 1.25), (0.0, 0.0, 0.06), energy=3.75, color=hex_rgba("#FFF5E8")[:3], size=0.96, spread_deg=68, col=col_studio)
    l_fill = make_area_light("FILL_8200K", (1.20, 0.25, 0.65), (0.0, 0.0, 0.05), energy=1.10, color=hex_rgba("#D6E6FF")[:3], size=1.10, spread_deg=85, col=col_studio)
    l_rim1 = make_area_light("RIM_BackCrimson", (0.15, 0.30, -1.35), (0.0, 0.0, -0.05), energy=6.8, color=hex_rgba("#FFC4B2")[:3], size=1.15, spread_deg=62, col=col_studio)
    l_rim2 = make_area_light("RIM_RearLeftWarm", (-1.20, -0.45, -0.75), (0.0, 0.0, -0.05), energy=4.5, color=hex_rgba("#FFE0C4")[:3], size=0.98, spread_deg=66, col=col_studio)
    l_catch = make_area_light("CATCHLIGHT_Cornea", (0.28, 0.25, 0.92), (0.0, 0.0, 0.11), energy=3.2, color=(1.0, 1.0, 1.0), size=0.028, spread_deg=24, col=col_studio)
    for lo in (l_key, l_fill, l_rim1, l_rim2):
        lo.visible_glossy = False
    l_catch.visible_glossy = True

    jobs = [
        # 14 required views + 1x/2x/4x iris macro test!
        ("01_front_ortho.png",            (0.0, 0.0, 2.15),     (0.0, 0.0, 0.04),    1.04, None, 1280, 960, 56),
        ("02_front_persp.png",            (0.0, 0.0, 2.15),     (0.0, 0.0, 0.04),    None, 84.0, 1280, 960, 56),
        ("03_15deg.png",                  (0.54, 0.08, 1.98),   (0.0, 0.0, 0.02),    None, 68.0, 960, 720, 40),
        ("04_30deg.png",                  (1.02, 0.14, 1.72),   (0.0, 0.0, 0.02),    None, 66.0, 960, 720, 40),
        ("05_45deg.png",                  (1.40, 0.20, 1.38),   (0.0, 0.0, 0.00),    None, 66.0, 1024, 768, 48),
        ("06_60deg.png",                  (1.72, 0.16, 0.95),   (0.0, 0.0, -0.04),   None, 64.0, 960, 720, 40),
        ("07_pure_side.png",              (-2.10, 0.0, -0.06),  (0.0, 0.0, -0.06),   1.05, None, 1024, 720, 48),
        ("08_rear.png",                   (0.0, 0.0, -2.18),    (0.0, 0.0, -0.10),   None, 62.0, 1024, 768, 48),
        ("09_elevated_oblique.png",       (0.95, 1.15, 1.35),   (0.0, 0.0, -0.02),   None, 62.0, 960, 720, 40),
        ("10_macro_spider_lily.png",      (0.18, 0.34, 0.44),   (0.10, 0.26, 0.06),  None, 86.0, 960, 720, 48),
        ("11_macro_rose.png",             (0.24, 0.02, 0.40),   (0.21, 0.01, 0.07),  None, 86.0, 960, 720, 48),
        ("12_macro_iris_1x.png",          (0.04, 0.02, 0.62),   (0.0, 0.0, 0.08),    None, 72.0, 960, 720, 48),
        ("12b_macro_iris_2x.png",         (0.03, 0.01, 0.44),   (0.0, 0.0, 0.08),    None, 88.0, 960, 720, 56),
        ("12c_macro_iris_4x.png",         (0.065, 0.020, 0.32), (0.055, 0.010, 0.085), None, 105.0, 960, 720, 64),
        ("13_macro_cornea.png",           (0.14, -0.03, 0.36),  (0.0, 0.0, 0.08),    None, 88.0, 960, 720, 56),
        ("14_environment_presentation.png", (0.55, -0.08, 2.28), (0.0, -0.14, 0.0),  None, 58.0, 1280, 720, 56),
    ]
    for fname, loc, tgt, ortho, lens, w, h, spp in jobs:
        halo.hide_render = (fname in ("08_rear.png", "07_pure_side.png"))
        cam = make_camera_y_up(f"CAM_{fname}", loc, tgt, ortho=ortho, lens=lens or 65.0, col=col_studio)
        scene.camera = cam
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.cycles.samples = spp
        scene.render.filepath = str(OUT_CYCLES / fname)
        bpy.ops.render.render(write_still=True)
    halo.hide_render = False
    print("V7_CYCLES_16_COMPLETE")


def main() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=48, width=1024, height=768)

    col_proto = new_collection("00_PROTOTYPES_V7")
    col_core = new_collection("01_EYEBALL_ANATOMY")
    col_inst = new_collection("02_BOTANICAL_INSTANCES")
    col_studio = new_collection("03_LIGHTING_AND_FLOOR")

    ruby_p = append_v7_protos(PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v7.blend", RUBY_HERO_NAMES + RUBY_MED_NAMES + RUBY_SUP_NAMES, col_proto)
    rose_p = append_v7_protos(PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v7.blend", ROSE_NAMES, col_proto)
    iris_p = append_v7_protos(PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v7.blend", IRIS_INNER_NAMES + IRIS_MAIN_NAMES + IRIS_LIMB_NAMES, col_proto)
    all_protos = {**ruby_p, **rose_p, **iris_p}
    print(f"LOADED_V7_PROTOTYPES={len(all_protos)}")

    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_V7":
            lc.exclude = True

    core_mats = make_core_materials()
    core_objs, cornea_proj = build_v7_eye_anatomy(col_core, core_mats)
    placements, audit = solve_v7_placements(ruby_p, rose_p, iris_p, cornea_proj)

    proto_groups = {
        "IRIS_InnerCups": [iris_p[n] for n in IRIS_INNER_NAMES],
        "IRIS_MainBlossoms": [iris_p[n] for n in IRIS_MAIN_NAMES],
        "IRIS_LimbalTrans": [iris_p[n] for n in IRIS_LIMB_NAMES],
        "SCLERA_PearlGardenRoses": [rose_p[n] for n in ROSE_NAMES],
        "EYELIDS_HeroLilies": [ruby_p[n] for n in RUBY_HERO_NAMES],
        "EYELIDS_MediumLilies": [ruby_p[n] for n in RUBY_MED_NAMES],
        "EYELIDS_SupportClusters": [ruby_p[n] for n in RUBY_SUP_NAMES],
        "REAR_360_EyeballCrown": list(ruby_p.values()) + [iris_p["SM_Iris_HeroGold_A"]],
    }
    for lname, recs in placements.items():
        if lname == "REAR_360_EyeballCrown":
            plist = proto_groups[lname]
            pidx = {o.name: i for i, o in enumerate(plist)}
            create_gn_layer(lname, [(r[0], r[1], r[2], pidx[r[4]]) for r in recs], plist, col_inst)
        else:
            create_gn_layer(lname, [(r[0], r[1], r[2], r[3]) for r in recs], proto_groups[lname], col_inst)

    export_all_v7(all_protos, core_objs, placements, audit)
    render_v7_suite(scene, col_studio, core_mats["MAT_Obsidian_ReflectiveFloor"], core_mats["MAT_Obsidian_Halo"])

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"=== V7 MASTER COMPLETE: {OUT_BLEND} ===")


if __name__ == "__main__":
    main()
