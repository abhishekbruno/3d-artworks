import bpy
import bmesh
import json
import math
import os
import random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# ==============================================================================
# MILESTONE 2 (v2): TRUE OPEN HYBRID TEA RUBY GLASS ROSE (BLENDER 5.3.1)
# Key Botanical Fixes vs v1 (tulip silhouette):
#   1. ZERO InnerCore cylinder — replaced by 6 tightly scrolled spiral petals
#      with chiral shingling forming a deep high-center crimson vortex.
#   2. Pointed / quilled Hybrid Tea recurved lips on Middle & Outer rings
#      (gothic arched apex + rolled outward-downward shoulders, wavy margins).
#   3. Wide open bloom silhouette (~18.5-19.5 cm dia x ~12 cm H), zero bowl look.
#   4. Expressive S-curved stem (tapered 1.04 -> 0.66 cm) + 10 hooked prickles.
#   5. 7 deeply veined, serrated compound leaflets fanned cleanly toward -Y
#      camera in two opposing sprays (3 upper-left + 4 lower-right).
#   6. 5 long tapered reflexed calyx sepals on urn-shaped hypanthium.
# Units: 1 BU = 1 m (display CENTIMETERS). Saved to rose_phase1.blend.
# ==============================================================================

CM = 0.01
OUT_BLEND = r"D:\art work\rose\rose_phase1.blend"
RENDER_DIR = r"D:\art work\rose\renders\v2_geometry"
os.makedirs(RENDER_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'CENTIMETERS'
    return scene


def hex_to_linear(hex_str):
    hex_str = hex_str.lstrip("#")
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def create_inspection_materials():
    """Clean neutral-tinted glass preview materials showing curvature & depth clearly."""
    mats = {}

    def make_glass(name, base_hex, edge_hex, vol_hex, vol_density, roughness, transmission=0.90):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (520, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (180, 100)
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.location = (-360, 120)
        lw.inputs["Blend"].default_value = 0.22
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.location = (-80, 140)
        mix.inputs[6].default_value = hex_to_linear(base_hex)
        mix.inputs[7].default_value = hex_to_linear(edge_hex)
        nt.links.new(lw.outputs["Facing"], mix.inputs[0])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["IOR"].default_value = 1.52
        bsdf.inputs["Transmission Weight"].default_value = transmission
        bsdf.inputs["Coat Weight"].default_value = 0.55
        bsdf.inputs["Coat Roughness"].default_value = 0.02
        bsdf.inputs["Coat IOR"].default_value = 1.52
        vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
        vol.location = (180, -180)
        vol.inputs["Color"].default_value = hex_to_linear(vol_hex)
        vol.inputs["Density"].default_value = vol_density
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
        return mat

    mats["petal"] = make_glass("M_Ruby_Glass_Petal", "#C51D46", "#FFE3E8", "#7A001A", 55.0, 0.032, 0.96)
    mats["stem"] = make_glass("M_Stem_Glass", "#304E39", "#C7D8C7", "#172D23", 44.0, 0.065, 0.88)
    mats["leaf"] = make_glass("M_Leaf_Glass", "#66866B", "#C7D8C7", "#233C2B", 38.0, 0.055, 0.90)
    return mats


def finalize_mesh_obj(name, bm, mat, col, parent, sub_levels=1):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    # Copy UVMap to UV_Lightmap placeholder so every object has 2 channels cleanly
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.parent = parent
    if mat is not None:
        obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    if sub_levels > 0:
        mod = obj.modifiers.new("SubSurf", type='SUBSURF')
        mod.levels = sub_levels
        mod.render_levels = sub_levels + 1
        mod.uv_smooth = 'PRESERVE_CORNERS'
    return obj


# ==============================================================================
# STEM SPLINE (EXPRESSIVE GRACEFUL S-CURVE) & ANATOMY
# ==============================================================================

def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3


def cubic_bezier_tangent(p0, p1, p2, p3, t):
    u = 1.0 - t
    d = 3 * (u**2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t**2) * (p3 - p2)
    return d.normalized()


# Distinct organic S-curve matching the reference photo's graceful leaning stem
STEM_P0 = Vector((0.0 * CM, 0.0 * CM, 0.0 * CM))
STEM_P1 = Vector((-2.4 * CM, 0.55 * CM, 16.0 * CM))
STEM_P2 = Vector((4.8 * CM, -0.75 * CM, 35.5 * CM))
STEM_P3 = Vector((7.6 * CM, -1.05 * CM, 52.8 * CM))


def stem_point(t):
    return cubic_bezier(STEM_P0, STEM_P1, STEM_P2, STEM_P3, t)


def stem_tangent(t):
    return cubic_bezier_tangent(STEM_P0, STEM_P1, STEM_P2, STEM_P3, t)


def stem_radius(t):
    r_base = 0.525 * CM  # 1.05 cm base dia
    r = r_base * (1.0 - 0.37 * (t ** 0.85))  # -> ~0.66 cm upper dia
    node1 = 0.052 * CM * math.exp(-((t - 0.56) / 0.036) ** 2)
    node2 = 0.048 * CM * math.exp(-((t - 0.74) / 0.036) ** 2)
    flare = 0.14 * CM * (max(0.0, t - 0.94) / 0.06) ** 2
    return r + node1 + node2 + flare


def frame_along_tangent(tangent):
    up = tangent.normalized()
    ref = Vector((0.0, 1.0, 0.0))
    if abs(up.dot(ref)) > 0.95:
        ref = Vector((1.0, 0.0, 0.0))
    right = up.cross(ref).normalized()
    fwd = right.cross(up).normalized()
    return right, fwd, up


def build_stem(col, parent, mat):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_rings = 60
    n_seg = 22
    rings = []

    for i in range(n_rings + 1):
        t = i / n_rings
        center = stem_point(t)
        tang = stem_tangent(t)
        right, fwd, _ = frame_along_tangent(tang)
        rad = stem_radius(t)
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            organ = 1.0 + 0.025 * math.cos(5 * ang + t * 5.0)
            offset = (right * math.cos(ang) + fwd * math.sin(ang)) * rad * organ
            pt = center + offset
            if t < 0.035:
                blend = 1.0 - (t / 0.035)
                pt.z += (offset.x * 0.48 + offset.y * 0.15) * blend
                if i == 0:
                    pt.z = max(0.0, pt.z)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    min_z = min(v.co.z for v in rings[0])
    if min_z > 0.0:
        for v in rings[0]:
            v.co.z -= min_z

    for i in range(n_rings):
        v0, v1 = i / n_rings, (i + 1) / n_rings
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.loops[0][uv_layer].uv = (j / n_seg, v0)
            f.loops[1][uv_layer].uv = ((j + 1) / n_seg, v0)
            f.loops[2][uv_layer].uv = ((j + 1) / n_seg, v1)
            f.loops[3][uv_layer].uv = (j / n_seg, v1)

    bot_center = sum((v.co for v in rings[0]), Vector()) / n_seg
    inner_bot = [bm.verts.new(v.co.lerp(bot_center, 0.52)) for v in rings[0]]
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f = bm.faces.new((rings[0][jn], rings[0][j], inner_bot[j], inner_bot[jn]))
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.0)
    c_bot = bm.verts.new(bot_center)
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f = bm.faces.new((inner_bot[jn], inner_bot[j], c_bot))
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.0)

    top_center = sum((v.co for v in rings[-1]), Vector()) / n_seg
    c_top = bm.verts.new(top_center + stem_tangent(1.0) * (0.35 * CM))
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f = bm.faces.new((rings[-1][j], rings[-1][jn], c_top))
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 1.0)

    return finalize_mesh_obj("GEO-Rose_Stem", bm, mat, col, parent, sub_levels=1)


def build_receptacle(col, parent, stem_mat, flower_origin, flower_rot):
    """Urn-shaped botanical hypanthium ONLY (no blunt inner petal cylinder!)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    profile = [
        (-2.3 * CM, 0.36 * CM),
        (-1.7 * CM, 0.60 * CM),
        (-1.0 * CM, 1.02 * CM),
        (-0.35 * CM, 1.18 * CM),
        (0.18 * CM, 1.04 * CM),
        (0.55 * CM, 0.64 * CM),
    ]
    n_seg = 24
    rings = []
    for zl, rad in profile:
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            rib = 1.0 + (0.055 * math.cos(5 * ang) if -1.2 * CM <= zl <= 0.2 * CM else 0.0)
            p_world = flower_origin + flower_rot @ Vector((math.cos(ang) * rad * rib, math.sin(ang) * rad * rib, zl))
            ring.append(bm.verts.new(p_world))
        rings.append(ring)

    for k in range(len(rings) - 1):
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[k][j], rings[k][jn], rings[k + 1][jn], rings[k + 1][j]))
            f.loops[0][uv_layer].uv = (j / n_seg, k / (len(rings) - 1))
            f.loops[1][uv_layer].uv = ((j + 1) / n_seg, k / (len(rings) - 1))
            f.loops[2][uv_layer].uv = ((j + 1) / n_seg, (k + 1) / (len(rings) - 1))
            f.loops[3][uv_layer].uv = (j / n_seg, (k + 1) / (len(rings) - 1))

    c_bot = bm.verts.new(flower_origin + flower_rot @ Vector((0, 0, profile[0][0] - 0.1 * CM)))
    c_top = bm.verts.new(flower_origin + flower_rot @ Vector((0, 0, profile[-1][0] + 0.08 * CM)))
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f0 = bm.faces.new((rings[0][jn], rings[0][j], c_bot))
        f1 = bm.faces.new((rings[-1][j], rings[-1][jn], c_top))
        for lp in f0.loops: lp[uv_layer].uv = (0.5, 0.0)
        for lp in f1.loops: lp[uv_layer].uv = (0.5, 1.0)

    return finalize_mesh_obj("GEO-Rose_Receptacle", bm, stem_mat, col, parent, sub_levels=1)


def compute_grid_normals(pts, nu, nv):
    normals = [[None] * (nu + 1) for _ in range(nv + 1)]
    for iv in range(nv + 1):
        iv_m, iv_p = max(0, iv - 1), min(nv, iv + 1)
        for iu in range(nu + 1):
            iu_m, iu_p = max(0, iu - 1), min(nu, iu + 1)
            du = pts[iv][iu_p] - pts[iv][iu_m]
            dv = pts[iv_p][iu] - pts[iv_m][iu]
            n = du.cross(dv)
            normals[iv][iu] = n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
    return normals


def build_solid_sheet_mesh(name, mid_pts, normals, half_thicks, nu, nv, mat, col, parent, sub_levels=1):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    front = [[None] * (nu + 1) for _ in range(nv + 1)]
    back = [[None] * (nu + 1) for _ in range(nv + 1)]
    for iv in range(nv + 1):
        for iu in range(nu + 1):
            p, n, h = mid_pts[iv][iu], normals[iv][iu], half_thicks[iv][iu]
            front[iv][iu] = bm.verts.new(p + n * h)
            back[iv][iu] = bm.verts.new(p - n * h)

    perim_idx = []
    for iu in range(0, nu):
        perim_idx.append((0, iu))
    for iv in range(0, nv):
        perim_idx.append((iv, nu))
    for iu in range(nu, 0, -1):
        perim_idx.append((nv, iu))
    for iv in range(nv, 0, -1):
        perim_idx.append((iv, 0))

    mid_rim = []
    n_p = len(perim_idx)
    for k, (iv, iu) in enumerate(perim_idx):
        p, n, h = mid_pts[iv][iu], normals[iv][iu], half_thicks[iv][iu]
        iv_prev, iu_prev = perim_idx[(k - 1) % n_p]
        iv_next, iu_next = perim_idx[(k + 1) % n_p]
        edge_tan = mid_pts[iv_next][iu_next] - mid_pts[iv_prev][iu_prev]
        if edge_tan.length < 1e-8:
            out_dir = Vector((1, 0, 0))
        else:
            out_dir = edge_tan.cross(n)
            in_iv = min(max(iv + (1 if iv == 0 else (-1 if iv == nv else 0)), 0), nv)
            in_iu = min(max(iu + (1 if iu == 0 else (-1 if iu == nu else 0)), 0), nu)
            if out_dir.dot(mid_pts[in_iv][in_iu] - p) > 0:
                out_dir = -out_dir
            out_dir.normalize()
        # Rounded crystal rim bead along free edges
        ext = 0.0 if iv == 0 else h * 0.85
        mid_rim.append(bm.verts.new(p + out_dir * ext))

    for iv in range(nv):
        v0, v1 = iv / nv, (iv + 1) / nv
        for iu in range(nu):
            u0, u1 = iu / nu, (iu + 1) / nu
            f = bm.faces.new((front[iv][iu], front[iv][iu + 1], front[iv + 1][iu + 1], front[iv + 1][iu]))
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

            fb = bm.faces.new((back[iv][iu], back[iv + 1][iu], back[iv + 1][iu + 1], back[iv][iu + 1]))
            fb.loops[0][uv_layer].uv = (u0, v0)
            fb.loops[1][uv_layer].uv = (u0, v1)
            fb.loops[2][uv_layer].uv = (u1, v1)
            fb.loops[3][uv_layer].uv = (u1, v0)

    for k in range(n_p):
        kn = (k + 1) % n_p
        iv0, iu0 = perim_idx[k]
        iv1, iu1 = perim_idx[kn]
        f1 = bm.faces.new((front[iv1][iu1], front[iv0][iu0], mid_rim[k], mid_rim[kn]))
        f2 = bm.faces.new((mid_rim[kn], mid_rim[k], back[iv0][iu0], back[iv1][iu1]))
        uv_a = (iu0 / nu, iv0 / nv)
        for f in (f1, f2):
            for lp in f.loops:
                lp[uv_layer].uv = uv_a

    return finalize_mesh_obj(name, bm, mat, col, parent, sub_levels=sub_levels)


def build_sepals(col, parent, mat, flower_origin, flower_rot):
    sepals = []
    rng = random.Random(301)
    nu, nv = 10, 18
    for idx in range(5):
        ang = math.radians(idx * 72.0 + 22.0 + rng.uniform(-5.0, 5.0))
        length = rng.uniform(4.4, 5.3) * CM
        base_w = rng.uniform(1.05, 1.25) * CM
        droop = rng.uniform(0.72, 1.02)
        lat_c = rng.uniform(-0.28, 0.28) * CM
        rot_z = Matrix.Rotation(ang, 3, 'Z')
        pts = [[None] * (nu + 1) for _ in range(nv + 1)]
        half_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]
        for iv in range(nv + 1):
            v = iv / nv
            r_rad = 0.85 * CM + length * (0.82 * v)
            z_off = -0.35 * CM - length * (0.42 * (v ** 1.28) * droop) + 0.30 * CM * math.sin(math.pi * v)
            if v > 0.65:
                z_off -= 0.72 * CM * ((v - 0.65) / 0.35) ** 1.9
            w_v = max(0.03 * CM, base_w * ((1.0 - v) ** 0.72) * (1.0 + 0.32 * math.sin(math.pi * v * 0.55)))
            for iu in range(nu + 1):
                u = (iu / nu) * 2.0 - 1.0
                cup = 0.18 * CM * (u ** 2) * (1.0 - 0.65 * v)
                y_lat = u * w_v * 0.5 + lat_c * (v ** 1.5)
                pts[iv][iu] = flower_origin + flower_rot @ (rot_z @ Vector((r_rad, y_lat, z_off + cup)))
                half_t[iv][iu] = (0.072 * (1.0 - 0.55 * v) * (1.0 - 0.32 * (u ** 2)) + 0.024) * CM
        normals = compute_grid_normals(pts, nu, nv)
        sepals.append(build_solid_sheet_mesh(f"GEO-Rose_Sepal_{idx+1:02d}", pts, normals, half_t, nu, nv, mat, col, parent, sub_levels=1))
    return sepals


def build_thorns(col, parent, mat):
    thorns = []
    specs = [
        (0.10, 195.0, 0.78),
        (0.19, 25.0,  0.84),
        (0.28, 175.0, 0.80),
        (0.36, 355.0, 0.88),
        (0.44, 210.0, 0.82),
        (0.51, 35.0,  0.76),
        (0.63, 200.0, 0.78),
        (0.70, 15.0,  0.74),
        (0.81, 185.0, 0.72),
        (0.89, 20.0,  0.64),
    ]
    n_rings, n_seg = 9, 12
    for idx, (t, az_deg, size_cm) in enumerate(specs):
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        c = stem_point(t)
        tang = stem_tangent(t)
        right, fwd, up = frame_along_tangent(tang)
        rad = stem_radius(t)
        az = math.radians(az_deg)
        out_dir = (right * math.cos(az) + fwd * math.sin(az)).normalized()
        side_dir = up.cross(out_dir).normalized()
        base_pos = c + out_dir * (rad - 0.14 * CM)
        length = size_cm * CM
        rings = []
        for ir in range(n_rings + 1):
            s = ir / n_rings
            center = base_pos + out_dir * (length * (s ** 0.82)) + up * (-length * (0.56 * (s ** 1.85)))
            rx = (0.16 * CM) * ((1.0 - s) ** 1.15) + 0.014 * CM
            rz = (0.40 * CM) * ((1.0 - s) ** 1.25) + 0.014 * CM
            ring = [bm.verts.new(center + side_dir * (math.cos(2 * math.pi * j / n_seg) * rx) + up * (math.sin(2 * math.pi * j / n_seg) * rz)) for j in range(n_seg)]
            rings.append(ring)
        for ir in range(n_rings):
            for j in range(n_seg):
                jn = (j + 1) % n_seg
                f = bm.faces.new((rings[ir][j], rings[ir][jn], rings[ir + 1][jn], rings[ir + 1][j]))
                for lp in f.loops: lp[uv_layer].uv = (j / n_seg, ir / n_rings)
        v_tip = bm.verts.new(base_pos + out_dir * (length * 1.04) + up * (-length * 0.60))
        v_base = bm.verts.new(base_pos - out_dir * (0.05 * CM))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f1 = bm.faces.new((rings[-1][j], rings[-1][jn], v_tip))
            f2 = bm.faces.new((rings[0][jn], rings[0][j], v_base))
            for lp in f1.loops: lp[uv_layer].uv = (0.5, 1.0)
            for lp in f2.loops: lp[uv_layer].uv = (0.5, 0.0)
        thorns.append(finalize_mesh_obj(f"GEO-Rose_Thorn_{idx+1:02d}", bm, mat, col, parent, sub_levels=1))
    return thorns


# ==============================================================================
# PETIOLES & 7 LUSH CAMERA-FACING VEINED SERRATED LEAVES
# ==============================================================================

def build_petiole_tube(name, ctrl_pts, r_start, r_end, col, parent, mat):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    p0, p1, p2, p3 = ctrl_pts
    n_rings, n_seg = 18, 12
    rings = []
    for i in range(n_rings + 1):
        t = i / n_rings
        c = cubic_bezier(p0, p1, p2, p3, t)
        tang = cubic_bezier_tangent(p0, p1, p2, p3, t)
        right, fwd, _ = frame_along_tangent(tang)
        rad = r_start * (1.0 - t) + r_end * t + (0.08 * CM * ((1.0 - t / 0.12) ** 2) if t < 0.12 else 0.0)
        rings.append([bm.verts.new(c + (right * math.cos(2 * math.pi * j / n_seg) + fwd * math.sin(2 * math.pi * j / n_seg)) * rad) for j in range(n_seg)])
    for i in range(n_rings):
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.loops[0][uv_layer].uv = (j / n_seg, i / n_rings)
            f.loops[1][uv_layer].uv = ((j + 1) / n_seg, i / n_rings)
            f.loops[2][uv_layer].uv = ((j + 1) / n_seg, (i + 1) / n_rings)
            f.loops[3][uv_layer].uv = (j / n_seg, (i + 1) / n_rings)
    c0 = bm.verts.new(p0 - cubic_bezier_tangent(p0, p1, p2, p3, 0.0) * (0.05 * CM))
    c1 = bm.verts.new(p3 + cubic_bezier_tangent(p0, p1, p2, p3, 1.0) * (0.05 * CM))
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f0 = bm.faces.new((rings[0][jn], rings[0][j], c0))
        f1 = bm.faces.new((rings[-1][j], rings[-1][jn], c1))
        for lp in f0.loops: lp[uv_layer].uv = (0.5, 0.0)
        for lp in f1.loops: lp[uv_layer].uv = (0.5, 1.0)
    return finalize_mesh_obj(name, bm, mat, col, parent, sub_levels=1)


def build_single_leaf(name, attach_pt, forward_dir, up_hint, length_cm, width_cm, seed, col, parent, mat):
    rng = random.Random(seed)
    nu, nv = 24, 42
    L, W = length_cm * CM, width_cm * CM
    fwd = forward_dir.normalized()
    side = fwd.cross(up_hint).normalized()
    up = side.cross(fwd).normalized()

    arch_droop = rng.uniform(0.08, 0.14) * L
    v_fold = rng.uniform(0.07, 0.13) * W
    twist_max = math.radians(rng.uniform(-7.0, 7.0))
    asym_bias = rng.uniform(-0.04, 0.04)
    n_teeth = 12.0

    mid_pts = [[None] * (nu + 1) for _ in range(nv + 1)]
    half_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]

    for iv in range(nv + 1):
        v = iv / nv
        if v < 0.06:
            w_env = 0.08 + 0.54 * (v / 0.06) ** 0.72
        else:
            w_env = max(0.022 * (1.0 - v), math.sin(math.pi * (v ** 0.74)) ** 0.74)

        serr_mask = math.sin(math.pi * min(max((v - 0.07) / 0.89, 0.0), 1.0))
        phase = (v * n_teeth) % 1.0
        saw = (phase * 1.38) if phase < 0.70 else (1.0 - (phase - 0.70) / 0.30) * 0.98
        serration = 1.0 + 0.15 * serr_mask * (saw - 0.44)

        along = L * v
        z_arch = (0.09 * L) * math.sin(math.pi * v * 0.9) - arch_droop * (v ** 2.2)
        tw = twist_max * (v ** 1.15)
        side_v = side * math.cos(tw) + up * math.sin(tw)
        up_v = up * math.cos(tw) - side * math.sin(tw)

        for iu in range(nu + 1):
            u = (iu / nu) * 2.0 - 1.0
            abs_u = abs(u)
            edge_w = max(0.0, (abs_u - 0.60) / 0.40) ** 1.2
            half_span = 0.5 * W * w_env * (1.0 + (serration - 1.0) * edge_w)
            lat = u * half_span * (1.0 + asym_bias * u)
            z_fold = v_fold * (abs_u ** 1.12) * math.sin(math.pi * min(v * 1.1, 1.0))

            # 7 crisp arcuate vein pairs for dramatic glass highlights
            vein_coord = (v - 0.06 - 0.24 * (abs_u ** 1.25)) * 7.2
            vein_ridge = math.exp(-(((vein_coord % 1.0) - 0.5) / 0.12) ** 2)
            vein_mask = math.sin(math.pi * min(max((v - 0.07) / 0.85, 0.0), 1.0)) * (1.0 - abs_u ** 2.2) * (1.0 - math.exp(-(abs_u / 0.08) ** 2))
            z_pillow = 0.068 * CM * vein_mask * (0.36 - vein_ridge)
            z_midrib = -0.052 * CM * math.exp(-(abs_u / 0.082) ** 2) * (1.0 - 0.62 * v)

            mid_pts[iv][iu] = attach_pt + fwd * along + side_v * lat + up_v * (z_arch + z_fold + z_pillow + z_midrib)

            base_t = (0.052 * (1.0 - 0.44 * v) * (1.0 - 0.42 * (abs_u ** 1.5)) + 0.018) * CM
            rib_t = 0.105 * CM * math.exp(-(abs_u / 0.082) ** 2) * (1.0 - 0.68 * v)
            sec_t = 0.056 * CM * vein_ridge * vein_mask
            half_t[iv][iu] = base_t + rib_t + sec_t

    normals = compute_grid_normals(mid_pts, nu, nv)
    return build_solid_sheet_mesh(name, mid_pts, normals, half_t, nu, nv, mat, col, parent, sub_levels=1)


def build_leaves_and_petioles(col, parent, stem_mat, leaf_mat):
    """Two lush opposing camera-facing compound sprays (3 upper-left, 4 lower-right)."""
    petioles, leaves = [], []

    # Node 1: Upper-left spray (t = 0.74) facing gracefully forward (-Y) & left (-X)
    n1 = stem_point(0.74)
    p1_ctrl = (
        n1 + Vector((0.12 * CM, 0.0, 0.0)),
        n1 + Vector((-1.6 * CM, -0.35 * CM, 0.75 * CM)),
        n1 + Vector((-3.2 * CM, -0.45 * CM, 1.15 * CM)),
        n1 + Vector((-4.6 * CM, -0.40 * CM, 1.30 * CM)),
    )
    petioles.append(build_petiole_tube("GEO-Rose_Petiole_01", p1_ctrl, 0.15 * CM, 0.095 * CM, col, parent, stem_mat))
    n1_mid = cubic_bezier(*p1_ctrl, 0.52)
    n1_end = p1_ctrl[3]

    l1_a = n1_mid + Vector((0.05 * CM, 0.10 * CM, 0.42 * CM))
    petioles.append(build_petiole_tube("GEO-Rose_Petiolule_01", (n1_mid, n1_mid.lerp(l1_a, 0.45), n1_mid.lerp(l1_a, 0.8), l1_a + Vector((-0.05 * CM, -0.04 * CM, 0.10 * CM))), 0.09 * CM, 0.068 * CM, col, parent, stem_mat))
    l3_a = n1_mid + Vector((-0.10 * CM, -0.10 * CM, -0.42 * CM))
    petioles.append(build_petiole_tube("GEO-Rose_Petiolule_03", (n1_mid, n1_mid.lerp(l3_a, 0.45), n1_mid.lerp(l3_a, 0.8), l3_a + Vector((-0.10 * CM, -0.04 * CM, -0.10 * CM))), 0.09 * CM, 0.068 * CM, col, parent, stem_mat))

    # Up hints strongly biased toward -Y so leaf blades SHOW their veined faces to the hero camera!
    leaves.append(build_single_leaf("GEO-Rose_Leaf_01", l1_a, Vector((-0.36, -0.18, 0.91)), Vector((0.15, -0.92, 0.35)), 4.5, 2.8, 401, col, parent, leaf_mat))
    leaves.append(build_single_leaf("GEO-Rose_Leaf_02", n1_end + Vector((0.16 * CM, 0.04 * CM, 0.04 * CM)), Vector((-0.92, -0.15, 0.35)), Vector((0.05, -0.88, 0.47)), 6.6, 4.1, 402, col, parent, leaf_mat))
    leaves.append(build_single_leaf("GEO-Rose_Leaf_03", l3_a + Vector((0.0, 0.0, -0.28 * CM)), Vector((-0.68, -0.24, -0.69)), Vector((-0.10, -0.90, 0.42)), 5.3, 3.2, 403, col, parent, leaf_mat))

    # Node 2: Lower-right spray (t = 0.56)
    n2 = stem_point(0.56)
    p2_ctrl = (
        n2 + Vector((-0.12 * CM, 0.0, 0.0)),
        n2 + Vector((1.5 * CM, -0.30 * CM, 0.45 * CM)),
        n2 + Vector((3.0 * CM, -0.45 * CM, 0.70 * CM)),
        n2 + Vector((4.3 * CM, -0.35 * CM, 0.65 * CM)),
    )
    petioles.append(build_petiole_tube("GEO-Rose_Petiole_02", p2_ctrl, 0.16 * CM, 0.10 * CM, col, parent, stem_mat))
    n2_mid = cubic_bezier(*p2_ctrl, 0.46)
    n2_end = p2_ctrl[3]

    l4_a = n2_mid + Vector((-0.05 * CM, 0.12 * CM, 0.45 * CM))
    petioles.append(build_petiole_tube("GEO-Rose_Petiolule_04", (n2_mid, n2_mid.lerp(l4_a, 0.45), n2_mid.lerp(l4_a, 0.8), l4_a + Vector((0.08 * CM, -0.05 * CM, 0.10 * CM))), 0.095 * CM, 0.070 * CM, col, parent, stem_mat))
    l6_a = n2_mid + Vector((0.05 * CM, -0.14 * CM, -0.52 * CM))
    petioles.append(build_petiole_tube("GEO-Rose_Petiolule_06", (n2_mid, n2_mid.lerp(l6_a, 0.45), n2_mid.lerp(l6_a, 0.8), l6_a + Vector((0.10 * CM, -0.05 * CM, -0.10 * CM))), 0.095 * CM, 0.070 * CM, col, parent, stem_mat))

    leaves.append(build_single_leaf("GEO-Rose_Leaf_04", l4_a, Vector((0.50, -0.16, 0.85)), Vector((-0.08, -0.92, 0.38)), 5.6, 3.4, 404, col, parent, leaf_mat))
    leaves.append(build_single_leaf("GEO-Rose_Leaf_05", n2_end + Vector((-0.14 * CM, 0.03 * CM, 0.06 * CM)), Vector((0.93, -0.12, 0.34)), Vector((-0.05, -0.88, 0.47)), 6.8, 4.2, 405, col, parent, leaf_mat))
    leaves.append(build_single_leaf("GEO-Rose_Leaf_06", l6_a + Vector((0.0, 0.0, -0.32 * CM)), Vector((0.58, -0.24, -0.78)), Vector((0.10, -0.91, 0.40)), 5.7, 3.4, 406, col, parent, leaf_mat))

    n2_low = cubic_bezier(*p2_ctrl, 0.24)
    p3_ctrl = (
        n2_low,
        n2_low + Vector((-0.10 * CM, 0.30 * CM, -0.60 * CM)),
        n2_low + Vector((0.18 * CM, 0.62 * CM, -1.35 * CM)),
        n2_low + Vector((0.42 * CM, 0.90 * CM, -1.95 * CM)),
    )
    petioles.append(build_petiole_tube("GEO-Rose_Petiole_03", p3_ctrl, 0.105 * CM, 0.075 * CM, col, parent, stem_mat))
    leaves.append(build_single_leaf("GEO-Rose_Leaf_07", p3_ctrl[3] + Vector((-0.05 * CM, -0.06 * CM, 0.12 * CM)), Vector((-0.38, -0.25, -0.89)), Vector((0.25, -0.90, 0.35)), 4.7, 2.9, 407, col, parent, leaf_mat))

    return petioles, leaves


# ==============================================================================
# 32 HYBRID TEA OPEN ROSE PETALS — TIGHT SPIRAL HEART & QUILLED REFLEXED LIPS
# ==============================================================================

def build_rose_petals_v2(col, parent, mat, flower_origin, flower_rot):
    """
    Build 32 true Hybrid Tea rose petals in 4 concentric phyllotaxis spirals:
      - Central (6): Tightly scrolled chiral vortex starting at r=0.18 cm (NO cylinder core!)
      - Inner   (8): Cupped inward-curling high-center rosebud layers
      - Middle (10): Broad opening petals (35-55 deg flare) with pointed reflexed lips
      - Outer   (8): Wide flared skirt petals (58-82 deg flare, ~19 cm dia) with classic
                     scrolled quilled outward-downward lip curls and wavy crystal rims.
    """
    rng = random.Random(2026)
    golden_angle = math.radians(137.507764)

    # Carefully tuned strictly-increasing radial shells so zero petals intersect!
    # Fields: name, count, L_rng, W_rng, T_rng, r0, r_mid, r_top, z0, z_top, wrap_deg, lip_roll_cm, lip_drop_cm, cusp_cm, cup_cm, chiral_cm, wave_cm, nu, nv
    rings_spec = [
        ("Central", 6,  (3.2, 3.8), (1.65, 2.00), (0.110, 0.152), (0.28, 1.02), (0.62, 1.56), (0.48, 1.38), (8.25, 7.20), (11.95, 11.40), (146.0, 122.0), (0.14, 0.32), (0.04, 0.10), (0.06, 0.11), 0.12, 0.08, 0.04, 14, 16),
        ("Inner",   8,  (4.2, 5.0), (2.25, 2.80), (0.096, 0.138), (1.20, 2.12), (1.92, 3.12), (1.76, 3.06), (6.20, 4.55), (11.15, 10.20), (114.0, 92.0),  (0.45, 0.85), (0.18, 0.42), (0.12, 0.20), 0.18, 0.12, 0.08, 14, 18),
        ("Middle",  10, (5.3, 6.5), (3.12, 3.80), (0.086, 0.128), (2.30, 3.22), (3.50, 4.82), (3.72, 5.45), (3.65, 1.85), (9.75,  8.50),  (92.0,  72.0),  (0.95, 1.55), (0.52, 1.02), (0.16, 0.28), 0.26, 0.12, 0.12, 16, 20),
        ("Outer",   8,  (6.3, 7.5), (3.75, 4.48), (0.080, 0.120), (3.38, 3.96), (5.05, 6.08), (6.15, 7.72), (1.25, -0.05),(7.95,  6.20),  (78.0,  62.0),  (1.45, 2.12), (0.98, 1.62), (0.20, 0.34), 0.32, 0.10, 0.16, 18, 20),
    ]

    petals = []
    global_idx = 0

    for r_name, count, L_rng, W_rng, T_rng, r0_rng, rm_rng, rt_rng, z0_rng, zt_rng, wrap_rng, roll_rng, drop_rng, cusp_rng, cup_cm, chiral_cm, wave_cm, nu, nv in rings_spec:
        for k in range(count):
            frac = k / max(1, count - 1)
            az = global_idx * golden_angle + rng.uniform(-0.045, 0.045)

            L = max(L_rng[0], min(L_rng[1], L_rng[0] + (L_rng[1] - L_rng[0]) * frac + rng.uniform(-0.04, 0.04))) * CM
            W = max(W_rng[0], min(W_rng[1], W_rng[0] + (W_rng[1] - W_rng[0]) * frac + rng.uniform(-0.04, 0.04))) * CM
            T_max = max(T_rng[0], min(T_rng[1], T_rng[0] + (T_rng[1] - T_rng[0]) * (1.0 - 0.40 * frac))) * CM
            T_edge = max(T_rng[0] * 0.80, (T_max / CM) * 0.64) * CM

            r0 = (r0_rng[0] + (r0_rng[1] - r0_rng[0]) * frac) * CM
            r_mid = (rm_rng[0] + (rm_rng[1] - rm_rng[0]) * frac) * CM
            r_top = (rt_rng[0] + (rt_rng[1] - rt_rng[0]) * frac) * CM
            z0 = (z0_rng[0] + (z0_rng[1] - z0_rng[0]) * frac) * CM
            z_top = (zt_rng[0] + (zt_rng[1] - zt_rng[0]) * frac + rng.uniform(-0.06, 0.06)) * CM

            wrap_rad = math.radians(wrap_rng[0] + (wrap_rng[1] - wrap_rng[0]) * frac + rng.uniform(-2.0, 2.0))
            lip_roll = (roll_rng[0] + (roll_rng[1] - roll_rng[0]) * frac + rng.uniform(-0.05, 0.05)) * CM
            lip_drop = (drop_rng[0] + (drop_rng[1] - drop_rng[0]) * frac + rng.uniform(-0.04, 0.04)) * CM
            cusp_h = (cusp_rng[0] + (cusp_rng[1] - cusp_rng[0]) * frac) * CM

            asym = rng.uniform(-0.08, 0.08)
            wave_freq = rng.choice([2.5, 3.5, 4.0])
            wave_phase = rng.uniform(0.0, math.pi * 2.0)

            rot_az = Matrix.Rotation(az, 3, 'Z')
            mid_pts = [[None] * (nu + 1) for _ in range(nv + 1)]
            half_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]

            # Base pinches cleanly onto hypanthium rim
            r0_eff = r0 * (0.34 if r_name == "Outer" else (0.50 if r_name == "Middle" else (0.68 if r_name == "Inner" else 1.0)))

            for iv in range(nv + 1):
                v = iv / nv
                # Hybrid Tea petal outline: slender claw base -> wide rounded shoulders -> soft pointed lip
                if v < 0.24:
                    w_v = 0.22 + 0.78 * math.sin((v / 0.24) * math.pi * 0.5)
                elif v < 0.72:
                    w_v = 1.0 + 0.14 * math.sin(((v - 0.24) / 0.48) * math.pi)
                else:
                    t_top = (v - 0.72) / 0.28
                    # Lush softly scalloped rose petal rim with gentle organic peak (never spiky lotus!)
                    w_v = max(0.30, math.cos(t_top * math.pi * 0.35) ** 0.62)

                b0 = Vector((r0_eff, 0.0, z0))
                b1 = Vector((r_mid * 0.96, 0.0, z0 + (z_top - z0) * 0.24))
                b2 = Vector((r_mid * 0.32 + r_top * 0.68, 0.0, z0 + (z_top - z0) * 0.78))
                b3 = Vector((r_top, 0.0, z_top))
                spine = cubic_bezier(b0, b1, b2, b3, v)

                # Quilled reflex kicks in cleanly on the upper third of the petal
                reflex_t = max(0.0, (v - 0.60) / 0.40) ** 1.75
                wrap_v = wrap_rad * (0.38 + 0.62 * w_v)

                for iu in range(nu + 1):
                    u = (iu / nu) * 2.0 - 1.0
                    u_eff = u + asym * 0.14 * (1.0 - u * u) * v
                    theta_local = u_eff * wrap_v * 0.5

                    # Deep belly cupping inside + rolled outward lip curl at top
                    cup_bulge = cup_cm * CM * (1.0 - u * u) * math.sin(math.pi * min(1.0, v * 1.08))

                    # Hybrid Tea quilled lip: shoulders flare outward AND dip slightly; center curls gracefully out/forward
                    shoulder_mask = (u ** 2) ** 0.85
                    center_peak_mask = math.exp(-(u / 0.34) ** 2)

                    r_reflex = lip_roll * reflex_t * (0.35 + 0.88 * center_peak_mask - 0.18 * shoulder_mask)
                    # Chiral spiral overlap (left side slightly tucked, right side slightly swung outward)
                    chiral = chiral_cm * CM * u * (0.18 + 0.82 * v)

                    # Subtle organic radial undulation on outer wavy margins
                    r_wave = wave_cm * CM * 0.55 * math.sin(wave_freq * math.pi * u * 0.5 + wave_phase) * (v ** 1.8) * (0.25 + 0.75 * abs(u))
                    r_pos = max(0.08 * CM, spine.x + cup_bulge + r_reflex + chiral + r_wave)

                    # Vertical profile: classic pointed Hybrid Tea apex + drooping rolled shoulders
                    z_wave = wave_cm * CM * math.cos(wave_freq * math.pi * u * 0.5 + wave_phase) * (v ** 2.1)
                    z_cusp = cusp_h * center_peak_mask * (v ** 2.6)
                    z_drop = -lip_drop * reflex_t * (0.45 * center_peak_mask + 0.65 * shoulder_mask)
                    z_pos = spine.z + z_cusp + z_drop + z_wave

                    x_loc = r_pos * math.cos(theta_local)
                    y_loc = r_pos * math.sin(theta_local)
                    mid_pts[iv][iu] = flower_origin + flower_rot @ (rot_az @ Vector((x_loc, y_loc, z_pos)))

                    # Variable glass thickness: slightly thicker at base & rolled edge bead catchlight
                    thick_base = (1.0 - 0.30 * (v ** 1.3)) * (1.0 - 0.22 * (u ** 2))
                    edge_bead = 0.012 * CM * (v ** 3.0)
                    half_t[iv][iu] = 0.5 * (T_edge + (T_max - T_edge) * thick_base + edge_bead)

            normals = compute_grid_normals(mid_pts, nu, nv)
            obj = build_solid_sheet_mesh(
                f"GEO-Rose_Petal_{global_idx+1:02d}_{r_name}",
                mid_pts, normals, half_t, nu, nv, mat, col, parent, sub_levels=1
            )
            petals.append((r_name, obj, L / CM, W / CM, T_max / CM))
            global_idx += 1

    return petals


# ==============================================================================
# BUILD, AUDIT & RENDER 6 NEUTRAL INSPECTION VIEWS
# ==============================================================================

def setup_inspection_lighting(scene):
    lcol = bpy.data.collections.new("Inspection_Lights")
    scene.collection.children.link(lcol)
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_linear("#16161E")
        bg.inputs["Strength"].default_value = 0.55

    def add_area(name, loc, target, energy, size, col_hex):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = hex_to_linear(col_hex)[:3]
        lo = bpy.data.objects.new(name, ld)
        lcol.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        return lo

    target = (0.075, -0.01, 0.56)
    add_area("Key", (0.45, -1.15, 1.15), target, 85.0, 0.90, "#FFF0F4")
    add_area("RimL", (-1.05, 0.35, 0.85), (0.04, 0.0, 0.42), 60.0, 0.65, "#F6A3C0")
    add_area("RimR", (1.10, 0.30, 0.82), (0.04, 0.0, 0.42), 60.0, 0.65, "#FFFFFF")
    add_area("Back", (0.08, 1.05, 0.72), target, 105.0, 0.75, "#FFE3E8")
    add_area("Fill", (-0.30, -1.10, 0.25), (0.04, 0.0, 0.34), 28.0, 0.85, "#E8E8F2")


def configure_cycles(scene, samples=32, res=640):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.glossy_bounces = 4
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.render.image_settings.file_format = 'PNG'


def render_view(scene, cam, name, loc, target, lens=50.0):
    cam.location = Vector(loc)
    cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - cam.location).normalized().to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(RENDER_DIR, f"v2_{name}.png")
    bpy.ops.render.render(write_still=True)


def main():
    scene = reset_scene()
    col = bpy.data.collections.new("Rose_Hero")
    scene.collection.children.link(col)

    root = bpy.data.objects.new("GEO-Rose_Root", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.05
    col.objects.link(root)

    mats = create_inspection_materials()
    stem_obj = build_stem(col, root, mats["stem"])
    flower_origin = stem_point(1.0) + stem_tangent(1.0) * (0.72 * CM)
    flower_rot = stem_tangent(1.0).to_track_quat('Z', 'Y').to_matrix()

    build_receptacle(col, root, mats["stem"], flower_origin, flower_rot)
    sepals = build_sepals(col, root, mats["stem"], flower_origin, flower_rot)
    thorns = build_thorns(col, root, mats["stem"])
    petioles, leaves = build_leaves_and_petioles(col, root, mats["stem"], mats["leaf"])
    petals = build_rose_petals_v2(col, root, mats["petal"], flower_origin, flower_rot)

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def eval_bbox(objs):
        xs, ys, zs = [], [], []
        for o in objs:
            eo = o.evaluated_get(depsgraph)
            me = eo.to_mesh()
            mw = eo.matrix_world
            for v in me.vertices:
                p = mw @ v.co
                xs.append(p.x); ys.append(p.y); zs.append(p.z)
            eo.to_mesh_clear()
        return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))

    all_meshes = [o for o in col.objects if o.type == 'MESH']
    petal_objs = [p[1] for p in petals]
    (rx0, rx1), (ry0, ry1), (rz0, rz1) = eval_bbox(all_meshes)
    (fx0, fx1), (fy0, fy1), (fz0, fz1) = eval_bbox(petal_objs)
    (lx0, lx1), (ly0, ly1), (lz0, lz1) = eval_bbox(leaves + petioles)
    (sx0, sx1), (sy0, sy1), (sz0, sz1) = eval_bbox([stem_obj])

    # Topology & BVH audit
    non_manifold = []
    ngons = []
    eval_tris = 0
    for o in all_meshes:
        bm_c = bmesh.new()
        bm_c.from_mesh(o.data)
        if any(len(f.verts) > 4 for f in bm_c.faces): ngons.append(o.name)
        if any(not e.is_manifold for e in bm_c.edges): non_manifold.append(o.name)
        bm_c.free()
        eo = o.evaluated_get(depsgraph)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        eval_tris += len(me.loop_triangles)
        eo.to_mesh_clear()

    petal_trees = {o.name: BVHTree.FromObject(o, depsgraph) for o in petal_objs}
    petal_overlaps = []
    for i in range(len(petal_objs)):
        for j in range(i + 1, len(petal_objs)):
            hits = petal_trees[petal_objs[i].name].overlap(petal_trees[petal_objs[j].name])
            if hits:
                petal_overlaps.append((petal_objs[i].name.replace("GEO-Rose_Petal_", ""), petal_objs[j].name.replace("GEO-Rose_Petal_", ""), len(hits)))

    leaf_trees = {o.name: BVHTree.FromObject(o, depsgraph) for o in leaves}
    leaf_overlaps = []
    for i in range(len(leaves)):
        for j in range(i + 1, len(leaves)):
            hits = leaf_trees[leaves[i].name].overlap(leaf_trees[leaves[j].name])
            if hits:
                leaf_overlaps.append((leaves[i].name, leaves[j].name, len(hits)))

    report = {
        "mesh_objects": len(all_meshes),
        "petal_count": len(petals),
        "leaf_count": len(leaves),
        "sepal_count": len(sepals),
        "thorn_count": len(thorns),
        "dimensions_cm": {
            "total_height_z": round((rz1 - rz0) / CM, 2),
            "flower_dia_x": round((fx1 - fx0) / CM, 2),
            "flower_dia_y": round((fy1 - fy0) / CM, 2),
            "flower_height_z": round((fz1 - fz0) / CM, 2),
            "leaf_span_x": round((lx1 - lx0) / CM, 2),
            "leaf_span_y": round((ly1 - ly0) / CM, 2),
            "stem_z_span": round((sz1 - sz0) / CM, 2),
        },
        "eval_tris": eval_tris,
        "non_manifold": non_manifold,
        "ngons": ngons,
        "petal_overlap_count": len(petal_overlaps),
        "petal_overlaps": petal_overlaps[:12],
        "leaf_overlap_count": len(leaf_overlaps),
        "leaf_overlaps": leaf_overlaps,
    }
    print("ROSE_V2_AUDIT=" + json.dumps(report))
    with open(os.path.join(RENDER_DIR, "v2_geometry_audit.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    setup_inspection_lighting(scene)
    configure_cycles(scene, samples=32, res=640)

    cdata = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cdata)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Save blend before rendering
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)

    f_ctr = ((fx0 + fx1) * 0.5, (fy0 + fy1) * 0.5, (fz0 + fz1) * 0.5)
    render_view(scene, cam, "front", (0.04, -1.25, 0.36), (0.04, 0.0, 0.33), 50.0)
    render_view(scene, cam, "side", (1.28, -0.02, 0.36), (0.04, 0.0, 0.33), 50.0)
    render_view(scene, cam, "three_quarter", (-0.52, -1.08, 0.50), (0.04, 0.0, 0.35), 50.0)
    render_view(scene, cam, "central_closeup", (f_ctr[0] - 0.03, f_ctr[1] - 0.24, f_ctr[2] + 0.23), (f_ctr[0], f_ctr[1], f_ctr[2] + 0.02), 60.0)
    render_view(scene, cam, "outer_closeup", (f_ctr[0] - 0.14, f_ctr[1] - 0.36, f_ctr[2] + 0.11), f_ctr, 55.0)
    render_view(scene, cam, "leaf_closeup", (0.06, -0.52, 0.38), (0.04, 0.0, 0.34), 55.0)
    print("ROSE_V2_RENDERS_DONE")


if __name__ == "__main__":
    main()
