"""GATE A — Clean-Room Anatomical Eye Framework & Grey-Clay Sculptural Guide.

Coordinate system (EXACT Section 3.1):
  Origin (0, 0, 0): eye / iris center
  X: horizontal eye axis (-X inner nasal canthus, +X outer temporal canthus)
  Y: vertical eye axis   (+Y upper eyelid/brow, -Y lower eyelid/cheek)
  Z: sculpture depth     (+Z forward toward frontal camera, -Z rear support)

Outputs:
  - D:\\3d-artworks\\eye\\01_DESIGN\\eye_guide_curves.blend
  - D:\\3d-artworks\\eye\\01_DESIGN\\gate_a_metrics.json
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\gate_a_front_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\gate_a_side_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\gate_a_three_quarter_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\gate_a_elevated_clay.png
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(r"D:\3d-artworks\eye")
DESIGN_DIR = ROOT / "01_DESIGN"
REND_DIR = DESIGN_DIR / "design_renders"
OUT_BLEND = DESIGN_DIR / "eye_guide_curves.blend"
OUT_METRICS = DESIGN_DIR / "gate_a_metrics.json"
REND_DIR.mkdir(parents=True, exist_ok=True)

# Parametric almond eye geometry in XY plane (+Z forward depth)
INNER_C = (-0.365, -0.024)
OUTER_C = (0.325, 0.020)
IRIS_R = 0.146
PUPIL_R = 0.056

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


def lid_width(is_up: bool, u: float) -> float:
    base = 0.074 if is_up else 0.056
    asym = (0.94 + 0.14 * math.sin(u * math.pi * 0.72)) if is_up else (0.92 + 0.12 * math.sin(u * math.pi * 0.65))
    return (0.012 if is_up else 0.010) + base * (math.sin(u * math.pi) ** 0.76) * asym


def eval_crease(is_up: bool, u: float) -> np.ndarray:
    return eval_rim(is_up, u) + eval_nout(is_up, u) * lid_width(is_up, u)


def sclera_z(x: float, y: float) -> float:
    """Convex anatomical eyeball relief dome in +Z depth."""
    dx = x / 0.36
    dy = y / 0.19
    r2 = min(1.25, dx * dx + dy * dy)
    return 0.020 - 0.016 * (r2 ** 0.92)


def lid_z(is_up: bool, u: float, f: float) -> float:
    """Sculpted overhanging eyelid fold ridge in +Z depth."""
    bp = eval_rim(is_up, u)
    sz = sclera_z(float(bp[0]), float(bp[1]))
    ridge = math.sin(min(1.0, f) * math.pi)
    taper = math.sin(u * math.pi) ** 0.60
    ov = 0.018 if is_up else 0.013
    return sz + (0.006 + ov * ridge * taper)


def new_col(name: str):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def make_clay_mat(name: str, val: float, rough: float = 0.68, spec: float = 0.25):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (val, val * 0.99, val * 0.97, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = spec
    return m


def make_thick_sheet(name: str, grid_front, thickness: float, mat, col):
    """Creates a closed watertight manifold clay slab from an (nu+1)x(nv+1) grid of front Vector points."""
    bm = bmesh.new()
    nu = len(grid_front) - 1
    nv = len(grid_front[0]) - 1
    vf = [[bm.verts.new(grid_front[i][j]) for j in range(nv + 1)] for i in range(nu + 1)]
    vb = [[bm.verts.new(grid_front[i][j] - Vector((0.0, 0.0, thickness))) for j in range(nv + 1)] for i in range(nu + 1)]
    for i in range(nu):
        for j in range(nv):
            a, b, c, d = vf[i][j], vf[i + 1][j], vf[i + 1][j + 1], vf[i][j + 1]
            if (b.co - a.co).length > 1e-5 or (c.co - d.co).length > 1e-5:
                try: bm.faces.new((a, b, c, d))
                except ValueError: pass
            a2, b2, c2, d2 = vb[i][j], vb[i + 1][j], vb[i + 1][j + 1], vb[i][j + 1]
            if (b2.co - a2.co).length > 1e-5 or (c2.co - d2.co).length > 1e-5:
                try: bm.faces.new((a2, d2, c2, b2))
                except ValueError: pass
    # Stitch boundary skirts cleanly
    for i in range(nu):
        for j in (0, nv):
            try:
                if j == 0: bm.faces.new((vf[i][j], vb[i][j], vb[i + 1][j], vf[i + 1][j]))
                else: bm.faces.new((vf[i][j], vf[i + 1][j], vb[i + 1][j], vb[i][j]))
            except ValueError: pass
    for j in range(nv):
        for i in (0, nu):
            try:
                if i == 0: bm.faces.new((vf[i][j], vf[i][j + 1], vb[i][j + 1], vb[i][j]))
                else: bm.faces.new((vf[i][j], vb[i][j], vb[i][j + 1], vf[i][j + 1]))
            except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(mat)
    col.objects.link(o)
    return o


def make_curve_obj(name: str, pts, bevel: float, mat, col, cyclic: bool = False, radii=None):
    cd = bpy.data.curves.new(name + "_C", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = bevel
    cd.bevel_resolution = 4
    sp = cd.splines.new("BEZIER")
    sp.use_cyclic_u = cyclic
    sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = Vector(p)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        if radii is not None:
            bp.radius = radii[i]
    o = bpy.data.objects.new(name, cd)
    o.data.materials.append(mat)
    col.objects.link(o)
    return o


def make_annulus_tier(name: str, r_in: float, r_out: float, z_front: float, thick: float,
                      mat, col, clip_up=None, clip_lo=None, segs: int = 80):
    bm = bmesh.new()
    vf_i, vf_o, vb_i, vb_o = [], [], [], []
    for s in range(segs):
        a = 2 * math.pi * s / segs
        ca, sa = math.cos(a), math.sin(a)
        xi, yi = ca * r_in, sa * r_in
        xo, yo = ca * r_out, sa * r_out
        if clip_up is not None:
            yi = min(yi, float(np.interp(xi, clip_up[:, 0], clip_up[:, 1])))
            yo = min(yo, float(np.interp(xo, clip_up[:, 0], clip_up[:, 1])))
        if clip_lo is not None:
            yi = max(yi, float(np.interp(xi, clip_lo[:, 0], clip_lo[:, 1])))
            yo = max(yo, float(np.interp(xo, clip_lo[:, 0], clip_lo[:, 1])))
        vf_i.append(bm.verts.new((xi, yi, z_front)))
        vf_o.append(bm.verts.new((xo, yo, z_front)))
        vb_i.append(bm.verts.new((xi, yi, z_front - thick)))
        vb_o.append(bm.verts.new((xo, yo, z_front - thick)))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((vf_i[s], vf_o[s], vf_o[sn], vf_i[sn]))
        bm.faces.new((vb_i[s], vb_i[sn], vb_o[sn], vb_o[s]))
        bm.faces.new((vf_i[s], vf_i[sn], vb_i[sn], vb_i[s]))
        bm.faces.new((vf_o[s], vb_o[s], vb_o[sn], vf_o[sn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(mat)
    col.objects.link(o)
    return o


def make_camera_y_up(name: str, loc, tgt, ortho=None, lens=50.0, col=None):
    """Explicit orthonormal camera basis using world +Y as UP (X=horiz, Y=vert, Z=depth forward)."""
    cd = bpy.data.cameras.new(name)
    cd.clip_start = 0.005
    cd.clip_end = 25.0
    if ortho is not None:
        cd.type = "ORTHO"; cd.ortho_scale = ortho
    else:
        cd.type = "PERSP"; cd.lens = lens
    co = bpy.data.objects.new(name, cd)
    loc_v, tgt_v = Vector(loc), Vector(tgt)
    co.location = loc_v
    z_cam = (loc_v - tgt_v).normalized()          # Camera looks along -z_cam
    up_w = Vector((0.0, 1.0, 0.0))
    x_cam = up_w.cross(z_cam).normalized()
    y_cam = z_cam.cross(x_cam).normalized()
    rot_m = Matrix((x_cam, y_cam, z_cam)).transposed()
    co.rotation_euler = rot_m.to_euler()
    (col or bpy.context.scene.collection).objects.link(co)
    return co


def enable_optix(scene):
    scene.render.engine = "CYCLES"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.022
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    used = []
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == "OPTIX")
            if d.use: used.append(d.name)
        scene.cycles.device = "GPU" if used else "CPU"
    except Exception as exc:
        scene.cycles.device = "CPU"
        print("OPTIX fallback:", exc)
    print(f"Cycles device: {scene.cycles.device} {used}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Neutral grey clay palette (subtle value separation to make every anatomical layer legible)
    c_lid = make_clay_mat("CLAY_Eyelid_MidLight", 0.50, 0.62, 0.25)
    c_lid_lo = make_clay_mat("CLAY_Eyelid_Lower", 0.42, 0.64, 0.24)
    c_scl = make_clay_mat("CLAY_Sclera_Light", 0.66, 0.58, 0.28)
    c_car = make_clay_mat("CLAY_Caruncle", 0.36, 0.65, 0.22)
    c_ir_a = make_clay_mat("CLAY_Iris_Dark", 0.16, 0.55, 0.30)
    c_ir_b = make_clay_mat("CLAY_Iris_Mid", 0.32, 0.50, 0.34)
    c_ir_c = make_clay_mat("CLAY_Iris_Light", 0.52, 0.46, 0.38)
    c_pup_w = make_clay_mat("CLAY_Pupil_Recessed", 0.03, 0.85, 0.10)
    c_pup_l = make_clay_mat("CLAY_Pupil_Lens", 0.10, 0.22, 0.55)
    c_bot_u = make_clay_mat("CLAY_BotanicalMass_Up", 0.26, 0.72, 0.20)
    c_bot_l = make_clay_mat("CLAY_BotanicalMass_Lo", 0.21, 0.74, 0.18)
    c_rear = make_clay_mat("CLAY_Rear_Support", 0.14, 0.78, 0.15)
    c_guide = make_clay_mat("CLAY_GuideCurve_Bright", 0.76, 0.42, 0.35)
    c_lash = make_clay_mat("CLAY_Lash_Filament_Guide", 0.62, 0.45, 0.35)

    # 9 Exact Named Collections (Section 3.2)
    col_01 = new_col("01_Primary_Silhouette")
    col_02 = new_col("02_Upper_Eyelid_Architecture")
    col_03 = new_col("03_Lower_Eyelid_Architecture")
    col_04 = new_col("04_Sclera_Region")
    col_05 = new_col("05_Iris_Region")
    col_06 = new_col("06_Pupil_Region")
    col_07 = new_col("07_Upper_Botanical_Ornamentation")
    col_08 = new_col("08_Lower_Botanical_Ornamentation")
    col_09 = new_col("09_Outer_Floral_Extensions")
    col_rig = new_col("STUDIO_LIGHTING_AND_CAMERAS")

    up_smp = np.array([eval_rim(True, u) for u in np.linspace(0, 1, 160)])
    lo_smp = np.array([eval_rim(False, u) for u in np.linspace(0, 1, 160)])

    # --- 01_Primary_Silhouette ---
    up_pts = [(float(eval_rim(True, u)[0]), float(eval_rim(True, u)[1]), lid_z(True, u, 0.0) + 0.002) for u in np.linspace(0, 1, 22)]
    lo_pts = [(float(eval_rim(False, u)[0]), float(eval_rim(False, u)[1]), lid_z(False, u, 0.0) + 0.002) for u in np.linspace(0, 1, 22)]
    make_curve_obj("CURVE_UpperEyelid_Rim", up_pts, 0.0032, c_guide, col_01)
    make_curve_obj("CURVE_LowerEyelid_Rim", lo_pts, 0.0028, c_guide, col_01)

    ic_arc = [(INNER_C[0] + math.cos(a) * 0.024, INNER_C[1] + math.sin(a) * 0.020, 0.012) for a in np.linspace(math.pi * 0.65, math.pi * 1.35, 9)]
    oc_arc = [(OUTER_C[0] + math.cos(a) * 0.022, OUTER_C[1] + math.sin(a) * 0.018, 0.012) for a in np.linspace(-math.pi * 0.35, math.pi * 0.35, 9)]
    make_curve_obj("CURVE_InnerCanthus", ic_arc, 0.0026, c_guide, col_01)
    make_curve_obj("CURVE_OuterCanthus", oc_arc, 0.0026, c_guide, col_01)

    # Organic almond-following outer botanical envelope (NO circular wreath!)
    env_pts = []
    for i in range(48):
        u = i / 48.0
        if u < 0.5:
            uu = u * 2.0
            po = eval_crease(True, uu); no = eval_nout(True, uu)
            off = 0.088 + 0.028 * math.sin(uu * math.pi) + 0.022 * (uu ** 1.8)
        else:
            uu = 1.0 - (u - 0.5) * 2.0
            po = eval_crease(False, uu); no = eval_nout(False, uu)
            off = 0.072 + 0.022 * math.sin(uu * math.pi)
        env_pts.append((float(po[0] + no[0] * off), float(po[1] + no[1] * off), 0.008))
    make_curve_obj("CURVE_OuterFloralSilhouette_Guide", env_pts, 0.0020, c_guide, col_01, cyclic=True)

    # --- 02_Upper_Eyelid_Architecture ---
    ug = []
    for i in range(49):
        u = i / 48.0; ri = eval_rim(True, u); cr = eval_crease(True, u)
        ug.append([Vector((float((ri * (1 - f) + cr * f)[0]), float((ri * (1 - f) + cr * f)[1]), lid_z(True, u, f))) for f in np.linspace(0, 1, 11)])
    make_thick_sheet("CLAY_UpperEyelid_Arch", ug, 0.012, c_lid, col_02)
    uc_pts = [(float(eval_crease(True, u)[0]), float(eval_crease(True, u)[1]), lid_z(True, u, 1.0) + 0.002) for u in np.linspace(0, 1, 22)]
    make_curve_obj("CURVE_UpperEyelid_Crease", uc_pts, 0.0026, c_guide, col_02)
    # Subtle fold ribs showing layered botanical flow
    for rf in (0.30, 0.58, 0.82):
        rpts = [(float((eval_rim(True, u) * (1 - rf) + eval_crease(True, u) * rf)[0]),
                 float((eval_rim(True, u) * (1 - rf) + eval_crease(True, u) * rf)[1]),
                 lid_z(True, u, rf) + 0.0022) for u in np.linspace(0.03, 0.97, 18)]
        make_curve_obj(f"CURVE_UpperLid_FoldRib_{int(rf*100)}", rpts, 0.0014, c_guide, col_02)

    # --- 03_Lower_Eyelid_Architecture ---
    lg = []
    for i in range(49):
        u = i / 48.0; ri = eval_rim(False, u); cr = eval_crease(False, u)
        lg.append([Vector((float((ri * (1 - f) + cr * f)[0]), float((ri * (1 - f) + cr * f)[1]), lid_z(False, u, f))) for f in np.linspace(0, 1, 10)])
    make_thick_sheet("CLAY_LowerEyelid_Arch", lg, 0.010, c_lid_lo, col_03)
    lc_pts = [(float(eval_crease(False, u)[0]), float(eval_crease(False, u)[1]), lid_z(False, u, 1.0) + 0.002) for u in np.linspace(0, 1, 22)]
    make_curve_obj("CURVE_LowerEyelid_Crease", lc_pts, 0.0022, c_guide, col_03)

    # --- 04_Sclera_Region ---
    sg = []
    for i in range(53):
        u = i / 52.0; pu = eval_rim(True, u); pl = eval_rim(False, u)
        row = []
        for j in range(21):
            v = j / 20.0; pt = pl * (1 - v) + pu * v
            x, y = float(pt[0]), float(pt[1])
            row.append(Vector((x, y, sclera_z(x, y))))
        sg.append(row)
    make_thick_sheet("CLAY_Sclera_Dome", sg, 0.014, c_scl, col_04)
    make_curve_obj("CURVE_UpperSclera_Bound", [(float(eval_rim(True, u)[0]), float(eval_rim(True, u)[1]) - 0.003, sclera_z(float(eval_rim(True, u)[0]), float(eval_rim(True, u)[1])) + 0.001) for u in np.linspace(0.06, 0.94, 18)], 0.0014, c_guide, col_04)
    make_curve_obj("CURVE_LowerSclera_Bound", [(float(eval_rim(False, u)[0]), float(eval_rim(False, u)[1]) + 0.003, sclera_z(float(eval_rim(False, u)[0]), float(eval_rim(False, u)[1])) + 0.001) for u in np.linspace(0.06, 0.94, 18)], 0.0014, c_guide, col_04)
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=10, radius=0.022, matrix=Matrix.Translation((INNER_C[0] + 0.024, INNER_C[1] + 0.002, 0.013)) @ Matrix.Diagonal((1.4, 0.85, 0.55, 1.0)))
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    for f in bm_c.faces: f.smooth = True
    mc = bpy.data.meshes.new("CLAY_Caruncle_Cradle_Mesh"); bm_c.to_mesh(mc); bm_c.free()
    oc_obj = bpy.data.objects.new("CLAY_Caruncle_Cradle", mc); oc_obj.data.materials.append(c_car); col_04.objects.link(oc_obj)

    # --- 05_Iris_Region (5 concentric stepped 3D clay tiers tucked cleanly behind overhanging lids!) ---
    iris_tiers = [
        ("CLAY_Iris_T1_InnerBorder", PUPIL_R, 0.066, 0.0178, 0.008, c_ir_a),
        ("CLAY_Iris_T2_InnerRays",   0.066,   0.092, 0.0196, 0.008, c_ir_c),
        ("CLAY_Iris_T3_AmberRing",   0.092,   0.118, 0.0184, 0.008, c_ir_b),
        ("CLAY_Iris_T4_BronzeRing",  0.118,   0.138, 0.0202, 0.008, c_ir_a),
        ("CLAY_Iris_T5_LimbalRim",   0.138,   IRIS_R, 0.0212, 0.009, c_ir_c),
    ]
    for nm, ri, ro, zf, th, mt in iris_tiers:
        make_annulus_tier(nm, ri, ro, zf, th, mt, col_05, clip_up=up_smp, clip_lo=lo_smp)
    ic_pts = []
    for s in range(48):
        a = 2 * math.pi * s / 48.0
        px, py = math.cos(a) * IRIS_R, math.sin(a) * IRIS_R
        py = min(py, float(np.interp(px, up_smp[:, 0], up_smp[:, 1])) - 0.001)
        py = max(py, float(np.interp(px, lo_smp[:, 0], lo_smp[:, 1])) + 0.001)
        ic_pts.append((px, py, 0.0216))
    make_curve_obj("CURVE_Iris_Circumference", ic_pts, 0.0016, c_guide, col_05, cyclic=True)
    for k in range(24):
        a = 2 * math.pi * k / 24.0
        p0 = (math.cos(a) * (PUPIL_R + 0.004), math.sin(a) * (PUPIL_R + 0.004), 0.0206)
        x1, y1 = math.cos(a) * (IRIS_R - 0.005), math.sin(a) * (IRIS_R - 0.005)
        y1 = min(y1, float(np.interp(x1, up_smp[:, 0], up_smp[:, 1])) - 0.002)
        y1 = max(y1, float(np.interp(x1, lo_smp[:, 0], lo_smp[:, 1])) + 0.002)
        make_curve_obj(f"CURVE_Iris_Spoke_{k+1:02d}", [p0, (x1, y1, 0.0208)], 0.0008, c_guide, col_05)

    # --- 06_Pupil_Region ---
    bm_pw = bmesh.new()
    bmesh.ops.create_cone(bm_pw, cap_ends=True, cap_tris=False, segments=64, radius1=PUPIL_R, radius2=PUPIL_R, depth=0.014, matrix=Matrix.Translation((0, 0, 0.012)))
    bmesh.ops.recalc_face_normals(bm_pw, faces=bm_pw.faces)
    for f in bm_pw.faces: f.smooth = True
    mpw = bpy.data.meshes.new("CLAY_Pupil_Well_Mesh"); bm_pw.to_mesh(mpw); bm_pw.free()
    opw = bpy.data.objects.new("CLAY_Pupil_Well", mpw); opw.data.materials.append(c_pup_w); col_06.objects.link(opw)

    bm_pl = bmesh.new(); rv = []
    for ir in range(1, 9):
        t = ir / 8.0; r = PUPIL_R * 0.96 * t; z = 0.0235 - 0.0055 * (t ** 1.9)
        rv.append([bm_pl.verts.new((math.cos(2 * math.pi * s / 48) * r, math.sin(2 * math.pi * s / 48) * r, z)) for s in range(48)])
    vc = bm_pl.verts.new((0, 0, 0.0235))
    for s in range(48): bm_pl.faces.new((vc, rv[0][s], rv[0][(s + 1) % 48]))
    for ir in range(7):
        for s in range(48): sn = (s + 1) % 48; bm_pl.faces.new((rv[ir][s], rv[ir + 1][s], rv[ir + 1][sn], rv[ir][sn]))
    bmesh.ops.recalc_face_normals(bm_pl, faces=bm_pl.faces)
    for f in bm_pl.faces: f.smooth = True
    mpl = bpy.data.meshes.new("CLAY_Pupil_LensGuide_Mesh"); bm_pl.to_mesh(mpl); bm_pl.free()
    opl = bpy.data.objects.new("CLAY_Pupil_LensGuide", mpl); opl.data.materials.append(c_pup_l); col_06.objects.link(opl)
    make_curve_obj("CURVE_Pupil_Circumference", [(math.cos(2 * math.pi * s / 36) * PUPIL_R, math.sin(2 * math.pi * s / 36) * PUPIL_R, 0.024) for s in range(36)], 0.0014, c_guide, col_06, cyclic=True)

    # --- 07_Upper_Botanical_Ornamentation ---
    bu = []
    for i in range(45):
        u = i / 44.0; cr = eval_crease(True, u); no = eval_nout(True, u)
        span = 0.078 + 0.026 * math.sin(u * math.pi) + 0.018 * (u ** 1.6)
        row = []
        for j in range(7):
            f = j / 6.0; pt = cr + no * (span * f)
            z = lid_z(True, u, 1.0) - 0.004 - 0.016 * (f ** 1.15)
            row.append(Vector((float(pt[0]), float(pt[1]), z)))
        bu.append(row)
    make_thick_sheet("CLAY_UpperBotanical_Mass", bu, 0.012, c_bot_u, col_07)
    for ff in (0.35, 0.72):
        fpts = []
        for u in np.linspace(0.04, 0.96, 18):
            cr = eval_crease(True, u); no = eval_nout(True, u)
            span = 0.078 + 0.026 * math.sin(u * math.pi) + 0.018 * (u ** 1.6)
            pt = cr + no * (span * ff)
            fpts.append((float(pt[0]), float(pt[1]), lid_z(True, u, 1.0) - 0.016 * (ff ** 1.15) + 0.002))
        make_curve_obj(f"CURVE_UpperBotanical_Flow_{int(ff*100)}", fpts, 0.0016, c_guide, col_07)

    # --- 08_Lower_Botanical_Ornamentation ---
    bl = []
    for i in range(45):
        u = i / 44.0; cr = eval_crease(False, u); no = eval_nout(False, u)
        span = 0.064 + 0.020 * math.sin(u * math.pi)
        row = []
        for j in range(7):
            f = j / 6.0; pt = cr + no * (span * f)
            z = lid_z(False, u, 1.0) - 0.004 - 0.014 * (f ** 1.15)
            row.append(Vector((float(pt[0]), float(pt[1]), z)))
        bl.append(row)
    make_thick_sheet("CLAY_LowerBotanical_Mass", bl, 0.011, c_bot_l, col_08)
    for ff in (0.35, 0.72):
        fpts = []
        for u in np.linspace(0.06, 0.94, 18):
            cr = eval_crease(False, u); no = eval_nout(False, u)
            span = 0.064 + 0.020 * math.sin(u * math.pi)
            pt = cr + no * (span * ff)
            fpts.append((float(pt[0]), float(pt[1]), lid_z(False, u, 1.0) - 0.014 * (ff ** 1.15) + 0.002))
        make_curve_obj(f"CURVE_LowerBotanical_Flow_{int(ff*100)}", fpts, 0.0014, c_guide, col_08)

    # Smooth continuous outer botanical collar ring (closes corner V-notches seamlessly!)
    bm_ob = bmesh.new(); v_in_r, v_out_r, v_bin_r, v_bout_r = [], [], [], []
    n_ob = 72
    for s in range(n_ob):
        a = 2 * math.pi * s / n_ob
        # Map angle seamlessly around an elongated almond outer mass
        ca, sa = math.cos(a), math.sin(a)
        rx_in, ry_in = 0.335, 0.195
        rx_out, ry_out = 0.435, 0.295
        xi, yi = -0.020 + ca * rx_in, 0.005 + sa * ry_in + (0.022 if sa > 0 else 0.008) * (1 - abs(ca))
        xo, yo = -0.015 + ca * rx_out + 0.018 * (ca ** 3), 0.008 + sa * ry_out + (0.036 if sa > 0 else -0.004) * (1 - abs(ca))
        z_in = 0.010 + 0.006 * abs(sa)
        z_out = -0.002 + 0.004 * abs(sa)
        v_in_r.append(bm_ob.verts.new((xi, yi, z_in)))
        v_out_r.append(bm_ob.verts.new((xo, yo, z_out)))
        v_bin_r.append(bm_ob.verts.new((xi, yi, z_in - 0.011)))
        v_bout_r.append(bm_ob.verts.new((xo, yo, z_out - 0.011)))
    for s in range(n_ob):
        sn = (s + 1) % n_ob
        bm_ob.faces.new((v_in_r[s], v_out_r[s], v_out_r[sn], v_in_r[sn]))
        bm_ob.faces.new((v_bin_r[s], v_bin_r[sn], v_bout_r[sn], v_bout_r[s]))
        bm_ob.faces.new((v_in_r[s], v_in_r[sn], v_bin_r[sn], v_bin_r[s]))
        bm_ob.faces.new((v_out_r[s], v_bout_r[s], v_bout_r[sn], v_out_r[sn]))
    bmesh.ops.recalc_face_normals(bm_ob, faces=bm_ob.faces)
    for f in bm_ob.faces: f.smooth = True
    m_ob = bpy.data.meshes.new("CLAY_CornerBridge_Collar_Mesh"); bm_ob.to_mesh(m_ob); bm_ob.free()
    o_ob = bpy.data.objects.new("CLAY_CornerBridge_Collar", m_ob); o_ob.data.materials.append(c_bot_l); col_08.objects.link(o_ob)

    # --- 09_Outer_Floral_Extensions (Rear support + forward lash & filament depth guides) ---
    rg = []
    for i in range(37):
        u = i / 36.0; pu = eval_crease(True, u); pl = eval_crease(False, u)
        rg.append([Vector((float((pl * (1 - v) + pu * v)[0]), float((pl * (1 - v) + pu * v)[1]), -0.006)) for v in np.linspace(0, 1, 9)])
    make_thick_sheet("CLAY_Rear_SupportArmature", rg, 0.014, c_rear, col_09)

    for is_u, cnt in ((True, 16), (False, 11)):
        for k in range(cnt):
            t = k / max(1, cnt - 1); u = (0.08 + 0.88 * t) if is_u else (0.14 + 0.78 * t)
            pr = eval_rim(is_u, u); no = eval_nout(is_u, u)
            ln = (0.105 if is_u else 0.060) * (0.55 + 0.55 * math.sin(t * math.pi * 0.82))
            p0 = Vector((float(pr[0] + no[0] * 0.006), float(pr[1] + no[1] * 0.006), lid_z(is_u, u, 0.08)))
            sw = 0.25 + 0.65 * (t ** 1.2)
            dx = np.array([no[0] * (1 - 0.45 * t) + sw * 0.72, no[1] * (0.95 - 0.28 * t)])
            dx /= max(1e-6, np.linalg.norm(dx))
            p1 = p0 + Vector((float(dx[0] * ln * 0.35), float(dx[1] * ln * 0.35), 0.014 if is_u else 0.009))
            p2 = p0 + Vector((float(dx[0] * ln * 0.75), float(dx[1] * ln * 0.75), 0.026 if is_u else 0.017))
            p3 = p0 + Vector((float(dx[0] * ln), float(dx[1] * ln), 0.032 if is_u else 0.021))
            make_curve_obj(f"CURVE_{'Upper' if is_u else 'Lower'}Lash_Guide_{k+1:02d}", [p0, p1, p2, p3],
                           0.0014 if is_u else 0.0010, c_lash, col_09, radii=[1.0, 0.65, 0.35, 0.12])

    # Forward-projecting spider-lily filament depth guides along brow & cheek
    for k in range(10):
        is_u = k < 6
        t = (k / 5.0) if is_u else ((k - 6) / 3.0)
        u = 0.12 + 0.76 * t
        cr = eval_crease(is_u, u); no = eval_nout(is_u, u)
        base = Vector((float(cr[0] + no[0] * 0.04), float(cr[1] + no[1] * 0.04), 0.018))
        tip = base + Vector((float(no[0] * 0.06), float(no[1] * 0.06), 0.048))
        mid = base.lerp(tip, 0.55) + Vector((0.0, 0.0, 0.016))
        make_curve_obj(f"CURVE_FilamentDepth_Guide_{k+1:02d}", [base, mid, tip], 0.0012, c_guide, col_09, radii=[0.9, 0.55, 1.3])

    # Pure #000000 infinite-space world (no floor, no horizon)
    scene.world = bpy.data.worlds.new("WORLD_PureBlack_GateA")
    bg = scene.world.node_tree.nodes.get("Background")
    if bg: bg.inputs["Color"].default_value = (0, 0, 0, 1); bg.inputs["Strength"].default_value = 0.0

    # Neutral clay sculpture lighting (raking key + cool fill + rim light)
    def area(nm, loc, tgt, en, sx, sy, col_rgb):
        ld = bpy.data.lights.new(nm, "AREA"); ld.shape = "RECTANGLE"; ld.energy = en; ld.size = sx; ld.size_y = sy; ld.color = col_rgb
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(loc)
        z_c = (Vector(loc) - Vector(tgt)).normalized(); up_w = Vector((0, 1, 0))
        x_c = up_w.cross(z_c).normalized(); y_c = z_c.cross(x_c).normalized()
        lo.rotation_euler = Matrix((x_c, y_c, z_c)).transposed().to_euler()
        col_rig.objects.link(lo)

    area("LGT_Clay_Key", (-0.85, 0.65, 1.35), (0, 0, 0.015), 68.0, 1.1, 0.9, (1.0, 0.98, 0.95))
    area("LGT_Clay_Fill", (1.10, -0.30, 1.10), (0, 0, 0.015), 20.0, 1.4, 1.0, (0.86, 0.92, 1.0))
    area("LGT_Clay_Rim", (0.15, 0.95, -0.35), (0, 0.08, 0.01), 38.0, 1.4, 0.6, (1.0, 1.0, 1.0))
    area("LGT_Clay_SideRake", (0.95, 0.15, 0.35), (0, 0, 0.02), 26.0, 0.5, 1.1, (1.0, 0.96, 0.92))

    # Cameras (+Y up, +Z forward!)
    cm_front = make_camera_y_up("CAM_GateA_Front", (0.0, 0.0, 2.5), (0.0, 0.0, 0.0), ortho=1.22, col=col_rig)
    cm_side = make_camera_y_up("CAM_GateA_Side", (-2.0, 0.0, 0.02), (0.0, 0.0, 0.02), ortho=0.80, col=col_rig)
    cm_3q = make_camera_y_up("CAM_GateA_3Q", (0.82, 0.12, 1.18), (0.0, 0.0, 0.015), lens=48.0, col=col_rig)
    cm_elev = make_camera_y_up("CAM_GateA_Elevated", (0.72, 0.76, 1.10), (0.0, 0.0, 0.015), lens=48.0, col=col_rig)

    enable_optix(scene)
    scene.view_settings.view_transform = "AgX"
    try: scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception: pass
    scene.view_settings.exposure = -0.35

    # Exact metrics audit across all built meshes/curves
    dg = bpy.context.evaluated_depsgraph_get()
    all_mn = np.array([np.inf, np.inf, np.inf])
    all_mx = np.array([-np.inf, -np.inf, -np.inf])
    col_stats = {}
    for col in (col_01, col_02, col_03, col_04, col_05, col_06, col_07, col_08, col_09):
        cmn, cmx = np.array([np.inf]*3), np.array([-np.inf]*3)
        for o in col.objects:
            ev = o.evaluated_get(dg)
            mt = ev.to_mesh()
            if len(mt.vertices) > 0:
                arr = np.empty(len(mt.vertices) * 3, dtype=np.float32)
                mt.vertices.foreach_get("co", arr); arr = arr.reshape((-1, 3))
                mw = np.array(ev.matrix_world, dtype=np.float32)
                vw = arr @ mw[:3, :3].T + mw[:3, 3]
                cmn = np.minimum(cmn, vw.min(axis=0))
                cmx = np.maximum(cmx, vw.max(axis=0))
            ev.to_mesh_clear()
        if np.all(np.isfinite(cmn)):
            all_mn = np.minimum(all_mn, cmn); all_mx = np.maximum(all_mx, cmx)
            col_stats[col.name] = {
                "object_count": len(col.objects),
                "min_m": [round(float(v), 5) for v in cmn],
                "max_m": [round(float(v), 5) for v in cmx],
                "span_cm": [round(float(v * 100), 2) for v in (cmx - cmn)],
            }
    span_cm = (all_mx - all_mn) * 100.0
    metrics = {
        "blend_path": str(OUT_BLEND),
        "coordinate_system": "X=horizontal, Y=vertical (+Y up), Z=depth (+Z forward)",
        "image_planes": 0,
        "tex_image_nodes": 0,
        "overall_bbox_min_m": [round(float(v), 5) for v in all_mn],
        "overall_bbox_max_m": [round(float(v), 5) for v in all_mx],
        "overall_span_cm": {"X_width": round(float(span_cm[0]), 2), "Y_height": round(float(span_cm[1]), 2), "Z_depth": round(float(span_cm[2]), 2)},
        "collections": col_stats,
    }
    OUT_METRICS.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    scene.camera = cm_front
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    shots = [
        (cm_front, REND_DIR / "gate_a_front_clay.png", 1280, 960, 64),
        (cm_side, REND_DIR / "gate_a_side_clay.png", 1280, 720, 64),
        (cm_3q, REND_DIR / "gate_a_three_quarter_clay.png", 1280, 900, 64),
        (cm_elev, REND_DIR / "gate_a_elevated_clay.png", 1280, 900, 56),
    ]
    for cam, fp, rx, ry, spp in shots:
        scene.camera = cam; scene.render.resolution_x = rx; scene.render.resolution_y = ry
        scene.cycles.samples = spp; scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(fp)
        t0 = time.perf_counter(); bpy.ops.render.render(write_still=True)
        print(f"  Rendered {fp.name} ({rx}x{ry} @ {spp} spp) in {time.perf_counter()-t0:.1f}s")

    scene.camera = cm_front
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"GATE A COMPLETE: {OUT_BLEND} | span={metrics['overall_span_cm']}")


if __name__ == "__main__":
    main()
