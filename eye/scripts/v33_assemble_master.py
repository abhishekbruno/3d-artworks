"""V3.3 Stage 2: Cohesive Living Floral Eye — Almond Silhouette, Continuous Golden Iris, Warm Ivory Roses, Clean Cornea & 10-View Acceptance Test.

Saves:
  03_MASTER_SCULPTURE\\Living_Infinity_Floral_Eye_V33.blend
  06_EXPORTS\\ue5_fbx_v33\\*.fbx  (+ synced to ue5_project\\SourceAssets\\Meshes\\)
  06_EXPORTS\\floral_eye_instances_ue5_v33.json  (+ ue5_project\\Content\\Data\\floral_eye_instances_ue5.json)
  06_EXPORTS\\living_floral_eye_v33.glb  (+ viewer\\public\\models\\infinity_floral_eye_assets.glb & .json)
  09_VALIDATION\\v33_cycles\\01..11 + GATE_A_greyscale.png
"""
from __future__ import annotations

import json
import math
import random
import shutil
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
OUT_BLEND = ROOT / "03_MASTER_SCULPTURE" / "Living_Infinity_Floral_Eye_V33.blend"
OUT_UE_FBX = ROOT / "06_EXPORTS" / "ue5_fbx_v33"
UE_MESH_DIR = ROOT / "ue5_project" / "SourceAssets" / "Meshes"
OUT_UE_MANIFEST = ROOT / "06_EXPORTS" / "floral_eye_instances_ue5_v33.json"
UE_MANIFEST = ROOT / "ue5_project" / "Content" / "Data" / "floral_eye_instances_ue5.json"
OUT_GLB = ROOT / "06_EXPORTS" / "living_floral_eye_v33.glb"
VIEWER_MODELS = ROOT / "viewer" / "public" / "models"
OUT_CYCLES = ROOT / "09_VALIDATION" / "v33_cycles"

for d in (OUT_BLEND.parent, OUT_UE_FBX, UE_MESH_DIR, VIEWER_MODELS, OUT_CYCLES):
    d.mkdir(parents=True, exist_ok=True)

B_ROT = Matrix(((0.0, 0.0, 1.0, 0.0), (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
CORE_PRE_YFLIP = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, -1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))

# Authoritative almond eye anatomy (Blender meters: X horiz, +Y up, +Z forward)
INNER_C = (-0.365, -0.024)
OUTER_C = (0.325, 0.020)
IRIS_R = 0.144
PUPIL_R = 0.056

# Controlled convex spherical eyeball curvature (~9 cm depth bulge, never pinches corners!)
EYE_SPHERE_R = 0.52
EYE_SPHERE_CZ = -0.445  # Apex Z = +0.075 m; corners recede to Z ≈ -0.015 m

UP_CTRL = (INNER_C, (-0.205, 0.155), (0.130, 0.194), OUTER_C)
LO_CTRL = (INNER_C, (-0.190, -0.140), (0.135, -0.152), OUTER_C)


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
    cap = (EYE_SPHERE_R * 0.85) ** 2
    r2c = min(cap, r2)
    z = EYE_SPHERE_CZ + math.sqrt(max(0.0001, EYE_SPHERE_R * EYE_SPHERE_R - r2c))
    if r2 > cap:
        z -= 0.14 * (math.sqrt(r2) - math.sqrt(cap))
    return z


def sclera_normal(x: float, y: float) -> Vector:
    e = 0.004
    dzdx = (sclera_z(x + e, y) - sclera_z(x - e, y)) / (2.0 * e)
    dzdy = (sclera_z(x, y + e) - sclera_z(x, y - e)) / (2.0 * e)
    return Vector((-dzdx, -dzdy, 1.0)).normalized()


def lid_z(is_up: bool, u: float, dist_out: float) -> float:
    bp = eval_rim(is_up, u)
    sz = sclera_z(float(bp[0]), float(bp[1]))
    taper = math.sin(max(0.0, min(1.0, u)) * math.pi) ** 0.56
    overhang = (0.032 if is_up else 0.022) * taper
    falloff = math.exp(-((dist_out / 0.115) ** 1.45))
    return sz + overhang * falloff - dist_out * 0.28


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

    def velvet_mat(name: str, hex_c: str, rough: float, spec: float = 0.0, sheen: float = 0.0):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_rgba(hex_c)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = sheen
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    def fresnel_transparent_mat(name: str, ior: float, gloss_rough: float, scale: float):
        """Pure transparent optical shell with crisp Fresnel glossy catchlight — ZERO grey milky wash!"""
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

    mats["MAT_Pupil_VelvetChamber"] = velvet_mat("MAT_Pupil_VelvetChamber", "#030203", rough=0.98, spec=0.0, sheen=0.0)
    mats["MAT_Limbal_OrganicRoot"] = velvet_mat("MAT_Limbal_OrganicRoot", "#180B06", rough=0.88, spec=0.10, sheen=0.14)
    mats["MAT_Eyelid_MarginVelvet"] = velvet_mat("MAT_Eyelid_MarginVelvet", "#100606", rough=0.72, spec=0.18, sheen=0.18)
    mats["MAT_Cornea_Optical"] = fresnel_transparent_mat("MAT_Cornea_Optical", ior=1.376, gloss_rough=0.02, scale=0.35)
    mats["MAT_TearMeniscus_Wet"] = fresnel_transparent_mat("MAT_TearMeniscus_Wet", ior=1.34, gloss_rough=0.025, scale=0.45)
    mats["MAT_Eyelash_VelvetBlack"] = velvet_mat("MAT_Eyelash_VelvetBlack", "#0E0706", rough=0.58, spec=0.22, sheen=0.16)
    mats["MAT_RearCalyx_MatteBotanical"] = velvet_mat("MAT_RearCalyx_MatteBotanical", "#0A0203", rough=0.95, spec=0.05, sheen=0.08)
    mats["MAT_Obsidian_ReflectiveFloor"] = velvet_mat("MAT_Obsidian_ReflectiveFloor", "#000000", rough=0.035, spec=0.85, sheen=0.0)
    return mats


def build_eye_anatomy(col: bpy.types.Collection, core_mats: dict) -> dict[str, bpy.types.Object]:
    objs = {}

    # 1. Layer 1 — Recessed Concave Pupil Chamber (deep charcoal-black #030203)
    bm_p = bmesh.new()
    segs, rings = 64, 16
    rv = []
    rim_z = sclera_z(PUPIL_R, 0.0) - 0.002  # ~+0.070 m
    floor_z = rim_z - 0.042                # ~+0.028 m
    for ir in range(rings + 1):
        t = ir / rings
        r = PUPIL_R * 1.05 * t
        z = floor_z + (rim_z - floor_z) * (t ** 2.6)
        if ir == 0:
            rv.append([bm_p.verts.new((0.0, 0.0, z))])
        else:
            rv.append([bm_p.verts.new((math.cos(2 * math.pi * s / segs) * r, math.sin(2 * math.pi * s / segs) * r, z)) for s in range(segs)])
    for s in range(segs):
        sn = (s + 1) % segs
        bm_p.faces.new((rv[0][0], rv[1][s], rv[1][sn]))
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

    # 2. Layer 2 — Organic Dark Espresso Limbal Root Ring
    rng = random.Random(818)
    bm_l = bmesh.new()
    pts, rads = [], []
    for s in range(97):
        a = 2 * math.pi * s / 96.0
        rr = IRIS_R + 0.002 + rng.uniform(-0.0018, 0.0018)
        x, y = math.cos(a) * rr, math.sin(a) * rr
        z = sclera_z(x, y) + (0.001 if inside_ap(x, y, margin=-0.006) else -0.009)
        pts.append(Vector((x, y, z)))
        rads.append(0.0052 * rng.uniform(0.85, 1.15))
    build_curved_tube_bmesh(bm_l, pts, rads, radial_segs=8, mat_index=0, cap_start=False, cap_end=False)
    for k in range(60):
        a = 2 * math.pi * k / 60.0 + rng.uniform(-0.02, 0.02)
        rr = IRIS_R + rng.uniform(-0.004, 0.004)
        x, y = math.cos(a) * rr, math.sin(a) * rr
        if not inside_ap(x, y, margin=-0.005):
            continue
        z = sclera_z(x, y) + rng.uniform(-0.001, 0.002)
        bmesh.ops.create_icosphere(bm_l, subdivisions=1, radius=rng.uniform(0.0028, 0.0055), matrix=Matrix.Translation((x, y, z)) @ Matrix.Diagonal((1.0, 1.0, 0.6, 1.0)))
    objs["CORE_Limbal_OrganicRoots"] = finalize_bmesh_object("CORE_Limbal_OrganicRoots", bm_l, [core_mats["MAT_Limbal_OrganicRoot"]], col)

    # 3. Clean Dark Velvet Eyelid Margin Rim framing the almond aperture (unmistakable eye silhouette!)
    bm_m = bmesh.new()
    for is_up, rad_mid in ((True, 0.0072), (False, 0.0054)):
        m_pts, m_rads = [], []
        for i in range(49):
            u = i / 48.0
            bp = eval_rim(is_up, u)
            z = sclera_z(float(bp[0]), float(bp[1])) + 0.009 + 0.005 * math.sin(u * math.pi)
            m_pts.append(Vector((float(bp[0]), float(bp[1]), z)))
            m_rads.append(rad_mid * (0.45 + 0.55 * math.sin(u * math.pi) ** 0.55))
        build_curved_tube_bmesh(bm_m, m_pts, m_rads, radial_segs=8, mat_index=0)
    objs["CORE_Eyelid_MarginRim"] = finalize_bmesh_object("CORE_Eyelid_MarginRim", bm_m, [core_mats["MAT_Eyelid_MarginVelvet"]], col)

    # 4. Layer 3 — Transparent Optical Cornea Dome (ZERO grey pupil wash, single crisp catchlight!)
    bm_c = bmesh.new()
    c_r = 0.152
    c_base_z = sclera_z(c_r, 0.0) + 0.002
    c_apex_z = 0.102
    cv = []
    for ir in range(17):
        t = ir / 16.0
        r = c_r * t
        z = c_base_z + (c_apex_z - c_base_z) * math.sqrt(max(0.0, 1.0 - (t ** 2) * 0.96))
        if ir == 0:
            cv.append([bm_c.verts.new((0.0, 0.0, z))])
        else:
            cv.append([bm_c.verts.new((math.cos(2 * math.pi * s / 64) * r, math.sin(2 * math.pi * s / 64) * r, z)) for s in range(64)])
    for s in range(64):
        sn = (s + 1) % 64
        bm_c.faces.new((cv[0][0], cv[1][s], cv[1][sn]))
    for ir in range(1, 16):
        for s in range(64):
            sn = (s + 1) % 64
            bm_c.faces.new((cv[ir][s], cv[ir + 1][s], cv[ir + 1][sn], cv[ir][sn]))
    objs["CORE_Cornea_OpticalDome"] = finalize_bmesh_object("CORE_Cornea_OpticalDome", bm_c, [core_mats["MAT_Cornea_Optical"]], col)
    objs["CORE_Cornea_OpticalDome"].visible_shadow = False

    # 5. Layer 4 — Narrow Lower Tear Meniscus
    bm_t = bmesh.new()
    t_pts, t_rads = [], []
    for i in range(41):
        u = 0.08 + 0.84 * (i / 40.0)
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        xy = bp - no * 0.005
        z = sclera_z(float(xy[0]), float(xy[1])) + 0.007
        t_pts.append(Vector((float(xy[0]), float(xy[1]), z)))
        t_rads.append(0.0022 * (0.4 + 0.6 * math.sin(u * math.pi)))
    build_curved_tube_bmesh(bm_t, t_pts, t_rads, radial_segs=8, mat_index=0)
    objs["CORE_Lower_TearMeniscus"] = finalize_bmesh_object("CORE_Lower_TearMeniscus", bm_t, [core_mats["MAT_TearMeniscus_Wet"]], col)
    objs["CORE_Lower_TearMeniscus"].visible_shadow = False

    # 6. Tucked Matte Rear Calyx Dome (strictly invisible from front/45°, fully clothed behind!)
    bm_rc = bmesh.new()
    rf, rb = [], []
    for ir in range(17):
        t = ir / 16.0
        row_f, row_b = [], []
        for s in range(48):
            a = 2 * math.pi * s / 48.0
            rx, ry = 0.34 * t, 0.185 * t
            z_front = sclera_z(rx * math.cos(a) * 0.8, ry * math.sin(a) * 0.8) - 0.032
            z_back = -0.145 + 0.115 * (t ** 1.75)
            row_f.append(bm_rc.verts.new((rx * math.cos(a), ry * math.sin(a), z_front)))
            row_b.append(bm_rc.verts.new((rx * math.cos(a), ry * math.sin(a), z_back)))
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
    objs["CORE_Rear_BotanicalCalyx"] = finalize_bmesh_object("CORE_Rear_BotanicalCalyx", bm_rc, [core_mats["MAT_RearCalyx_MatteBotanical"]], col)

    # 7. Crisp Sweeping Curved Eyelashes emerging cleanly ABOVE eyelid flowers
    rng_l = random.Random(303)
    bm_e = bmesh.new()
    for k in range(17):
        u_mid = 0.06 + 0.88 * (k / 16.0)
        for _ in range(rng_l.choice((2, 2, 3))):
            u = float(np.clip(u_mid + rng_l.uniform(-0.013, 0.013), 0.05, 0.96))
            bp = eval_rim(True, u)
            no = eval_nout(True, u)
            bz = sclera_z(float(bp[0]), float(bp[1])) + 0.015 + 0.008 * math.sin(u * math.pi)
            length = (0.048 + 0.088 * (u ** 0.72)) * (0.50 + 0.55 * math.sin(u * math.pi) ** 0.58) * rng_l.uniform(0.86, 1.16)
            base_r = (0.0016 + 0.0010 * math.sin(u * math.pi)) * rng_l.uniform(0.86, 1.12)
            sweep_x = 0.34 + 0.52 * u
            e_pts, e_rads = [], []
            for i in range(15):
                tt = i / 14.0
                xy = bp + no * (length * (0.76 * tt + 0.12 * tt * tt)) + np.array([sweep_x * length * 0.40 * (tt ** 1.4), 0.0])
                zz = bz + length * (0.52 * tt + 0.30 * math.sin(tt * math.pi * 0.85))
                e_pts.append(Vector((float(xy[0]), float(xy[1]), zz)))
                e_rads.append(base_r * ((1.0 - tt) ** 1.32) + 0.00020)
            build_curved_tube_bmesh(bm_e, e_pts, e_rads, radial_segs=6, mat_index=0)
    for k in range(20):
        u = float(np.clip(0.10 + 0.82 * (k / 19.0) + rng_l.uniform(-0.010, 0.010), 0.08, 0.93))
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        bz = sclera_z(float(bp[0]), float(bp[1])) + 0.012
        length = (0.026 + 0.036 * (math.sin(u * math.pi) ** 0.65)) * rng_l.uniform(0.84, 1.14)
        base_r = 0.0011 * rng_l.uniform(0.84, 1.14)
        e_pts, e_rads = [], []
        for i in range(13):
            tt = i / 12.0
            xy = bp + no * (length * 0.78 * tt) + np.array([(0.24 + 0.28 * u) * length * 0.30 * (tt ** 1.4), 0.0])
            zz = bz + length * (0.45 * tt + 0.18 * math.sin(tt * math.pi * 0.8))
            e_pts.append(Vector((float(xy[0]), float(xy[1]), zz)))
            e_rads.append(base_r * ((1.0 - tt) ** 1.35) + 0.00016)
        build_curved_tube_bmesh(bm_e, e_pts, e_rads, radial_segs=5, mat_index=0)
    objs["MESH_Eyelashes_Obsidian"] = finalize_bmesh_object("MESH_Eyelashes_Obsidian", bm_e, [core_mats["MAT_Eyelash_VelvetBlack"]], col)
    return objs


def append_v33_protos(blend_path: Path, names: list[str], col: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    loaded = {}
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        avail = set(df.objects)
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


def solve_v33_placements(ruby_p: dict, rose_p: dict, iris_p: dict) -> dict[str, list]:
    rng = random.Random(3301)
    out: dict[str, list] = {}

    coll_r = proto_xy_radius(iris_p["SM_Iris_Collarette_Petal"])
    chry_r = proto_xy_radius(iris_p["SM_Iris_AmberChrysanthemum_A"])
    orn_r = proto_xy_radius(iris_p["SM_Iris_AmberOrnamental_B"])
    brz_r = proto_xy_radius(iris_p["SM_Iris_BronzeRosette_Outer"])

    # --- 1. Continuous Non-Spiky Golden Botanical Iris (~134 rosettes) ---
    coll, mid_a, out_b = [], [], []
    # Smooth circular overlapping collarette hugging pupil rim (ZERO jagged gear teeth!)
    for i in range(36):
        a = 2 * math.pi * i / 36.0 + rng.uniform(-0.02, 0.02)
        rad = PUPIL_R + 0.001
        x, y = math.cos(a) * rad, math.sin(a) * rad
        z = sclera_z(x, y) + 0.001
        scl = (0.024 / coll_r) * rng.uniform(0.94, 1.06)
        coll.append((Vector((x, y, z)), align_x_z_to_euler(Vector((math.cos(a), math.sin(a), 0.06)).normalized(), sclera_normal(x, y)), scl, 0, "SM_Iris_Collarette_Petal", "iris"))

    for r_ring, cnt, base_sz in ((0.086, 24, 0.023), (0.109, 32, 0.022)):
        for i in range(cnt):
            a = 2 * math.pi * (i + 0.5 * (r_ring > 0.095)) / cnt + rng.uniform(-0.04, 0.04)
            rad = r_ring + rng.uniform(-0.003, 0.003)
            x, y = math.cos(a) * rad, math.sin(a) * rad
            if not inside_ap(x, y, margin=-0.004):
                continue
            z = sclera_z(x, y) + 0.004 + rng.uniform(-0.001, 0.002)
            vi = i % 2
            pname = "SM_Iris_AmberChrysanthemum_A" if vi == 0 else "SM_Iris_AmberOrnamental_B"
            scl = (base_sz / (chry_r if vi == 0 else orn_r)) * rng.uniform(0.88, 1.12)
            n = (sclera_normal(x, y) + Vector((rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.10), 0.0))).normalized()
            mid_a.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, pname, "iris"))

    for i in range(42):
        a = 2 * math.pi * i / 42.0 + rng.uniform(-0.03, 0.03)
        rad = 0.130 + rng.uniform(-0.003, 0.003)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.004):
            continue
        z = sclera_z(x, y) + 0.002 + rng.uniform(-0.001, 0.002)
        scl = (0.020 / brz_r) * rng.uniform(0.88, 1.14)
        n = (sclera_normal(x, y) + Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0.0))).normalized()
        out_b.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, 0, "SM_Iris_BronzeRosette_Outer", "iris"))

    out["IRIS_Golden_Collarette"] = coll
    out["IRIS_MidAmber_Flowers"] = mid_a
    out["IRIS_OuterBronze_Wreath"] = out_b

    # --- 2. Full Continuous Almond Pearl-White Rose Sclera (~105 recognizable roses!) ---
    rose_names = ["SM_PearlGardenRose_Full_A", "SM_PearlGardenRose_Full_B", "SM_PearlGardenRose_Cupped_C", "SM_PearlGardenRose_Medium_D", "SM_PearlGardenRose_Bud_Small"]
    rose_refs = [proto_xy_radius(rose_p[n]) for n in rose_names]
    placed: list[tuple[float, float, float]] = []
    roses = []
    for r_min, r_max, tries, v_choices, ov_fac in (
        (0.0215, 0.0260, 8000, [0, 1, 2], 0.80),
        (0.0155, 0.0212, 10000, [0, 1, 2, 3], 0.74),
        (0.0105, 0.0152, 12000, [3, 4, 2], 0.68),
        (0.0072, 0.0105, 12000, [4, 3], 0.62),
    ):
        for _ in range(tries):
            x = rng.uniform(INNER_C[0] + 0.022, OUTER_C[0] - 0.006)
            y = rng.uniform(-0.150, 0.175)
            d_iris = math.hypot(x, y)
            rr = rng.uniform(r_min, r_max)
            if not inside_ap(x, y, margin=rr * 0.36):
                continue
            if d_iris < IRIS_R + 0.003 + rr * 0.56:
                continue
            if any(math.hypot(x - px, y - py) < (rr + pr) * ov_fac for px, py, pr in placed):
                continue
            placed.append((x, y, rr))
            vi = rng.choice(v_choices)
            scl = (rr / rose_refs[vi]) * 1.18
            z = sclera_z(x, y) + rng.uniform(-0.001, 0.003)
            n = (sclera_normal(x, y) + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.0))).normalized()
            roses.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, rose_names[vi], "rose"))
    out["SCLERA_PearlGardenRoses"] = roses

    # --- 3. Disciplined 3-Band Red Botanical Eyelids (ZERO chaotic random wreath!) ---
    lid_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_LidFold_Compact"])
    med_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Medium_Arch"])
    h_open_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Hero_Open"])
    h_curl_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Hero_Curled"])

    l_fold, l_mid, l_hero = [], [], []
    # Band 1: Smooth parallel sculpted eyelid fold arcs (upper 3 rows, lower 2 rows)
    for is_up, rows in ((True, ((0.015, 28, 0.023), (0.044, 24, 0.025), (0.074, 20, 0.027))),
                        (False, ((0.013, 24, 0.021), (0.040, 20, 0.023)))):
        for d_out, cnt, desired_r in rows:
            for i in range(cnt):
                u = float(np.clip(0.03 + 0.94 * (i / max(1, cnt - 1)) + rng.uniform(-0.006, 0.006), 0.02, 0.98))
                bp = eval_rim(is_up, u)
                no = eval_nout(is_up, u)
                taper = 0.58 + 0.44 * math.sin(u * math.pi) ** 0.55
                xy = bp + no * (d_out * taper)
                z = lid_z(is_up, u, d_out) + rng.uniform(-0.001, 0.003)
                scl = (desired_r / lid_r) * taper * rng.uniform(0.88, 1.12)
                td = Vector((float(no[0]) * 0.24, float(no[1]) * 0.24, 0.96)).normalized()
                l_fold.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, 0, "SM_RubySpiderLily_LidFold_Compact", "ruby"))

    # Petite crimson inner nasal caruncle cluster tucked inside left corner
    for cx, cy, cr in ((-0.344, -0.022, 0.016), (-0.326, -0.025, 0.014)):
        l_fold.append((Vector((cx, cy, sclera_z(cx, cy) + 0.005)), align_vec_to_euler(sclera_normal(cx, cy), rng.uniform(0.0, math.tau)), cr / lid_r, 0, "SM_RubySpiderLily_LidFold_Compact", "ruby"))

    # Band 2: Graceful ordered mid spider lily crest following the exact almond curve
    for is_up, d_base, cnt in ((True, 0.095, 22), (False, 0.072, 18)):
        for i in range(cnt):
            u = float(np.clip(0.02 + 0.96 * (i / max(1, cnt - 1)) + rng.uniform(-0.008, 0.008), 0.0, 1.0))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            taper = 0.68 + 0.36 * math.sin(u * math.pi) ** 0.55
            xy = bp + no * (d_base * taper + rng.uniform(-0.005, 0.006))
            z = lid_z(is_up, u, d_base) - 0.004 + rng.uniform(-0.002, 0.004)
            scl = (0.036 / med_r) * rng.uniform(0.88, 1.12)
            td = Vector((float(no[0]) * 0.42, float(no[1]) * 0.42, 0.88)).normalized()
            l_mid.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, 0, "SM_RubySpiderLily_Medium_Arch", "ruby"))

    # Band 3: Restrained outer hero spider lilies crowning the almond contour (NO explosion!)
    for is_up, d_base, cnt, sz in ((True, 0.125, 16, 0.056), (False, 0.098, 14, 0.050)):
        for i in range(cnt):
            uc = float(np.clip(0.02 + 0.96 * (i / max(1, cnt - 1)) + rng.uniform(-0.008, 0.008), 0.0, 1.0))
            bp = eval_rim(is_up, uc)
            no = eval_nout(is_up, uc)
            taper = 0.72 + 0.30 * math.sin(uc * math.pi) ** 0.55
            xy = bp + no * (d_base * taper + rng.uniform(-0.005, 0.006))
            z = lid_z(is_up, uc, d_base) - 0.010 + rng.uniform(-0.003, 0.004)
            vi = i % 2
            pname = "SM_RubySpiderLily_Hero_Open" if vi == 0 else "SM_RubySpiderLily_Hero_Curled"
            scl = (sz / (h_open_r if vi == 0 else h_curl_r)) * rng.uniform(0.88, 1.12)
            td = Vector((float(no[0]) * 0.50, float(no[1]) * 0.50, 0.85)).normalized()
            l_hero.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pname, "ruby"))

    # Disciplined nasal & temporal corner wraps closing pointed eye corners cohesively
    for cx, cy, ang0, ang1, r_mid, r_hero, n_mid, n_hero in (
        (OUTER_C[0] + 0.010, OUTER_C[1], -0.78, 0.78, 0.055, 0.095, 8, 6),
        (INNER_C[0] - 0.008, INNER_C[1], math.pi - 0.70, math.pi + 0.70, 0.050, 0.088, 6, 4),
    ):
        for k in range(n_mid):
            ang = ang0 + (ang1 - ang0) * (k / max(1, n_mid - 1))
            x, y = cx + math.cos(ang) * r_mid * 1.12, cy + math.sin(ang) * r_mid * 0.86
            td = Vector((math.cos(ang) * 0.42, math.sin(ang) * 0.34, 0.86)).normalized()
            l_mid.append((Vector((x, y, sclera_z(OUTER_C[0] if cx > 0 else INNER_C[0], 0.0) + 0.002)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), 0.036 / med_r, 0, "SM_RubySpiderLily_Medium_Arch", "ruby"))
        for k in range(n_hero):
            ang = ang0 + (ang1 - ang0) * (k / max(1, n_hero - 1))
            x, y = cx + math.cos(ang) * r_hero * 1.14, cy + math.sin(ang) * r_hero * 0.88
            vi = k % 2
            pname = "SM_RubySpiderLily_Hero_Open" if vi == 0 else "SM_RubySpiderLily_Hero_Curled"
            td = Vector((math.cos(ang) * 0.56, math.sin(ang) * 0.42, 0.74)).normalized()
            l_hero.append((Vector((x, y, -0.008)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), 0.052 / (h_open_r if vi == 0 else h_curl_r), vi, pname, "ruby"))

    # --- 4. Complete Orderly 360° Rear Botanical Crown (~155 blossoms) ---
    rear_list = []
    for ir in range(5):
        t = 0.20 + 0.80 * (ir / 4.0)
        n_ring = int(14 + 28 * t)
        for k in range(n_ring):
            a = 2 * math.pi * (k + 0.5 * (ir % 2)) / n_ring + rng.uniform(-0.04, 0.04)
            rx, ry = 0.35 * t, 0.195 * t
            x, y = rx * math.cos(a), ry * math.sin(a)
            z = -0.148 + 0.115 * (t ** 1.75)
            n_dir = Vector((math.cos(a) * t * 0.78, math.sin(a) * t * 0.78, -1.0)).normalized()
            if ir == 0:
                pname = "SM_Iris_AmberChrysanthemum_A"
                scl = 0.044 / chry_r
                fam = "iris"
            elif ir == 1:
                pname = "SM_RubySpiderLily_LidFold_Compact"
                scl = 0.048 / lid_r
                fam = "ruby"
            else:
                pname = "SM_RubySpiderLily_Medium_Arch" if (k % 2 == 0) else "SM_RubySpiderLily_Hero_Open"
                scl = (0.050 / med_r) if "Medium" in pname else (0.058 / h_open_r)
                fam = "ruby"
            rear_list.append((Vector((x, y, z)), align_vec_to_euler(n_dir, rng.uniform(0.0, math.tau)), scl, 0, pname, fam))

    out["EYELIDS_Band1_Folds"] = l_fold
    out["EYELIDS_Band2_MidLilies"] = l_mid
    out["EYELIDS_Band3_OuterHeroes"] = l_hero
    out["REAR_360_Botanical_Crown"] = rear_list
    return out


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


def export_all(all_protos: dict, core_objs: dict, placements: dict) -> None:
    exported = []
    # Clean stale old FBXs from UE source dir? No, keep untouched safely; overwrite matching names cleanly
    for pname, obj in all_protos.items():
        ratio = 0.44 if "PearlGardenRose" in pname else (0.58 if "RubySpiderLily" in pname or "Iris_Amber" in pname or "Iris_Bronze" in pname else 0.90)
        dup = decimate_copy(obj, ratio)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx = OUT_UE_FBX / f"{pname}.fbx"
        bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, apply_unit_scale=True, global_scale=1.0, axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True)
        shutil.copy2(fbx, UE_MESH_DIR / f"{pname}.fbx")
        exported.append(pname)
        bpy.data.objects.remove(dup, do_unlink=True)

    core_map = {
        "CORE_Pupil_RecessedBowl": "SM_Pupil_RecessedBowl",
        "CORE_Limbal_OrganicRoots": "SM_Limbal_OrganicRoots",
        "CORE_Eyelid_MarginRim": "SM_Eyelid_MarginRim",
        "CORE_Cornea_OpticalDome": "SM_Cornea_OpticalDome",
        "CORE_Lower_TearMeniscus": "SM_Lower_TearMeniscus",
        "CORE_Rear_BotanicalCalyx": "SM_Rear_BotanicalCalyx",
        "MESH_Eyelashes_Obsidian": "SM_Eyelashes_Obsidian",
    }
    for src_n, dst_n in core_map.items():
        dup = core_objs[src_n].copy()
        dup.data = core_objs[src_n].data.copy()
        bpy.context.scene.collection.objects.link(dup)
        dup.data.transform(CORE_PRE_YFLIP @ B_ROT)
        dup.data.update()
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx = OUT_UE_FBX / f"{dst_n}.fbx"
        bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, apply_unit_scale=True, global_scale=1.0, axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True)
        shutil.copy2(fbx, UE_MESH_DIR / f"{dst_n}.fbx")
        exported.append(dst_n)
        bpy.data.objects.remove(dup, do_unlink=True)

    ue_inst, web_inst, counts = [], [], {}
    for lname, recs in placements.items():
        for idx, (pb, eb, sc, _vi, pn, fam) in enumerate(recs):
            ph = ((pb.x * 1.45 + pb.y * 0.85) + 0.20 * math.sin(idx * 1.7)) % math.tau
            gu = 0.82 + 0.36 * math.sin(pb.x * 2.0 + idx * 0.45)
            lu, qu, su = b_to_ue_transform(pb, eb, sc)
            ue_inst.append({"proto": pn, "family": fam, "layer": lname, "location": lu, "quat": qu, "scale": su, "phase": round(ph, 4), "gust": round(gu, 4)})
            web_inst.append({"proto": pn, "family": fam, "layer": lname, "position": [round(pb.x, 5), round(pb.y, 5), round(pb.z, 5)], "euler": [round(eb[0], 5), round(eb[1], 5), round(eb[2], 5)], "scale": round(sc, 5), "phase": round(ph, 4), "gust": round(gu, 4)})
        counts[lname] = len(recs)

    OUT_UE_MANIFEST.write_text(json.dumps({"version": "3.3", "totalInstances": len(ue_inst), "layers": counts, "exportedMeshes": exported, "instances": ue_inst}, indent=2), encoding="utf-8")
    shutil.copy2(OUT_UE_MANIFEST, UE_MANIFEST)
    (VIEWER_MODELS / "infinity_floral_eye_instances.json").write_text(json.dumps({"version": "3.3", "totalInstances": len(web_inst), "layers": counts, "instances": web_inst}), encoding="utf-8")

    # Export real-time WebGL GLB
    temps = []
    for pname, obj in all_protos.items():
        ratio = 0.28 if "PearlGardenRose" in pname else (0.44 if "RubySpiderLily" in pname or "Iris_Amber" in pname or "Iris_Bronze" in pname else 0.85)
        dup = decimate_copy(obj, ratio)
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
    bpy.ops.export_scene.gltf(filepath=str(OUT_GLB), export_format="GLB", use_selection=True, export_yup=False, export_apply=True, export_normals=True, export_attributes=True, export_materials="EXPORT")
    shutil.copy2(OUT_GLB, VIEWER_MODELS / "infinity_floral_eye_assets.glb")
    for o in temps:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"V33_EXPORTED FBX={len(exported)} INSTANCES={len(ue_inst)} COUNTS={json.dumps(counts)} GLB_BYTES={OUT_GLB.stat().st_size}")


def render_acceptance_suite(scene: bpy.types.Scene, col_studio: bpy.types.Collection, floor_mat: bpy.types.Material) -> None:
    bm_f = bmesh.new()
    bmesh.ops.create_grid(bm_f, x_segments=1, y_segments=1, size=2.4)
    floor = finalize_bmesh_object("ENV_V33_ReflectiveFloor", bm_f, [floor_mat], col_studio)
    floor.location = Vector((0.0, -0.34, 0.0))
    floor.rotation_euler = (math.radians(90.0), 0.0, 0.0)

    l_key = make_area_light("KEY_5500K", (-1.00, 0.85, 1.25), (0.0, 0.0, 0.05), energy=6.0, color=hex_rgba("#FFF5E8")[:3], size=0.88, spread_deg=68, col=col_studio)
    l_fill = make_area_light("FILL_8200K", (1.20, 0.25, 0.65), (0.0, 0.0, 0.05), energy=1.35, color=hex_rgba("#D6E6FF")[:3], size=1.08, spread_deg=85, col=col_studio)
    l_rim1 = make_area_light("RIM_BackCrimson", (0.15, 0.30, -1.25), (0.0, 0.0, 0.0), energy=6.8, color=hex_rgba("#FFC4B2")[:3], size=1.10, spread_deg=62, col=col_studio)
    l_rim2 = make_area_light("RIM_RearLeftWarm", (-1.15, -0.45, -0.65), (0.0, 0.0, -0.02), energy=4.5, color=hex_rgba("#FFE0C4")[:3], size=0.95, spread_deg=66, col=col_studio)
    l_catch = make_area_light("CATCHLIGHT_Cornea", (0.26, 0.24, 0.90), (0.0, 0.0, 0.09), energy=2.8, color=(1.0, 1.0, 1.0), size=0.028, spread_deg=24, col=col_studio)
    for lo in (l_key, l_fill, l_rim1, l_rim2):
        lo.visible_glossy = False
    l_catch.visible_glossy = True

    jobs = [
        ("01_front_ortho.png",       (0.0, 0.0, 2.35),       (0.0, 0.0, 0.02),  1.12, None, 1024, 768, 48),
        ("02_front_cinematic.png",   (0.0, 0.0, 2.05),       (0.0, 0.0, 0.04),  None, 92.0, 1280, 960, 64),
        ("03_30deg.png",             (0.95, 0.14, 1.65),     (0.0, 0.0, 0.02),  None, 66.0, 1024, 768, 48),
        ("04_45deg.png",             (1.36, 0.20, 1.36),     (0.0, 0.0, 0.02),  None, 66.0, 1024, 768, 48),
        ("05_side.png",              (-2.05, 0.0, 0.0),      (0.0, 0.0, 0.0),   0.98, None, 1024, 720, 48),
        ("06_rear.png",              (0.0, 0.0, -2.05),      (0.0, 0.0, -0.05), None, 62.0, 1024, 768, 48),
        ("07_macro_spider_lily.png", (0.24, 0.22, 0.42),     (0.14, 0.16, 0.05),None, 90.0, 960, 720, 56),
        ("08_macro_white_rose.png",  (0.24, 0.02, 0.36),     (0.21, 0.01, 0.05),None, 90.0, 960, 720, 56),
        ("09_macro_golden_iris.png", (0.04, 0.02, 0.42),     (0.0, 0.0, 0.06),  None, 90.0, 960, 720, 56),
        ("10_pupil_cornea.png",      (0.12, -0.03, 0.32),    (0.0, 0.0, 0.06),  None, 90.0, 960, 720, 64),
        ("11_reflective_floor.png",  (0.55, -0.08, 2.25),    (0.0, -0.14, 0.0), None, 58.0, 1280, 720, 56),
    ]
    for fname, loc, tgt, ortho, lens, w, h, spp in jobs:
        cam = make_camera_y_up(f"CAM_{fname}", loc, tgt, ortho=ortho, lens=lens or 65.0, col=col_studio)
        scene.camera = cam
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.cycles.samples = spp
        scene.render.filepath = str(OUT_CYCLES / fname)
        bpy.ops.render.render(write_still=True)
    print("V33_CYCLES_ACCEPTANCE_COMPLETE")


def main() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=48, width=1024, height=768)

    col_proto = new_collection("00_PROTOTYPES_V33")
    col_core = new_collection("01_EYE_ANATOMY")
    col_inst = new_collection("02_BOTANICAL_INSTANCES")
    col_studio = new_collection("03_LIGHTING_AND_FLOOR")

    ruby_p = append_v33_protos(PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v33.blend", [
        "SM_RubySpiderLily_LidFold_Compact", "SM_RubySpiderLily_Medium_Arch",
        "SM_RubySpiderLily_Hero_Open", "SM_RubySpiderLily_Hero_Curled",
    ], col_proto)
    rose_p = append_v33_protos(PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v33.blend", [
        "SM_PearlGardenRose_Full_A", "SM_PearlGardenRose_Full_B", "SM_PearlGardenRose_Cupped_C",
        "SM_PearlGardenRose_Medium_D", "SM_PearlGardenRose_Bud_Small",
    ], col_proto)
    iris_p = append_v33_protos(PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v33.blend", [
        "SM_Iris_Collarette_Petal", "SM_Iris_AmberChrysanthemum_A",
        "SM_Iris_AmberOrnamental_B", "SM_Iris_BronzeRosette_Outer",
    ], col_proto)
    all_protos = {**ruby_p, **rose_p, **iris_p}

    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_V33":
            lc.exclude = True

    core_mats = make_core_materials()
    core_objs = build_eye_anatomy(col_core, core_mats)
    placements = solve_v33_placements(ruby_p, rose_p, iris_p)

    proto_groups = {
        "IRIS_Golden_Collarette": [iris_p["SM_Iris_Collarette_Petal"]],
        "IRIS_MidAmber_Flowers": [iris_p["SM_Iris_AmberChrysanthemum_A"], iris_p["SM_Iris_AmberOrnamental_B"]],
        "IRIS_OuterBronze_Wreath": [iris_p["SM_Iris_BronzeRosette_Outer"]],
        "SCLERA_PearlGardenRoses": [rose_p["SM_PearlGardenRose_Full_A"], rose_p["SM_PearlGardenRose_Full_B"], rose_p["SM_PearlGardenRose_Cupped_C"], rose_p["SM_PearlGardenRose_Medium_D"], rose_p["SM_PearlGardenRose_Bud_Small"]],
        "EYELIDS_Band1_Folds": [ruby_p["SM_RubySpiderLily_LidFold_Compact"]],
        "EYELIDS_Band2_MidLilies": [ruby_p["SM_RubySpiderLily_Medium_Arch"]],
        "EYELIDS_Band3_OuterHeroes": [ruby_p["SM_RubySpiderLily_Hero_Open"], ruby_p["SM_RubySpiderLily_Hero_Curled"]],
        "REAR_360_Botanical_Crown": list(ruby_p.values()) + [iris_p["SM_Iris_AmberChrysanthemum_A"]],
    }
    for lname, recs in placements.items():
        if lname == "REAR_360_Botanical_Crown":
            plist = proto_groups[lname]
            pidx = {o.name: i for i, o in enumerate(plist)}
            create_gn_layer(lname, [(r[0], r[1], r[2], pidx[r[4]]) for r in recs], plist, col_inst)
        else:
            create_gn_layer(lname, [(r[0], r[1], r[2], r[3]) for r in recs], proto_groups[lname], col_inst)

    export_all(all_protos, core_objs, placements)
    render_acceptance_suite(scene, col_studio, core_mats["MAT_Obsidian_ReflectiveFloor"])

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"=== V3.3 MASTER COMPLETE: {OUT_BLEND} ===")


if __name__ == "__main__":
    main()
