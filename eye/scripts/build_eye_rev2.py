"""GATE A Revision 2 — Organic Botanical Eye Architecture (No Mechanical Casing / No Final Flowers).

Preserves ALL Gate A v1 files untouched. Saves Revision 2 cleanly alongside v1:
  - D:\\3d-artworks\\eye\\01_DESIGN\\eye_guide_curves_rev2.blend
  - D:\\3d-artworks\\eye\\01_DESIGN\\gate_a_rev2_metrics.json
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\rev2\\gate_a_rev2_front_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\rev2\\gate_a_rev2_three_quarter_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\rev2\\gate_a_rev2_elevated_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\rev2\\gate_a_rev2_side_clay.png
  - D:\\3d-artworks\\eye\\01_DESIGN\\design_renders\\rev2\\gate_a_rev2_front_placement_guides.png
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(r"D:\3d-artworks\eye")
DESIGN_DIR = ROOT / "01_DESIGN"
REND_DIR = DESIGN_DIR / "design_renders" / "rev2"
OUT_BLEND = DESIGN_DIR / "eye_guide_curves_rev2.blend"
OUT_METRICS = DESIGN_DIR / "gate_a_rev2_metrics.json"
REND_DIR.mkdir(parents=True, exist_ok=True)

# Preserved exact foundation from Gate A v1
INNER_C = (-0.365, -0.024)
OUTER_C = (0.325, 0.020)
IRIS_R = 0.146
PUPIL_R = 0.056

UP_CTRL = (INNER_C, (-0.205, 0.155), (0.130, 0.194), OUTER_C)
LO_CTRL = (INNER_C, (-0.190, -0.140), (0.135, -0.152), OUTER_C)


def hex_lin(h: str):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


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
    if is_up:
        # Organic upper arch with gentle outer fullness
        wave = 1.0 + 0.09 * math.sin(u * math.pi * 2.4) + 0.08 * (u ** 1.4)
        return (0.011 + 0.068 * (math.sin(u * math.pi) ** 0.78)) * wave
    # Distinct softer asymmetric lower contour (fuller mid-nasal, tapers gently toward outer corner)
    wave = 1.0 + 0.08 * math.sin(u * math.pi * 2.1 + 0.8) + 0.07 * (1.0 - u)
    return (0.009 + 0.048 * (math.sin(u * math.pi) ** 0.85)) * wave


def eval_crease(is_up: bool, u: float) -> np.ndarray:
    return eval_rim(is_up, u) + eval_nout(is_up, u) * lid_width(is_up, u)


UP_SMP = np.array([eval_rim(True, u) for u in np.linspace(0, 1, 200)])
LO_SMP = np.array([eval_rim(False, u) for u in np.linspace(0, 1, 200)])


def inside_ap(x: float, y: float, margin: float = 0.0) -> bool:
    if x < INNER_C[0] + margin or x > OUTER_C[0] - margin:
        return False
    yu = float(np.interp(x, UP_SMP[:, 0], UP_SMP[:, 1])) - margin
    yl = float(np.interp(x, LO_SMP[:, 0], LO_SMP[:, 1])) + margin
    return yl < y < yu


def dist_edge(x: float, y: float) -> float:
    if x < INNER_C[0] or x > OUTER_C[0]:
        return 0.0
    du = float(np.interp(x, UP_SMP[:, 0], UP_SMP[:, 1])) - y
    dl = y - float(np.interp(x, LO_SMP[:, 0], LO_SMP[:, 1]))
    return max(0.0, min(du, dl, (x - INNER_C[0]) * 0.82, (OUTER_C[0] - x) * 0.82))


def sclera_z(x: float, y: float) -> float:
    dx, dy = x / 0.36, y / 0.19
    r2 = min(1.25, dx * dx + dy * dy)
    return 0.020 - 0.0155 * (r2 ** 0.90)


def lid_z(is_up: bool, u: float, f: float) -> float:
    bp = eval_rim(is_up, u)
    sz = sclera_z(float(bp[0]), float(bp[1]))
    ridge = math.sin(min(1.0, f) * math.pi)
    taper = math.sin(u * math.pi) ** 0.62
    mod = 1.0 + 0.08 * math.sin(u * math.pi * 3.0 + (0.0 if is_up else 1.2))
    ov = (0.020 if is_up else 0.013) * mod
    return sz + (0.006 + ov * ridge * taper)


def new_col(name: str, parent=None):
    c = bpy.data.collections.new(name)
    (bpy.context.scene.collection if parent is None else parent).children.link(c)
    return c


def make_mat(name: str, rgba, rough: float = 0.68, spec: float = 0.24):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = spec
    return m


def make_thick_sheet(name: str, grid_front, thickness: float, mat, col):
    bm = bmesh.new()
    nu, nv = len(grid_front) - 1, len(grid_front[0]) - 1
    vf = [[bm.verts.new(grid_front[i][j]) for j in range(nv + 1)] for i in range(nu + 1)]
    vb = [[bm.verts.new(grid_front[i][j] - Vector((0.0, 0.0, thickness))) for j in range(nv + 1)] for i in range(nu + 1)]
    for i in range(nu):
        for j in range(nv):
            for seq in ((vf[i][j], vf[i + 1][j], vf[i + 1][j + 1], vf[i][j + 1]),
                        (vb[i][j], vb[i][j + 1], vb[i + 1][j + 1], vb[i + 1][j])):
                try: bm.faces.new(seq)
                except ValueError: pass
    for i in range(nu):
        for j in (0, nv):
            try:
                bm.faces.new((vf[i][j], vb[i][j], vb[i + 1][j], vf[i + 1][j]) if j == 0 else (vf[i][j], vf[i + 1][j], vb[i + 1][j], vb[i][j]))
            except ValueError: pass
    for j in range(nv):
        for i in (0, nu):
            try:
                bm.faces.new((vf[i][j], vf[i][j + 1], vb[i][j + 1], vb[i][j]) if i == 0 else (vf[i][j], vb[i][j], vb[i][j + 1], vf[i][j + 1]))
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


def make_scalloped_iris_terrace(name: str, r_in: float, r_out: float, z_front: float, thick: float,
                                scallops: int, amp_r: float, amp_z: float, phase: float, mat, col):
    bm = bmesh.new()
    segs = 96
    vf_i, vf_o, vb_i, vb_o = [], [], [], []
    for s in range(segs):
        a = 2 * math.pi * s / segs
        ca, sa = math.cos(a), math.sin(a)
        wv = math.sin(a * scallops + phase)
        ri = r_in + (amp_r * 0.35 * wv if r_in > PUPIL_R + 0.002 else 0.0)
        ro = r_out + amp_r * wv
        zf = z_front + amp_z * math.cos(a * scallops + phase)
        xi, yi = ca * ri, sa * ri
        xo, yo = ca * ro, sa * ro
        yi = float(np.clip(yi, np.interp(xi, LO_SMP[:, 0], LO_SMP[:, 1]) + 0.001, np.interp(xi, UP_SMP[:, 0], UP_SMP[:, 1]) - 0.001))
        yo = float(np.clip(yo, np.interp(xo, LO_SMP[:, 0], LO_SMP[:, 1]) + 0.001, np.interp(xo, UP_SMP[:, 0], UP_SMP[:, 1]) - 0.001))
        vf_i.append(bm.verts.new((xi, yi, zf)))
        vf_o.append(bm.verts.new((xo, yo, zf)))
        vb_i.append(bm.verts.new((xi, yi, zf - thick)))
        vb_o.append(bm.verts.new((xo, yo, zf - thick)))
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


def make_cushion_group(name: str, placements, mat, col, z_squash: float = 0.22):
    """Combines smooth high-segment domed botanical placement cushions into one clean guide mesh (NOT final flowers!)."""
    bm = bmesh.new()
    for (x, y, z, r) in placements:
        bmesh.ops.create_uvsphere(
            bm, u_segments=28, v_segments=12, radius=r,
            matrix=Matrix.Translation((x, y, z)) @ Matrix.Diagonal((1.0, 1.0, z_squash, 1.0))
        )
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


def make_camera_y_up(name: str, loc, tgt, ortho=None, lens=48.0, col=None):
    cd = bpy.data.cameras.new(name)
    cd.clip_start = 0.005
    cd.clip_end = 25.0
    if ortho is not None:
        cd.type = "ORTHO"; cd.ortho_scale = ortho
    else:
        cd.type = "PERSP"; cd.lens = lens
    co = bpy.data.objects.new(name, cd)
    lv, tv = Vector(loc), Vector(tgt)
    co.location = lv
    zc = (lv - tv).normalized()
    xc = Vector((0.0, 1.0, 0.0)).cross(zc).normalized()
    yc = zc.cross(xc).normalized()
    co.rotation_euler = Matrix((xc, yc, zc)).transposed().to_euler()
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
    rng = random.Random(20261235)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Neutral grey clay palette (subtle value hierarchy, zero mechanical contrast)
    clay_mats = {
        "lid_up": make_mat("CLAY_UpperLid_Soft", (0.44, 0.43, 0.42, 1.0), 0.64, 0.24),
        "lid_lo": make_mat("CLAY_LowerLid_Soft", (0.37, 0.36, 0.35, 1.0), 0.66, 0.22),
        "lid_sec": make_mat("CLAY_Lid_Secondary", (0.28, 0.27, 0.27, 1.0), 0.72, 0.20),
        "sclera": make_mat("CLAY_Sclera_Bed", (0.64, 0.63, 0.61, 1.0), 0.62, 0.24),
        "rose_sock": make_mat("CLAY_Rose_Sockets", (0.76, 0.75, 0.72, 1.0), 0.54, 0.28),
        "hero_pad": make_mat("CLAY_HeroLily_Space", (0.48, 0.46, 0.44, 1.0), 0.60, 0.26),
        "med_pad": make_mat("CLAY_MedLily_Space", (0.36, 0.35, 0.34, 1.0), 0.66, 0.22),
        "sup_pad": make_mat("CLAY_SupportRed_Space", (0.26, 0.25, 0.25, 1.0), 0.70, 0.20),
        "ir_gold": make_mat("CLAY_Iris_InnerGold", (0.58, 0.56, 0.52, 1.0), 0.44, 0.38),
        "ir_amber": make_mat("CLAY_Iris_Amber", (0.40, 0.38, 0.36, 1.0), 0.52, 0.32),
        "ir_bronze": make_mat("CLAY_Iris_Bronze", (0.24, 0.23, 0.22, 1.0), 0.58, 0.30),
        "ir_sock": make_mat("CLAY_Iris_Sockets", (0.50, 0.48, 0.45, 1.0), 0.48, 0.34),
        "pup_well": make_mat("CLAY_Pupil_Well", (0.03, 0.03, 0.035, 1.0), 0.88, 0.10),
        "pup_lens": make_mat("CLAY_Pupil_Lens", (0.09, 0.09, 0.10, 1.0), 0.22, 0.56),
        "caruncle": make_mat("CLAY_Caruncle", (0.34, 0.33, 0.32, 1.0), 0.68, 0.22),
        "rear": make_mat("CLAY_Discreet_Rear", (0.12, 0.12, 0.13, 1.0), 0.82, 0.12),
        "lash": make_mat("CLAY_Lashes_Filaments", (0.64, 0.62, 0.60, 1.0), 0.46, 0.32),
    }

    # Color-coded placement overlay materials (Pass 2 front view only!)
    color_mats = {
        "hero_pad": make_mat("ZONE_HeroSpiderLilies", hex_lin("#C8283E"), 0.52, 0.30),
        "med_pad": make_mat("ZONE_MedSpiderLilies", hex_lin("#8E1B30"), 0.56, 0.28),
        "sup_pad": make_mat("ZONE_SupportRedFlowers", hex_lin("#5E1222"), 0.62, 0.24),
        "lid_up": make_mat("ZONE_UpperLidMain", hex_lin("#741729"), 0.60, 0.24),
        "lid_lo": make_mat("ZONE_LowerLidMain", hex_lin("#5C1220"), 0.62, 0.22),
        "lid_sec": make_mat("ZONE_LidSecondary", hex_lin("#430C18"), 0.68, 0.20),
        "sclera": make_mat("ZONE_ScleraBed", hex_lin("#8E96A4"), 0.66, 0.20),
        "rose_sock": make_mat("ZONE_ScleraRoseSockets", hex_lin("#E8EEF5"), 0.48, 0.30),
        "ir_gold": make_mat("ZONE_IrisInnerGold", hex_lin("#E5B44A"), 0.40, 0.42),
        "ir_amber": make_mat("ZONE_IrisAmber", hex_lin("#C87C26"), 0.48, 0.34),
        "ir_bronze": make_mat("ZONE_IrisBronze", hex_lin("#7A4620"), 0.54, 0.30),
        "ir_sock": make_mat("ZONE_IrisSockets", hex_lin("#D89634"), 0.44, 0.36),
        "pup_well": make_mat("ZONE_Pupil", hex_lin("#060608"), 0.90, 0.08),
        "pup_lens": make_mat("ZONE_PupilLens", hex_lin("#0A0A0D"), 0.20, 0.58),
        "caruncle": make_mat("ZONE_Caruncle", hex_lin("#781A2A"), 0.60, 0.24),
        "rear": make_mat("ZONE_RearSupport", hex_lin("#1A1618"), 0.85, 0.10),
        "lash": make_mat("ZONE_LashesFilaments", hex_lin("#D8D2C8"), 0.44, 0.34),
    }

    obj_mat_key: list[tuple[bpy.types.Object, str]] = []
    def tag(obj, key):
        obj_mat_key.append((obj, key))
        return obj

    # Named collections
    col_hidden = new_col("00_Construction_Refs_HIDDEN")
    col_01 = new_col("01_Primary_Almond_Contour")
    col_02 = new_col("02_Upper_Eyelid_Organic")
    col_03 = new_col("03_Lower_Eyelid_Organic")
    col_04 = new_col("04_Sclera_Rose_Spaces")
    col_05 = new_col("05_Iris_Botanical_Regions")
    col_06 = new_col("06_Pupil_Region")
    col_07 = new_col("07_Outer_Botanical_Placement")
    col_08 = new_col("08_Eyelashes_And_Filaments")
    col_09 = new_col("09_Discreet_Rear_Support")
    col_rig = new_col("STUDIO_LIGHTING_AND_CAMERAS")

    # Hidden construction radial spokes (hide_render=True — reference only, zero mechanical look!)
    for k in range(24):
        a = 2 * math.pi * k / 24.0
        p0 = (math.cos(a) * PUPIL_R, math.sin(a) * PUPIL_R, 0.022)
        p1 = (math.cos(a) * IRIS_R, math.sin(a) * IRIS_R, 0.022)
        make_curve_obj(f"REF_IrisSpoke_{k+1:02d}", [p0, p1], 0.0007, clay_mats["ir_gold"], col_hidden)
    col_hidden.hide_render = True
    col_hidden.hide_viewport = True

    # --- 01_Primary_Almond_Contour (subtle feathered rim lines, ZERO thick outer oval!) ---
    up_rim_pts = [(float(eval_rim(True, u)[0]), float(eval_rim(True, u)[1]), lid_z(True, u, 0.0) + 0.0012) for u in np.linspace(0, 1, 24)]
    lo_rim_pts = [(float(eval_rim(False, u)[0]), float(eval_rim(False, u)[1]), lid_z(False, u, 0.0) + 0.0012) for u in np.linspace(0, 1, 24)]
    tag(make_curve_obj("CURVE_Almond_UpperRim", up_rim_pts, 0.0020, clay_mats["lid_up"], col_01), "lid_up")
    tag(make_curve_obj("CURVE_Almond_LowerRim", lo_rim_pts, 0.0018, clay_mats["lid_lo"], col_01), "lid_lo")

    # --- 02_Upper_Eyelid_Organic (main floral band + secondary ornamental terrace, NO parallel rails!) ---
    ug_main = []
    ug_sec = []
    for i in range(49):
        u = i / 48.0; ri = eval_rim(True, u); cr = eval_crease(True, u); no = eval_nout(True, u)
        ug_main.append([Vector((float((ri * (1 - f) + cr * f)[0]), float((ri * (1 - f) + cr * f)[1]), lid_z(True, u, f * 0.72))) for f in np.linspace(0, 0.68, 8)])
        # Secondary terrace tapers gracefully to 0 at corners (no blunt corner step!)
        sec_env = math.sin(u * math.pi) ** 0.85
        sec_w = (0.044 * sec_env + 0.014 * sec_env * (u ** 1.3)) * (1.0 + 0.12 * math.sin(u * math.pi * 3.0))
        p_mid = ri * 0.34 + cr * 0.66
        ug_sec.append([Vector((float((p_mid + no * (sec_w * f))[0]), float((p_mid + no * (sec_w * f))[1]), lid_z(True, u, 0.68) - 0.010 * (f ** 1.15))) for f in np.linspace(0, 1, 7)])
    tag(make_thick_sheet("CLAY_UpperLid_MainBand", ug_main, 0.011, clay_mats["lid_up"], col_02), "lid_up")
    tag(make_thick_sheet("CLAY_UpperLid_SecondaryZone", ug_sec, 0.009, clay_mats["lid_sec"], col_02), "lid_sec")

    # --- 03_Lower_Eyelid_Organic (complementary asymmetric lower architecture!) ---
    lg_main = []
    lg_sec = []
    for i in range(49):
        u = i / 48.0; ri = eval_rim(False, u); cr = eval_crease(False, u); no = eval_nout(False, u)
        lg_main.append([Vector((float((ri * (1 - f) + cr * f)[0]), float((ri * (1 - f) + cr * f)[1]), lid_z(False, u, f * 0.74))) for f in np.linspace(0, 0.70, 7)])
        sec_env = math.sin(u * math.pi) ** 0.90
        sec_w = (0.036 * sec_env * (1.10 - 0.24 * u)) * (1.0 + 0.10 * math.sin(u * math.pi * 2.8 + 1.0))
        p_mid = ri * 0.32 + cr * 0.68
        lg_sec.append([Vector((float((p_mid + no * (sec_w * f))[0]), float((p_mid + no * (sec_w * f))[1]), lid_z(False, u, 0.70) - 0.009 * (f ** 1.15))) for f in np.linspace(0, 1, 6)])
    tag(make_thick_sheet("CLAY_LowerLid_MainBand", lg_main, 0.010, clay_mats["lid_lo"], col_03), "lid_lo")
    tag(make_thick_sheet("CLAY_LowerLid_SecondaryZone", lg_sec, 0.008, clay_mats["lid_sec"], col_03), "lid_sec")

    # --- 04_Sclera_Rose_Spaces (convex dome + non-overlapping miniature rose sockets!) ---
    sg = []
    for i in range(53):
        u = i / 52.0; pu = eval_rim(True, u); pl = eval_rim(False, u)
        sg.append([Vector((float((pl * (1 - v) + pu * v)[0]), float((pl * (1 - v) + pu * v)[1]), sclera_z(float((pl * (1 - v) + pu * v)[0]), float((pl * (1 - v) + pu * v)[1])))) for v in np.linspace(0, 1, 21)])
    tag(make_thick_sheet("CLAY_Sclera_Dome", sg, 0.012, clay_mats["sclera"], col_04), "sclera")
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=14, v_segments=9, radius=0.020, matrix=Matrix.Translation((INNER_C[0] + 0.024, INNER_C[1] + 0.002, 0.012)) @ Matrix.Diagonal((1.4, 0.85, 0.50, 1.0)))
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    for f in bm_c.faces: f.smooth = True
    mc = bpy.data.meshes.new("CLAY_Caruncle_Mesh"); bm_c.to_mesh(mc); bm_c.free()
    oc = bpy.data.objects.new("CLAY_Caruncle", mc); oc.data.materials.append(clay_mats["caruncle"]); col_04.objects.link(oc); tag(oc, "caruncle")

    # Multi-scale non-overlapping sclera rose socket placements (NO final roses yet!)
    rose_socks = []
    cands = []
    for _ in range(18000):
        x = rng.uniform(INNER_C[0] + 0.016, OUTER_C[0] - 0.008)
        y = rng.uniform(-0.145, 0.165)
        if not inside_ap(x, y, 0.003): continue
        ri = math.hypot(x, y)
        if ri < IRIS_R + 0.006: continue
        if math.hypot(x - (INNER_C[0] + 0.024), y - (INNER_C[1] + 0.002)) < 0.022: continue
        cands.append((x, y, min(dist_edge(x, y), ri - (IRIS_R + 0.004))))
    rng.shuffle(cands)
    for rmin, rmax, dmin, cap in [(0.0145, 0.0185, 0.009, 44), (0.0102, 0.0142, 0.0045, 68), (0.0066, 0.0102, 0.0018, 78), (0.0046, 0.0068, 0.0008, 60)]:
        added = 0
        for x, y, d in cands:
            if d < dmin: continue
            r = min(rmax, max(rmin, d * rng.uniform(0.80, 1.04)))
            if not inside_ap(x, y, max(0.0025, r * 0.56)): continue
            if math.hypot(x, y) < IRIS_R + r * 0.72 + 0.0015: continue
            if any((x - ox) ** 2 + (y - oy) ** 2 < (0.88 * (r + oa)) ** 2 for ox, oy, oa in [(p[0], p[1], p[3]) for p in rose_socks]): continue
            rose_socks.append((x, y, sclera_z(x, y) + 0.0022 + rng.uniform(0.0, 0.0028), r))
            added += 1
            if added >= cap: break
        rng.shuffle(cands)
    tag(make_cushion_group("GUIDE_ScleraRoseSockets", rose_socks, clay_mats["rose_sock"], col_04, 0.28), "rose_sock")

    # --- 05_Iris_Botanical_Regions (5 organically scalloped jewellery terraces — ZERO spokes!) ---
    iris_defs = [
        ("CLAY_Iris_InnerGoldPetals",      PUPIL_R, 0.072, 0.0192, 0.007, 24, 0.0032, 0.0012, 0.0, "ir_gold"),
        ("CLAY_Iris_AmberFlowers",         0.072,   0.098, 0.0186, 0.007, 20, 0.0038, 0.0014, 0.2, "ir_amber"),
        ("CLAY_Iris_BronzeStructures",     0.098,   0.122, 0.0200, 0.008, 28, 0.0030, 0.0012, 0.4, "ir_bronze"),
        ("CLAY_Iris_RadialFilamentsZone",  0.122,   0.136, 0.0188, 0.007, 32, 0.0018, 0.0008, 0.1, "ir_amber"),
        ("CLAY_Iris_OuterTransition",      0.136,   IRIS_R, 0.0206, 0.008, 36, 0.0016, 0.0007, 0.3, "ir_bronze"),
    ]
    for nm, ri, ro, zf, th, sc_n, ar, az, ph, mk in iris_defs:
        tag(make_scalloped_iris_terrace(nm, ri, ro, zf, th, sc_n, ar, az, ph, clay_mats[mk], col_05), mk)

    # Organic radial placement cushions across amber & bronze iris tiers
    ir_socks = []
    for rad_m, cnt, rs, zf in [(0.085, 24, 0.0082, 0.0202), (0.110, 32, 0.0086, 0.0214), (0.130, 36, 0.0056, 0.0208)]:
        for i in range(cnt):
            a = 2 * math.pi * i / cnt + rng.uniform(-0.03, 0.03)
            x, y = math.cos(a) * rad_m, math.sin(a) * rad_m
            if inside_ap(x, y, 0.002):
                ir_socks.append((x, y, zf + rng.uniform(-0.0008, 0.0010), rs * rng.uniform(0.88, 1.12)))
    tag(make_cushion_group("GUIDE_IrisFloralSockets", ir_socks, clay_mats["ir_sock"], col_05, 0.25), "ir_sock")

    # --- 06_Pupil_Region ---
    bm_pw = bmesh.new()
    bmesh.ops.create_cone(bm_pw, cap_ends=True, cap_tris=False, segments=64, radius1=PUPIL_R, radius2=PUPIL_R, depth=0.012, matrix=Matrix.Translation((0, 0, 0.011)))
    bmesh.ops.recalc_face_normals(bm_pw, faces=bm_pw.faces)
    for f in bm_pw.faces: f.smooth = True
    mpw = bpy.data.meshes.new("CLAY_Pupil_Well_Mesh"); bm_pw.to_mesh(mpw); bm_pw.free()
    opw = bpy.data.objects.new("CLAY_Pupil_Well", mpw); opw.data.materials.append(clay_mats["pup_well"]); col_06.objects.link(opw); tag(opw, "pup_well")

    bm_pl = bmesh.new(); rv = []
    for ir in range(1, 9):
        t = ir / 8.0; r = PUPIL_R * 0.96 * t; z = 0.0222 - 0.0046 * (t ** 1.9)
        rv.append([bm_pl.verts.new((math.cos(2 * math.pi * s / 48) * r, math.sin(2 * math.pi * s / 48) * r, z)) for s in range(48)])
    vc = bm_pl.verts.new((0, 0, 0.0222))
    for s in range(48): bm_pl.faces.new((vc, rv[0][s], rv[0][(s + 1) % 48]))
    for ir in range(7):
        for s in range(48): sn = (s + 1) % 48; bm_pl.faces.new((rv[ir][s], rv[ir + 1][s], rv[ir + 1][sn], rv[ir][sn]))
    bmesh.ops.recalc_face_normals(bm_pl, faces=bm_pl.faces)
    for f in bm_pl.faces: f.smooth = True
    mpl = bpy.data.meshes.new("CLAY_Pupil_LensGuide_Mesh"); bm_pl.to_mesh(mpl); bm_pl.free()
    opl = bpy.data.objects.new("CLAY_Pupil_LensGuide", mpl); opl.data.materials.append(clay_mats["pup_lens"]); col_06.objects.link(opl); tag(opl, "pup_lens")

    # --- 07_Outer_Botanical_Placement (organic hero, medium & supporting cushions — NO oval casing!) ---
    hero_pads, med_pads, sup_pads = [], [], []
    # Hero spider lilies: smooth organic upper brow arch + cohesive connected temporal wing
    for i in range(18):
        t = i / 17.0; u = 0.04 + 0.92 * t
        cr = eval_crease(True, u); no = eval_nout(True, u)
        off = 0.030 + 0.024 * math.sin(t * math.pi * 0.88) + 0.016 * (t ** 1.6) + rng.uniform(-0.006, 0.010)
        r = (0.030 + 0.012 * math.sin(t * math.pi * 0.9) + 0.005 * t) * rng.uniform(0.90, 1.10)
        x, y = float(cr[0] + no[0] * off), float(cr[1] + no[1] * off)
        if not any((x - ox) ** 2 + (y - oy) ** 2 < (0.80 * (r + oa)) ** 2 for ox, oy, _, oa in hero_pads):
            hero_pads.append((x, y, 0.014 + rng.uniform(0.0, 0.012), r))
    # Graceful lower hero accents (tucked organically close to lower contour)
    for i in range(9):
        t = i / 8.0; u = 0.12 + 0.76 * t
        cr = eval_crease(False, u); no = eval_nout(False, u)
        off = 0.028 + 0.016 * math.sin(t * math.pi) + rng.uniform(-0.006, 0.008)
        r = (0.026 + 0.008 * math.sin(t * math.pi)) * rng.uniform(0.92, 1.08)
        hero_pads.append((float(cr[0] + no[0] * off), float(cr[1] + no[1] * off), 0.010 + rng.uniform(0.0, 0.010), r))
    # Subtle connected outer-canthus plume hugging the temporal corner (ZERO detached floating dots!)
    hero_pads.append((OUTER_C[0] + 0.056, OUTER_C[1] + 0.026, 0.016, 0.032))
    hero_pads.append((OUTER_C[0] + 0.092, OUTER_C[1] + 0.050, 0.013, 0.026))
    med_pads.append((OUTER_C[0] + 0.042, OUTER_C[1] + 0.004, 0.012, 0.022))
    med_pads.append((OUTER_C[0] + 0.072, OUTER_C[1] + 0.038, 0.011, 0.020))

    # Medium spider lily cushions weaving around secondary zone
    for is_u, cnt in ((True, 22), (False, 16)):
        for i in range(cnt):
            t = i / max(1, cnt - 1); u = 0.04 + 0.92 * t
            cr = eval_crease(is_u, u); no = eval_nout(is_u, u)
            off = rng.uniform(0.006, 0.056)
            r = rng.uniform(0.019, 0.028)
            x, y = float(cr[0] + no[0] * off), float(cr[1] + no[1] * off)
            if not any((x - ox) ** 2 + (y - oy) ** 2 < (0.82 * (r + oa)) ** 2 for ox, oy, _, oa in med_pads):
                med_pads.append((x, y, 0.008 + rng.uniform(0.0, 0.012), r))

    # Supporting smaller red floral cushions bridging lids into outer spray
    for _ in range(110):
        is_u = rng.random() < 0.56; u = rng.uniform(0.02, 0.98)
        cr = eval_crease(is_u, u); no = eval_nout(is_u, u)
        off = rng.uniform(-0.022, 0.072)
        r = rng.uniform(0.010, 0.017)
        x, y = float(cr[0] + no[0] * off), float(cr[1] + no[1] * off)
        if inside_ap(x, y, 0.0): continue
        if not any((x - ox) ** 2 + (y - oy) ** 2 < (0.78 * (r + oa)) ** 2 for ox, oy, _, oa in sup_pads):
            sup_pads.append((x, y, 0.012 + rng.uniform(-0.004, 0.010), r))

    tag(make_cushion_group("GUIDE_HeroSpiderLilies", hero_pads, clay_mats["hero_pad"], col_07, 0.24), "hero_pad")
    tag(make_cushion_group("GUIDE_MediumSpiderLilies", med_pads, clay_mats["med_pad"], col_07, 0.26), "med_pad")
    tag(make_cushion_group("GUIDE_SupportingRedFlowers", sup_pads, clay_mats["sup_pad"], col_07, 0.28), "sup_pad")

    # --- 08_Eyelashes_And_Filaments (organic clustered lashes + forward-projecting depth arcs) ---
    for is_u, n_cl in ((True, 11), (False, 8)):
        for cl in range(n_cl):
            tc = cl / max(1, n_cl - 1)
            ub = (0.09 + 0.84 * tc) if is_u else (0.16 + 0.72 * tc)
            for j in range(rng.choice([2, 3]) if is_u else rng.choice([1, 2])):
                u = max(0.06, min(0.96, ub + rng.uniform(-0.015, 0.015)))
                pr = eval_rim(is_u, u); no = eval_nout(is_u, u)
                ln = (0.105 if is_u else 0.056) * (0.48 + 0.65 * math.sin(tc * math.pi * 0.82)) * rng.uniform(0.8, 1.2)
                sw = 0.24 + 0.72 * (tc ** 1.15)
                dx = np.array([no[0] * (1 - 0.50 * tc) + sw * 0.72, no[1] * (0.95 - 0.28 * tc)])
                dx /= max(1e-6, np.linalg.norm(dx))
                p0 = Vector((float(pr[0] + no[0] * 0.005), float(pr[1] + no[1] * 0.005), lid_z(is_u, u, 0.08)))
                p1 = p0 + Vector((float(dx[0] * ln * 0.34), float(dx[1] * ln * 0.34), 0.013 if is_u else 0.008))
                p2 = p0 + Vector((float(dx[0] * ln * 0.72), float(dx[1] * ln * 0.72), 0.025 if is_u else 0.016))
                p3 = p0 + Vector((float(dx[0] * ln), float(dx[1] * ln), 0.032 if is_u else 0.020))
                tag(make_curve_obj(f"GUIDE_{'Up' if is_u else 'Lo'}Lash_{cl:02d}_{j}", [p0, p1, p2, p3],
                                   0.0011 if is_u else 0.0008, clay_mats["lash"], col_08, radii=[1.0, 0.62, 0.30, 0.08]), "lash")

    # Delicate sweeping spider-lily filament depth arcs (+Z forward!)
    for (x, y, z, r) in hero_pads[::2]:
        ang = math.atan2(y, x) + rng.uniform(-0.35, 0.35)
        b = Vector((x, y, z + 0.004))
        t = b + Vector((math.cos(ang) * 0.055, math.sin(ang) * 0.055, 0.038 + rng.uniform(0, 0.012)))
        m = b.lerp(t, 0.55) + Vector((0, 0, 0.014))
        tag(make_curve_obj(f"GUIDE_FilamentArc_{len(obj_mat_key)}", [b, m, t], 0.0009, clay_mats["lash"], col_08, radii=[0.8, 0.45, 1.15]), "lash")

    # --- 09_Discreet_Rear_Support (strictly recessed behind core, ZERO outer plate!) ---
    rg = []
    for i in range(37):
        u = i / 36.0; pu = eval_rim(True, u); pl = eval_rim(False, u)
        rg.append([Vector((float((pl * (1 - v) + pu * v)[0]) * 0.94, float((pl * (1 - v) + pu * v)[1]) * 0.94, -0.006)) for v in np.linspace(0, 1, 9)])
    tag(make_thick_sheet("CLAY_Discreet_RearArmature", rg, 0.012, clay_mats["rear"], col_09), "rear")

    # Pure #000000 infinite-space world + sculptural clay lighting
    scene.world = bpy.data.worlds.new("WORLD_PureBlack_GateA_Rev2")
    bg = scene.world.node_tree.nodes.get("Background")
    if bg: bg.inputs["Color"].default_value = (0, 0, 0, 1); bg.inputs["Strength"].default_value = 0.0

    def area(nm, loc, tgt, en, sx, sy, col_rgb):
        ld = bpy.data.lights.new(nm, "AREA"); ld.shape = "RECTANGLE"; ld.energy = en; ld.size = sx; ld.size_y = sy; ld.color = col_rgb
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(loc)
        zc = (Vector(loc) - Vector(tgt)).normalized(); xc = Vector((0, 1, 0)).cross(zc).normalized(); yc = zc.cross(xc).normalized()
        lo.rotation_euler = Matrix((xc, yc, zc)).transposed().to_euler()
        col_rig.objects.link(lo)

    area("LGT_Key", (-0.85, 0.65, 1.32), (0, 0, 0.015), 74.0, 1.15, 0.90, (1.0, 0.98, 0.95))
    area("LGT_Fill", (1.10, -0.35, 1.05), (0, 0, 0.015), 22.0, 1.40, 1.00, (0.88, 0.92, 1.0))
    area("LGT_Rim", (0.12, 0.95, -0.32), (0, 0.08, 0.01), 40.0, 1.45, 0.60, (1.0, 1.0, 1.0))
    area("LGT_Rake", (0.95, 0.14, 0.36), (0, 0, 0.02), 28.0, 0.45, 1.10, (1.0, 0.96, 0.92))

    cm_front = make_camera_y_up("CAM_Rev2_Front", (0.04, 0.01, 2.5), (0.04, 0.01, 0.0), ortho=1.28, col=col_rig)
    cm_3q = make_camera_y_up("CAM_Rev2_3Q", (0.86, 0.12, 1.16), (0.02, 0.0, 0.015), lens=48.0, col=col_rig)
    cm_elev = make_camera_y_up("CAM_Rev2_Elevated", (0.74, 0.78, 1.12), (0.02, 0.0, 0.015), lens=48.0, col=col_rig)
    cm_side = make_camera_y_up("CAM_Rev2_Side", (-2.0, 0.0, 0.02), (0.0, 0.0, 0.02), ortho=0.80, col=col_rig)

    enable_optix(scene)
    scene.view_settings.view_transform = "AgX"
    try: scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception: pass
    scene.view_settings.exposure = -0.30

    # Measure exact bounds
    dg = bpy.context.evaluated_depsgraph_get()
    mn = np.array([np.inf]*3); mx = np.array([-np.inf]*3)
    for o, _ in obj_mat_key:
        ev = o.evaluated_get(dg); mt = ev.to_mesh()
        if len(mt.vertices) > 0:
            arr = np.empty(len(mt.vertices)*3, dtype=np.float32)
            mt.vertices.foreach_get("co", arr); arr = arr.reshape((-1, 3))
            mw = np.array(ev.matrix_world, dtype=np.float32)
            vw = arr @ mw[:3, :3].T + mw[:3, 3]
            mn = np.minimum(mn, vw.min(axis=0)); mx = np.maximum(mx, vw.max(axis=0))
        ev.to_mesh_clear()
    span = (mx - mn) * 100.0
    metrics = {
        "blend_path": str(OUT_BLEND),
        "coordinate_system": "X=horizontal, Y=vertical (+Y up), Z=depth (+Z forward)",
        "image_planes": 0,
        "tex_image_nodes": 0,
        "outer_oval_casing_removed": True,
        "overall_bbox_min_m": [round(float(v), 5) for v in mn],
        "overall_bbox_max_m": [round(float(v), 5) for v in mx],
        "overall_span_cm": {"X_width": round(float(span[0]), 2), "Y_height": round(float(span[1]), 2), "Z_depth": round(float(span[2]), 2)},
        "placement_guide_counts": {
            "hero_spider_lilies": len(hero_pads),
            "medium_spider_lilies": len(med_pads),
            "supporting_red_flowers": len(sup_pads),
            "sclera_rose_sockets": len(rose_socks),
            "iris_floral_sockets": len(ir_socks),
        },
    }
    OUT_METRICS.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # Save neutral grey-clay scene FIRST
    scene.camera = cm_front
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Pass 1: 4 Neutral Grey-Clay Renders
    for cam, fn, rx, ry, spp in [
        (cm_front, "gate_a_rev2_front_clay.png", 1280, 960, 64),
        (cm_3q, "gate_a_rev2_three_quarter_clay.png", 1280, 900, 64),
        (cm_elev, "gate_a_rev2_elevated_clay.png", 1280, 900, 56),
        (cm_side, "gate_a_rev2_side_clay.png", 1280, 720, 64),
    ]:
        scene.camera = cam; scene.render.resolution_x = rx; scene.render.resolution_y = ry
        scene.cycles.samples = spp; scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(REND_DIR / fn)
        t0 = time.perf_counter(); bpy.ops.render.render(write_still=True)
        print(f"  Rendered {fn} in {time.perf_counter()-t0:.1f}s")

    # Pass 2: Color-Coded Placement Guides Front View (in-memory swap ONLY, NOT saved over clay!)
    for o, k in obj_mat_key:
        o.data.materials[0] = color_mats[k]
    scene.camera = cm_front; scene.render.resolution_x = 1280; scene.render.resolution_y = 960
    scene.cycles.samples = 64; scene.render.filepath = str(REND_DIR / "gate_a_rev2_front_placement_guides.png")
    t0 = time.perf_counter(); bpy.ops.render.render(write_still=True)
    print(f"  Rendered gate_a_rev2_front_placement_guides.png in {time.perf_counter()-t0:.1f}s")

    # Restore neutral grey clay mats (already saved in OUT_BLEND)
    print(f"GATE A REV 2 COMPLETE: span={metrics['overall_span_cm']} | guides={metrics['placement_guide_counts']}")


if __name__ == "__main__":
    main()
