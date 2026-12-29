import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# ==============================================================================
# PHASE 1 (v3): BOTANICAL RUBY GLASS ROSE MODELLING (BLENDER 5.3.1)
# Units: 1 Blender Unit = 1 m (scene display = CENTIMETERS, scale_length = 1.0)
# Target Dimensions:
#   Total rose height: 65.0 cm
#   Flower diameter:   18.0 cm
#   Flower height:     12.0 cm
#   Max leaf span:     <= 20.0 cm
#   Stem diameter:     0.65 - 1.05 cm tapered
#   Petals:            32 (6 Central, 8 Inner, 10 Middle, 8 Outer), 0 intersections
#   Leaves:            7 (2 small 4-5cm, 3 medium 5-6cm, 2 large 6-8cm), 0 intersections
#   Sepals:            5
# ==============================================================================

CM = 0.01


def clear_existing_rose():
    col = bpy.data.collections.get("Rose_Hero")
    if col is not None:
        for obj in list(col.objects):
            mesh = obj.data if obj.type == 'MESH' else None
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh and mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(col)

    for obj in list(bpy.data.objects):
        if obj.name.startswith("GEO-Rose"):
            mesh = obj.data if obj.type == 'MESH' else None
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh and mesh.users == 0:
                bpy.data.meshes.remove(mesh)

    for mat_name in ("M_Ruby_Glass_Petal", "M_Stem_Glass", "M_Leaf_Glass", "M_Glass_Edge"):
        mat = bpy.data.materials.get(mat_name)
        if mat and mat.users == 0:
            bpy.data.materials.remove(mat)


def hex_to_linear(hex_str):
    hex_str = hex_str.lstrip("#")
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    def srgb_to_lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


def create_preview_glass_materials():
    """Phase 1 preview materials: exact palette + IOR 1.52 + Fresnel edge highlight."""
    mats = {}

    def make_glass(name, base_hex, edge_hex, roughness, transmission, ior=1.52, coat=0.35):
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (520, 0)

        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (200, 0)

        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.location = (-320, 120)
        lw.inputs["Blend"].default_value = 0.28

        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.location = (-60, 120)
        mix.inputs[6].default_value = hex_to_linear(base_hex)
        mix.inputs[7].default_value = hex_to_linear(edge_hex)

        nt.links.new(lw.outputs["Facing"], mix.inputs[0])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["IOR"].default_value = ior
        bsdf.inputs["Transmission Weight"].default_value = transmission
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.04
        bsdf.inputs["Coat IOR"].default_value = ior

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    mats["petal"] = make_glass("M_Ruby_Glass_Petal", "#8F001F", "#FFE3E8", roughness=0.055, transmission=0.88, coat=0.35)
    mats["stem"] = make_glass("M_Stem_Glass", "#304E39", "#C7D8C7", roughness=0.095, transmission=0.76, coat=0.25)
    mats["leaf"] = make_glass("M_Leaf_Glass", "#66866B", "#C7D8C7", roughness=0.085, transmission=0.78, coat=0.25)
    return mats


def link_to_collection(obj, col, parent=None):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent


def add_subsurf(obj, levels=1, render_levels=2):
    mod = obj.modifiers.new("SubSurf", type='SUBSURF')
    mod.levels = levels
    mod.render_levels = render_levels
    mod.uv_smooth = 'PRESERVE_CORNERS'


def finalize_mesh_obj(name, bm, mat, col, parent, add_sub=True, sub_levels=1):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col, parent)
    if mat is not None:
        obj.data.materials.append(mat)

    for p in obj.data.polygons:
        p.use_smooth = True

    if add_sub:
        add_subsurf(obj, levels=sub_levels, render_levels=sub_levels + 1)
    return obj


# ==============================================================================
# STEM SPLINE & STEM + RECEPTACLE + SEPALS + THORNS
# ==============================================================================

def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3


def cubic_bezier_tangent(p0, p1, p2, p3, t):
    u = 1.0 - t
    d = 3 * (u**2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t**2) * (p3 - p2)
    return d.normalized()


STEM_P0 = Vector((0.0, 0.0, 0.0))
STEM_P1 = Vector((-0.6 * CM, 0.25 * CM, 17.5 * CM))
STEM_P2 = Vector((2.8 * CM, -0.5 * CM, 35.8 * CM))
STEM_P3 = Vector((5.6 * CM, -0.8 * CM, 52.8 * CM))


def stem_point(t):
    return cubic_bezier(STEM_P0, STEM_P1, STEM_P2, STEM_P3, t)


def stem_tangent(t):
    return cubic_bezier_tangent(STEM_P0, STEM_P1, STEM_P2, STEM_P3, t)


def stem_radius(t):
    r_base = 0.520 * CM  # 1.04 cm dia
    r = r_base * (1.0 - 0.365 * (t ** 0.85))  # -> 0.66 cm dia near top
    node1 = 0.045 * CM * math.exp(-((t - 0.59) / 0.035) ** 2)
    node2 = 0.042 * CM * math.exp(-((t - 0.75) / 0.035) ** 2)
    flare = 0.12 * CM * (max(0.0, t - 0.94) / 0.06) ** 2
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

    n_rings = 54
    n_seg = 20
    rings = []

    for i in range(n_rings + 1):
        t = i / n_rings
        center = stem_point(t)
        tang = stem_tangent(t)
        right, fwd, up = frame_along_tangent(tang)
        rad = stem_radius(t)

        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            organ = 1.0 + 0.022 * math.cos(5 * ang + t * 4.0)
            offset = (right * math.cos(ang) + fwd * math.sin(ang)) * rad * organ
            pt = center + offset

            if t < 0.035:
                blend = 1.0 - (t / 0.035)
                cut_dz = (offset.x * 0.45 + offset.y * 0.12)
                pt.z += cut_dz * blend
                if i == 0:
                    pt.z = max(0.0, pt.z)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    min_z = min(v.co.z for v in rings[0])
    if min_z > 0.0:
        for v in rings[0]:
            v.co.z -= min_z

    for i in range(n_rings):
        v0_frac = i / n_rings
        v1_frac = (i + 1) / n_rings
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.loops[0][uv_layer].uv = (j / n_seg, v0_frac)
            f.loops[1][uv_layer].uv = ((j + 1) / n_seg, v0_frac)
            f.loops[2][uv_layer].uv = ((j + 1) / n_seg, v1_frac)
            f.loops[3][uv_layer].uv = (j / n_seg, v1_frac)

    bot_center = sum((v.co for v in rings[0]), Vector()) / n_seg
    inner_bot = [bm.verts.new(v.co.lerp(bot_center, 0.55)) for v in rings[0]]
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f = bm.faces.new((rings[0][jn], rings[0][j], inner_bot[j], inner_bot[jn]))
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.0)
    c_bot = bm.verts.new(bot_center)
    for j in range(0, n_seg, 2):
        j1 = (j + 1) % n_seg
        j2 = (j + 2) % n_seg
        f = bm.faces.new((inner_bot[j2], inner_bot[j1], inner_bot[j], c_bot))
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.0)

    top_center = sum((v.co for v in rings[-1]), Vector()) / n_seg
    c_top = bm.verts.new(top_center + stem_tangent(1.0) * (0.3 * CM))
    for j in range(0, n_seg, 2):
        j1 = (j + 1) % n_seg
        j2 = (j + 2) % n_seg
        f = bm.faces.new((rings[-1][j], rings[-1][j1], rings[-1][j2], c_top))
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 1.0)

    return finalize_mesh_obj("GEO-Rose_Stem", bm, mat, col, parent, add_sub=True, sub_levels=1)


def build_receptacle(col, parent, stem_mat, petal_mat, flower_origin, flower_rot):
    objs = []

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    profile = [
        (-2.2 * CM, 0.36 * CM),
        (-1.6 * CM, 0.58 * CM),
        (-0.9 * CM, 0.92 * CM),
        (-0.3 * CM, 1.04 * CM),
        (0.20 * CM, 0.90 * CM),
        (0.60 * CM, 0.60 * CM),
    ]
    n_seg = 24
    rings = []
    for zl, rad in profile:
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            rib = 1.0 + (0.05 * math.cos(5 * ang) if -1.2 * CM <= zl <= 0.2 * CM else 0.0)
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
    c_top = bm.verts.new(flower_origin + flower_rot @ Vector((0, 0, profile[-1][0] + 0.15 * CM)))
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f0 = bm.faces.new((rings[0][jn], rings[0][j], c_bot))
        f1 = bm.faces.new((rings[-1][j], rings[-1][jn], c_top))
        for lp in f0.loops: lp[uv_layer].uv = (0.5, 0.0)
        for lp in f1.loops: lp[uv_layer].uv = (0.5, 1.0)

    objs.append(finalize_mesh_obj("GEO-Rose_Receptacle", bm, stem_mat, col, parent, add_sub=True, sub_levels=1))

    # Slender ruby glass internal core (kept narrow so inner petals never intersect it)
    bm2 = bmesh.new()
    uv2 = bm2.loops.layers.uv.new("UVMap")
    core_prof = [
        (0.2 * CM, 0.55 * CM),
        (2.0 * CM, 0.52 * CM),
        (4.5 * CM, 0.42 * CM),
        (7.0 * CM, 0.28 * CM),
        (8.6 * CM, 0.14 * CM),
    ]
    rings2 = []
    for zl, rad in core_prof:
        ring = []
        for j in range(20):
            ang = 2.0 * math.pi * j / 20
            p_world = flower_origin + flower_rot @ Vector((math.cos(ang) * rad, math.sin(ang) * rad, zl))
            ring.append(bm2.verts.new(p_world))
        rings2.append(ring)

    for k in range(len(rings2) - 1):
        for j in range(20):
            jn = (j + 1) % 20
            f = bm2.faces.new((rings2[k][j], rings2[k][jn], rings2[k + 1][jn], rings2[k + 1][j]))
            for lp in f.loops: lp[uv2].uv = (j / 20, k / (len(rings2) - 1))

    cb2 = bm2.verts.new(flower_origin + flower_rot @ Vector((0, 0, core_prof[0][0] - 0.1 * CM)))
    ct2 = bm2.verts.new(flower_origin + flower_rot @ Vector((0, 0, core_prof[-1][0] + 0.2 * CM)))
    for j in range(20):
        jn = (j + 1) % 20
        f0 = bm2.faces.new((rings2[0][jn], rings2[0][j], cb2))
        f1 = bm2.faces.new((rings2[-1][j], rings2[-1][jn], ct2))
        for lp in f0.loops: lp[uv2].uv = (0.5, 0.0)
        for lp in f1.loops: lp[uv2].uv = (0.5, 1.0)

    objs.append(finalize_mesh_obj("GEO-Rose_InnerCore", bm2, petal_mat, col, parent, add_sub=True, sub_levels=1))
    return objs


def build_solid_sheet_mesh(name, mid_pts, normals, half_thicks, nu, nv, mat, col, parent, uv_scale=(1.0, 1.0), sub_levels=1):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    front = [[None] * (nu + 1) for _ in range(nv + 1)]
    back = [[None] * (nu + 1) for _ in range(nv + 1)]

    for iv in range(nv + 1):
        for iu in range(nu + 1):
            p = mid_pts[iv][iu]
            n = normals[iv][iu]
            h = half_thicks[iv][iu]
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
        p = mid_pts[iv][iu]
        n = normals[iv][iu]
        h = half_thicks[iv][iu]
        iv_prev, iu_prev = perim_idx[(k - 1) % n_p]
        iv_next, iu_next = perim_idx[(k + 1) % n_p]
        edge_tan = (mid_pts[iv_next][iu_next] - mid_pts[iv_prev][iu_prev])
        if edge_tan.length < 1e-8:
            out_dir = Vector((1, 0, 0))
        else:
            out_dir = edge_tan.cross(n)
            in_iv = min(max(iv + (1 if iv == 0 else (-1 if iv == nv else 0)), 0), nv)
            in_iu = min(max(iu + (1 if iu == 0 else (-1 if iu == nu else 0)), 0), nu)
            inward = mid_pts[in_iv][in_iu] - p
            if out_dir.dot(inward) > 0:
                out_dir = -out_dir
            out_dir.normalize()
        ext = 0.0 if iv == 0 else h * 0.72
        mid_rim.append(bm.verts.new(p + out_dir * ext))

    for iv in range(nv):
        v0 = (iv / nv) * uv_scale[1]
        v1 = ((iv + 1) / nv) * uv_scale[1]
        for iu in range(nu):
            u0 = (iu / nu) * uv_scale[0]
            u1 = ((iu + 1) / nu) * uv_scale[0]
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
        u_a = (iu0 / nu) * uv_scale[0]
        v_a = (iv0 / nv) * uv_scale[1]
        for f in (f1, f2):
            for lp in f.loops:
                lp[uv_layer].uv = (u_a, v_a)

    return finalize_mesh_obj(name, bm, mat, col, parent, add_sub=True, sub_levels=sub_levels)


def compute_grid_normals(pts, nu, nv):
    normals = [[None] * (nu + 1) for _ in range(nv + 1)]
    for iv in range(nv + 1):
        iv_m = max(0, iv - 1)
        iv_p = min(nv, iv + 1)
        for iu in range(nu + 1):
            iu_m = max(0, iu - 1)
            iu_p = min(nu, iu + 1)
            du = pts[iv][iu_p] - pts[iv][iu_m]
            dv = pts[iv_p][iu] - pts[iv_m][iu]
            n = du.cross(dv)
            if n.length < 1e-9:
                n = Vector((0, 0, 1))
            else:
                n.normalize()
            normals[iv][iu] = n
    return normals


def build_sepals(col, parent, mat, flower_origin, flower_rot):
    sepals = []
    rng = random.Random(101)
    nu, nv = 8, 16

    for idx in range(5):
        ang = math.radians(idx * 72.0 + 18.0 + rng.uniform(-6.0, 6.0))
        length = rng.uniform(3.6, 4.4) * CM
        base_w = rng.uniform(0.80, 0.96) * CM
        droop = rng.uniform(0.64, 0.92)
        lateral_curve = rng.uniform(-0.22, 0.22) * CM

        rot_z = Matrix.Rotation(ang, 3, 'Z')
        pts = [[None] * (nu + 1) for _ in range(nv + 1)]
        half_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]

        for iv in range(nv + 1):
            v = iv / nv
            r_rad = 0.72 * CM + length * (0.86 * v)
            z_off = -0.38 * CM - length * (0.36 * (v ** 1.35) * droop) + 0.20 * CM * math.sin(math.pi * v)
            if v > 0.70:
                z_off -= 0.44 * CM * ((v - 0.70) / 0.30) ** 2

            w_v = base_w * ((1.0 - v) ** 0.78) * (1.0 + 0.28 * math.sin(math.pi * v * 0.65))
            w_v = max(w_v, 0.03 * CM)

            for iu in range(nu + 1):
                u = (iu / nu) * 2.0 - 1.0
                cup = 0.14 * CM * (u ** 2) * (1.0 - 0.6 * v)
                y_lat = u * w_v * 0.5 + lateral_curve * (v ** 1.5)
                p_local = Vector((r_rad, y_lat, z_off + cup))
                pts[iv][iu] = flower_origin + flower_rot @ (rot_z @ p_local)

                t_val = (0.068 * (1.0 - 0.55 * v) * (1.0 - 0.35 * (u ** 2)) + 0.022) * CM
                half_t[iv][iu] = t_val

        normals = compute_grid_normals(pts, nu, nv)
        obj = build_solid_sheet_mesh(
            f"GEO-Rose_Sepal_{idx+1:02d}", pts, normals, half_t, nu, nv,
            mat, col, parent, sub_levels=1
        )
        sepals.append(obj)
    return sepals


def build_thorns(col, parent, mat):
    thorns = []
    thorn_specs = [
        (0.11, 35.0, 0.62),
        (0.20, 165.0, 0.68),
        (0.29, 290.0, 0.66),
        (0.38, 90.0, 0.72),
        (0.47, 230.0, 0.64),
        (0.54, 130.0, 0.66),
        (0.67, 315.0, 0.60),
        (0.82, 55.0, 0.62),
        (0.90, 210.0, 0.54),
    ]
    n_rings = 9
    n_seg = 12

    for idx, (t, az_deg, size_cm) in enumerate(thorn_specs):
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
            reach = length * (s ** 0.85)
            hook_z = -length * (0.48 * (s ** 1.9))
            center = base_pos + out_dir * reach + up * hook_z

            rx = (0.14 * CM) * ((1.0 - s) ** 1.15) + 0.015 * CM
            rz = (0.34 * CM) * ((1.0 - s) ** 1.25) + 0.015 * CM
            ring = []
            for j in range(n_seg):
                a = 2.0 * math.pi * j / n_seg
                pt = center + side_dir * (math.cos(a) * rx) + up * (math.sin(a) * rz)
                ring.append(bm.verts.new(pt))
            rings.append(ring)

        for ir in range(n_rings):
            for j in range(n_seg):
                jn = (j + 1) % n_seg
                f = bm.faces.new((rings[ir][j], rings[ir][jn], rings[ir + 1][jn], rings[ir + 1][j]))
                for lp in f.loops:
                    lp[uv_layer].uv = (j / n_seg, ir / n_rings)

        tip_pt = base_pos + out_dir * (length * 1.04) + up * (-length * 0.52)
        v_tip = bm.verts.new(tip_pt)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[-1][j], rings[-1][jn], v_tip))
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 1.0)

        v_base = bm.verts.new(base_pos - out_dir * (0.05 * CM))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[0][jn], rings[0][j], v_base))
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.0)

        obj = finalize_mesh_obj(f"GEO-Rose_Thorn_{idx+1:02d}", bm, mat, col, parent, add_sub=True, sub_levels=1)
        thorns.append(obj)
    return thorns


# ==============================================================================
# PETIOLES & 7 INDIVIDUALLY MODELLED LEAVES (CRISP VEINS, SERRATION, 0 OVERLAP)
# ==============================================================================

def build_petiole_tube(name, ctrl_pts, r_start, r_end, col, parent, mat):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    p0, p1, p2, p3 = ctrl_pts
    n_rings = 18
    n_seg = 12
    rings = []

    for i in range(n_rings + 1):
        t = i / n_rings
        c = cubic_bezier(p0, p1, p2, p3, t)
        tang = cubic_bezier_tangent(p0, p1, p2, p3, t)
        right, fwd, _ = frame_along_tangent(tang)
        rad = r_start * (1.0 - t) + r_end * t
        if t < 0.12:
            rad += 0.08 * CM * ((1.0 - t / 0.12) ** 2)
        ring = []
        for j in range(n_seg):
            a = 2.0 * math.pi * j / n_seg
            ring.append(bm.verts.new(c + (right * math.cos(a) + fwd * math.sin(a)) * rad))
        rings.append(ring)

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

    return finalize_mesh_obj(name, bm, mat, col, parent, add_sub=True, sub_levels=1)


def build_single_leaf(name, attach_pt, forward_dir, up_hint, length_cm, width_cm, seed, col, parent, mat):
    """
    Build one individually sculpted rose leaf with pronounced 3D central midrib,
    6 pairs of arcuate secondary veins, crisp serrated margins, and V-fold.
    """
    rng = random.Random(seed)
    nu = 24
    nv = 44

    L = length_cm * CM
    W = width_cm * CM

    fwd = forward_dir.normalized()
    side = fwd.cross(up_hint).normalized()
    up = side.cross(fwd).normalized()

    arch_droop = rng.uniform(0.08, 0.14) * L
    v_fold = rng.uniform(0.08, 0.14) * W
    twist_max = math.radians(rng.uniform(-8.0, 8.0))
    asym_bias = rng.uniform(-0.05, 0.05)

    mid_pts = [[None] * (nu + 1) for _ in range(nv + 1)]
    half_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]

    n_teeth = 11.0

    for iv in range(nv + 1):
        v = iv / nv
        if v < 0.06:
            w_env = 0.08 + 0.50 * (v / 0.06) ** 0.7
        else:
            w_env = math.sin(math.pi * (v ** 0.76)) ** 0.76
            w_env = max(w_env, 0.025 * (1.0 - v))

        serr_mask = math.sin(math.pi * min(max((v - 0.08) / 0.88, 0.0), 1.0))
        phase = (v * n_teeth) % 1.0
        saw = (phase * 1.35) if phase < 0.72 else (1.0 - (phase - 0.72) / 0.28) * 0.98
        serration = 1.0 + 0.13 * serr_mask * (saw - 0.45)

        along = L * v
        z_arch = (0.10 * L) * math.sin(math.pi * v * 0.9) - arch_droop * (v ** 2.2)

        tw = twist_max * (v ** 1.2)
        side_v = side * math.cos(tw) + up * math.sin(tw)
        up_v = up * math.cos(tw) - side * math.sin(tw)

        for iu in range(nu + 1):
            u = (iu / nu) * 2.0 - 1.0
            abs_u = abs(u)

            edge_w = max(0.0, (abs_u - 0.62) / 0.38) ** 1.2
            half_span = 0.5 * W * w_env * (1.0 + (serration - 1.0) * edge_w)
            lat = u * half_span * (1.0 + asym_bias * u)

            z_fold = v_fold * (abs_u ** 1.15) * math.sin(math.pi * min(v * 1.1, 1.0))

            # Secondary veins: 6 arcuate pairs with clear 3D geometric relief
            vein_coord = (v - 0.08 - 0.22 * (abs_u ** 1.25)) * 6.5
            vein_ridge = math.exp(-(((vein_coord % 1.0) - 0.5) / 0.13) ** 2)
            vein_mask = math.sin(math.pi * min(max((v - 0.08) / 0.84, 0.0), 1.0)) * (1.0 - abs_u ** 2.2) * (1.0 - math.exp(-(abs_u / 0.09) ** 2))
            z_pillow = 0.055 * CM * vein_mask * (0.38 - vein_ridge)

            midrib_mask = math.exp(-(abs_u / 0.085) ** 2) * (1.0 - 0.65 * v)
            z_midrib = -0.042 * CM * midrib_mask

            pt = attach_pt + fwd * along + side_v * lat + up_v * (z_arch + z_fold + z_pillow + z_midrib)
            mid_pts[iv][iu] = pt

            base_t = (0.048 * (1.0 - 0.45 * v) * (1.0 - 0.45 * (abs_u ** 1.5)) + 0.016) * CM
            rib_t = 0.090 * CM * math.exp(-(abs_u / 0.085) ** 2) * (1.0 - 0.70 * v)
            sec_t = 0.046 * CM * vein_ridge * vein_mask
            half_t[iv][iu] = base_t + rib_t + sec_t

    normals = compute_grid_normals(mid_pts, nu, nv)
    return build_solid_sheet_mesh(name, mid_pts, normals, half_t, nu, nv, mat, col, parent, sub_levels=1)


def build_leaves_and_petioles(col, parent, stem_mat, leaf_mat):
    """
    7 individually modelled leaves (2 small 4-5cm, 3 medium 5-6cm, 2 large 6-8cm),
    spaced cleanly via petiolules so zero leaves intersect and span <= 20 cm.
    """
    petioles = []
    leaves = []

    # Node 1: Upper-left trifoliate cluster at stem t = 0.75
    n1 = stem_point(0.75)
    p1_ctrl = (
        n1 + Vector((0.15 * CM, 0.0, 0.0)),
        n1 + Vector((-1.3 * CM, -0.25 * CM, 0.8 * CM)),
        n1 + Vector((-2.5 * CM, -0.35 * CM, 1.3 * CM)),
        n1 + Vector((-3.5 * CM, -0.30 * CM, 1.5 * CM)),
    )
    petioles.append(build_petiole_tube("GEO-Rose_Petiole_01", p1_ctrl, 0.14 * CM, 0.09 * CM, col, parent, stem_mat))

    n1_mid = cubic_bezier(*p1_ctrl, 0.50)
    n1_end = p1_ctrl[3]

    # Short petiolules connecting lateral leaflets physically into Petiole_01
    l1_attach = n1_mid + Vector((0.05 * CM, 0.08 * CM, 0.35 * CM))
    petioles.append(build_petiole_tube(
        "GEO-Rose_Petiolule_01",
        (n1_mid, n1_mid.lerp(l1_attach, 0.4), n1_mid.lerp(l1_attach, 0.8), l1_attach + Vector((-0.05 * CM, -0.05 * CM, 0.15 * CM))),
        0.085 * CM, 0.065 * CM, col, parent, stem_mat
    ))
    l3_attach = n1_mid + Vector((-0.05 * CM, -0.10 * CM, -0.35 * CM))
    petioles.append(build_petiole_tube(
        "GEO-Rose_Petiolule_03",
        (n1_mid, n1_mid.lerp(l3_attach, 0.4), n1_mid.lerp(l3_attach, 0.8), l3_attach + Vector((-0.10 * CM, -0.05 * CM, -0.10 * CM))),
        0.085 * CM, 0.065 * CM, col, parent, stem_mat
    ))

    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_01", l1_attach,
        Vector((-0.34, -0.25, 0.91)), Vector((0.15, -0.68, 0.71)),
        length_cm=4.4, width_cm=2.7, seed=201, col=col, parent=parent, mat=leaf_mat
    ))
    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_02", n1_end + Vector((0.15 * CM, 0.03 * CM, -0.06 * CM)),
        Vector((-0.90, -0.20, 0.38)), Vector((0.0, -0.58, 0.81)),
        length_cm=6.6, width_cm=3.9, seed=202, col=col, parent=parent, mat=leaf_mat
    ))
    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_03", l3_attach,
        Vector((-0.76, -0.38, -0.52)), Vector((-0.1, -0.65, 0.75)),
        length_cm=5.2, width_cm=3.1, seed=203, col=col, parent=parent, mat=leaf_mat
    ))

    # Node 2: Lower-right compound cluster (4 leaflets) at stem t = 0.59
    n2 = stem_point(0.59)
    p2_ctrl = (
        n2 + Vector((-0.15 * CM, 0.0, 0.0)),
        n2 + Vector((1.4 * CM, -0.25 * CM, 0.45 * CM)),
        n2 + Vector((2.9 * CM, -0.35 * CM, 0.65 * CM)),
        n2 + Vector((4.1 * CM, -0.25 * CM, 0.55 * CM)),
    )
    petioles.append(build_petiole_tube("GEO-Rose_Petiole_02", p2_ctrl, 0.15 * CM, 0.095 * CM, col, parent, stem_mat))

    n2_mid = cubic_bezier(*p2_ctrl, 0.44)
    n2_end = p2_ctrl[3]

    l4_attach = n2_mid + Vector((-0.05 * CM, 0.08 * CM, 0.35 * CM))
    petioles.append(build_petiole_tube(
        "GEO-Rose_Petiolule_04",
        (n2_mid, n2_mid.lerp(l4_attach, 0.4), n2_mid.lerp(l4_attach, 0.8), l4_attach + Vector((0.08 * CM, -0.05 * CM, 0.12 * CM))),
        0.090 * CM, 0.068 * CM, col, parent, stem_mat
    ))
    l6_attach = n2_mid + Vector((0.05 * CM, -0.12 * CM, -0.38 * CM))
    petioles.append(build_petiole_tube(
        "GEO-Rose_Petiolule_06",
        (n2_mid, n2_mid.lerp(l6_attach, 0.4), n2_mid.lerp(l6_attach, 0.8), l6_attach + Vector((0.10 * CM, -0.06 * CM, -0.10 * CM))),
        0.090 * CM, 0.068 * CM, col, parent, stem_mat
    ))

    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_04", l4_attach,
        Vector((0.58, -0.26, 0.77)), Vector((0.0, -0.60, 0.80)),
        length_cm=5.5, width_cm=3.3, seed=204, col=col, parent=parent, mat=leaf_mat
    ))
    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_05", n2_end + Vector((-0.15 * CM, 0.02 * CM, -0.05 * CM)),
        Vector((0.94, -0.16, 0.28)), Vector((0.0, -0.55, 0.83)),
        length_cm=7.0, width_cm=4.1, seed=205, col=col, parent=parent, mat=leaf_mat
    ))
    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_06", l6_attach,
        Vector((0.72, -0.38, -0.58)), Vector((0.05, -0.62, 0.78)),
        length_cm=5.7, width_cm=3.3, seed=206, col=col, parent=parent, mat=leaf_mat
    ))

    # Sub-petiolule & 7th leaflet (small 4.6 cm) cleanly separated below right cluster
    n2_low = cubic_bezier(*p2_ctrl, 0.26)
    p3_ctrl = (
        n2_low,
        n2_low + Vector((0.35 * CM, 0.35 * CM, -0.45 * CM)),
        n2_low + Vector((0.65 * CM, 0.65 * CM, -0.90 * CM)),
        n2_low + Vector((0.90 * CM, 0.90 * CM, -1.35 * CM)),
    )
    petioles.append(build_petiole_tube("GEO-Rose_Petiole_03", p3_ctrl, 0.10 * CM, 0.075 * CM, col, parent, stem_mat))
    leaves.append(build_single_leaf(
        "GEO-Rose_Leaf_07", p3_ctrl[3] + Vector((-0.06 * CM, -0.08 * CM, 0.12 * CM)),
        Vector((0.35, 0.52, -0.78)), Vector((0.15, -0.55, 0.82)),
        length_cm=4.6, width_cm=2.8, seed=207, col=col, parent=parent, mat=leaf_mat
    ))

    return petioles, leaves


# ==============================================================================
# 32 INDIVIDUALLY MODELLED SOLID ROSE PETALS (0 INTERSECTIONS, ROSEBUD CROWN)
# ==============================================================================

def build_rose_petals(col, parent, mat, flower_origin, flower_rot):
    """
    Build 32 individually sculpted solid quad petals across 4 spiral rings:
    - Central Ring: 6 petals  (L: 3.0-3.8 cm, W: 1.5-2.0 cm, T: 0.10-0.16 cm)
    - Inner Ring:   8 petals  (L: 4.0-5.0 cm, W: 2.0-2.8 cm, T: 0.09-0.14 cm)
    - Middle Ring:  10 petals (L: 5.0-6.5 cm, W: 3.0-3.8 cm, T: 0.08-0.13 cm)
    - Outer Ring:   8 petals  (L: 6.0-7.5 cm, W: 3.5-4.5 cm, T: 0.08-0.12 cm)
    Strict monotonic radial shells guarantee zero petal-to-petal intersection.
    """
    rng = random.Random(42)
    golden_angle = math.radians(137.507764)

    # Strict radial progression across every petal k within every ring!
    rings_spec = [
        # name, count, L_rng, W_rng, T_rng, r0_rng, rb_rng, rt_rng, z0_rng, zt_rng, wrap_rng, ref_rng, cup_cm, shingle_cm, nu, nv
        ("Central", 6,  (3.25, 3.78), (1.62, 1.98), (0.102, 0.148), (0.28, 0.92), (0.58, 1.38), (0.52, 1.35), (8.35, 7.55), (11.75, 11.30), (132.0, 108.0), (0.06, 0.22), 0.08, 0.00, 12, 14),
        ("Inner",   8,  (4.20, 4.95), (2.20, 2.78), (0.092, 0.136), (1.08, 1.92), (1.58, 2.68), (1.65, 2.85), (6.75, 5.25), (11.35, 10.60), (104.0, 86.0),  (0.32, 0.65), 0.14, 0.12, 14, 16),
        ("Middle",  10, (5.25, 6.45), (3.10, 3.78), (0.084, 0.126), (2.08, 3.05), (2.95, 4.28), (3.40, 5.35), (4.30, 2.35), (10.15, 9.05),  (84.0, 68.0),   (0.70, 1.25), 0.22, 0.25, 14, 18),
        ("Outer",   8,  (6.30, 7.48), (3.70, 4.46), (0.080, 0.118), (3.22, 3.95), (4.55, 5.55), (6.65, 8.35), (1.55, 0.00), (8.55, 7.20),   (72.0, 60.0),   (1.15, 1.78), 0.28, 0.35, 16, 18),
    ]

    petals = []
    global_idx = 0

    for ring_name, count, L_rng, W_rng, T_rng, r0_rng, rb_rng, rt_rng, z0_rng, zt_rng, wrap_rng, ref_rng, cup_cm, shing_cm, nu, nv in rings_spec:
        for k in range(count):
            frac = k / max(1, count - 1)
            az = global_idx * golden_angle + rng.uniform(-0.06, 0.06)

            L = (L_rng[0] + (L_rng[1] - L_rng[0]) * frac + rng.uniform(-0.04, 0.04)) * CM
            L = max(L_rng[0] * CM, min(L_rng[1] * CM, L))

            W = (W_rng[0] + (W_rng[1] - W_rng[0]) * frac + rng.uniform(-0.04, 0.04)) * CM
            W = max(W_rng[0] * CM, min(W_rng[1] * CM, W))

            T_max = (T_rng[0] + (T_rng[1] - T_rng[0]) * (1.0 - 0.45 * frac) + rng.uniform(-0.002, 0.002)) * CM
            T_max = max(T_rng[0] * CM, min(T_rng[1] * CM, T_max))
            T_edge = max(T_rng[0] * 0.85, T_max / CM * 0.68) * CM

            # Strictly monotonic radial anchors per petal so shells never cross
            r0 = (r0_rng[0] + (r0_rng[1] - r0_rng[0]) * frac) * CM
            r_belly = (rb_rng[0] + (rb_rng[1] - rb_rng[0]) * frac) * CM
            r_top = (rt_rng[0] + (rt_rng[1] - rt_rng[0]) * frac) * CM

            z0 = (z0_rng[0] + (z0_rng[1] - z0_rng[0]) * frac) * CM
            z_top = (zt_rng[0] + (zt_rng[1] - zt_rng[0]) * frac + rng.uniform(-0.08, 0.08)) * CM

            wrap_rad = math.radians(wrap_rng[0] + (wrap_rng[1] - wrap_rng[0]) * frac + rng.uniform(-2.0, 2.0))
            reflex = (ref_rng[0] + (ref_rng[1] - ref_rng[0]) * frac + rng.uniform(-0.04, 0.04)) * CM

            asym = rng.uniform(-0.06, 0.06)
            wave_freq = rng.choice([2.0, 3.0])
            wave_amp = rng.uniform(0.05, 0.12) * CM * (1.0 if ring_name in ("Middle", "Outer") else 0.20)
            wave_phase = rng.uniform(0.0, math.pi)
            cleft_amp = rng.uniform(-0.06, 0.08) * CM if ring_name == "Central" else rng.uniform(-0.10, 0.16) * CM

            mid_pts = [[None] * (nu + 1) for _ in range(nv + 1)]
            half_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]

            rot_az = Matrix.Rotation(az, 3, 'Z')

            for iv in range(nv + 1):
                v = iv / nv

                if v < 0.22:
                    w_v = 0.28 + 0.72 * math.sin((v / 0.22) * math.pi * 0.5)
                elif v < 0.78:
                    w_v = 1.0 + 0.08 * math.sin(((v - 0.22) / 0.56) * math.pi)
                else:
                    t_top = (v - 0.78) / 0.22
                    # Broader rounded rose petal rim (especially on Central/Inner)
                    w_v = math.cos(t_top * math.pi * (0.32 if ring_name == "Central" else 0.40))

                #Note: outer ring base r0 tucks smoothly toward receptacle while belly swells cleanly
                r0_eff = r0 * (0.36 if ring_name == "Outer" else (0.52 if ring_name == "Middle" else (0.70 if ring_name == "Inner" else 1.0)))
                b0 = Vector((r0_eff, 0.0, z0))
                b1 = Vector((r_belly, 0.0, z0 + (z_top - z0) * 0.22))
                b2 = Vector((r_top * 0.88 + r_belly * 0.12, 0.0, z0 + (z_top - z0) * 0.78))
                b3 = Vector((r_top, 0.0, z_top))
                spine = cubic_bezier(b0, b1, b2, b3, v)

                reflex_v = reflex * (max(0.0, (v - 0.66) / 0.34) ** 1.8)
                wrap_v = wrap_rad * (0.45 + 0.55 * w_v)

                for iu in range(nu + 1):
                    u = (iu / nu) * 2.0 - 1.0
                    u_eff = u + asym * 0.12 * (1.0 - u * u) * v
                    theta_local = u_eff * wrap_v * 0.5

                    cup_bulge = cup_cm * CM * (1.0 - u * u) * math.sin(math.pi * v)
                    lip_u = 1.0 - 0.52 * (u ** 2)
                    r_pos = spine.x + cup_bulge + reflex_v * lip_u
                    r_pos += shing_cm * CM * u * (0.25 + 0.75 * v) * 0.12

                    z_wave = wave_amp * math.sin(wave_freq * math.pi * u * 0.5 + wave_phase) * (v ** 2.0)
                    z_apex = cleft_amp * (math.exp(-(u / 0.26) ** 2)) * (v ** 2.8)
                    z_pos = spine.z - reflex_v * 0.30 * lip_u + z_wave + z_apex

                    x_loc = r_pos * math.cos(theta_local)
                    y_loc = r_pos * math.sin(theta_local)
                    mid_pts[iv][iu] = flower_origin + flower_rot @ (rot_az @ Vector((x_loc, y_loc, z_pos)))

                    thick_factor = (1.0 - 0.36 * (v ** 1.4)) * (1.0 - 0.24 * (u ** 2))
                    t_cur = T_edge + (T_max - T_edge) * thick_factor
                    half_t[iv][iu] = 0.5 * t_cur

            normals = compute_grid_normals(mid_pts, nu, nv)
            obj = build_solid_sheet_mesh(
                f"GEO-Rose_Petal_{global_idx+1:02d}_{ring_name}",
                mid_pts, normals, half_t, nu, nv, mat, col, parent, sub_levels=1
            )
            petals.append((ring_name, obj, L / CM, W / CM, T_max / CM))
            global_idx += 1

    return petals


# ==============================================================================
# BUILD & COMPREHENSIVE AUDIT
# ==============================================================================

clear_existing_rose()

col = bpy.data.collections.new("Rose_Hero")
bpy.context.scene.collection.children.link(col)

root = bpy.data.objects.new("GEO-Rose_Root", None)
root.empty_display_type = 'PLAIN_AXES'
root.empty_display_size = 0.05
col.objects.link(root)

mats = create_preview_glass_materials()

stem_obj = build_stem(col, root, mats["stem"])

flower_origin = stem_point(1.0) + stem_tangent(1.0) * (0.75 * CM)
tang_top = stem_tangent(1.0)
flower_rot = tang_top.to_track_quat('Z', 'Y').to_matrix()

receptacles = build_receptacle(col, root, mats["stem"], mats["petal"], flower_origin, flower_rot)
sepals = build_sepals(col, root, mats["stem"], flower_origin, flower_rot)
thorns = build_thorns(col, root, mats["stem"])
petioles, leaves = build_leaves_and_petioles(col, root, mats["stem"], mats["leaf"])
petals = build_rose_petals(col, root, mats["petal"], flower_origin, flower_rot)

bpy.context.view_layer.update()
depsgraph = bpy.context.evaluated_depsgraph_get()

def eval_bbox_world(objs):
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

all_mesh_objs = [o for o in col.objects if o.type == 'MESH']
petal_objs = [p[1] for p in petals]

(rx0, rx1), (ry0, ry1), (rz0, rz1) = eval_bbox_world(all_mesh_objs)
(fx0, fx1), (fy0, fy1), (fz0, fz1) = eval_bbox_world(petal_objs)
(lx0, lx1), (ly0, ly1), (lz0, lz1) = eval_bbox_world(leaves + petioles)
(sx0, sx1), (sy0, sy1), (sz0, sz1) = eval_bbox_world([stem_obj])

# Topology + BVH Intersection Audit
total_base_verts = 0
total_base_faces = 0
total_eval_verts = 0
total_eval_tris = 0
ngon_objs = []
non_manifold_objs = []
missing_uv_objs = []
missing_mat_objs = []

for o in all_mesh_objs:
    bm_chk = bmesh.new()
    bm_chk.from_mesh(o.data)
    total_base_verts += len(bm_chk.verts)
    total_base_faces += len(bm_chk.faces)
    if any(len(f.verts) > 4 for f in bm_chk.faces):
        ngon_objs.append(o.name)
    if any(not e.is_manifold for e in bm_chk.edges):
        non_manifold_objs.append(o.name)
    bm_chk.free()

    if len(o.data.uv_layers) == 0:
        missing_uv_objs.append(o.name)
    if len(o.data.materials) == 0 or o.data.materials[0] is None:
        missing_mat_objs.append(o.name)

    eo = o.evaluated_get(depsgraph)
    me = eo.to_mesh()
    me.calc_loop_triangles()
    total_eval_verts += len(me.vertices)
    total_eval_tris += len(me.loop_triangles)
    eo.to_mesh_clear()

# BVH overlap check on petals and leaves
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

mat_counts = {}
for o in all_mesh_objs:
    mname = o.data.materials[0].name if o.data.materials and o.data.materials[0] else "NONE"
    mat_counts[mname] = mat_counts.get(mname, 0) + 1

result = {
    "total_mesh_objects": len(all_mesh_objs),
    "petal_count": len(petals),
    "leaf_count": len(leaves),
    "sepal_count": len(sepals),
    "thorn_count": len(thorns),
    "petiole_count": len(petioles),
    "dimensions_cm": {
        "total_rose_height_z": round((rz1 - rz0) / CM, 2),
        "total_x_span": round((rx1 - rx0) / CM, 2),
        "total_y_span": round((ry1 - ry0) / CM, 2),
        "flower_diameter_x": round((fx1 - fx0) / CM, 2),
        "flower_diameter_y": round((fy1 - fy0) / CM, 2),
        "flower_height_z": round((fz1 - fz0) / CM, 2),
        "leaf_span_x": round((lx1 - lx0) / CM, 2),
        "leaf_span_y": round((ly1 - ly0) / CM, 2),
        "stem_z_span": round((sz1 - sz0) / CM, 2),
    },
    "topology": {
        "base_vertices": total_base_verts,
        "base_faces": total_base_faces,
        "eval_vertices": total_eval_verts,
        "eval_triangles": total_eval_tris,
        "ngon_objects": ngon_objs,
        "non_manifold_objects": non_manifold_objs,
        "missing_uv_objects": missing_uv_objs,
        "missing_mat_objects": missing_mat_objs,
        "petal_overlap_pairs": petal_overlaps,
        "leaf_overlap_pairs": leaf_overlaps,
    },
    "materials": mat_counts,
}
