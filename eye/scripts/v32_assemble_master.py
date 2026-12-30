"""V3.2 Stages 5–7: Spherical 4-Layer Optical Anatomy + 360° Master Botanical Eye, Exports & Cycles Gate Renders.

Builds:
  03_MASTER_SCULPTURE\\Living_Infinity_Floral_Eye_V32.blend
  04_ANIMATION\\wind_cluster_profile.json
  06_EXPORTS\\ue5_fbx\\*.fbx  (+ synced copies in ue5_project\\SourceAssets\\Meshes\\)
  06_EXPORTS\\floral_eye_instances_ue5.json  (+ copy in ue5_project\\Content\\Data\\)
  06_EXPORTS\\living_floral_eye_v32.glb  (+ synced copies in viewer\\public\\models\\)
  09_VALIDATION\\cycles\\*.png  (10 views incl. Front Ortho, 95mm Cinematic, 45°, Side, Rear, Macros, Pupil/Cornea, Reflective Floor)

Never modifies original Infinity_Floral_Eye.blend or original prototype .blend files!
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
from mathutils import Euler, Matrix, Quaternion, Vector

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

ROOT = Path(r"D:\3d-artworks\eye")
PROTO_DIR = ROOT / "02_BOTANICAL_PROTOTYPES"
OUT_BLEND = ROOT / "03_MASTER_SCULPTURE" / "Living_Infinity_Floral_Eye_V32.blend"
OUT_ANIM = ROOT / "04_ANIMATION" / "wind_cluster_profile.json"
OUT_UE_FBX = ROOT / "06_EXPORTS" / "ue5_fbx"
UE_MESH_DIR = ROOT / "ue5_project" / "SourceAssets" / "Meshes"
OUT_UE_MANIFEST = ROOT / "06_EXPORTS" / "floral_eye_instances_ue5.json"
UE_MANIFEST = ROOT / "ue5_project" / "Content" / "Data" / "floral_eye_instances_ue5.json"
OUT_GLB = ROOT / "06_EXPORTS" / "living_floral_eye_v32.glb"
VIEWER_MODELS = ROOT / "viewer" / "public" / "models"
OUT_CYCLES = ROOT / "09_VALIDATION" / "cycles"

for d in (OUT_BLEND.parent, OUT_ANIM.parent, OUT_UE_FBX, UE_MESH_DIR, VIEWER_MODELS, OUT_CYCLES):
    d.mkdir(parents=True, exist_ok=True)

# Right-handed basis permutation B: Blender (X, Y, Z) -> UE5 (X_ue=+Z_b, Y_ue=+X_b, Z_ue=+Y_b), det=+1
B_ROT = Matrix((
    (0.0, 0.0, 1.0, 0.0),
    (1.0, 0.0, 0.0, 0.0),
    (0.0, 1.0, 0.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))
# Blender FBX export maps (X, Y, Z) -> UE (X, -Y, Z), so pre-negate Y for static core/rear meshes
CORE_PRE_YFLIP = Matrix((
    (1.0, 0.0, 0.0, 0.0),
    (0.0, -1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))

# ---------------------------------------------------------------------------
# V3.2 Genuine Spherical Almond Eye Anatomy (Blender meters: X horiz, +Y up, +Z forward)
# ---------------------------------------------------------------------------
INNER_C = (-0.365, -0.024)
OUTER_C = (0.325, 0.020)
IRIS_R = 0.146
PUPIL_R = 0.058

# True spherical eyeball sclera curvature!
EYE_SPHERE_R = 0.44
EYE_SPHERE_CZ = -0.345  # Apex at Z = +0.095 m; corners recede to Z ≈ -0.025 m (~12 cm convex depth!)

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
    # Genuine spherical convex eyeball curve!
    r2 = x * x + y * y
    cap = (EYE_SPHERE_R * 0.92) ** 2
    r2c = min(cap, r2)
    z = EYE_SPHERE_CZ + math.sqrt(max(0.0001, EYE_SPHERE_R * EYE_SPHERE_R - r2c))
    # Smooth gradual recession outside r > 0.39 m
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
    # Dimensional eyelids project +2.8..4.0 cm ahead of the spherical sclera rim!
    overhang = (0.038 if is_up else 0.026) * taper
    falloff = math.exp(-((dist_out / 0.115) ** 1.45))
    return sz + overhang * falloff - dist_out * 0.32


def proto_xy_radius(obj: bpy.types.Object) -> float:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    if not xs:
        return 0.03
    return max(0.005, max(math.hypot(x, y) for x, y in zip(xs, ys)))


def align_vec_to_euler(z_dir: Vector, spin: float) -> tuple[float, float, float]:
    q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(z_dir.normalized())
    q_spin = Euler((0.0, 0.0, spin), "XYZ").to_quaternion()
    eul = (q_align @ q_spin).to_euler("XYZ")
    return (eul.x, eul.y, eul.z)


def align_x_z_to_euler(x_dir: Vector, z_dir: Vector) -> tuple[float, float, float]:
    z = z_dir.normalized()
    x = (x_dir - z * x_dir.dot(z)).normalized()
    y = z.cross(x).normalized()
    rot = Matrix((
        (x.x, y.x, z.x, 0.0),
        (x.y, y.y, z.y, 0.0),
        (x.z, y.z, z.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    eul = rot.to_euler("XYZ")
    return (eul.x, eul.y, eul.z)


def b_to_ue_transform(pos_b: Vector, euler_b: tuple[float, float, float], scale: float) -> tuple[list[float], list[float], float]:
    loc_u = [round(pos_b.z * 100.0, 4), round(pos_b.x * 100.0, 4), round(pos_b.y * 100.0, 4)]
    r_b = Euler(euler_b, "XYZ").to_matrix().to_4x4()
    r_u = (B_ROT @ r_b).to_3x3()
    q_u = r_u.to_quaternion().normalized()
    return loc_u, [round(q_u.x, 6), round(q_u.y, 6), round(q_u.z, 6), round(q_u.w, 6)], round(scale, 5)


def ue_quat_from_bloom_dir(bloom_dir_ue: Vector, spin_rad: float) -> list[float]:
    q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(bloom_dir_ue.normalized())
    q_spin = Quaternion((0.0, 0.0, 1.0), spin_rad)
    q = (q_align @ q_spin).normalized()
    return [round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6)]


def make_core_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    def simple_bsdf(name: str, color_hex: str, rough: float, spec: float, metal: float = 0.0, sheen: float = 0.0, trans: float = 0.0, ior: float = 1.45, alpha: float = 1.0) -> bpy.types.Material:
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_rgba(color_hex)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["IOR"].default_value = ior
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = sheen
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = trans
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    mats["MAT_Pupil_VelvetChamber"] = simple_bsdf("MAT_Pupil_VelvetChamber", "#020102", rough=0.98, spec=0.01, sheen=0.0)
    mats["MAT_Limbal_OrganicRoot"] = simple_bsdf("MAT_Limbal_OrganicRoot", "#120805", rough=0.88, spec=0.10, sheen=0.15)
    mats["MAT_Cornea_Optical"] = simple_bsdf("MAT_Cornea_Optical", "#FFFFFF", rough=0.018, spec=0.90, trans=1.0, ior=1.376, alpha=1.0)
    mats["MAT_TearMeniscus_Wet"] = simple_bsdf("MAT_TearMeniscus_Wet", "#F5F8FC", rough=0.025, spec=0.82, trans=0.96, ior=1.34, alpha=1.0)
    mats["MAT_Eyelash_VelvetBlack"] = simple_bsdf("MAT_Eyelash_VelvetBlack", "#0E0706", rough=0.58, spec=0.24, sheen=0.18)
    mats["MAT_RearCalyx_MatteBotanical"] = simple_bsdf("MAT_RearCalyx_MatteBotanical", "#0A0203", rough=0.95, spec=0.05, sheen=0.10)
    mats["MAT_DriftingPetal_Ruby"] = simple_bsdf("MAT_DriftingPetal_Ruby", "#8E1216", rough=0.74, spec=0.20, sheen=0.35)
    mats["MAT_PollenMote_Gold"] = simple_bsdf("MAT_PollenMote_Gold", "#E0A442", rough=0.65, spec=0.25)
    mats["MAT_Obsidian_ReflectiveFloor"] = simple_bsdf("MAT_Obsidian_ReflectiveFloor", "#020203", rough=0.04, spec=0.65, metal=0.25)
    return mats


# ---------------------------------------------------------------------------
# Four-Layer Optical Eye + Eyelashes + Complete 360° Rear Calyx
# ---------------------------------------------------------------------------

def build_four_layer_optical_eye(col: bpy.types.Collection, core_mats: dict) -> dict[str, bpy.types.Object]:
    objs = {}

    # Layer 1 — Recessed Concave Pupil Chamber (sits physically behind golden iris florets!)
    bm_p = bmesh.new()
    segs, rings = 64, 16
    rv = []
    rim_z = sclera_z(PUPIL_R, 0.0) - 0.005  # ~+0.086 m
    floor_z = rim_z - 0.052                # ~+0.034 m (deep concave 5.2 cm parallax chamber!)
    for ir in range(rings + 1):
        t = ir / rings
        r = PUPIL_R * 1.04 * t
        # Smooth concave bowl rising cleanly to rim lip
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
    # Rear closure so chamber is watertight
    back = [bm_p.verts.new((math.cos(2 * math.pi * s / segs) * PUPIL_R * 1.04, math.sin(2 * math.pi * s / segs) * PUPIL_R * 1.04, floor_z - 0.015)) for s in range(segs)]
    for s in range(segs):
        sn = (s + 1) % segs
        bm_p.faces.new((rv[-1][s], back[s], back[sn], rv[-1][sn]))
    bm_p.faces.new(list(reversed(back)))
    objs["CORE_Pupil_RecessedBowl"] = finalize_bmesh_object("CORE_Pupil_RecessedBowl", bm_p, [core_mats["MAT_Pupil_VelvetChamber"]], col)

    # Layer 2 — Organic Limbal Transition (shadowed botanical roots + 72 irregular dark buds, NO uniform gold ring!)
    rng = random.Random(818)
    bm_l = bmesh.new()
    segs_arc = 96
    pts, rads = [], []
    for s in range(segs_arc + 1):
        a = 2 * math.pi * s / segs_arc
        rr = IRIS_R + 0.002 + rng.uniform(-0.0025, 0.0025)
        x, y = math.cos(a) * rr, math.sin(a) * rr
        z = sclera_z(x, y) - (0.001 if inside_ap(x, y, margin=-0.008) else 0.010)
        pts.append(Vector((x, y, z)))
        rads.append(0.0055 * rng.uniform(0.75, 1.25))
    build_curved_tube_bmesh(bm_l, pts, rads, radial_segs=8, mat_index=0, cap_start=False, cap_end=False)
    for k in range(72):
        a = 2 * math.pi * k / 72.0 + rng.uniform(-0.03, 0.03)
        rr = IRIS_R + rng.uniform(-0.006, 0.005)
        x, y = math.cos(a) * rr, math.sin(a) * rr
        if not inside_ap(x, y, margin=-0.005):
            continue
        z = sclera_z(x, y) + rng.uniform(-0.002, 0.003)
        b_rad = rng.uniform(0.0032, 0.0068)
        bmesh.ops.create_icosphere(bm_l, subdivisions=1, radius=b_rad, matrix=Matrix.Translation((x, y, z)) @ Matrix.Diagonal((1.0, 1.0, 0.65, 1.0)))
    objs["CORE_Limbal_OrganicRoots"] = finalize_bmesh_object("CORE_Limbal_OrganicRoots", bm_l, [core_mats["MAT_Limbal_OrganicRoot"]], col)

    # Layer 3 — Transparent Cornea Optical Dome (single crisp Fresnel catchlight, IOR 1.376!)
    bm_c = bmesh.new()
    c_r = 0.168
    c_base_z = sclera_z(c_r, 0.0) + 0.002
    c_apex_z = 0.122  # projects smoothly ahead of iris & pupil bowl!
    c_rings, c_segs = 18, 64
    cv = []
    for ir in range(c_rings + 1):
        t = ir / c_rings
        r = c_r * t
        # Smooth spherical corneal bulge
        z = c_base_z + (c_apex_z - c_base_z) * math.sqrt(max(0.0, 1.0 - (t ** 2) * 0.96))
        if ir == 0:
            cv.append([bm_c.verts.new((0.0, 0.0, z))])
        else:
            cv.append([bm_c.verts.new((math.cos(2 * math.pi * s / c_segs) * r, math.sin(2 * math.pi * s / c_segs) * r, z)) for s in range(c_segs)])
    for s in range(c_segs):
        sn = (s + 1) % c_segs
        bm_c.faces.new((cv[0][0], cv[1][s], cv[1][sn]))
    for ir in range(1, c_rings):
        for s in range(c_segs):
            sn = (s + 1) % c_segs
            bm_c.faces.new((cv[ir][s], cv[ir + 1][s], cv[ir + 1][sn], cv[ir][sn]))
    objs["CORE_Cornea_OpticalDome"] = finalize_bmesh_object("CORE_Cornea_OpticalDome", bm_c, [core_mats["MAT_Cornea_Optical"]], col)
    objs["CORE_Cornea_OpticalDome"].visible_shadow = False

    # Layer 4 — Narrow Lower Tear Meniscus (restrained natural moisture highlight along lower rim)
    bm_t = bmesh.new()
    t_pts, t_rads = [], []
    for i in range(41):
        u = 0.08 + 0.84 * (i / 40.0)
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        xy = bp - no * 0.005
        z = sclera_z(float(xy[0]), float(xy[1])) + 0.007
        t_pts.append(Vector((float(xy[0]), float(xy[1]), z)))
        t_rads.append(0.0024 * (0.4 + 0.6 * math.sin(u * math.pi)))
    build_curved_tube_bmesh(bm_t, t_pts, t_rads, radial_segs=8, mat_index=0)
    objs["CORE_Lower_TearMeniscus"] = finalize_bmesh_object("CORE_Lower_TearMeniscus", bm_t, [core_mats["MAT_TearMeniscus_Wet"]], col)
    objs["CORE_Lower_TearMeniscus"].visible_shadow = False

    # Sculpted dark botanical Rear Calyx Dome tucked strictly inside outer flowers (invisible rim!)
    bm_rc = bmesh.new()
    rc_rings, rc_segs = 18, 56
    rf, rb = [], []
    for ir in range(rc_rings + 1):
        t = ir / rc_rings
        row_f, row_b = [], []
        for s in range(rc_segs):
            a = 2 * math.pi * s / rc_segs
            ca, sa = math.cos(a), math.sin(a)
            rib = 1.0 + 0.03 * math.cos(a * 16.0) * math.sin(t * math.pi)
            rx = 0.36 * t * rib
            ry = 0.20 * t * rib
            # Rounded rear hemisphere dome back to Z = -0.155 m!
            z_front = sclera_z(rx * ca * 0.82, ry * sa * 0.82) - 0.030
            z_back = -0.155 + 0.125 * (t ** 1.75)
            row_f.append(bm_rc.verts.new((rx * ca, ry * sa, z_front)))
            row_b.append(bm_rc.verts.new((rx * ca, ry * sa, z_back)))
        rf.append(row_f)
        rb.append(row_b)
    for ir in range(rc_rings):
        for s in range(rc_segs):
            sn = (s + 1) % rc_segs
            bm_rc.faces.new((rf[ir][s], rf[ir + 1][s], rf[ir + 1][sn], rf[ir][sn]))
            bm_rc.faces.new((rb[ir][s], rb[ir][sn], rb[ir + 1][sn], rb[ir + 1][s]))
    for s in range(rc_segs):
        sn = (s + 1) % rc_segs
        bm_rc.faces.new((rf[-1][s], rb[-1][s], rb[-1][sn], rf[-1][sn]))
    objs["CORE_Rear_BotanicalCalyx"] = finalize_bmesh_object("CORE_Rear_BotanicalCalyx", bm_rc, [core_mats["MAT_RearCalyx_MatteBotanical"]], col)

    # Eyelashes curving cleanly off dimensional spherical eyelids
    rng_l = random.Random(303)
    bm_e = bmesh.new()
    for k in range(18):
        u_mid = 0.06 + 0.90 * (k / 17.0)
        for _ in range(rng_l.choice((2, 2, 3))):
            u = float(np.clip(u_mid + rng_l.uniform(-0.015, 0.015), 0.04, 0.97))
            bp = eval_rim(True, u)
            no = eval_nout(True, u)
            bz = lid_z(True, u, 0.004) + 0.006
            length = (0.048 + 0.090 * (u ** 0.72)) * (0.48 + 0.58 * math.sin(u * math.pi) ** 0.6) * rng_l.uniform(0.84, 1.18)
            base_r = (0.0014 + 0.0010 * math.sin(u * math.pi)) * rng_l.uniform(0.84, 1.14)
            sweep_x = 0.35 + 0.58 * u
            e_pts, e_rads = [], []
            for i in range(15):
                tt = i / 14.0
                xy = bp + no * (length * (0.72 * tt + 0.14 * tt * tt)) + np.array([sweep_x * length * 0.42 * (tt ** 1.45), 0.0])
                zz = bz + length * (0.45 * tt + 0.32 * math.sin(tt * math.pi * 0.85))
                e_pts.append(Vector((float(xy[0]), float(xy[1]), zz)))
                e_rads.append(base_r * ((1.0 - tt) ** 1.35) + 0.00018)
            build_curved_tube_bmesh(bm_e, e_pts, e_rads, radial_segs=6, mat_index=0)
    for k in range(22):
        u = float(np.clip(0.09 + 0.84 * (k / 21.0) + rng_l.uniform(-0.012, 0.012), 0.07, 0.94))
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        bz = lid_z(False, u, 0.004) + 0.004
        length = (0.028 + 0.042 * (math.sin(u * math.pi) ** 0.65)) * rng_l.uniform(0.82, 1.16)
        base_r = 0.0010 * rng_l.uniform(0.80, 1.16)
        e_pts, e_rads = [], []
        for i in range(13):
            tt = i / 12.0
            xy = bp + no * (length * 0.76 * tt) + np.array([(0.24 + 0.32 * u) * length * 0.32 * (tt ** 1.4), 0.0])
            zz = bz + length * (0.42 * tt + 0.22 * math.sin(tt * math.pi * 0.8))
            e_pts.append(Vector((float(xy[0]), float(xy[1]), zz)))
            e_rads.append(base_r * ((1.0 - tt) ** 1.4) + 0.00014)
        build_curved_tube_bmesh(bm_e, e_pts, e_rads, radial_segs=5, mat_index=0)
    objs["MESH_Eyelashes_Obsidian"] = finalize_bmesh_object("MESH_Eyelashes_Obsidian", bm_e, [core_mats["MAT_Eyelash_VelvetBlack"]], col)

    # Drifting ruby petal & pollen mote helper prototypes (exported for UE5 Niagara/HISM & WebGL!)
    bm_dp = bmesh.new()
    def dp_mid(u: float, v: float) -> Vector:
        hw = 0.009 * math.sin(math.pi * (u ** 0.78))
        return Vector((u * 0.036 - 0.018, v * hw, 0.006 * math.sin(u * math.pi * 1.4) - 0.004 * (v * v)))
    def dp_ht(u: float, v: float) -> float:
        return 0.00045
    build_thick_petal_bmesh(bm_dp, 12, 5, dp_mid, dp_ht, mat_index=0)
    objs["SM_DriftingPetal_Ruby"] = finalize_bmesh_object("SM_DriftingPetal_Ruby", bm_dp, [core_mats["MAT_DriftingPetal_Ruby"]], col)

    bm_pm = bmesh.new()
    bmesh.ops.create_icosphere(bm_pm, subdivisions=1, radius=0.004)
    objs["SM_PollenMote"] = finalize_bmesh_object("SM_PollenMote", bm_pm, [core_mats["MAT_PollenMote_Gold"]], col)

    return objs


def append_v32_protos(blend_path: Path, names: list[str], col: bpy.types.Collection) -> dict[str, bpy.types.Object]:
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


def create_gn_layer(name: str, records: list[tuple[Vector, tuple[float, float, float], float, int]], proto_list: list[bpy.types.Object], col: bpy.types.Collection) -> bpy.types.Object:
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


# ---------------------------------------------------------------------------
# Placement Solvers (Spherical Sclera + Overlapping Eyelids + 360° Rear!)
# ---------------------------------------------------------------------------

def solve_all_placements(ruby_p: dict, rose_p: dict, iris_p: dict) -> dict[str, list]:
    rng = random.Random(2026)
    out: dict[str, list] = {}

    star_r = proto_xy_radius(iris_p["SM_Iris_GoldenStarburst_Cluster"])
    chry_r = proto_xy_radius(iris_p["SM_Iris_AmberChrysanthemum_A"])
    orn_r = proto_xy_radius(iris_p["SM_Iris_AmberOrnamental_B"])
    brz_r = proto_xy_radius(iris_p["SM_Iris_BronzeRosette_Outer"])
    fil_r = proto_xy_radius(iris_p["SM_Iris_RadialFiligree_Sprig"])

    # Iris layers on spherical convex surface surrounding recessed pupil chamber
    star, mid_a, out_b, fil = [], [], [], []
    for i in range(22):
        a = 2 * math.pi * i / 22.0 + rng.uniform(-0.04, 0.04)
        rad = PUPIL_R + 0.004 + rng.uniform(-0.002, 0.002)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        z = sclera_z(x, y) - 0.003 + rng.uniform(-0.001, 0.002)
        scl = (0.040 / star_r) * rng.uniform(0.86, 1.16)
        star.append((Vector((x, y, z)), align_x_z_to_euler(Vector((math.cos(a), math.sin(a), 0.10)).normalized(), sclera_normal(x, y)), scl, 0, "SM_Iris_GoldenStarburst_Cluster", "iris"))

    for r_ring, cnt, base_sz in ((0.088, 20, 0.020), (0.111, 26, 0.019)):
        for i in range(cnt):
            a = 2 * math.pi * (i + 0.5 * (r_ring > 0.095)) / cnt + rng.uniform(-0.05, 0.05)
            rad = r_ring + rng.uniform(-0.004, 0.004)
            x, y = math.cos(a) * rad, math.sin(a) * rad
            if not inside_ap(x, y, margin=-0.005):
                continue
            z = sclera_z(x, y) + 0.004 + rng.uniform(-0.002, 0.003)
            vi = i % 2
            pname = "SM_Iris_AmberChrysanthemum_A" if vi == 0 else "SM_Iris_AmberOrnamental_B"
            scl = (base_sz / (chry_r if vi == 0 else orn_r)) * rng.uniform(0.84, 1.18)
            n = (sclera_normal(x, y) + Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), 0.0))).normalized()
            mid_a.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, pname, "iris"))

    for i in range(38):
        a = 2 * math.pi * i / 38.0 + rng.uniform(-0.04, 0.04)
        rad = 0.132 + rng.uniform(-0.004, 0.004)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.004):
            continue
        z = sclera_z(x, y) + 0.002 + rng.uniform(-0.002, 0.003)
        vi = 0 if rng.random() < 0.72 else 1
        pname = "SM_Iris_BronzeRosette_Outer" if vi == 0 else "SM_Iris_AmberOrnamental_B"
        scl = (0.018 / (brz_r if vi == 0 else orn_r)) * rng.uniform(0.82, 1.18)
        n = (sclera_normal(x, y) + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.0))).normalized()
        out_b.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, pname, "iris"))

    for i in range(32):
        a = 2 * math.pi * (i + 0.25) / 32.0 + rng.uniform(-0.03, 0.03)
        rad = 0.088 + rng.uniform(-0.006, 0.006)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.002):
            continue
        z = sclera_z(x, y) + 0.008
        scl = (0.044 / fil_r) * rng.uniform(0.85, 1.18)
        fil.append((Vector((x, y, z)), align_x_z_to_euler(Vector((math.cos(a), math.sin(a), 0.08)).normalized(), sclera_normal(x, y)), scl, 0, "SM_Iris_RadialFiligree_Sprig", "iris"))

    out["IRIS_GoldenStarburst_Crown"] = star
    out["IRIS_MidAmber_Flowers"] = mid_a
    out["IRIS_OuterBronze_Wreath"] = out_b
    out["IRIS_Radial_Filigrees"] = fil

    # Sclera dense packing of individual velvety pearl-white roses wrapping spherical eyeball!
    rose_names = ["SM_PearlGardenRose_Full_A", "SM_PearlGardenRose_Full_B", "SM_PearlGardenRose_Cupped_C", "SM_PearlGardenRose_Crystal_D", "SM_PearlGardenRose_Bud_Small"]
    rose_refs = [proto_xy_radius(rose_p[n]) for n in rose_names]
    placed: list[tuple[float, float, float]] = []
    roses = []
    for r_min, r_max, tries, v_choices, ov_fac in (
        (0.0205, 0.0265, 8000, [0, 1, 2, 3], 0.78),
        (0.0145, 0.0205, 10000, [0, 1, 2, 3], 0.73),
        (0.0098, 0.0145, 12000, [4, 2, 3, 0], 0.68),
        (0.0068, 0.0098, 12000, [4, 2], 0.62),
    ):
        for _ in range(tries):
            x = rng.uniform(INNER_C[0] + 0.040, OUTER_C[0] - 0.004)
            y = rng.uniform(-0.155, 0.175)
            d_iris = math.hypot(x, y)
            rr = rng.uniform(r_min, r_max)
            if not inside_ap(x, y, margin=rr * 0.48):
                continue
            if d_iris < IRIS_R + 0.005 + rr * 0.56:
                continue
            if any(math.hypot(x - px, y - py) < (rr + pr) * ov_fac for px, py, pr in placed):
                continue
            placed.append((x, y, rr))
            vi = rng.choice(v_choices)
            scl = (rr / rose_refs[vi]) * 1.22
            z = sclera_z(x, y) + rng.uniform(-0.002, 0.004)
            n = (sclera_normal(x, y) + Vector((rng.uniform(-0.16, 0.16), rng.uniform(-0.16, 0.16), 0.0))).normalized()
            roses.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi, rose_names[vi], "rose"))
    out["SCLERA_PearlGardenRoses"] = roses

    # Red botanical eyelids wrapping forward over spherical sclera + 360° side/rear coverage!
    h_open_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Hero_Open"])
    h_curl_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Hero_Curled"])
    med_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Medium_Arch"])
    ros_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Compact_Rosette"])
    bud_r = proto_xy_radius(ruby_p["SM_RubySpiderLily_Delicate_Bud"])

    l_inner, l_mid, l_hero, l_fth = [], [], [], []
    for is_up, rows in ((True, ((0.006, 30, 0.021), (0.036, 26, 0.024), (0.070, 22, 0.026))),
                        (False, ((0.006, 26, 0.019), (0.034, 22, 0.022)))):
        for d_out, cnt, desired_r in rows:
            for i in range(cnt):
                u = float(np.clip(0.03 + 0.94 * (i / max(1, cnt - 1)) + rng.uniform(-0.010, 0.010), 0.02, 0.98))
                bp = eval_rim(is_up, u)
                no = eval_nout(is_up, u)
                taper = 0.62 + 0.42 * math.sin(u * math.pi) ** 0.55
                xy = bp + no * (d_out * taper + rng.uniform(-0.004, 0.005))
                z = lid_z(is_up, u, d_out) + rng.uniform(-0.003, 0.005)
                scl = (desired_r / ros_r) * taper * rng.uniform(0.80, 1.20)
                td = Vector((float(no[0]) * 0.30, float(no[1]) * 0.30, 0.95)).normalized()
                l_inner.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, 0, "SM_RubySpiderLily_Compact_Rosette", "ruby"))

    for is_up, d_base, cnt in ((True, 0.088, 24), (False, 0.068, 20)):
        for i in range(cnt):
            u = float(np.clip(0.01 + 0.98 * (i / max(1, cnt - 1)) + rng.uniform(-0.018, 0.018), 0.0, 1.0))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            taper = 0.72 + 0.35 * math.sin(u * math.pi) ** 0.55
            xy = bp + no * (d_base * taper + rng.uniform(-0.012, 0.016))
            z = lid_z(is_up, u, d_base) - 0.008 + rng.uniform(-0.006, 0.009)
            vi = 0 if rng.random() < 0.65 else 1
            pname = "SM_RubySpiderLily_Medium_Arch" if vi == 0 else "SM_RubySpiderLily_Compact_Rosette"
            scl = (0.036 / (med_r if vi == 0 else ros_r)) * rng.uniform(0.80, 1.24)
            td = Vector((float(no[0]) * 0.46 + rng.uniform(-0.14, 0.14), float(no[1]) * 0.46 + rng.uniform(-0.14, 0.14), 0.85)).normalized()
            l_mid.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pname, "ruby"))

    for is_up, d_base, cnt, sz in ((True, 0.122, 20, 0.064), (False, 0.100, 18, 0.058)):
        for i in range(cnt):
            uc = float(np.clip(-0.02 + 1.04 * (i / max(1, cnt - 1)) + rng.uniform(-0.018, 0.018), 0.0, 1.0))
            bp = eval_rim(is_up, uc)
            no = eval_nout(is_up, uc)
            xy = bp + no * (d_base + rng.uniform(-0.016, 0.020))
            z = lid_z(is_up, uc, d_base) - 0.010 + rng.uniform(-0.008, 0.012)
            vi = i % 2
            pname = "SM_RubySpiderLily_Hero_Open" if vi == 0 else "SM_RubySpiderLily_Hero_Curled"
            scl = (sz / (h_open_r if vi == 0 else h_curl_r)) * rng.uniform(0.80, 1.22)
            td = Vector((float(no[0]) * 0.54 + rng.uniform(-0.16, 0.16), float(no[1]) * 0.54 + rng.uniform(-0.16, 0.16), 0.82)).normalized()
            l_hero.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pname, "ruby"))

    # Corner wraps closing nasal (-X) and temporal (+X) seamlessly!
    for cx, cy, ang0, ang1, r_min, r_max, n_mid, n_hero in (
        (OUTER_C[0] + 0.012, OUTER_C[1], -0.95, 0.95, 0.022, 0.115, 16, 12),
        (INNER_C[0] - 0.008, INNER_C[1], math.pi - 0.85, math.pi + 0.85, 0.018, 0.095, 12, 8),
    ):
        for k in range(n_mid):
            ang = rng.uniform(ang0, ang1)
            rr = rng.uniform(r_min, r_max * 0.72)
            x, y = cx + math.cos(ang) * rr * 1.15, cy + math.sin(ang) * rr * 0.88
            z = sclera_z(OUTER_C[0] if cx > 0 else INNER_C[0], 0.0) + 0.006 + rng.uniform(-0.006, 0.008)
            vi = 0 if rng.random() < 0.62 else 1
            pname = "SM_RubySpiderLily_Medium_Arch" if vi == 0 else "SM_RubySpiderLily_Compact_Rosette"
            scl = rng.uniform(0.028, 0.044) / (med_r if vi == 0 else ros_r)
            td = Vector((math.cos(ang) * 0.45, math.sin(ang) * 0.38, 0.85)).normalized()
            l_mid.append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pname, "ruby"))
        for k in range(n_hero):
            ang = ang0 + (ang1 - ang0) * (k / max(1, n_hero - 1)) + rng.uniform(-0.08, 0.08)
            rr = rng.uniform(r_max * 0.65, r_max * 1.25)
            x, y = cx + math.cos(ang) * rr * 1.18, cy + math.sin(ang) * rr * 0.92
            z = -0.012 + rng.uniform(-0.010, 0.010)
            vi = k % 2
            pname = "SM_RubySpiderLily_Hero_Open" if vi == 0 else "SM_RubySpiderLily_Hero_Curled"
            scl = rng.uniform(0.048, 0.066) / (h_open_r if vi == 0 else h_curl_r)
            td = Vector((math.cos(ang) * 0.60, math.sin(ang) * 0.45, 0.68)).normalized()
            l_hero.append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pname, "ruby"))

    # Outer feathered halo blossoms
    for is_up, cnt in ((True, 72), (False, 58)):
        for _ in range(cnt):
            u = float(np.clip(rng.uniform(-0.03, 1.03), 0.0, 1.0))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            d = rng.uniform(0.110 if is_up else 0.088, 0.200 if is_up else 0.165)
            xy = bp + no * d + np.array([rng.uniform(-0.022, 0.022), rng.uniform(-0.016, 0.016)])
            z = lid_z(is_up, u, d) - 0.016 + rng.uniform(-0.016, 0.014)
            vi = 0 if rng.random() < 0.72 else 1
            pname = "SM_RubySpiderLily_Delicate_Bud" if vi == 0 else "SM_RubySpiderLily_Compact_Rosette"
            scl = rng.uniform(0.016, 0.032) / (bud_r if vi == 0 else ros_r)
            td = Vector((float(no[0]) * 0.64 + rng.uniform(-0.22, 0.22), float(no[1]) * 0.64 + rng.uniform(-0.22, 0.22), 0.72)).normalized()
            l_fth.append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi, pname, "ruby"))

    # Complete 360° REAR BOTANICAL SCULPTURE wrapping the sculpted rear calyx seamlessly!
    rear_list = []
    for ir in range(6):
        t = 0.16 + 0.84 * (ir / 5.0)
        n_ring = int(18 + 36 * t)
        for k in range(n_ring):
            a = 2 * math.pi * (k + 0.5 * (ir % 2)) / n_ring + rng.uniform(-0.07, 0.07)
            rx, ry = 0.37 * t, 0.21 * t
            x, y = rx * math.cos(a), ry * math.sin(a)
            z = -0.158 + 0.125 * (t ** 1.75) + rng.uniform(-0.005, 0.005)
            n_dir = Vector((math.cos(a) * t * 0.82, math.sin(a) * t * 0.82, -1.0)).normalized()
            if ir == 0:
                pname = rng.choice(["SM_Iris_AmberChrysanthemum_A", "SM_Iris_BronzeRosette_Outer"])
                ref_r = chry_r if "Chrysanthemum" in pname else brz_r
                scl = rng.uniform(0.040, 0.056) / ref_r
                fam = "iris"
            else:
                pname = rng.choice(["SM_RubySpiderLily_Hero_Open", "SM_RubySpiderLily_Hero_Curled", "SM_RubySpiderLily_Medium_Arch", "SM_RubySpiderLily_Compact_Rosette"])
                ref_r = h_open_r if "Open" in pname else (h_curl_r if "Curled" in pname else (med_r if "Medium" in pname else ros_r))
                scl = rng.uniform(0.048, 0.074) / ref_r
                fam = "ruby"
            rear_list.append((Vector((x, y, z)), align_vec_to_euler(n_dir, rng.uniform(0.0, math.tau)), scl, 0, pname, fam))

    out["EYELIDS_Inner_Folds"] = l_inner
    out["EYELIDS_Mid_SpiderLilies"] = l_mid
    out["EYELIDS_Outer_Hero_SpiderLilies"] = l_hero
    out["EYELIDS_Outer_Feathered_Accents"] = l_fth
    out["REAR_360_Botanical_Crown"] = rear_list
    return out


# ---------------------------------------------------------------------------
# Exports (UE 5.8.4 FBX + Manifest, WebGL Real-Time GLB + Manifest)
# ---------------------------------------------------------------------------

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


def export_ue5_fbx_and_manifest(all_protos: dict[str, bpy.types.Object], core_objs: dict[str, bpy.types.Object], placements: dict[str, list]) -> None:
    exported = []
    # Export prototypes (Z-up, local +Z bloom axis maps cleanly to UE +Z before quaternion alignment)
    for pname, obj in all_protos.items():
        ratio = 0.42 if "PearlGardenRose" in pname else (0.56 if "RubySpiderLily" in pname or "Iris_Amber" in pname or "Iris_Bronze" in pname else 1.0)
        dup = decimate_copy(obj, ratio)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx_path = OUT_UE_FBX / f"{pname}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            apply_unit_scale=True,
            global_scale=1.0,
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            colors_type="LINEAR",
            use_mesh_modifiers=True,
        )
        shutil.copy2(fbx_path, UE_MESH_DIR / f"{pname}.fbx")
        exported.append(pname)
        bpy.data.objects.remove(dup, do_unlink=True)

    # Export static 4-layer optical core + eyelashes + rear calyx + drifting petal/pollen in exact UE coordinates
    ue_core_map = {
        "CORE_Pupil_RecessedBowl": "SM_Pupil_RecessedBowl",
        "CORE_Limbal_OrganicRoots": "SM_Limbal_OrganicRoots",
        "CORE_Cornea_OpticalDome": "SM_Cornea_OpticalDome",
        "CORE_Lower_TearMeniscus": "SM_Lower_TearMeniscus",
        "CORE_Rear_BotanicalCalyx": "SM_Rear_Botanical_Calyx",
        "MESH_Eyelashes_Obsidian": "SM_Eyelashes_Obsidian",
        "SM_DriftingPetal_Ruby": "SM_DriftingPetal_Ruby",
        "SM_PollenMote": "SM_PollenMote",
    }
    for src_name, dst_name in ue_core_map.items():
        src = core_objs[src_name]
        dup = src.copy()
        dup.data = src.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        if dst_name not in ("SM_DriftingPetal_Ruby", "SM_PollenMote"):
            dup.data.transform(CORE_PRE_YFLIP @ B_ROT)
            dup.data.update()
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx_path = OUT_UE_FBX / f"{dst_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            apply_unit_scale=True,
            global_scale=1.0,
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            colors_type="LINEAR",
            use_mesh_modifiers=True,
        )
        shutil.copy2(fbx_path, UE_MESH_DIR / f"{dst_name}.fbx")
        exported.append(dst_name)
        bpy.data.objects.remove(dup, do_unlink=True)

    # Instance manifests (both UE5 Z-up cm AND WebGL Y-up meters!)
    ue_instances = []
    web_instances = []
    cluster_phases = {}
    for layer_name, recs in placements.items():
        for idx, (pos_b, eul_b, scl, _vi, pname, fam) in enumerate(recs):
            # Spatially correlated cluster phase + gentle per-flower nuance
            spatial_phase = (pos_b.x * 1.45 + pos_b.y * 0.85) % math.tau
            ph = (spatial_phase + 0.22 * math.sin(idx * 1.73)) % math.tau
            gust = 0.80 + 0.40 * math.sin(pos_b.x * 2.1 + idx * 0.5)
            loc_u, quat_u, scl_u = b_to_ue_transform(pos_b, eul_b, scl)
            ue_instances.append({
                "proto": pname,
                "family": fam,
                "layer": layer_name,
                "location": loc_u,
                "quat": quat_u,
                "scale": scl_u,
                "phase": round(ph, 4),
                "gust": round(gust, 4),
            })
            web_instances.append({
                "proto": pname,
                "family": fam,
                "layer": layer_name,
                "position": [round(pos_b.x, 5), round(pos_b.y, 5), round(pos_b.z, 5)],
                "euler": [round(eul_b[0], 5), round(eul_b[1], 5), round(eul_b[2], 5)],
                "scale": round(scl, 5),
                "phase": round(ph, 4),
                "gust": round(gust, 4),
            })
        cluster_phases[layer_name] = len(recs)

    ue_doc = {"version": "3.2", "totalInstances": len(ue_instances), "exportedMeshes": exported, "instances": ue_instances}
    web_doc = {"version": "3.2", "totalInstances": len(web_instances), "layers": cluster_phases, "instances": web_instances}
    anim_doc = {
        "version": "3.2",
        "windProfilesHz": {"rose": 0.21, "ruby_lily": 0.42, "iris": 0.34, "stamen_delayed": 0.95},
        "pupilDilationRange": [0.97, 1.03],
        "layerCounts": cluster_phases,
    }
    OUT_UE_MANIFEST.write_text(json.dumps(ue_doc, indent=2), encoding="utf-8")
    shutil.copy2(OUT_UE_MANIFEST, UE_MANIFEST)
    (VIEWER_MODELS / "infinity_floral_eye_instances.json").write_text(json.dumps(web_doc), encoding="utf-8")
    OUT_ANIM.write_text(json.dumps(anim_doc, indent=2), encoding="utf-8")
    print(f"EXPORTED_UE5_FBX={len(exported)} INSTANCES={len(ue_instances)}")


def export_realtime_glb(all_protos: dict[str, bpy.types.Object], core_objs: dict[str, bpy.types.Object]) -> None:
    temp_objs = []
    bpy.ops.object.select_all(action="DESELECT")
    for pname, obj in all_protos.items():
        ratio = 0.28 if "PearlGardenRose" in pname else (0.42 if "RubySpiderLily" in pname or "Iris_Amber" in pname or "Iris_Bronze" in pname else 0.85)
        dup = decimate_copy(obj, ratio)
        dup.name = pname
        temp_objs.append(dup)
    for cname, obj in core_objs.items():
        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.name = cname
        bpy.context.scene.collection.objects.link(dup)
        temp_objs.append(dup)

    bpy.ops.object.select_all(action="DESELECT")
    for o in temp_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = temp_objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=False,
        export_apply=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
    )
    shutil.copy2(OUT_GLB, VIEWER_MODELS / "infinity_floral_eye_assets.glb")
    for o in temp_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"EXPORTED_GLB={OUT_GLB} ({OUT_GLB.stat().st_size} B)")


# ---------------------------------------------------------------------------
# Cycles OptiX Realism Gate Renders (incl. Black Reflective Floor & Single Catchlight)
# ---------------------------------------------------------------------------

def render_cycles_gates(scene: bpy.types.Scene, col_studio: bpy.types.Collection, floor_mat: bpy.types.Material) -> None:
    # Actual obsidian black reflective floor directly beneath the eye!
    bm_f = bmesh.new()
    bmesh.ops.create_grid(bm_f, x_segments=1, y_segments=1, size=2.4)
    floor = finalize_bmesh_object("ENV_Cycles_ReflectiveFloor", bm_f, [floor_mat], col_studio)
    floor.location = Vector((0.0, -0.34, 0.0))
    floor.rotation_euler = (math.radians(90.0), 0.0, 0.0)

    # 5500 K 45° key, subtle 8200 K cool fill, warm crimson/amber rear rim, ONE tiny crisp cornea catchlight
    l_key = make_area_light("KEY_5500K", (-1.05, 0.85, 1.15), (0.0, 0.0, 0.06), energy=5.2, color=hex_rgba("#FFF5E8")[:3], size=0.85, spread_deg=66, col=col_studio)
    l_fill = make_area_light("FILL_8200K", (1.20, 0.25, 0.55), (0.0, 0.0, 0.05), energy=0.9, color=hex_rgba("#D6E6FF")[:3], size=1.05, spread_deg=85, col=col_studio)
    l_rim1 = make_area_light("RIM_BackCrimson", (0.15, 0.30, -1.25), (0.0, 0.0, 0.02), energy=6.0, color=hex_rgba("#FFC4B2")[:3], size=1.10, spread_deg=60, col=col_studio)
    l_rim2 = make_area_light("RIM_RearLeftWarm", (-1.15, -0.45, -0.65), (0.0, 0.0, -0.02), energy=4.0, color=hex_rgba("#FFE0C4")[:3], size=0.95, spread_deg=65, col=col_studio)
    l_catch = make_area_light("CATCHLIGHT_Cornea", (0.28, 0.26, 0.92), (0.0, 0.0, 0.11), energy=2.4, color=(1.0, 1.0, 1.0), size=0.030, spread_deg=26, col=col_studio)
    for lo in (l_key, l_fill, l_rim1, l_rim2):
        lo.visible_glossy = False  # Prevents glowing studio light discs reflecting on the mirror floor or petals!
    l_catch.visible_glossy = True  # Single crisp catchlight strictly on the curved cornea dome!

    jobs = [
        ("v32_front_ortho.png",       (0.0, 0.0, 2.40),       (0.0, 0.0, 0.04),  1.18, None, 1024, 768, 48),
        ("v32_front_cinematic.png",   (0.0, 0.0, 2.15),       (0.0, 0.0, 0.06),  None, 95.0, 1280, 960, 64),
        ("v32_45deg.png",             (1.42, 0.22, 1.42),     (0.0, 0.0, 0.02),  None, 65.0, 1024, 768, 48),
        ("v32_side.png",              (-2.05, 0.0, 0.0),      (0.0, 0.0, 0.0),   1.02, None, 1024, 720, 48),
        ("v32_rear.png",              (0.0, 0.0, -2.10),      (0.0, 0.0, -0.05), None, 62.0, 1024, 768, 48),
        ("v32_macro_lily.png",        (0.24, 0.22, 0.44),     (0.16, 0.16, 0.08),None, 95.0, 960, 720, 56),
        ("v32_macro_rose.png",        (0.24, 0.02, 0.38),     (0.21, 0.01, 0.06),None, 95.0, 960, 720, 56),
        ("v32_macro_iris.png",        (0.04, 0.02, 0.44),     (0.0, 0.0, 0.08),  None, 95.0, 960, 720, 56),
        ("v32_pupil_cornea.png",      (0.14, -0.04, 0.36),    (0.0, 0.0, 0.08),  None, 95.0, 960, 720, 64),
        ("v32_reflective_floor.png",  (0.65, -0.08, 2.30),    (0.0, -0.14, 0.0), None, 58.0, 1280, 720, 56),
    ]
    for fname, loc, tgt, ortho, lens, w, h, spp in jobs:
        cam = make_camera_y_up(f"CAM_{fname}", loc, tgt, ortho=ortho, lens=lens or 65.0, col=col_studio)
        scene.camera = cam
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.cycles.samples = spp
        scene.render.filepath = str(OUT_CYCLES / fname)
        bpy.ops.render.render(write_still=True)

    # Create Greyscale Gate A image from v32_front_cinematic.png using pure stdlib/cv2 outside or PIL if present
    print("CYCLES_GATES_COMPLETE")


def main() -> None:
    scene = clear_scene()
    setup_cycles_optix(scene, samples=48, width=1024, height=768)

    col_proto = new_collection("00_PROTOTYPES_V32")
    col_core = new_collection("01_FOUR_LAYER_OPTICAL_EYE")
    col_inst = new_collection("02_BOTANICAL_INSTANCES")
    col_studio = new_collection("03_LIGHTING_AND_FLOOR")

    ruby_p = append_v32_protos(PROTO_DIR / "Ruby_Spider_Lily" / "ruby_spider_lily_v32.blend", [
        "SM_RubySpiderLily_Hero_Open", "SM_RubySpiderLily_Hero_Curled", "SM_RubySpiderLily_Medium_Arch",
        "SM_RubySpiderLily_Compact_Rosette", "SM_RubySpiderLily_Delicate_Bud",
    ], col_proto)
    rose_p = append_v32_protos(PROTO_DIR / "Pearl_Garden_Rose" / "pearl_garden_rose_v32.blend", [
        "SM_PearlGardenRose_Full_A", "SM_PearlGardenRose_Full_B", "SM_PearlGardenRose_Cupped_C",
        "SM_PearlGardenRose_Crystal_D", "SM_PearlGardenRose_Bud_Small",
    ], col_proto)
    iris_p = append_v32_protos(PROTO_DIR / "Amber_Ornamental_Flower" / "amber_iris_v32.blend", [
        "SM_Iris_GoldenStarburst_Cluster", "SM_Iris_AmberChrysanthemum_A", "SM_Iris_AmberOrnamental_B",
        "SM_Iris_BronzeRosette_Outer", "SM_Iris_RadialFiligree_Sprig",
    ], col_proto)
    all_protos = {**ruby_p, **rose_p, **iris_p}

    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_V32":
            lc.exclude = True

    core_mats = make_core_materials()
    core_objs = build_four_layer_optical_eye(col_core, core_mats)
    # Hide drifting petal/pollen helpers from master Cycles render
    core_objs["SM_DriftingPetal_Ruby"].hide_render = True
    core_objs["SM_PollenMote"].hide_render = True

    placements = solve_all_placements(ruby_p, rose_p, iris_p)

    proto_groups = {
        "IRIS_GoldenStarburst_Crown": [iris_p["SM_Iris_GoldenStarburst_Cluster"]],
        "IRIS_MidAmber_Flowers": [iris_p["SM_Iris_AmberChrysanthemum_A"], iris_p["SM_Iris_AmberOrnamental_B"]],
        "IRIS_OuterBronze_Wreath": [iris_p["SM_Iris_BronzeRosette_Outer"], iris_p["SM_Iris_AmberOrnamental_B"]],
        "IRIS_Radial_Filigrees": [iris_p["SM_Iris_RadialFiligree_Sprig"]],
        "SCLERA_PearlGardenRoses": [rose_p["SM_PearlGardenRose_Full_A"], rose_p["SM_PearlGardenRose_Full_B"], rose_p["SM_PearlGardenRose_Cupped_C"], rose_p["SM_PearlGardenRose_Crystal_D"], rose_p["SM_PearlGardenRose_Bud_Small"]],
        "EYELIDS_Inner_Folds": [ruby_p["SM_RubySpiderLily_Compact_Rosette"]],
        "EYELIDS_Mid_SpiderLilies": [ruby_p["SM_RubySpiderLily_Medium_Arch"], ruby_p["SM_RubySpiderLily_Compact_Rosette"]],
        "EYELIDS_Outer_Hero_SpiderLilies": [ruby_p["SM_RubySpiderLily_Hero_Open"], ruby_p["SM_RubySpiderLily_Hero_Curled"]],
        "EYELIDS_Outer_Feathered_Accents": [ruby_p["SM_RubySpiderLily_Delicate_Bud"], ruby_p["SM_RubySpiderLily_Compact_Rosette"]],
        "REAR_360_Botanical_Crown": list(ruby_p.values()) + [iris_p["SM_Iris_AmberChrysanthemum_A"], iris_p["SM_Iris_BronzeRosette_Outer"]],
    }
    for lname, recs in placements.items():
        if lname == "REAR_360_Botanical_Crown":
            # Remap indices to the combined list
            plist = proto_groups[lname]
            pidx = {o.name: i for i, o in enumerate(plist)}
            create_gn_layer(lname, [(r[0], r[1], r[2], pidx[r[4]]) for r in recs], plist, col_inst)
        else:
            create_gn_layer(lname, [(r[0], r[1], r[2], r[3]) for r in recs], proto_groups[lname], col_inst)

    export_ue5_fbx_and_manifest(all_protos, core_objs, placements)
    export_realtime_glb(all_protos, core_objs)
    render_cycles_gates(scene, col_studio, core_mats["MAT_Obsidian_ReflectiveFloor"])

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"=== V3.2 MASTER ASSEMBLY COMPLETE: {OUT_BLEND} ===")


if __name__ == "__main__":
    main()
