import bpy
import bmesh
import json
import math
import os
import random
import shutil
import time
from mathutils import Vector, Matrix, Euler

# ==============================================================================
# HOLOGRAPHIC RUBY ROSE — MASTER PRODUCTION SPECIFICATION (v5)
# Authoritative 250 mm Blown-Glass Ruby Crystal Rose Sculpture
# Metric metres (MM = 0.001) in Blender 5.3.1 -> Single 100x scale for UE5 cm FBX
# Outputs:
#   - D:\art work\rose\rose_master_v5.blend
#   - D:\art work\rose\exports\v5_master\HolographicRubyRose_MasterV5.glb
#   - D:\art work\rose\exports\v5_master\rose_v5_metadata.json
#   - D:\art work\rose\exports\v5_master\SM_V5_*.fbx & petals\SM_V5_Petal_01..22.fbx
#   - D:\art work\rose\renders\v5_master\01..15.png (AgX Cycles OPTIX + CPU OIDN)
# ==============================================================================

MM = 0.001
M_TO_CM = 100.0

OUT_BLEND = r"D:\art work\rose\rose_master_v5.blend"
EXPORT_DIR = r"D:\art work\rose\exports\v5_master"
PETAL_DIR = os.path.join(EXPORT_DIR, "petals")
WEB_MODELS = r"D:\art work\rose\web\public\models"
RENDER_DIR = r"D:\art work\rose\renders\v5_master"
for d in (EXPORT_DIR, PETAL_DIR, WEB_MODELS, RENDER_DIR):
    os.makedirs(d, exist_ok=True)


def hex_lin(hex_str):
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def smoothstep01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def damped_open(frame, f_start, f_end, overshoot=0.045):
    if frame <= f_start:
        return 0.0
    if frame >= f_end:
        t_over = (frame - f_end) / 24.0
        if t_over > 1.8:
            return 1.0
        return 1.0 + overshoot * math.exp(-3.4 * t_over) * math.sin(math.pi * 2.1 * t_over)
    t = (frame - f_start) / max(1.0, f_end - f_start)
    return 1.0 - (1.0 - smoothstep01(t)) ** 1.32


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


# ==============================================================================
# §5 PHYSICALLY BASED MATERIAL LIBRARY (ALL 8 REQUIRED MATERIALS!)
# ==============================================================================
def make_glass_mat(name, base_hex, vol_hex, vol_density, ior=1.54, rough=0.022, rim_hex="#FFE3E8", rim_emit=0.18, trans=0.97, disp_coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (760, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (380, 0)
    bsdf.inputs["Base Color"].default_value = hex_lin(base_hex)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Transmission Weight"].default_value = trans
    bsdf.inputs["Specular IOR Level"].default_value = 0.90
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.009
    bsdf.inputs["Coat IOR"].default_value = min(1.58, ior + 0.02)

    # Subtle micro-scratch roughness variation (0.015 - 0.045, keeps outer lips polished!)
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-600, -80)
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.location = (-380, -80)
    ns.inputs["Scale"].default_value = 65.0
    ns.inputs["Detail"].default_value = 4.0
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.location = (-160, -80)
    mr.inputs["To Min"].default_value = max(0.010, rough - 0.007)
    mr.inputs["To Max"].default_value = rough + 0.015
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # Delicate Fresnel grazing rim highlight (crystal white-pink, zero fake neon!)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-440, -280)
    lw.inputs["Blend"].default_value = 0.28
    cr = nt.nodes.new("ShaderNodeValToRGB"); cr.location = (-180, -280)
    cr.color_ramp.elements[0].position = 0.62
    cr.color_ramp.elements[0].color = hex_lin("#000000")
    cr.color_ramp.elements[1].position = 0.97
    cr.color_ramp.elements[1].color = hex_lin(rim_hex)
    nt.links.new(lw.outputs["Fresnel"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = rim_emit

    # Optional restrained thin-film tint hint (~Abbe 50 feel)
    if disp_coat > 0 and "Coat Tint" in bsdf.inputs:
        bsdf.inputs["Coat Tint"].default_value = hex_lin("#FFF2F8")

    # Beer-Lambert depth-dependent volume absorption: T(d) = exp(-sigma_a * d)
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol.location = (380, -320)
    vol.inputs["Color"].default_value = hex_lin(vol_hex)
    vol.inputs["Density"].default_value = vol_density

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return m


def build_materials():
    mats = {
        "M_Inner_Crimson_Crystal": make_glass_mat("M_Inner_Crimson_Crystal", "#6E0622", "#4B0013", 180.0, ior=1.55, rough=0.024, rim_hex="#FFB5C4", rim_emit=0.22),
        "M_Ruby_Glass_Petal":      make_glass_mat("M_Ruby_Glass_Petal",      "#960628", "#6E001C", 115.0, ior=1.54, rough=0.020, rim_hex="#FFE3E8", rim_emit=0.26, disp_coat=1.0),
        "M_Outer_Clear_Crystal":   make_glass_mat("M_Outer_Clear_Crystal",   "#DF4A72", "#A8143A", 58.0,  ior=1.56, rough=0.015, rim_hex="#FFF9FF", rim_emit=0.32, disp_coat=1.0),
        "M_Emerald_Glass_Stem":    make_glass_mat("M_Emerald_Glass_Stem",    "#2B5038", "#152B1E", 95.0,  ior=1.52, rough=0.032, rim_hex="#C7DEC9", rim_emit=0.08, trans=0.78),
        "M_Crystal_Leaf":          make_glass_mat("M_Crystal_Leaf",          "#5B8062", "#1E3A28", 68.0,  ior=1.52, rough=0.028, rim_hex="#D8EAD9", rim_emit=0.10, trans=0.86),
        "M_Crystal_Thorn":         make_glass_mat("M_Crystal_Thorn",         "#3B242B", "#260812", 120.0, ior=1.52, rough=0.024, rim_hex="#EED0D6", rim_emit=0.12, trans=0.72),
        "M_Glass_Sepal":           make_glass_mat("M_Glass_Sepal",           "#2F553C", "#162C20", 85.0,  ior=1.52, rough=0.026, rim_hex="#CBE0CD", rim_emit=0.10, trans=0.82),
    }

    # M_Obsidian_Mirror (§8): #050508, Metallic 0, Roughness 0.045-0.068, Clearcoat 1.0
    mo = bpy.data.materials.new("M_Obsidian_Mirror")
    mo.use_nodes = True
    nt = mo.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (220, 0)
    bsdf.inputs["Base Color"].default_value = hex_lin("#050508")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.90
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-520, -100)
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.location = (-300, -100)
    ns.inputs["Scale"].default_value = 28.0
    ns.inputs["Detail"].default_value = 3.0
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.location = (-80, -100)
    mr.inputs["To Min"].default_value = 0.042
    mr.inputs["To Max"].default_value = 0.066
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["M_Obsidian_Mirror"] = mo

    # Wispy pink-crimson projected caustic glow decal on mirror disc
    mc = bpy.data.materials.new("M_Rose_Caustics")
    mc.use_nodes = True
    nt = mc.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (800, 0)
    transp = nt.nodes.new("ShaderNodeBsdfTransparent"); transp.location = (260, 120)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (260, -80)
    em.inputs["Strength"].default_value = 1.9
    mix = nt.nodes.new("ShaderNodeMixShader"); mix.location = (560, 0)

    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-860, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-660, 140)
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    # Radial distance mask (r = length(xy) / 0.135)
    vm = nt.nodes.new("ShaderNodeVectorMath"); vm.operation = 'LENGTH'; vm.location = (-640, -120)
    nt.links.new(tc.outputs["Object"], vm.inputs[0])
    rad_mr = nt.nodes.new("ShaderNodeMapRange"); rad_mr.location = (-400, -120)
    rad_mr.inputs["From Min"].default_value = 0.015
    rad_mr.inputs["From Max"].default_value = 0.135
    rad_mr.inputs["To Min"].default_value = 1.0
    rad_mr.inputs["To Max"].default_value = 0.0
    rad_mr.clamp = True
    nt.links.new(vm.outputs["Value"], rad_mr.inputs["Value"])

    # Delicate Voronoi caustic filaments
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = 'DISTANCE_TO_EDGE'; vor.location = (-440, 120)
    vor.inputs["Scale"].default_value = 22.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (-180, 120)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = hex_lin("#FFC8DA")
    ramp.color_ramp.elements[1].position = 0.22
    ramp.color_ramp.elements[1].color = hex_lin("#000000")
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])

    mult_col = nt.nodes.new("ShaderNodeVectorMath"); mult_col.operation = 'SCALE'; mult_col.location = (60, -80)
    nt.links.new(ramp.outputs["Color"], mult_col.inputs[0])
    nt.links.new(rad_mr.outputs["Result"], mult_col.inputs["Scale"])
    nt.links.new(mult_col.outputs["Vector"], em.inputs["Color"])

    mult_a = nt.nodes.new("ShaderNodeMath"); mult_a.operation = 'MULTIPLY'; mult_a.location = (60, 160)
    nt.links.new(ramp.outputs["Color"], mult_a.inputs[0])
    nt.links.new(rad_mr.outputs["Result"], mult_a.inputs[1])
    nt.links.new(mult_a.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["M_Rose_Caustics"] = mc
    return mats


# ==============================================================================
# §4.1-4.2 CLOSED WATERTIGHT BLOWN-GLASS PETAL WITH BULBOUS THICKENED LIP
# ==============================================================================
def build_watertight_petal_mesh(name, length_m, width_m, cup_depth_m, flare_out_m, recurve_m, body_thick_m, lip_thick_m, wave_amp_m, asym_skew, seed):
    """
    Constructs a 100% closed watertight manifold blown-glass petal shell:
    - Local +X radially outward, +Y hinge tangent, +Z upward
    - Front surface + Back surface + smooth rounded rim-bridge loop (ZERO open edges!)
    - Body thickness: 1.2 - 2.0 mm tapering smoothly into 2.5 - 4.0 mm bulbous blown-glass lip!
    """
    nu = 12  # lateral segments
    nv = 11  # height segments
    rng = random.Random(seed)
    wave_phase = rng.uniform(0.0, math.tau)

    def mid_point_and_thick(un, vn):
        # un in [-1, 1], vn in [0, 1]
        # Classic rose petal heart/obovate silhouette
        w_env = math.sin(min(1.0, vn ** 0.62) * math.pi * 0.90) * (0.28 + 0.72 * (vn ** 0.42))
        y = un * (width_m * 0.5) * w_env + asym_skew * (vn ** 1.3) * width_m * 0.08
        # Slight notch / soft heart dip at top center
        top_dip = -0.045 * length_m * math.exp(-((un * 3.1) ** 2)) * (vn ** 3.0)
        z = vn * length_m + top_dip
        # Organic cupping inward + outward flare + upper rim recurve + gentle wave
        x_cup = -cup_depth_m * (1.0 - un * un) * math.sin(vn * math.pi * 0.95)
        x_flare = flare_out_m * (vn ** 1.55)
        x_recurve = recurve_m * max(0.0, (vn - 0.66) / 0.34) ** 1.85
        x_wave = wave_amp_m * math.sin(un * 3.4 + wave_phase) * (vn ** 2.1)
        x = x_flare + x_cup + x_recurve + x_wave

        # Blown-glass thickness: 1.2-2.0 mm body swelling smoothly to 2.5-4.0 mm bulbous rim lip!
        edge_dist = max(0.0, (vn - 0.72) / 0.28)
        side_dist = max(0.0, (abs(un) - 0.70) / 0.30) * max(0.0, (vn - 0.22) / 0.78)
        lip_k = smoothstep01(max(edge_dist, side_dist * 0.85))
        half_t = 0.5 * (body_thick_m * (1.0 - lip_k) + lip_thick_m * lip_k)
        return Vector((x, y, z)), half_t

    bm = bmesh.new()
    # Compute midpoint grid & normals
    grid_p = [[None] * (nu + 1) for _ in range(nv + 1)]
    grid_t = [[0.0] * (nu + 1) for _ in range(nv + 1)]
    for iv in range(nv + 1):
        vn = iv / nv
        for iu in range(nu + 1):
            un = -1.0 + 2.0 * iu / nu
            p, ht = mid_point_and_thick(un, vn)
            grid_p[iv][iu] = p
            grid_t[iv][iu] = ht

    grid_n = [[Vector((1, 0, 0))] * (nu + 1) for _ in range(nv + 1)]
    for iv in range(nv + 1):
        for iu in range(nu + 1):
            p_l = grid_p[iv][max(0, iu - 1)]
            p_r = grid_p[iv][min(nu, iu + 1)]
            p_d = grid_p[max(0, iv - 1)][iu]
            p_u = grid_p[min(nv, iv + 1)][iu]
            n = (p_r - p_l).cross(p_u - p_d)
            if n.length < 1e-9:
                n = Vector((1, 0, 0))
            else:
                n.normalize()
            # Ensure outward radial orientation
            if n.x < 0:
                n = -n
            grid_n[iv][iu] = n

    # Outer & inner vertex grids
    v_out = [[bm.verts.new(grid_p[iv][iu] + grid_n[iv][iu] * grid_t[iv][iu]) for iu in range(nu + 1)] for iv in range(nv + 1)]
    v_in  = [[bm.verts.new(grid_p[iv][iu] - grid_n[iv][iu] * grid_t[iv][iu]) for iu in range(nu + 1)] for iv in range(nv + 1)]

    # Front & Back faces
    for iv in range(nv):
        for iu in range(nu):
            bm.faces.new((v_out[iv][iu], v_out[iv][iu + 1], v_out[iv + 1][iu + 1], v_out[iv + 1][iu]))
            bm.faces.new((v_in[iv][iu], v_in[iv + 1][iu], v_in[iv + 1][iu + 1], v_in[iv][iu + 1]))

    # Smooth bulbous rounded rim bridge loop around the entire perimeter!
    # Perimeter order (CCW looking from +X): bottom -> right -> top -> left
    perim_idx = []
    for iu in range(nu):
        perim_idx.append((0, iu))
    for iv in range(nv):
        perim_idx.append((iv, nu))
    for iu in range(nu, 0, -1):
        perim_idx.append((nv, iu))
    for iv in range(nv, 0, -1):
        perim_idx.append((iv, 0))

    # Build rounded mid-lip ring inflated outward for true bulbous blown-glass rim highlight!
    v_lip = []
    for iv, iu in perim_idx:
        p = grid_p[iv][iu]
        ht = grid_t[iv][iu]
        # Outward rim tangent estimate away from center of petal
        center = Vector((p.x, 0.0, 0.45 * length_m))
        d_rim = (p - center)
        d_rim.x = 0.0
        if d_rim.length < 1e-6:
            d_rim = Vector((0.0, 0.0, -1.0 if iv == 0 else 1.0))
        else:
            d_rim.normalize()
        # Extra 0.85 * ht outward bulge makes the lip beautifully rounded & bulbous!
        v_lip.append(bm.verts.new(p + d_rim * (ht * 0.92)))

    np_cnt = len(perim_idx)
    for k in range(np_cnt):
        kn = (k + 1) % np_cnt
        iv0, iu0 = perim_idx[k]
        iv1, iu1 = perim_idx[kn]
        bm.faces.new((v_out[iv0][iu0], v_lip[k], v_lip[kn], v_out[iv1][iu1]))
        bm.faces.new((v_lip[k], v_in[iv0][iu0], v_in[iv1][iu1], v_lip[kn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    nm_edges = sum(1 for e in bm.edges if not e.is_manifold)
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.update()
    return me, nm_edges


# ==============================================================================
# §4.5-4.7 STEM (145 mm, 6.0->4.8 mm, 40 deg cut), CALYX, 5 SEPALS, 5 THORNS, 6 LEAFLETS
# ==============================================================================
def stem_point(t):
    """Subtle S-curve swept stem from z=0 (cut tip) to z=145 mm (receptacle base)."""
    z = t * 145.0 * MM
    x = (math.sin(t * math.pi * 1.45) * 7.2 - 1.5 * t) * MM
    y = (math.cos(t * math.pi * 1.15) - 1.0) * 2.4 * MM
    return Vector((x, y, z))


def stem_tangent(t):
    eps = 0.005
    p0 = stem_point(max(0.0, t - eps))
    p1 = stem_point(min(1.0, t + eps))
    return (p1 - p0).normalized()


def stem_radius(t):
    # Lower 4.8 mm dia (r=2.4 mm) -> upper 6.0 mm dia (r=3.0 mm)
    return (2.4 + 0.6 * t) * MM


def build_stem_mesh():
    bm = bmesh.new()
    segs = 22
    ring_n = 16
    rings = []
    cut_angle = math.radians(40.0)  # §4.5: bevelled 35-45 deg angled lower cut!
    for i in range(segs + 1):
        t = i / segs
        c = stem_point(t)
        tang = stem_tangent(t)
        ref = Vector((0, 1, 0)) if abs(tang.y) < 0.9 else Vector((1, 0, 0))
        u = tang.cross(ref).normalized()
        v = u.cross(tang).normalized()
        r = stem_radius(t)
        ring = []
        for k in range(ring_n):
            a = k / ring_n * math.tau
            # Slight organic cross-section irregularity
            r_org = r * (1.0 + 0.04 * math.sin(a * 3.0 + t * 5.0))
            pt = c + (u * math.cos(a) + v * math.sin(a)) * r_org
            if i == 0:
                # 40 degree angled botanical stem cut
                pt.z += (pt.x - c.x) * math.tan(cut_angle)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for i in range(segs):
        for k in range(ring_n):
            kn = (k + 1) % ring_n
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))

    # Cap bottom angled cut cleanly with bevel inset + cap top
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("GEO-V5_Stem_Mesh")
    bm.to_mesh(me); bm.free()
    return me


def build_receptacle_mesh():
    """Swollen urn-shaped calyx receptacle sitting naturally atop stem (z=142..156 mm)."""
    bm = bmesh.new()
    base = stem_point(1.0)
    ring_n = 20
    profile = [
        (-3.0, 2.9), (0.0, 3.3), (3.5, 5.8), (7.5, 8.6), (11.5, 9.8), (14.5, 8.2), (16.0, 4.6)
    ]
    rings = []
    for dz_mm, r_mm in profile:
        ring = []
        for k in range(ring_n):
            a = k / ring_n * math.tau
            ring.append(bm.verts.new(Vector((base.x + math.cos(a) * r_mm * MM, base.y + math.sin(a) * r_mm * MM, base.z + dz_mm * MM))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(ring_n):
            kn = (k + 1) % ring_n
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("GEO-V5_Receptacle_Mesh")
    bm.to_mesh(me); bm.free()
    return me


def build_sepal_mesh(name, length_mm, width_mm, seed):
    """Downward-curving tapered solid glass sepal (35-45 mm L x 10-14 mm W)."""
    rng = random.Random(seed)
    nu, nv = 6, 10
    bm = bmesh.new()
    v_top = []
    v_bot = []
    for iv in range(nv + 1):
        vn = iv / nv
        w = width_mm * MM * math.sin(min(1.0, (1.0 - vn) * 1.15) * math.pi * 0.5) * (0.14 + 0.86 * (1.0 - vn ** 0.72))
        x = vn * length_mm * MM * 0.88
        z = - (vn ** 1.45) * length_mm * MM * 0.58 + rng.uniform(-0.2, 0.2) * MM * vn
        t_half = (1.15 * (1.0 - vn * 0.72)) * MM
        row_t, row_b = [], []
        for iu in range(nu + 1):
            un = -1.0 + 2.0 * iu / nu
            y = un * w * 0.5
            arch = (1.0 - un * un) * 0.8 * MM
            row_t.append(bm.verts.new(Vector((x, y, z + arch + t_half))))
            row_b.append(bm.verts.new(Vector((x, y, z + arch - t_half))))
        v_top.append(row_t)
        v_bot.append(row_b)

    for iv in range(nv):
        for iu in range(nu):
            bm.faces.new((v_top[iv][iu], v_top[iv][iu + 1], v_top[iv + 1][iu + 1], v_top[iv + 1][iu]))
            bm.faces.new((v_bot[iv][iu], v_bot[iv + 1][iu], v_bot[iv + 1][iu + 1], v_bot[iv][iu + 1]))
    # Stitch edges watertight
    for iu in range(nu):
        bm.faces.new((v_top[0][iu], v_bot[0][iu], v_bot[0][iu + 1], v_top[0][iu + 1]))
        bm.faces.new((v_top[nv][iu], v_top[nv][iu + 1], v_bot[nv][iu + 1], v_bot[nv][iu]))
    for iv in range(nv):
        bm.faces.new((v_top[iv][0], v_top[iv + 1][0], v_bot[iv + 1][0], v_bot[iv][0]))
        bm.faces.new((v_top[iv][nu], v_bot[iv][nu], v_bot[iv + 1][nu], v_top[iv + 1][nu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    return me


def build_thorn_mesh(name, length_mm, base_dia_mm):
    """Recurved conical prickle thorn (6-10 mm L, 4-5 mm base dia, flared root)."""
    bm = bmesh.new()
    segs = 7
    ring_n = 10
    rings = []
    for i in range(segs + 1):
        u = i / segs
        r = (base_dia_mm * 0.5) * MM * ((1.0 - u) ** 1.35) * (1.28 if i == 0 else 1.0)
        r = max(0.08 * MM, r)
        x = u * length_mm * MM
        z = -(u ** 1.85) * length_mm * MM * 0.36  # classic downward recurve!
        ring = []
        for k in range(ring_n):
            a = k / ring_n * math.tau
            rx = 1.45 if i == 0 else 1.0  # flared elliptical attachment root
            ring.append(bm.verts.new(Vector((x, math.cos(a) * r, z + math.sin(a) * r * rx))))
        rings.append(ring)
    for i in range(segs):
        for k in range(ring_n):
            kn = (k + 1) % ring_n
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    return me


def build_leaflet_mesh(name, length_mm, width_mm):
    """
    §4.7: Serrated crystal leaflet with ACTUAL 3D sculpted geometric central midrib
    and pinnate secondary veins (0.45-0.55 mm ridge height catching grazing light!).
    """
    nu, nv = 12, 16
    bm = bmesh.new()
    v_top, v_bot = [], []
    for iv in range(nv + 1):
        vn = iv / nv
        # Ovate silhouette + crisp botanical serrations along margins!
        base_w = math.sin(min(1.0, vn ** 0.72) * math.pi)
        serration = 1.0 + 0.085 * math.sin(vn * 12.0 * math.pi) * math.sin(vn * math.pi)
        w = width_mm * MM * base_w * serration
        x = vn * length_mm * MM
        droop_z = -math.sin(vn * math.pi * 0.75) * 4.2 * MM
        row_t, row_b = [], []
        for iu in range(nu + 1):
            un = -1.0 + 2.0 * iu / nu
            y = un * w * 0.5
            # Gentle upward fold along midrib
            v_fold = abs(un) * 2.2 * MM * math.sin(vn * math.pi)
            # ACTUAL 3D midrib ridge (0.55 mm height!) + pinnate secondary veins (0.42 mm height!)
            midrib = 0.55 * MM * math.exp(-((un * 6.5) ** 2)) * (1.0 - 0.55 * vn)
            vein_phase = (vn * 7.0 - abs(un) * 2.6) * math.pi
            pinnate = 0.42 * MM * max(0.0, math.sin(vein_phase)) ** 4.0 * math.sin(vn * math.pi) * (1.0 - 0.4 * abs(un))
            z = droop_z + v_fold
            t_half = 0.55 * MM
            row_t.append(bm.verts.new(Vector((x, y, z + t_half + midrib + pinnate))))
            row_b.append(bm.verts.new(Vector((x, y, z - t_half))))
        v_top.append(row_t)
        v_bot.append(row_b)

    for iv in range(nv):
        for iu in range(nu):
            bm.faces.new((v_top[iv][iu], v_top[iv][iu + 1], v_top[iv + 1][iu + 1], v_top[iv + 1][iu]))
            bm.faces.new((v_bot[iv][iu], v_bot[iv + 1][iu], v_bot[iv + 1][iu + 1], v_bot[iv][iu + 1]))
    for iu in range(nu):
        bm.faces.new((v_top[0][iu], v_bot[0][iu], v_bot[0][iu + 1], v_top[0][iu + 1]))
        bm.faces.new((v_top[nv][iu], v_top[nv][iu + 1], v_bot[nv][iu + 1], v_bot[nv][iu]))
    for iv in range(nv):
        bm.faces.new((v_top[iv][0], v_top[iv + 1][0], v_bot[iv + 1][0], v_bot[iv][0]))
        bm.faces.new((v_top[iv][nu], v_bot[iv][nu], v_bot[iv + 1][nu], v_top[iv + 1][nu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    return me


def build_petiole_mesh(name, length_mm, dia_mm):
    bm = bmesh.new()
    segs = 8; rn = 8; r = dia_mm * 0.5 * MM
    rings = []
    for i in range(segs + 1):
        u = i / segs
        c = Vector((u * length_mm * MM, 0.0, math.sin(u * math.pi) * 2.5 * MM - u * 4.0 * MM))
        rings.append([bm.verts.new(c + Vector((0, math.cos(k / rn * math.tau) * r, math.sin(k / rn * math.tau) * r))) for k in range(rn)])
    for i in range(segs):
        for k in range(rn):
            kn = (k + 1) % rn
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    return me


# ==============================================================================
# §3 & §8: 360 mm x 10 mm BEVELLED OBSIDIAN MIRROR DISC
# ==============================================================================
def build_mirror_disc(mats):
    ecol = ensure_col("Mirror_Environment")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=96, radius1=180.0 * MM, radius2=180.0 * MM, depth=10.0 * MM)
    # Place top surface cleanly at Z = 0.0 (disc spans Z = -10..0 mm)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, -5.0 * MM))
    top_bottom_edges = [e for e in bm.edges if len(e.link_faces) == 2 and abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.2]
    bmesh.ops.bevel(bm, geom=top_bottom_edges, offset=2.5 * MM, segments=3, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("GEO-V5_MirrorDisc_Mesh")
    bm.to_mesh(me); bm.free()
    disc = bpy.data.objects.new("SM_V5_MirrorDisc", me)
    disc.data.materials.append(mats["M_Obsidian_Mirror"])
    ecol.objects.link(disc)

    # Wispy pink-crimson projected caustic sheet at Z = +0.2 mm
    bm_c = bmesh.new()
    bmesh.ops.create_grid(bm_c, x_segments=1, y_segments=1, size=0.145)
    me_c = bpy.data.meshes.new("GEO-V5_CausticDecal_Mesh")
    bm_c.to_mesh(me_c); bm_c.free()
    caustic = bpy.data.objects.new("FX_V5_PinkCaustics", me_c)
    caustic.location = Vector((0.0, 0.0, 0.0002))
    caustic.data.materials.append(mats["M_Rose_Caustics"])
    ecol.objects.link(caustic)
    return disc, caustic


# ==============================================================================
# BUILD COMPLETE AUTHORITATIVE 250 mm SCULPTURE
# ==============================================================================
def build_sculpture(mats):
    rcol = ensure_col("Rose_Master_V5")
    root = bpy.data.objects.new("GEO-V5_RoseRoot", None)
    rcol.objects.link(root)

    # Stem & Calyx receptacle
    stem_me = build_stem_mesh()
    stem_me.materials.append(mats["M_Emerald_Glass_Stem"])
    stem_obj = bpy.data.objects.new("GEO-V5_Stem", stem_me)
    stem_obj.parent = root
    rcol.objects.link(stem_obj)

    rec_me = build_receptacle_mesh()
    rec_me.materials.append(mats["M_Emerald_Glass_Stem"])
    rec_obj = bpy.data.objects.new("GEO-V5_Receptacle", rec_me)
    rec_obj.parent = root
    rcol.objects.link(rec_obj)

    top_stem = stem_point(1.0)
    bloom_base = top_stem + Vector((0.0, 0.0, 12.0 * MM))

    # 5 Individual pointed sepals (35-45 mm L x 10-14 mm W)
    sep_objs = []
    for i in range(5):
        ang = i * (math.tau / 5.0) + 0.18
        sme = build_sepal_mesh(f"GEO-V5_Sepal_{i+1:02d}", 38.0 + (i % 3) * 3.0, 11.2 + (i % 2) * 1.6, 400 + i)
        sme.materials.append(mats["M_Glass_Sepal"])
        so = bpy.data.objects.new(f"GEO-V5_Sepal_{i+1:02d}", sme)
        so.parent = root
        so.location = top_stem + Vector((math.cos(ang) * 7.2 * MM, math.sin(ang) * 7.2 * MM, 9.5 * MM))
        so.rotation_euler = (0.0, math.radians(10.0), ang)
        rcol.objects.link(so)
        sep_objs.append(so)

    # 5 Recurved conical prickle thorns (6-10 mm L, 4-5 mm base dia, non-uniform spacing)
    thorn_specs = [
        (0.18, 0.35,  8.5, 4.6),
        (0.37, 2.55,  7.2, 4.2),
        (0.54, 4.40,  9.4, 4.8),
        (0.73, 1.35,  6.8, 4.1),
        (0.86, 3.65,  8.0, 4.4),
    ]
    thorn_objs = []
    for i, (ts, az, lm, dm) in enumerate(thorn_specs):
        p = stem_point(ts)
        rad = stem_radius(ts) * 0.85
        tme = build_thorn_mesh(f"GEO-V5_Thorn_{i+1:02d}", lm, dm)
        tme.materials.append(mats["M_Crystal_Thorn"])
        to = bpy.data.objects.new(f"GEO-V5_Thorn_{i+1:02d}", tme)
        to.parent = root
        to.location = p + Vector((math.cos(az) * rad, math.sin(az) * rad, 0.0))
        to.rotation_euler = (0.0, 0.0, az)
        rcol.objects.link(to)
        thorn_objs.append(to)

    # 2 Alternating trifoliate compound branches = 6 sculpted-vein leaflets!
    leaf_objs = []
    petiole_objs = []
    branches = [
        (0.42, math.radians(22.0),  36.0, 54.0, 31.0, 42.0, 23.0),
        (0.68, math.radians(196.0), 33.0, 51.0, 29.5, 40.0, 22.0),
    ]
    leaf_idx = 1
    for bi, (ts, az, pet_l, term_l, term_w, lat_l, lat_w) in enumerate(branches):
        bp = stem_point(ts)
        pme = build_petiole_mesh(f"GEO-V5_Petiole_{bi+1:02d}", pet_l, 2.5)
        pme.materials.append(mats["M_Emerald_Glass_Stem"])
        po = bpy.data.objects.new(f"GEO-V5_Petiole_{bi+1:02d}", pme)
        po.parent = root
        po.location = bp
        po.rotation_euler = (0.0, math.radians(-14.0), az)
        rcol.objects.link(po)
        petiole_objs.append(po)

        tip = bp + Matrix.Rotation(az, 3, 'Z') @ Vector((pet_l * MM * 0.96, 0.0, -3.5 * MM))
        # Terminal leaflet
        lme_t = build_leaflet_mesh(f"GEO-V5_Leaf_{leaf_idx:02d}_Term", term_l, term_w)
        lme_t.materials.append(mats["M_Crystal_Leaf"])
        lo_t = bpy.data.objects.new(f"GEO-V5_Leaf_{leaf_idx:02d}_Term", lme_t)
        lo_t.parent = root
        lo_t.location = tip
        lo_t.rotation_euler = (math.radians(8.0), math.radians(18.0), az)
        rcol.objects.link(lo_t)
        leaf_objs.append(lo_t)
        leaf_idx += 1

        # Two lateral leaflets
        for side in (-1, 1):
            lme_l = build_leaflet_mesh(f"GEO-V5_Leaf_{leaf_idx:02d}_Lat", lat_l, lat_w)
            lme_l.materials.append(mats["M_Crystal_Leaf"])
            lo_l = bpy.data.objects.new(f"GEO-V5_Leaf_{leaf_idx:02d}_Lat", lme_l)
            lo_l.parent = root
            lo_l.location = bp + Matrix.Rotation(az, 3, 'Z') @ Vector((pet_l * MM * 0.56, side * 3.0 * MM, -1.8 * MM))
            lo_l.rotation_euler = (math.radians(side * 12.0), math.radians(22.0), az + side * math.radians(56.0))
            rcol.objects.link(lo_l)
            leaf_objs.append(lo_l)
            leaf_idx += 1

    # 22 Individually sculpted watertight blown-glass petals (3 tiers, golden angle!)
    golden = math.radians(137.508)
    tiers = [
        # (count, mat, r_mm, len_mm, wid_mm, cup_mm, flare_mm, rec_mm, body_mm, lip_mm, wave_mm, closed_deg, fs, fe)
        (6, "M_Inner_Crimson_Crystal", 5.5,  56.0, 32.0, 11.5, 10.5,  3.0, 1.8, 3.0, 1.0, -14.0, 60,  125),
        (7, "M_Ruby_Glass_Petal",      10.5, 70.0, 46.0, 13.5, 25.0,  7.5, 1.6, 3.4, 2.2, -26.0, 110, 195),
        (9, "M_Outer_Clear_Crystal",   15.0, 82.0, 58.0, 11.0, 44.0, 13.5, 1.35, 3.8, 3.4, -40.0, 175, 285),
    ]
    petal_objs = []
    petal_meta = []
    total_nm = 0
    rng = random.Random(505)
    p_idx = 1

    for tier_i, (cnt, mat_name, r_mm, lm, wm, cm, fl, rc, bm_t, lm_t, wv, c_deg, fs, fe) in enumerate(tiers):
        for k in range(cnt):
            az = (p_idx - 1) * golden + rng.uniform(-0.08, 0.08)
            r_j = r_mm * (0.94 + 0.14 * (k / max(1, cnt - 1)))
            z_j = bloom_base.z + (tier_i * 0.0 - 0.0015 * tier_i) + rng.uniform(-1.4, 1.4) * MM
            p_len = lm * rng.uniform(0.95, 1.06)
            p_wid = wm * rng.uniform(0.94, 1.07)
            p_name = f"SM_V5_Petal_{p_idx:02d}_{['Inner','Mid','Outer'][tier_i]}"

            me, nm_cnt = build_watertight_petal_mesh(
                p_name, p_len * MM, p_wid * MM, cm * MM, fl * MM, rc * MM,
                bm_t * MM, lm_t * MM, wv * MM, rng.uniform(-0.8, 0.8), 1000 + p_idx
            )
            total_nm += nm_cnt
            me.materials.append(mats[mat_name])

            po = bpy.data.objects.new(p_name, me)
            po.parent = root
            po.matrix_parent_inverse = Matrix.Identity(4)
            pivot = Vector((bloom_base.x + math.cos(az) * r_j * MM, bloom_base.y + math.sin(az) * r_j * MM, z_j))
            po.location = pivot
            po.rotation_euler = (0.0, 0.0, az)
            rcol.objects.link(po)
            petal_objs.append(po)

            # Collect upper rim emitters on Middle & Outer guard tiers
            emitters = []
            if tier_i >= 1:
                zs_v = [v.co.z for v in me.vertices]
                zmax = max(zs_v)
                cands = [v.co.copy() for v in me.vertices if v.co.z >= zmax * 0.86]
                cands.sort(key=lambda pt: pt.y)
                for j in range(min(4, len(cands))):
                    pk = cands[int((j + 0.5) * len(cands) / 4)]
                    emitters.append([round(pk.x, 5), round(pk.y, 5), round(pk.z, 5)])

            petal_meta.append({
                "index": p_idx,
                "name": p_name,
                "ring": ["InnerCore", "Middle", "OuterGuard"][tier_i],
                "material": mat_name,
                "pivot_m": [round(pivot.x, 5), round(pivot.y, 5), round(pivot.z, 5)],
                "pivot_cm": [round(pivot.x * M_TO_CM, 4), round(pivot.y * M_TO_CM, 4), round(pivot.z * M_TO_CM, 4)],
                "yaw_rad": round(az, 5),
                "yaw_deg": round(math.degrees(az), 4),
                "closed_pitch_deg": round(c_deg + rng.uniform(-2.0, 2.0), 3),
                "f_start": round(fs + rng.uniform(-8, 10), 2),
                "f_end": round(fe + rng.uniform(-8, 10), 2),
                "non_manifold": nm_cnt,
                "edge_emitters_local_m": emitters,
            })
            p_idx += 1

    # Position root hovering 30 mm above mirror disc (Z=0), tilted 20 deg clockwise!
    root.location = Vector((0.0, 0.0, 30.0 * MM))
    root.rotation_euler = (0.0, math.radians(20.0), 0.0)

    return root, stem_obj, rec_obj, sep_objs, thorn_objs, petiole_objs, leaf_objs, petal_objs, petal_meta, total_nm


def add_bloom_shapekeys_and_animate(scene, root, petal_objs, petal_meta):
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 360  # 12 s timeline (10 s bloom + settle/float)

    for po, pm in zip(petal_objs, petal_meta):
        me = po.data
        po.shape_key_add(name="Basis", from_mix=False)
        sk = po.shape_key_add(name="BudCurl", from_mix=False)
        zs = [v.co.z for v in me.vertices]
        z0, z1 = min(zs), max(zs)
        span = max(1e-5, z1 - z0)
        curl_in = (0.012 if pm["ring"] == "InnerCore" else 0.020 if pm["ring"] == "Middle" else 0.032)
        for vi, v in enumerate(me.vertices):
            vn = max(0.0, min(1.0, (v.co.z - z0) / span))
            k = max(0.0, (vn - 0.25) / 0.75) ** 1.65
            sk.data[vi].co = Vector((v.co.x - curl_in * k, v.co.y * (1.0 - 0.25 * k), v.co.z + curl_in * 0.42 * k))

        fs, fe = pm["f_start"], pm["f_end"]
        c_rad = math.radians(pm["closed_pitch_deg"])
        yaw = pm["yaw_rad"]
        for f in sorted(set(list(range(1, 361, 8)) + [360])):
            ok = damped_open(f, fs, fe, overshoot=0.04)
            po.rotation_euler = (0.0, c_rad * (1.0 - ok), yaw)
            po.keyframe_insert("rotation_euler", frame=f)
            sk.value = max(0.0, min(1.0, 1.0 - ok * 1.02))
            sk.keyframe_insert("value", frame=f)

    # Gentle hover float (30 mm clearance +/- 5 mm @ 0.25 Hz)
    for f in sorted(set(list(range(1, 361, 8)) + [360])):
        t = (f - 1) / 30.0
        root.location = Vector((math.sin(t * 0.7) * 0.002, math.cos(t * 0.6) * 0.0018, 30.0 * MM + math.sin(t * math.tau * 0.25) * 4.5 * MM))
        root.rotation_euler = (0.0, math.radians(20.0), math.radians(6.0 * math.sin(t * 0.32)))
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)


def build_fairy_dust():
    """§10: Varied 0.1-2.0 mm crystal fairy dust & 4-point optical star glints."""
    fcol = ensure_col("Fairy_Dust_V5")
    def mk_mat(name, hx, strg):
        m = bpy.data.materials.new(name); m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_lin(hx)
        bsdf.inputs["Emission Color"].default_value = hex_lin(hx)
        bsdf.inputs["Emission Strength"].default_value = strg
        bsdf.inputs["Roughness"].default_value = 0.02
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m
    ms = [mk_mat("M_FD5_White", "#FFF9FF", 9.0), mk_mat("M_FD5_Pink", "#FFD8EA", 7.5), mk_mat("M_FD5_Ruby", "#C51D46", 7.0)]

    bm_d = bmesh.new(); bmesh.ops.create_icosphere(bm_d, subdivisions=0, radius=1.0)
    me_d = bpy.data.meshes.new("FD5_Diamond"); bm_d.to_mesh(me_d); bm_d.free()
    bm_s = bmesh.new()
    for sx, sz in ((2.6, 0.22), (0.22, 2.6)):
        g = bmesh.ops.create_cube(bm_s, size=1.0)
        bmesh.ops.scale(bm_s, verts=g["verts"], vec=(sx, 0.08, sz))
    me_s = bpy.data.meshes.new("FD5_Star4"); bm_s.to_mesh(me_s); bm_s.free()

    rng = random.Random(555)
    for i in range(92):
        ang = rng.uniform(0, math.tau)
        rad = rng.uniform(45.0, 210.0) * MM
        z = rng.uniform(18.0, 290.0) * MM
        is_star = (i % 5 == 0)
        me = (me_s if is_star else me_d).copy()
        me.materials.append(ms[i % 3])
        o = bpy.data.objects.new(f"FX_V5_Dust_{i+1:02d}", me)
        fcol.objects.link(o)
        o.location = Vector((math.cos(ang) * rad + 0.04, math.sin(ang) * rad, z))
        o.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        sz = (rng.uniform(0.9, 1.8) if is_star else rng.uniform(0.4, 1.1)) * MM
        o.scale = (sz, sz, sz)


def setup_lighting_and_world(scene):
    lcol = ensure_col("Studio_Lighting_V5")
    world = bpy.data.worlds.new("V5_DarkStudio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = hex_lin("#020204")
    bg.inputs["Strength"].default_value = 0.04

    def area(name, loc, tgt, energy, size, hx, glossy=False):
        ld = bpy.data.lights.new(name, type='AREA'); ld.energy = energy; ld.size = size; ld.color = hex_lin(hx)[:3]
        lo = bpy.data.objects.new(name, ld); lcol.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        lo.visible_glossy = glossy
        return lo

    def pt(name, loc, energy, rad, hx, glossy=True):
        ld = bpy.data.lights.new(name, type='POINT'); ld.energy = energy; ld.shadow_soft_size = rad; ld.color = hex_lin(hx)[:3]
        lo = bpy.data.objects.new(name, ld); lcol.objects.link(lo)
        lo.location = Vector(loc); lo.visible_glossy = glossy
        return lo

    tgt = (0.04, 0.0, 0.21)
    area("Key_OverheadNeutral", (0.12, -0.52, 0.78), tgt, 38.0, 0.42, "#FFF9FF", glossy=False)
    area("Rim_LeftPalePink",    (-0.68, 0.08, 0.36), tgt, 32.0, 0.24, "#FFD8EA", glossy=False)
    area("Rim_RightCoolWhite",  (0.72,  0.08, 0.38), tgt, 34.0, 0.24, "#F2F6FF", glossy=False)
    area("Back_Transmission",   (0.05,  0.65, 0.32), (0.05, 0.0, 0.23), 72.0, 0.34, "#FFB5C4", glossy=False)
    area("Fill_CentralDetail",  (-0.20, -0.62, 0.22), (0.04, 0.0, 0.20), 7.5, 0.38, "#E8DCE6", glossy=False)
    # Pinpoint edge sparkle lights (tiny size = crisp blown-glass lip highlights, ZERO floor slabs!)
    pt("Glint_LipA", (-0.18, -0.32, 0.48), 9.5, 0.015, "#FFF9FF", glossy=True)
    pt("Glint_LipB", (0.24, -0.26, 0.42),  8.5, 0.014, "#FFE3E8", glossy=True)


def measure_and_export(scene, root, stem_obj, rec_obj, sep_objs, thorn_objs, petiole_objs, leaf_objs, petal_objs, disc, petal_meta, total_nm):
    scene.frame_set(330)  # fully bloomed rest state for measurements & exports!
    deps = bpy.context.evaluated_depsgraph_get()
    inv_r = root.matrix_world.inverted()

    def local_bbox(objs):
        pts = []
        for o in objs:
            eo = o.evaluated_get(deps)
            for v in eo.data.vertices:
                pts.append(inv_r @ (eo.matrix_world @ v.co))
        xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
        return (max(xs) - min(xs)) * 1000, (max(ys) - min(ys)) * 1000, (max(zs) - min(zs)) * 1000

    all_rose = [stem_obj, rec_obj] + sep_objs + thorn_objs + petiole_objs + leaf_objs + petal_objs
    rx_mm, ry_mm, rz_mm = local_bbox(all_rose)
    bx_mm, by_mm, bz_mm = local_bbox(petal_objs)
    total_tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in all_rose)
    disc_tris = sum(len(p.vertices) - 2 for p in disc.data.polygons)

    # Export GLB (Rose + Morphs ONLY — Mirror Disc rendered cleanly with live planar reflection in Web!)
    glb_path = os.path.join(EXPORT_DIR, "HolographicRubyRose_MasterV5.glb")
    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    for o in all_rose:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path, export_format='GLB', use_selection=True,
        export_apply=False, export_morph=True, export_morph_normal=True,
        export_materials='EXPORT', export_yup=True, export_normals=True
    )
    shutil.copy2(glb_path, os.path.join(WEB_MODELS, "HolographicRubyRose_MasterV5.glb"))

    # Helper for UE5 single 100x cm FBX exports (1 UU = 1 cm)
    def export_fbx(objs, fp):
        orig = scene.unit_settings.scale_length
        scene.unit_settings.scale_length = 0.01
        try:
            bpy.ops.object.select_all(action='DESELECT')
            for o in objs:
                o.select_set(True)
            bpy.context.view_layer.objects.active = objs[0]
            bpy.ops.export_scene.fbx(
                filepath=fp, use_selection=True, object_types={'MESH'},
                use_mesh_modifiers=False, mesh_smooth_type='FACE',
                apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
                global_scale=1.0, axis_forward='-Z', axis_up='Y', bake_anim=False
            )
        finally:
            scene.unit_settings.scale_length = orig

    def export_joined_cm(src_objs, name, fp, use_root_inv=True):
        temps = []
        for i, o in enumerate(src_objs):
            me = o.data.copy()
            if use_root_inv:
                me.transform(inv_r @ o.matrix_world)
            me.transform(Matrix.Scale(M_TO_CM, 4))
            t = bpy.data.objects.new(f"TMP_{name}_{i}", me)
            scene.collection.objects.link(t)
            temps.append(t)
        bpy.ops.object.select_all(action='DESELECT')
        for t in temps: t.select_set(True)
        bpy.context.view_layer.objects.active = temps[0]
        if len(temps) > 1: bpy.ops.object.join()
        j = bpy.context.view_layer.objects.active
        j.name = name
        export_fbx([j], fp)
        bpy.data.objects.remove(j, do_unlink=True)

    export_joined_cm([disc], "SM_V5_MirrorDisc", os.path.join(EXPORT_DIR, "SM_V5_MirrorDisc.fbx"), use_root_inv=False)
    export_joined_cm([stem_obj, rec_obj] + sep_objs + thorn_objs + petiole_objs, "SM_V5_StemAndCalyx", os.path.join(EXPORT_DIR, "SM_V5_StemAndCalyx.fbx"))
    export_joined_cm(leaf_objs, "SM_V5_Leaves", os.path.join(EXPORT_DIR, "SM_V5_Leaves.fbx"))
    export_joined_cm(all_rose, "SM_V5_ShadowProxy", os.path.join(EXPORT_DIR, "SM_V5_ShadowProxy.fbx"))

    for po in petal_objs:
        me = po.data.copy()
        if me.shape_keys:
            me.shape_keys.animation_data_clear()
        me.transform(Matrix.Scale(M_TO_CM, 4))
        t = bpy.data.objects.new(po.name, me)
        scene.collection.objects.link(t)
        export_fbx([t], os.path.join(PETAL_DIR, f"{po.name}.fbx"))
        bpy.data.objects.remove(t, do_unlink=True)
        bpy.data.meshes.remove(me)

    meta = {
        "version": "v5_master_250mm",
        "measurements_mm": {
            "total_sculpture_length_z": round(rz_mm, 2),
            "bloom_width_x": round(bx_mm, 2),
            "bloom_width_y": round(by_mm, 2),
            "bloom_height_z": round(bz_mm, 2),
            "exposed_stem_mm": 145.0,
            "stem_upper_dia_mm": 6.0,
            "stem_lower_dia_mm": 4.8,
            "mirror_dia_mm": 360.0,
            "mirror_thickness_mm": 10.0,
            "hover_gap_mm": 30.0,
            "flower_tilt_deg": 20.0,
        },
        "counts": {
            "petals": len(petal_objs),
            "sepals": len(sep_objs),
            "thorns": len(thorn_objs),
            "leaflets": len(leaf_objs),
            "non_manifold_petal_edges": total_nm,
            "hero_rose_triangles": total_tris,
            "mirror_disc_triangles": disc_tris,
        },
        "bloom_duration_s": 10.0,
        "gravity_mps2": 9.81,
        "petals": petal_meta,
    }
    mp = os.path.join(EXPORT_DIR, "rose_v5_metadata.json")
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    shutil.copy2(mp, os.path.join(WEB_MODELS, "rose_v5_metadata.json"))
    print("V5_EXPORT_AUDIT=" + json.dumps(meta["measurements_mm"]) + " " + json.dumps(meta["counts"]) + f" glb_bytes={os.path.getsize(glb_path)}")
    return meta


def render_15_validation_shots(scene):
    ccol = ensure_col("V5_Cameras")
    def cam(name, lens, loc, tgt):
        cd = bpy.data.cameras.new(name); cd.lens = lens
        co = bpy.data.objects.new(name, cd); ccol.objects.link(co)
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - co.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        return co

    c_hero   = cam("C_Hero",    52.0, (-0.22, -0.78, 0.28), (0.04, 0.0, 0.14))
    c_spiral = cam("C_Spiral",  85.0, (0.06,  -0.18, 0.42), (0.06, 0.0, 0.24))
    c_inner  = cam("C_Inner",   85.0, (-0.04, -0.22, 0.34), (0.06, 0.0, 0.23))
    c_rim    = cam("C_Rim",     90.0, (-0.12, -0.24, 0.28), (0.04, 0.0, 0.23))
    c_thick  = cam("C_Thick",   95.0, (0.20,  -0.20, 0.24), (0.05, 0.0, 0.23))
    c_stem   = cam("C_Stem",    65.0, (-0.18, -0.36, 0.14), (0.02, 0.0, 0.11))
    c_thorn  = cam("C_Thorn",   95.0, (-0.07, -0.14, 0.11), (0.02, 0.0, 0.10))
    c_leaf   = cam("C_Leaf",    85.0, (-0.14, -0.20, 0.15), (-0.02, 0.0, 0.13))
    c_calyx  = cam("C_Calyx",   85.0, (0.14,  -0.20, 0.16), (0.05, 0.0, 0.18))
    c_refl   = cam("C_Refl",    45.0, (-0.24, -0.82, 0.18), (0.03, 0.0, 0.04))
    c_caust  = cam("C_Caustic", 55.0, (-0.14, -0.46, 0.28), (0.01, 0.0, 0.00))
    c_port   = cam("C_Port",    54.0, (-0.20, -0.74, 0.26), (0.04, 0.0, 0.13))

    # Cycles GPU OPTIX + CPU OIDN + AgX tone mapping (§12 & §13)
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.cycles.use_auto_tile = True
    scene.cycles.tile_size = 1024
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 10
    scene.cycles.transmission_bounces = 10
    scene.cycles.glossy_bounces = 4
    scene.view_settings.view_transform = 'AgX'
    scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_percentage = 100
    scene.camera = c_hero

    shots = [
        ("01_complete_rose.png",             c_hero,   330, 1280, 720),
        ("02_central_spiral_closeup.png",    c_spiral, 330, 1280, 720),
        ("03_inner_petal_closeup.png",       c_inner,  330, 1280, 720),
        ("04_outer_rim_closeup.png",         c_rim,    330, 1280, 720),
        ("05_glass_thickness.png",           c_thick,  330, 1280, 720),
        ("06_internal_refraction.png",       c_spiral, 330, 1280, 720),
        ("07_stem_curvature.png",            c_stem,   330, 1280, 720),
        ("08_thorn_construction.png",        c_thorn,  330, 1280, 720),
        ("09_leaf_venation.png",             c_leaf,   330, 1280, 720),
        ("10_calyx_construction.png",        c_calyx,  330, 1280, 720),
        ("11_obsidian_reflection.png",       c_refl,   330, 1280, 720),
        ("12_pink_caustics.png",             c_caust,  330, 1280, 720),
        ("13_fairy_dust_particles.png",      c_hero,   290, 1280, 720),
        ("14_blooming_sequence.png",         c_hero,   150, 1280, 720),
        ("15_final_cinematic_composition.png", c_port, 330, 720, 1280),
    ]
    for fn, c, f, rx, ry in shots:
        scene.frame_set(f); scene.camera = c
        scene.render.resolution_x = rx; scene.render.resolution_y = ry
        scene.render.filepath = os.path.join(RENDER_DIR, fn)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"V5_RENDER_OK {fn} {rx}x{ry} f={f} {time.time()-t0:.1f}s {os.path.getsize(scene.render.filepath)}B")


def main():
    clear_scene()
    scene = bpy.context.scene
    mats = build_materials()
    disc, _ = build_mirror_disc(mats)
    root, stem_obj, rec_obj, sep_objs, thorn_objs, petiole_objs, leaf_objs, petal_objs, petal_meta, total_nm = build_sculpture(mats)
    add_bloom_shapekeys_and_animate(scene, root, petal_objs, petal_meta)
    build_fairy_dust()
    setup_lighting_and_world(scene)
    measure_and_export(scene, root, stem_obj, rec_obj, sep_objs, thorn_objs, petiole_objs, leaf_objs, petal_objs, disc, petal_meta, total_nm)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    render_15_validation_shots(scene)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("V5_MASTER_ALL_DONE")


if __name__ == "__main__":
    main()
