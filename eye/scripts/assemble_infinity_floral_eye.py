"""Stages 6, 7 & 8 — Assemble & Render Infinity Floral Eye in Infinite Black Space.

Imports the 3 verified glass botanical prototype libraries into 00_PROTOTYPES and
instances them via Geometry Nodes on exact almond-eye placement point clouds.
Zero image planes, zero TEX_IMAGE nodes, zero HTML/dashboard outputs.

Usage:
  blender --background --python assemble_infinity_floral_eye.py           # full final renders
  blender --background --python assemble_infinity_floral_eye.py -- --draft # fast critique pass
"""
from __future__ import annotations

import json
import math
import random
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
    build_eye_core_materials,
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
OUT_BLEND = ROOT / "Infinity_Floral_Eye.blend"
OUT_RENDERS = ROOT / "renders"
OUT_RENDERS.mkdir(parents=True, exist_ok=True)

DRAFT_MODE = "--draft" in sys.argv

# Approved almond eye foundation (preserved coordinate system: X horiz, +Y up, +Z forward)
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


def dist_edge(x: float, y: float) -> float:
    if x < INNER_C[0] or x > OUTER_C[0]:
        return 0.0
    return max(0.0, min(y_upper(x) - y, y - y_lower(x), (x - INNER_C[0]) * 0.85, (OUTER_C[0] - x) * 0.85))


def sclera_z(x: float, y: float) -> float:
    dx, dy = x / 0.36, y / 0.19
    r2 = min(1.30, dx * dx + dy * dy)
    return 0.030 - 0.022 * (r2 ** 0.88)


def sclera_normal(x: float, y: float) -> Vector:
    e = 0.004
    dzdx = (sclera_z(x + e, y) - sclera_z(x - e, y)) / (2.0 * e)
    dzdy = (sclera_z(x, y + e) - sclera_z(x, y - e)) / (2.0 * e)
    return Vector((-dzdx, -dzdy, 1.0)).normalized()


def lid_z(is_up: bool, u: float, dist_out: float) -> float:
    bp = eval_rim(is_up, u)
    sz = sclera_z(float(bp[0]), float(bp[1]))
    taper = math.sin(max(0.0, min(1.0, u)) * math.pi) ** 0.58
    arch = (0.028 if is_up else 0.020) * taper
    # Fullness peaks slightly outside lid margin then gently falls off posteriorly
    falloff = math.exp(-((dist_out / 0.115) ** 1.65))
    return sz + 0.010 + arch * falloff - dist_out * 0.16


def proto_xy_radius(obj: bpy.types.Object) -> float:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    if not xs:
        return 0.03
    return max(0.005, max(math.hypot(x, y) for x, y in zip(xs, ys)))


def align_vec_to_euler(z_dir: Vector, spin: float) -> tuple[float, float, float]:
    """Return XYZ Euler rotating local +Z onto z_dir, with axial spin around local +Z."""
    q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(z_dir.normalized())
    q_spin = Euler((0.0, 0.0, spin), "XYZ").to_quaternion()
    eul = (q_align @ q_spin).to_euler("XYZ")
    return (eul.x, eul.y, eul.z)


def align_x_z_to_euler(x_dir: Vector, z_dir: Vector) -> tuple[float, float, float]:
    """Return XYZ Euler aligning local +X to x_dir and local +Z to z_dir."""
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


# ---------------------------------------------------------------------------
# Prototype Appending & Geometry Nodes Instancing
# ---------------------------------------------------------------------------

def append_objects_from_blend(blend_path: Path, names: list[str], col: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    loaded: dict[str, bpy.types.Object] = {}
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        avail = set(data_from.objects)
        data_to.objects = [n for n in names if n in avail]
    for obj in data_to.objects:
        if obj is not None:
            # Reset prototype to world origin for clean instancing!
            obj.location = Vector((0.0, 0.0, 0.0))
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.scale = (1.0, 1.0, 1.0)
            obj.hide_render = False
            obj.hide_viewport = False
            col.objects.link(obj)
            loaded[obj.name] = obj
    return loaded


def create_instanced_point_cloud(
    name: str,
    records: list[tuple[Vector, tuple[float, float, float], float, int]],
    proto_objs: list[bpy.types.Object],
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Create a mesh point-cloud object instancing proto_objs via Geometry Nodes.

    Each record: (position, euler_xyz, uniform_scale, variant_index).
    Preserves individual editable prototype objects & per-instance transforms.
    """
    me = bpy.data.meshes.new(name + "_Pts")
    verts = [tuple(r[0]) for r in records]
    me.from_pydata(verts, [], [])
    me.update()

    n = len(records)
    if n > 0:
        attr_rot = me.attributes.new(name="inst_rot", type="FLOAT_VECTOR", domain="POINT")
        attr_rot.data.foreach_set("vector", [c for r in records for c in r[1]])
        attr_scl = me.attributes.new(name="inst_scale", type="FLOAT", domain="POINT")
        attr_scl.data.foreach_set("value", [r[2] for r in records])
        attr_var = me.attributes.new(name="inst_variant", type="INT", domain="POINT")
        attr_var.data.foreach_set("value", [r[3] % max(1, len(proto_objs)) for r in records])

    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)

    # Create temporary mini-collection holding this layer's prototype variants
    pcol = bpy.data.collections.new(f"INST_{name}")
    for po in proto_objs:
        pcol.objects.link(po)
    # Attach under hidden/excluded helper collection so GN reads them without rendering at origin
    inst_root = bpy.data.collections.get("00_PROTOTYPES_GN_REF")
    if inst_root is None:
        inst_root = bpy.data.collections.new("00_PROTOTYPES_GN_REF")
        bpy.context.scene.collection.children.link(inst_root)
    inst_root.children.link(pcol)

    # Build Geometry Nodes modifier (Blender 5.3 compatible)
    mod = obj.modifiers.new(name="GN_InstanceFlowers", type="NODES")
    ng = bpy.data.node_groups.new(name=f"GN_{name}", type="GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes = ng.nodes
    links = ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_col = nodes.new("GeometryNodeCollectionInfo")
    n_col.inputs["Collection"].default_value = pcol
    n_col.inputs["Separate Children"].default_value = True
    n_col.inputs["Reset Children"].default_value = True

    n_rot = nodes.new("GeometryNodeInputNamedAttribute")
    n_rot.data_type = "FLOAT_VECTOR"
    n_rot.inputs["Name"].default_value = "inst_rot"

    n_scl = nodes.new("GeometryNodeInputNamedAttribute")
    n_scl.data_type = "FLOAT"
    n_scl.inputs["Name"].default_value = "inst_scale"

    n_var = nodes.new("GeometryNodeInputNamedAttribute")
    n_var.data_type = "INT"
    n_var.inputs["Name"].default_value = "inst_variant"

    n_iop = nodes.new("GeometryNodeInstanceOnPoints")
    n_iop.inputs["Pick Instance"].default_value = True

    links.new(n_in.outputs["Geometry"], n_iop.inputs["Points"])
    links.new(n_col.outputs["Instances"], n_iop.inputs["Instance"])
    links.new(n_rot.outputs["Attribute"], n_iop.inputs["Rotation"])
    links.new(n_scl.outputs["Attribute"], n_iop.inputs["Scale"])
    links.new(n_var.outputs["Attribute"], n_iop.inputs["Instance Index"])
    links.new(n_iop.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


# ---------------------------------------------------------------------------
# Concealed Core, Pupil & Limbal Ring
# ---------------------------------------------------------------------------

def build_concealed_core_and_pupil(col: bpy.types.Collection, core_mats: dict, bronze_mat, gold_mat) -> None:
    # 1. Recessed concealed dark backing tucked tightly inside aperture (invisible from side/3Q!)
    bm = bmesh.new()
    nx, ny = 42, 24
    xs = np.linspace(INNER_C[0] + 0.012, OUTER_C[0] - 0.012, nx)
    vf = []
    vb = []
    for ix, x in enumerate(xs):
        xc = float(np.clip(x, INNER_C[0] + 0.014, OUTER_C[0] - 0.014))
        yt = y_upper(xc) + 0.014 * math.sin(max(0.0, min(1.0, (x - INNER_C[0]) / (OUTER_C[0] - INNER_C[0]))) * math.pi)
        yb = y_lower(xc) - 0.012 * math.sin(max(0.0, min(1.0, (x - INNER_C[0]) / (OUTER_C[0] - INNER_C[0]))) * math.pi)
        row_f, row_b = [], []
        for iy in range(ny):
            f = iy / (ny - 1)
            y = yb + (yt - yb) * f
            zf = sclera_z(x, y) - 0.016
            zb = zf - 0.009
            row_f.append(bm.verts.new((x, y, zf)))
            row_b.append(bm.verts.new((x, y, zb)))
        vf.append(row_f)
        vb.append(row_b)
    for i in range(nx - 1):
        for j in range(ny - 1):
            bm.faces.new((vf[i][j], vf[i + 1][j], vf[i + 1][j + 1], vf[i][j + 1]))
            bm.faces.new((vb[i][j], vb[i][j + 1], vb[i + 1][j + 1], vb[i + 1][j]))
    for i in range(nx - 1):
        bm.faces.new((vf[i][0], vb[i][0], vb[i + 1][0], vf[i + 1][0]))
        bm.faces.new((vf[i][ny - 1], vf[i + 1][ny - 1], vb[i + 1][ny - 1], vb[i][ny - 1]))
    for j in range(ny - 1):
        bm.faces.new((vf[0][j], vf[0][j + 1], vb[0][j + 1], vb[0][j]))
        bm.faces.new((vf[nx - 1][j], vb[nx - 1][j], vb[nx - 1][j + 1], vf[nx - 1][j + 1]))
    finalize_bmesh_object("CORE_Concealed_Backing", bm, [core_mats["MAT_Concealed_Core"]], col)

    # 2. Deep abyssal obsidian crystal pupil (restrained mirror reflection — never huge white ovals!)
    pupil_mat = core_mats["MAT_Obsidian_Pupil"]
    p_bsdf = next(n for n in pupil_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p_bsdf.inputs["Base Color"].default_value = hex_rgba("#000000")
    p_bsdf.inputs["Roughness"].default_value = 0.03
    p_bsdf.inputs["Specular IOR Level"].default_value = 0.14
    p_bsdf.inputs["Coat Weight"].default_value = 0.22
    p_bsdf.inputs["Coat Roughness"].default_value = 0.02

    bm_p = bmesh.new()
    segs = 64
    rings = 14
    rv_f = []
    for ir in range(rings + 1):
        t = ir / rings
        r = PUPIL_R * 1.04 * t
        # Gentle shallow optical curvature so highlights stay small jewel-like glints
        z = 0.026 - 0.004 * (t ** 2.0) - 0.005 * (t ** 6.0)
        if ir == 0:
            rv_f.append([bm_p.verts.new((0.0, 0.0, z))])
        else:
            rv_f.append([bm_p.verts.new((math.cos(2 * math.pi * s / segs) * r, math.sin(2 * math.pi * s / segs) * r, z)) for s in range(segs)])
    for s in range(segs):
        sn = (s + 1) % segs
        bm_p.faces.new((rv_f[0][0], rv_f[1][s], rv_f[1][sn]))
    for ir in range(1, rings):
        for s in range(segs):
            sn = (s + 1) % segs
            bm_p.faces.new((rv_f[ir][s], rv_f[ir + 1][s], rv_f[ir + 1][sn], rv_f[ir][sn]))
    # Rear cap
    back_ring = [bm_p.verts.new((math.cos(2 * math.pi * s / segs) * PUPIL_R * 1.04, math.sin(2 * math.pi * s / segs) * PUPIL_R * 1.04, 0.006)) for s in range(segs)]
    for s in range(segs):
        sn = (s + 1) % segs
        bm_p.faces.new((rv_f[-1][s], back_ring[s], back_ring[sn], rv_f[-1][sn]))
    bm_p.faces.new(list(reversed(back_ring)))
    finalize_bmesh_object("PUPIL_Obsidian_Center", bm_p, [pupil_mat], col)

    # 3. Delicate antique-gold inner pupil collarette transition ring
    bm_r = bmesh.new()
    segs_r = 72
    pts = []
    rads = []
    for s in range(segs_r + 1):
        a = 2 * math.pi * s / segs_r
        pts.append(Vector((math.cos(a) * (PUPIL_R + 0.0022), math.sin(a) * (PUPIL_R + 0.0022), 0.0255)))
        rads.append(0.0021)
    build_curved_tube_bmesh(bm_r, pts, rads, radial_segs=8, mat_index=0, cap_start=False, cap_end=False)
    finalize_bmesh_object("PUPIL_Gold_TransitionRing", bm_r, [gold_mat], col)

    # 4. Seamless continuous dark-bronze limbal shadow ring (single smooth arc, zero capped pill segments!)
    bm_l = bmesh.new()
    segs_arc = 96
    arc_pts = []
    arc_rads = []
    for s in range(segs_arc + 1):
        a = 2 * math.pi * s / segs_arc
        x = math.cos(a) * 0.1465
        y = math.sin(a) * 0.1465
        # Tuck slightly behind overhanging upper/lower eyelids smoothly
        z = sclera_z(x, y) + (0.0025 if inside_ap(x, y, margin=-0.006) else -0.006)
        arc_pts.append(Vector((x, y, z)))
        arc_rads.append(0.0052)
    # Create a satin dark-bronze limbal material so speculars stay soft instead of polka-dotted
    limbal_mat = bpy.data.materials.new("MAT_Limbal_DarkBronzeSatin")
    l_nt = limbal_mat.node_tree
    l_bsdf = next(n for n in l_nt.nodes if n.type == "BSDF_PRINCIPLED")
    l_bsdf.inputs["Base Color"].default_value = hex_rgba("#2B1406")
    l_bsdf.inputs["Metallic"].default_value = 0.45
    l_bsdf.inputs["Roughness"].default_value = 0.36
    l_bsdf.inputs["Coat Weight"].default_value = 0.35
    build_curved_tube_bmesh(bm_l, arc_pts, arc_rads, radial_segs=10, mat_index=0, cap_start=False, cap_end=False)
    finalize_bmesh_object("IRIS_Limbal_ShadowRing", bm_l, [limbal_mat], col)


# ---------------------------------------------------------------------------
# Eyelashes (Individual Sculpted Curved Tapered 3D Meshes)
# ---------------------------------------------------------------------------

def build_eyelashes(col: bpy.types.Collection, lash_mat) -> None:
    rng = random.Random(303)
    bm = bmesh.new()
    # Upper eyelashes — rich sweeping clusters arching upward, forward (+Z), and temporally outward (+X)
    u_bases = []
    for k in range(18):
        u_mid = 0.06 + 0.90 * (k / 17.0)
        # 2 to 3 lashes per organic micro-cluster
        for sub in range(rng.choice((2, 2, 3))):
            u_bases.append(float(np.clip(u_mid + rng.uniform(-0.016, 0.016), 0.04, 0.97)))

    for u in u_bases:
        bp = eval_rim(True, u)
        no = eval_nout(True, u)
        bz = lid_z(True, u, 0.004) + 0.008
        # Longer & more dramatically swept toward temporal outer corner!
        length = (0.046 + 0.088 * (u ** 0.72)) * (0.48 + 0.58 * math.sin(u * math.pi) ** 0.6) * rng.uniform(0.84, 1.18)
        base_r = (0.0014 + 0.0011 * math.sin(u * math.pi)) * rng.uniform(0.82, 1.15)
        sweep_x = 0.35 + 0.58 * u
        pts, rads = [], []
        segs = 14
        for i in range(segs + 1):
            t = i / segs
            xy = bp + no * (length * (0.72 * t + 0.14 * (t ** 2))) + np.array([sweep_x * length * 0.42 * (t ** 1.45), 0.0])
            z = bz + length * (0.48 * t + 0.32 * math.sin(t * math.pi * 0.85))
            pts.append(Vector((float(xy[0]), float(xy[1]), z)))
            rads.append(base_r * ((1.0 - t) ** 1.35) + 0.00018)
        build_curved_tube_bmesh(bm, pts, rads, radial_segs=6, mat_index=0)

    # Lower eyelashes — delicate fine downward-sweeping lashes
    for k in range(22):
        u = 0.09 + 0.84 * (k / 21.0) + rng.uniform(-0.012, 0.012)
        u = float(np.clip(u, 0.07, 0.94))
        bp = eval_rim(False, u)
        no = eval_nout(False, u)
        bz = lid_z(False, u, 0.004) + 0.005
        length = (0.028 + 0.042 * (math.sin(u * math.pi) ** 0.65)) * rng.uniform(0.82, 1.16)
        base_r = 0.00105 * rng.uniform(0.80, 1.18)
        pts, rads = [], []
        segs = 12
        for i in range(segs + 1):
            t = i / segs
            xy = bp + no * (length * (0.76 * t)) + np.array([(0.24 + 0.32 * u) * length * 0.32 * (t ** 1.4), 0.0])
            z = bz + length * (0.44 * t + 0.22 * math.sin(t * math.pi * 0.8))
            pts.append(Vector((float(xy[0]), float(xy[1]), z)))
            rads.append(base_r * ((1.0 - t) ** 1.4) + 0.00014)
        build_curved_tube_bmesh(bm, pts, rads, radial_segs=5, mat_index=0)

    finalize_bmesh_object("MESH_Eyelashes_Obsidian", bm, [lash_mat], col)


# ---------------------------------------------------------------------------
# Placement Solvers
# ---------------------------------------------------------------------------

def solve_iris_placements(protos: dict[str, bpy.types.Object]) -> dict[str, list]:
    rng = random.Random(404)
    star_r = proto_xy_radius(protos["SM_Iris_GoldenStarburst_Cluster"])
    chry_r = proto_xy_radius(protos["SM_Iris_AmberChrysanthemum_A"])
    orn_r = proto_xy_radius(protos["SM_Iris_AmberOrnamental_B"])
    brz_r = proto_xy_radius(protos["SM_Iris_BronzeRosette_Outer"])
    fil_r = proto_xy_radius(protos["SM_Iris_RadialFiligree_Sprig"])

    out = {"starburst": [], "mid_amber": [], "outer_bronze": [], "filigrees": []}

    # 1. Inner jagged antique-gold starburst collarette (22 radial spikes around pupil!)
    n_star = 22
    for i in range(n_star):
        a = 2 * math.pi * i / n_star + rng.uniform(-0.04, 0.04)
        rad = PUPIL_R + 0.002 + rng.uniform(-0.001, 0.002)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        z = 0.025 + rng.uniform(-0.001, 0.003)
        scl = (0.040 / star_r) * rng.uniform(0.90, 1.14)
        x_dir = Vector((math.cos(a), math.sin(a), 0.12)).normalized()
        z_dir = sclera_normal(x, y)
        out["starburst"].append((Vector((x, y, z)), align_x_z_to_euler(x_dir, z_dir), scl, 0))

    # 2. Mid honey-amber ornamental flowers (2 staggered concentric rings clipped cleanly to almond aperture)
    for r_ring, cnt, base_sz in ((0.088, 18, 0.019), (0.109, 24, 0.018)):
        for i in range(cnt):
            a = 2 * math.pi * (i + 0.5 * (r_ring > 0.095)) / cnt + rng.uniform(-0.05, 0.05)
            rad = r_ring + rng.uniform(-0.004, 0.004)
            x, y = math.cos(a) * rad, math.sin(a) * rad
            if not inside_ap(x, y, margin=-0.004):
                continue
            z = sclera_z(x, y) + 0.005 + rng.uniform(-0.002, 0.004)
            vi = i % 2
            ref_r = chry_r if vi == 0 else orn_r
            scl = (base_sz / ref_r) * rng.uniform(0.86, 1.16)
            n = (sclera_normal(x, y) + Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), 0.0))).normalized()
            out["mid_amber"].append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi))

    # 3. Outer dark-bronze & copper wreath right inside limbal ring
    for i in range(36):
        a = 2 * math.pi * i / 36.0 + rng.uniform(-0.04, 0.04)
        rad = 0.130 + rng.uniform(-0.005, 0.005)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.003):
            continue
        z = sclera_z(x, y) + 0.003 + rng.uniform(-0.002, 0.003)
        vi = 0 if rng.random() < 0.72 else 1
        ref_r = brz_r if vi == 0 else orn_r
        scl = (0.017 / ref_r) * rng.uniform(0.84, 1.16)
        n = (sclera_normal(x, y) + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.0))).normalized()
        out["outer_bronze"].append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi))

    # 4. Fine radial antique-gold filigree sprigs radiating between starburst and outer bronze wreath
    n_fil = 32
    for i in range(n_fil):
        a = 2 * math.pi * (i + 0.25) / n_fil + rng.uniform(-0.03, 0.03)
        rad = 0.088 + rng.uniform(-0.006, 0.006)
        x, y = math.cos(a) * rad, math.sin(a) * rad
        if not inside_ap(x, y, margin=-0.002):
            continue
        z = sclera_z(x, y) + 0.009
        scl = (0.044 / fil_r) * rng.uniform(0.88, 1.15)
        x_dir = Vector((math.cos(a), math.sin(a), 0.08)).normalized()
        out["filigrees"].append((Vector((x, y, z)), align_x_z_to_euler(x_dir, sclera_normal(x, y)), scl, 0))
    return out


def solve_sclera_rose_placements(rose_protos: list[bpy.types.Object]) -> list:
    """Dense 4-pass packing of ~95-130 unmistakable 32-petal pearl roses across the entire almond sclera."""
    rng = random.Random(505)
    radii_ref = [proto_xy_radius(o) for o in rose_protos]
    placed: list[tuple[float, float, float]] = []
    records = []

    passes = [
        (0.0205, 0.0255, 8000, [0, 1, 2, 3], 0.78),  # hero sculpted pearl roses
        (0.0145, 0.0200, 10000, [0, 1, 2, 3], 0.74), # rich mid-layer packing
        (0.0098, 0.0142, 12000, [4, 2, 3, 0], 0.70), # tight corner & seam roses
        (0.0068, 0.0098, 12000, [4, 2], 0.64),       # delicate miniature buds filling remaining dark gaps!
    ]
    for r_min, r_max, tries, v_choices, ov_fac in passes:
        for _ in range(tries):
            x = rng.uniform(INNER_C[0] + 0.044, OUTER_C[0] - 0.004)
            y = rng.uniform(-0.152, 0.172)
            d_iris = math.hypot(x, y)
            rr = rng.uniform(r_min, r_max)
            if not inside_ap(x, y, margin=rr * 0.24):
                continue
            if d_iris < IRIS_R + 0.001 + rr * 0.50:
                continue
            if any(math.hypot(x - px, y - py) < (rr + pr) * ov_fac for px, py, pr in placed):
                continue
            placed.append((x, y, rr))
            vi = rng.choice(v_choices)
            # Slightly fuller scale than collision radius so neighbouring pearl petals kiss seamlessly!
            scl = (rr / radii_ref[vi]) * 1.18
            z = sclera_z(x, y) + rng.uniform(-0.002, 0.004) - (0.003 if rr < 0.010 else 0.0)
            n = (sclera_normal(x, y) + Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), 0.0))).normalized()
            records.append((Vector((x, y, z)), align_vec_to_euler(n, rng.uniform(0.0, math.tau)), scl, vi))
    return records


def solve_red_eyelid_placements(protos: dict[str, bpy.types.Object]) -> dict[str, list]:
    """4 layered botanical crimson zones recreating the reference almond eye & feathered spider-lily halo."""
    rng = random.Random(606)
    hero_open_r = proto_xy_radius(protos["SM_RubySpiderLily_Hero_Open"])
    hero_curl_r = proto_xy_radius(protos["SM_RubySpiderLily_Hero_Curled"])
    med_r = proto_xy_radius(protos["SM_RubySpiderLily_Medium_Arch"])
    ros_r = proto_xy_radius(protos["SM_RubySpiderLily_Compact_Rosette"])
    bud_r = proto_xy_radius(protos["SM_RubySpiderLily_Delicate_Bud"])

    out = {"inner_folds": [], "mid_lids": [], "outer_heroes": [], "feathers": []}

    # 1. Inner sculpted eyelid fold rows (dense compact ruby rosettes right along Bezier upper & lower rims)
    for is_up, rows in ((True, ((0.008, 28, 0.021), (0.036, 26, 0.024), (0.068, 22, 0.025))),
                        (False, ((0.007, 25, 0.019), (0.033, 22, 0.022)))):
        for d_out, cnt, desired_r in rows:
            for i in range(cnt):
                u = 0.03 + 0.94 * (i / max(1, cnt - 1)) + rng.uniform(-0.010, 0.010)
                u = float(np.clip(u, 0.02, 0.98))
                bp = eval_rim(is_up, u)
                no = eval_nout(is_up, u)
                taper = 0.62 + 0.42 * math.sin(u * math.pi) ** 0.55
                xy = bp + no * (d_out * taper + rng.uniform(-0.004, 0.005))
                z = lid_z(is_up, u, d_out) + rng.uniform(-0.003, 0.005)
                scl = (desired_r / ros_r) * taper * rng.uniform(0.84, 1.14)
                tilt_dir = Vector((float(no[0]) * 0.28, float(no[1]) * 0.28, 1.0)).normalized()
                out["inner_folds"].append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(tilt_dir, rng.uniform(0.0, math.tau)), scl, 0))

    # Petite crimson inner nasal caruncle cluster tucked smoothly inside left eye corner
    for (cx, cy, cr) in ((-0.340, -0.020, 0.016), (-0.320, -0.026, 0.014), (-0.325, -0.010, 0.013), (-0.305, -0.020, 0.011)):
        z = sclera_z(cx, cy) + 0.006
        scl = cr / ros_r
        out["inner_folds"].append((Vector((cx, cy, z)), align_vec_to_euler(sclera_normal(cx, cy), rng.uniform(0.0, math.tau)), scl, 0))

    # 2. Mid eyelid orbital botanical weave (medium arched spider lilies + compact rosettes)
    for is_up, d_base, cnt in ((True, 0.088, 22), (False, 0.068, 19)):
        for i in range(cnt):
            u = 0.01 + 0.98 * (i / max(1, cnt - 1)) + rng.uniform(-0.018, 0.018)
            u = float(np.clip(u, 0.0, 1.0))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            taper = 0.72 + 0.35 * math.sin(u * math.pi) ** 0.55
            xy = bp + no * (d_base * taper + rng.uniform(-0.012, 0.016))
            z = lid_z(is_up, u, d_base) - 0.006 + rng.uniform(-0.005, 0.009)
            vi = 0 if rng.random() < 0.65 else 1
            ref_r = med_r if vi == 0 else ros_r
            scl = (0.036 / ref_r) * rng.uniform(0.82, 1.22)
            tilt_dir = Vector((float(no[0]) * 0.44 + rng.uniform(-0.14, 0.14), float(no[1]) * 0.44 + rng.uniform(-0.14, 0.14), 0.88)).normalized()
            out["mid_lids"].append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(tilt_dir, rng.uniform(0.0, math.tau)), scl, vi))

    # 3. Outer hero spider lilies crowning upper arch, temporal wrap, nasal wrap & lower crescent
    for is_up, d_base, cnt, sz in ((True, 0.122, 19, 0.062), (False, 0.100, 17, 0.056)):
        for i in range(cnt):
            u = -0.02 + 1.04 * (i / max(1, cnt - 1)) + rng.uniform(-0.018, 0.018)
            uc = float(np.clip(u, 0.0, 1.0))
            bp = eval_rim(is_up, uc)
            no = eval_nout(is_up, uc)
            xy = bp + no * (d_base + rng.uniform(-0.016, 0.020))
            z = lid_z(is_up, uc, d_base) - 0.008 + rng.uniform(-0.008, 0.012)
            vi = i % 2
            ref_r = hero_open_r if vi == 0 else hero_curl_r
            scl = (sz / ref_r) * rng.uniform(0.84, 1.18)
            tilt_dir = Vector((float(no[0]) * 0.50 + rng.uniform(-0.16, 0.16), float(no[1]) * 0.50 + rng.uniform(-0.16, 0.16), 0.85)).normalized()
            out["outer_heroes"].append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(tilt_dir, rng.uniform(0.0, math.tau)), scl, vi))

    # Dedicated continuous corner wraps closing BOTH temporal (+X) and nasal (-X) gaps cohesively!
    for cx, cy, ang0, ang1, r_min, r_max, n_mid, n_hero, n_fth in (
        # Temporal outer corner wrap (+X)
        (OUTER_C[0] + 0.012, OUTER_C[1], -0.95, 0.95, 0.022, 0.115, 14, 10, 26),
        # Nasal inner corner wrap (-X)
        (INNER_C[0] - 0.008, INNER_C[1], math.pi - 0.85, math.pi + 0.85, 0.018, 0.095, 10, 7, 18),
    ):
        for k in range(n_mid):
            ang = rng.uniform(ang0, ang1)
            rr = rng.uniform(r_min, r_max * 0.72)
            x, y = cx + math.cos(ang) * rr * 1.15, cy + math.sin(ang) * rr * 0.88
            z = sclera_z(OUTER_C[0] if cx > 0 else INNER_C[0], 0.0) + 0.008 + rng.uniform(-0.006, 0.010)
            vi = 0 if rng.random() < 0.62 else 1
            ref_r = med_r if vi == 0 else ros_r
            scl = (rng.uniform(0.028, 0.042) / ref_r)
            td = Vector((math.cos(ang) * 0.42, math.sin(ang) * 0.36, 0.88)).normalized()
            out["mid_lids"].append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi))
        for k in range(n_hero):
            ang = ang0 + (ang1 - ang0) * (k / max(1, n_hero - 1)) + rng.uniform(-0.08, 0.08)
            rr = rng.uniform(r_max * 0.65, r_max * 1.25)
            x, y = cx + math.cos(ang) * rr * 1.18, cy + math.sin(ang) * rr * 0.92
            z = 0.002 + rng.uniform(-0.010, 0.012)
            vi = k % 2
            ref_r = hero_open_r if vi == 0 else hero_curl_r
            scl = (rng.uniform(0.048, 0.064) / ref_r)
            td = Vector((math.cos(ang) * 0.55, math.sin(ang) * 0.45, 0.78)).normalized()
            out["outer_heroes"].append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi))
        for _ in range(n_fth):
            ang = rng.uniform(ang0 - 0.12, ang1 + 0.12)
            rr = rng.uniform(r_max * 0.55, r_max * 1.55)
            x, y = cx + math.cos(ang) * rr * 1.18, cy + math.sin(ang) * rr * 0.92
            z = -0.004 + rng.uniform(-0.014, 0.012)
            vi = 0 if rng.random() < 0.72 else 1
            ref_r = bud_r if vi == 0 else ros_r
            scl = (rng.uniform(0.016, 0.030) / ref_r)
            td = Vector((math.cos(ang) * 0.62, math.sin(ang) * 0.52, 0.74)).normalized()
            out["feathers"].append((Vector((x, y, z)), align_vec_to_euler(td, rng.uniform(0.0, math.tau)), scl, vi))

    # 4. Outer feathered delicate ruby blossoms softening the entire halo into infinite black space
    for is_up, cnt in ((True, 72), (False, 58)):
        for _ in range(cnt):
            u = float(np.clip(rng.uniform(-0.03, 1.03), 0.0, 1.0))
            bp = eval_rim(is_up, u)
            no = eval_nout(is_up, u)
            d = rng.uniform(0.110 if is_up else 0.088, 0.200 if is_up else 0.165)
            xy = bp + no * d + np.array([rng.uniform(-0.022, 0.022), rng.uniform(-0.016, 0.016)])
            z = lid_z(is_up, u, d) - 0.014 + rng.uniform(-0.016, 0.014)
            vi = 0 if rng.random() < 0.72 else 1
            ref_r = bud_r if vi == 0 else ros_r
            scl = (rng.uniform(0.015, 0.030) / ref_r)
            tilt_dir = Vector((float(no[0]) * 0.60 + rng.uniform(-0.24, 0.24), float(no[1]) * 0.60 + rng.uniform(-0.24, 0.24), 0.78)).normalized()
            out["feathers"].append((Vector((float(xy[0]), float(xy[1]), z)), align_vec_to_euler(tilt_dir, rng.uniform(0.0, math.tau)), scl, vi))
    return out


# ---------------------------------------------------------------------------
# Infinite Black Starfield (Delicate Distant Pinpoints)
# ---------------------------------------------------------------------------

def build_infinite_starfield(col: bpy.types.Collection) -> None:
    rng = random.Random(707)
    # 3 subtle emission materials (warm white, cool starlight, dim amber-dust)
    star_mats = []
    for mname, col_h, strength in (
        ("MAT_Star_Ivory", "#FFF9EC", 2.8),
        ("MAT_Star_BlueWhite", "#DDEBFF", 2.2),
        ("MAT_Star_FaintDust", "#C8C2BC", 1.1),
    ):
        m = bpy.data.materials.new(mname)
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hex_rgba(col_h)
        em.inputs["Strength"].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        star_mats.append(m)

    # Single combined mesh of tiny sparse pinpoint icospheres behind the eye (zero floor/horizon/nebula!)
    bm = bmesh.new()
    for _ in range(360):
        z = rng.uniform(-9.0, -1.8)
        span_x = abs(z) * 0.85 + 1.4
        span_y = abs(z) * 0.65 + 1.0
        x = rng.uniform(-span_x, span_x)
        y = rng.uniform(-span_y, span_y)
        r = rng.uniform(0.0014, 0.0046) * (abs(z) / 4.2)
        mi = rng.choices([0, 1, 2], weights=[0.42, 0.28, 0.30])[0]
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation((x, y, z)))
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mi
    finalize_bmesh_object("STARS_Infinite_Backdrop", bm, star_mats, col)


def setup_compositor_glare(scene: bpy.types.Scene) -> None:
    """Keep Cycles AgX output razor-sharp with zero streak glare or bloom haze across pupil/petals."""
    try:
        if hasattr(scene, "use_nodes"):
            scene.use_nodes = False
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Main Assembly & Rendering
# ---------------------------------------------------------------------------

def main() -> None:
    scene = clear_scene()
    base_spp = 56 if DRAFT_MODE else 144
    setup_cycles_optix(scene, samples=base_spp, width=1024 if DRAFT_MODE else 1920, height=768 if DRAFT_MODE else 1440)
    core_mats = build_eye_core_materials()

    col_proto_root = new_collection("00_PROTOTYPES_GN_REF")
    col_ruby_p = new_collection("PROTO_RUBY_SPIDER_LILIES", col_proto_root)
    col_rose_p = new_collection("PROTO_PEARL_GARDEN_ROSES", col_proto_root)
    col_iris_p = new_collection("PROTO_AMBER_IRIS_FLOWERS", col_proto_root)

    col_core = new_collection("01_CONCEALED_CORE_AND_PUPIL")
    col_iris = new_collection("02_IRIS_BOTANICAL_MANDALA")
    col_sclera = new_collection("03_SCLERA_PEARL_ROSES")
    col_lids = new_collection("04_RED_BOTANICAL_EYELIDS")
    col_lashes = new_collection("05_EYELASHES")
    col_stars = new_collection("06_INFINITE_STARFIELD")
    col_studio = new_collection("07_CINEMATIC_LIGHTING_AND_CAMERAS")

    ruby_protos = append_objects_from_blend(
        PROTO_DIR / "ruby_spider_lily.blend",
        [
            "SM_RubySpiderLily_Hero_Open",
            "SM_RubySpiderLily_Hero_Curled",
            "SM_RubySpiderLily_Medium_Arch",
            "SM_RubySpiderLily_Compact_Rosette",
            "SM_RubySpiderLily_Delicate_Bud",
        ],
        col_ruby_p,
    )
    rose_protos = append_objects_from_blend(
        PROTO_DIR / "pearl_garden_rose.blend",
        [
            "SM_PearlGardenRose_Full_A",
            "SM_PearlGardenRose_Full_B",
            "SM_PearlGardenRose_Cupped_C",
            "SM_PearlGardenRose_Crystal_D",
            "SM_PearlGardenRose_Bud_Small",
        ],
        col_rose_p,
    )
    iris_protos = append_objects_from_blend(
        PROTO_DIR / "amber_ornamental_flower.blend",
        [
            "SM_Iris_GoldenStarburst_Cluster",
            "SM_Iris_AmberChrysanthemum_A",
            "SM_Iris_AmberOrnamental_B",
            "SM_Iris_BronzeRosette_Outer",
            "SM_Iris_RadialFiligree_Sprig",
        ],
        col_iris_p,
    )

    # Exclude prototype source collection from direct camera render (instances still render cleanly via GN!)
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_GN_REF":
            lc.exclude = True

    # Pull gold & bronze materials directly from imported iris library
    gold_mat = bpy.data.materials.get("MAT_AntiqueGold_Metal")
    bronze_mat = bpy.data.materials.get("MAT_DeepBronze_Glass")

    # 1. Core, Obsidian Pupil & Limbal Ring
    build_concealed_core_and_pupil(col_core, core_mats, bronze_mat, gold_mat)

    # 2. Iris Botanical Mandala
    iris_pts = solve_iris_placements(iris_protos)
    create_instanced_point_cloud("IRIS_GoldenStarburst_Crown", iris_pts["starburst"],
                                 [iris_protos["SM_Iris_GoldenStarburst_Cluster"]], col_iris)
    create_instanced_point_cloud("IRIS_MidAmber_Flowers", iris_pts["mid_amber"],
                                 [iris_protos["SM_Iris_AmberChrysanthemum_A"], iris_protos["SM_Iris_AmberOrnamental_B"]], col_iris)
    create_instanced_point_cloud("IRIS_OuterBronze_Wreath", iris_pts["outer_bronze"],
                                 [iris_protos["SM_Iris_BronzeRosette_Outer"], iris_protos["SM_Iris_AmberOrnamental_B"]], col_iris)
    create_instanced_point_cloud("IRIS_Radial_Filigrees", iris_pts["filigrees"],
                                 [iris_protos["SM_Iris_RadialFiligree_Sprig"]], col_iris)

    # 3. Sclera Pearl Roses
    rose_list = [
        rose_protos["SM_PearlGardenRose_Full_A"],
        rose_protos["SM_PearlGardenRose_Full_B"],
        rose_protos["SM_PearlGardenRose_Cupped_C"],
        rose_protos["SM_PearlGardenRose_Crystal_D"],
        rose_protos["SM_PearlGardenRose_Bud_Small"],
    ]
    sclera_pts = solve_sclera_rose_placements(rose_list)
    create_instanced_point_cloud("SCLERA_PearlGardenRoses", sclera_pts, rose_list, col_sclera)

    # 4. Red Botanical Eyelids & Feathered Outer Halo
    lid_pts = solve_red_eyelid_placements(ruby_protos)
    create_instanced_point_cloud("EYELIDS_Inner_Folds", lid_pts["inner_folds"],
                                 [ruby_protos["SM_RubySpiderLily_Compact_Rosette"]], col_lids)
    create_instanced_point_cloud("EYELIDS_Mid_SpiderLilies", lid_pts["mid_lids"],
                                 [ruby_protos["SM_RubySpiderLily_Medium_Arch"], ruby_protos["SM_RubySpiderLily_Compact_Rosette"]], col_lids)
    create_instanced_point_cloud("EYELIDS_Outer_Hero_SpiderLilies", lid_pts["outer_heroes"],
                                 [ruby_protos["SM_RubySpiderLily_Hero_Open"], ruby_protos["SM_RubySpiderLily_Hero_Curled"]], col_lids)
    create_instanced_point_cloud("EYELIDS_Outer_Feathered_Accents", lid_pts["feathers"],
                                 [ruby_protos["SM_RubySpiderLily_Delicate_Bud"], ruby_protos["SM_RubySpiderLily_Compact_Rosette"]], col_lids)

    # 5. Eyelashes
    build_eyelashes(col_lashes, core_mats["MAT_Eyelash_Obsidian"])

    # 6. Infinite Starfield
    build_infinite_starfield(col_stars)

    # 7. Cinematic Studio Lighting (moody deep ruby saturation, luminous pearl roses, tiny crisp catchlight)
    make_area_light("LIGHT_Key_Main", (-1.05, 1.12, 1.26), (0.0, 0.0, 0.03),
                    energy=11.5, color=(1.0, 0.94, 0.88), size=1.08, spread_deg=70, col=col_studio)
    make_area_light("LIGHT_Rim_Cool_Right", (1.30, 0.42, 0.06), (0.0, 0.0, 0.04),
                    energy=10.5, color=(0.86, 0.92, 1.0), size=0.68, spread_deg=56, col=col_studio)
    make_area_light("LIGHT_Rim_Warm_Left", (-1.20, -0.55, 0.24), (0.0, 0.0, 0.04),
                    energy=7.5, color=(1.0, 0.84, 0.68), size=0.76, spread_deg=60, col=col_studio)
    make_area_light("LIGHT_Back_Translucency", (0.0, 0.14, -1.20), (0.0, 0.0, 0.03),
                    energy=14.0, color=(1.0, 0.78, 0.70), size=1.05, spread_deg=55, col=col_studio)
    make_area_light("LIGHT_Catchlight_Crisp", (0.42, 0.38, 1.44), (0.0, 0.0, 0.03),
                    energy=1.6, color=(0.98, 0.98, 1.0), size=0.048, spread_deg=40, col=col_studio)
    make_area_light("LIGHT_Fill_Subtle", (1.05, -0.95, 0.98), (0.0, 0.0, 0.03),
                    energy=1.4, color=(0.95, 0.90, 0.95), size=0.80, spread_deg=82, col=col_studio)

    setup_compositor_glare(scene)

    # 8. Cameras (+Y up orthonormal basis, generous framing for full outer halo & side depth!)
    cam_final = make_camera_y_up(
        "CAM_Final_Cinematic", (0.01, 0.01, 2.28), (0.00, 0.01, 0.03),
        lens=68.0, col=col_studio, fstop=10.0, focus_dist=2.24,
    )
    cam_front = make_camera_y_up("CAM_Front_Ortho", (0.00, 0.01, 2.55), (0.00, 0.01, 0.03), ortho=1.24, col=col_studio)
    cam_tq = make_camera_y_up("CAM_ThreeQuarter", (1.36, 0.30, 1.66), (0.00, 0.01, 0.03), lens=62.0, col=col_studio)
    cam_side = make_camera_y_up("CAM_Side_Ortho", (-2.25, 0.01, 0.05), (0.0, 0.01, 0.05), ortho=1.12, col=col_studio)
    cam_macro = make_camera_y_up("CAM_Macro_Detail", (0.20, 0.12, 0.56), (0.14, 0.02, 0.03), lens=85.0, col=col_studio)

    scene.camera = cam_final
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    counts = {
        "iris_starburst": len(iris_pts["starburst"]),
        "iris_mid_amber": len(iris_pts["mid_amber"]),
        "iris_outer_bronze": len(iris_pts["outer_bronze"]),
        "iris_filigrees": len(iris_pts["filigrees"]),
        "sclera_pearl_roses": len(sclera_pts),
        "lid_inner_folds": len(lid_pts["inner_folds"]),
        "lid_mid_lilies": len(lid_pts["mid_lids"]),
        "lid_outer_heroes": len(lid_pts["outer_heroes"]),
        "lid_outer_feathers": len(lid_pts["feathers"]),
    }
    print("ASSEMBLY_INSTANCE_COUNTS " + json.dumps(counts))

    # Render required 5 views
    if DRAFT_MODE:
        render_jobs = [
            (cam_final, "Infinity_Floral_Eye_Final.png", 1024, 768, 56),
            (cam_front, "Infinity_Floral_Eye_Front.png", 1024, 768, 48),
            (cam_tq, "Infinity_Floral_Eye_ThreeQuarter.png", 1024, 768, 48),
            (cam_side, "Infinity_Floral_Eye_Side.png", 1024, 680, 48),
            (cam_macro, "Infinity_Floral_Eye_Macro.png", 1024, 768, 56),
        ]
    else:
        render_jobs = [
            (cam_final, "Infinity_Floral_Eye_Final.png", 1920, 1440, 160),
            (cam_front, "Infinity_Floral_Eye_Front.png", 1600, 1200, 128),
            (cam_tq, "Infinity_Floral_Eye_ThreeQuarter.png", 1600, 1200, 128),
            (cam_side, "Infinity_Floral_Eye_Side.png", 1600, 1080, 128),
            (cam_macro, "Infinity_Floral_Eye_Macro.png", 1600, 1200, 160),
        ]

    for cam, fname, w, h, spp in render_jobs:
        scene.camera = cam
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.cycles.samples = spp
        scene.render.filepath = str(OUT_RENDERS / fname)
        bpy.ops.render.render(write_still=True)

    scene.camera = cam_final
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"INFINITY_FLORAL_EYE_DONE ({'DRAFT' if DRAFT_MODE else 'FINAL'}): {OUT_BLEND}")


if __name__ == "__main__":
    main()
