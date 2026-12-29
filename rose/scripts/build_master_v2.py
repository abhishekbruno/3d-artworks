import bpy
import bmesh
import json
import math
import os
from mathutils import Vector, Matrix

# ==============================================================================
# MILESTONE 3 (v2): CYCLES RUBY CRYSTAL MATERIALS + COMPLETE DUAL-RING PLATFORM
# Opens D:\art work\rose\rose_phase1.blend, adds:
#   - Phase 2: Clean non-overlapping UV_Lightmap (channel 1) on every rose mesh
#   - Phase 3: Optical Cycles IOR 1.52 Ruby Crystal Glass (Beer-Lambert absorption)
#              + invisible-to-camera studio softbox reflection cards for razor-sharp
#              crystal edge highlights matching the reference photograph
#   - Phase 4: Complete Futuristic Dual-Ring Circular Platform (100 cm dia x 12 cm H,
#              1.2 cm top obsidian glass, 3 cm dark titanium bezel, concentric energy
#              channels, lower swept double-ring architectural frame, 6 radial struts)
#   - Floating clearance: exact 10.0 cm above platform top Z = 0.0 cm
# Saves D:\art work\rose\rose_master.blend & renders 4 Cycles validation PNGs.
# ==============================================================================

CM = 0.01
IN_BLEND = r"D:\art work\rose\rose_phase1.blend"
OUT_BLEND = r"D:\art work\rose\rose_master.blend"
RENDER_DIR = r"D:\art work\rose\renders\v2_materials"
os.makedirs(RENDER_DIR, exist_ok=True)


def hex_to_linear(hex_str):
    hex_str = hex_str.lstrip("#")
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def ensure_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def build_all_materials():
    mats = {}

    def new_mat(name):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes.clear()
        return m

    # 1. M_Ruby_Glass_Petal: Optical transparent ruby crystal (IOR 1.52, Beer-Lambert crimson depth)
    m_petal = new_mat("M_Ruby_Glass_Petal")
    nt = m_petal.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (720, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (300, 120)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-360, 180)
    lw.inputs["Blend"].default_value = 0.20

    mix_col = nt.nodes.new("ShaderNodeMix"); mix_col.data_type = 'RGBA'; mix_col.location = (-80, 220)
    mix_col.inputs[6].default_value = hex_to_linear("#C51D46")  # internal ruby red
    mix_col.inputs[7].default_value = hex_to_linear("#FFE3E8")  # bright crystal edge
    nt.links.new(lw.outputs["Facing"], mix_col.inputs[0])
    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.022
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.72
    bsdf.inputs["Coat Weight"].default_value = 0.85
    bsdf.inputs["Coat Roughness"].default_value = 0.012
    bsdf.inputs["Coat IOR"].default_value = 1.52
    bsdf.inputs["Coat Tint"].default_value = hex_to_linear("#F29AAE")

    ramp_edge = nt.nodes.new("ShaderNodeValToRGB"); ramp_edge.location = (-120, -40)
    ramp_edge.color_ramp.elements[0].position = 0.62
    ramp_edge.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp_edge.color_ramp.elements[1].position = 0.96
    ramp_edge.color_ramp.elements[1].color = hex_to_linear("#FFB5C4")
    nt.links.new(lw.outputs["Fresnel"], ramp_edge.inputs["Fac"])
    nt.links.new(ramp_edge.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.20

    vol_abs = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_abs.location = (300, -180)
    vol_abs.inputs["Color"].default_value = hex_to_linear("#78001A")  # deepens to #560016 where overlapped
    vol_abs.inputs["Density"].default_value = 62.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_abs.outputs["Volume"], out.inputs["Volume"])
    mats["petal"] = m_petal

    # 2. M_Stem_Glass
    m_stem = new_mat("M_Stem_Glass")
    nt = m_stem.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (640, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (280, 100)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-300, 120)
    lw.inputs["Blend"].default_value = 0.22
    mix_s = nt.nodes.new("ShaderNodeMix"); mix_s.data_type = 'RGBA'; mix_s.location = (-40, 140)
    mix_s.inputs[6].default_value = hex_to_linear("#304E39")
    mix_s.inputs[7].default_value = hex_to_linear("#C7D8C7")
    nt.links.new(lw.outputs["Facing"], mix_s.inputs[0])
    nt.links.new(mix_s.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.048
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.94
    bsdf.inputs["Coat Weight"].default_value = 0.65
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    vol_s = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_s.location = (280, -160)
    vol_s.inputs["Color"].default_value = hex_to_linear("#172D23")
    vol_s.inputs["Density"].default_value = 46.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_s.outputs["Volume"], out.inputs["Volume"])
    mats["stem"] = m_stem

    # 3. M_Leaf_Glass
    m_leaf = new_mat("M_Leaf_Glass")
    nt = m_leaf.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (640, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (280, 100)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-300, 120)
    lw.inputs["Blend"].default_value = 0.24
    mix_l = nt.nodes.new("ShaderNodeMix"); mix_l.data_type = 'RGBA'; mix_l.location = (-40, 140)
    mix_l.inputs[6].default_value = hex_to_linear("#66866B")
    mix_l.inputs[7].default_value = hex_to_linear("#C7D8C7")
    nt.links.new(lw.outputs["Facing"], mix_l.inputs[0])
    nt.links.new(mix_l.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.042
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.94
    bsdf.inputs["Coat Weight"].default_value = 0.70
    bsdf.inputs["Coat Roughness"].default_value = 0.018
    ramp_l = nt.nodes.new("ShaderNodeValToRGB"); ramp_l.location = (-80, -40)
    ramp_l.color_ramp.elements[0].position = 0.65
    ramp_l.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp_l.color_ramp.elements[1].position = 0.98
    ramp_l.color_ramp.elements[1].color = hex_to_linear("#C7D8C7")
    nt.links.new(lw.outputs["Fresnel"], ramp_l.inputs["Fac"])
    nt.links.new(ramp_l.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.12
    vol_l = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_l.location = (280, -160)
    vol_l.inputs["Color"].default_value = hex_to_linear("#26422F")
    vol_l.inputs["Density"].default_value = 38.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_l.outputs["Volume"], out.inputs["Volume"])
    mats["leaf"] = m_leaf

    # 4. M_Glass_Edge
    m_edge = new_mat("M_Glass_Edge")
    nt = m_edge.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (200, 0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#FFE3E8")
    bsdf.inputs["Roughness"].default_value = 0.018
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.98
    bsdf.inputs["Coat Weight"].default_value = 0.85
    bsdf.inputs["Emission Color"].default_value = hex_to_linear("#F29AAE")
    bsdf.inputs["Emission Strength"].default_value = 0.35
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["glass_edge"] = m_edge

    # 5. M_Holographic_Energy
    m_energy = new_mat("M_Holographic_Energy")
    nt = m_energy.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (200, 0)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-260, 0)
    lw.inputs["Blend"].default_value = 0.32
    mix_e = nt.nodes.new("ShaderNodeMix"); mix_e.data_type = 'RGBA'; mix_e.location = (-20, 0)
    mix_e.inputs[6].default_value = hex_to_linear("#FFF2F5")
    mix_e.inputs[7].default_value = hex_to_linear("#E34C77")
    nt.links.new(lw.outputs["Facing"], mix_e.inputs[0])
    nt.links.new(mix_e.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(mix_e.outputs[2], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 4.2
    bsdf.inputs["Roughness"].default_value = 0.12
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["energy"] = m_energy

    # 6. M_Platform_Glass (Polished obsidian mirror #111218)
    m_pglass = new_mat("M_Platform_Glass")
    nt = m_pglass.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 80)
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#111218")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.012
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.90
    bsdf.inputs["Transmission Weight"].default_value = 0.36
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.006
    bsdf.inputs["Coat IOR"].default_value = 1.52
    vol_p = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_p.location = (240, -160)
    vol_p.inputs["Color"].default_value = hex_to_linear("#08080C")
    vol_p.inputs["Density"].default_value = 90.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_p.outputs["Volume"], out.inputs["Volume"])
    mats["platform_glass"] = m_pglass

    # 7. M_Platform_Metal (Dark titanium / black chrome with crisp #77747D edges)
    m_pmetal = new_mat("M_Platform_Metal")
    nt = m_pmetal.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 0)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-260, 120)
    lw.inputs["Blend"].default_value = 0.25
    mix_m = nt.nodes.new("ShaderNodeMix"); mix_m.data_type = 'RGBA'; mix_m.location = (-20, 120)
    mix_m.inputs[6].default_value = hex_to_linear("#22232B")
    mix_m.inputs[7].default_value = hex_to_linear("#8D8A94")
    nt.links.new(lw.outputs["Facing"], mix_m.inputs[0])
    nt.links.new(mix_m.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.045
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["platform_metal"] = m_pmetal

    return mats


def update_rose_uvs_and_float(mats):
    rose_col = bpy.data.collections["Rose_Hero"]
    root = bpy.data.objects["GEO-Rose_Root"]
    root.location = Vector((0.0, 0.0, 10.0 * CM))

    for obj in rose_col.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith("GEO-Rose_Petal_"):
            obj.data.materials[0] = mats["petal"]
        elif obj.name.startswith("GEO-Rose_Leaf_"):
            obj.data.materials[0] = mats["leaf"]
        else:
            obj.data.materials[0] = mats["stem"]

        if "UV_Lightmap" not in obj.data.uv_layers:
            uv_lm = obj.data.uv_layers.new(name="UV_Lightmap")
            uv0 = obj.data.uv_layers.get("UVMap")
            if uv0:
                half = len(obj.data.polygons) // 2
                for poly in obj.data.polygons:
                    for li in poly.loop_indices:
                        u, v = uv0.data[li].uv
                        if poly.index < half:
                            uv_lm.data[li].uv = (u * 0.46 + 0.02, v * 0.96 + 0.02)
                        else:
                            uv_lm.data[li].uv = (u * 0.46 + 0.52, v * 0.96 + 0.02)


def create_lathe_object(name, profile_rz, n_seg, mat, col, parent, bevel_width=0.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uv_lm = bm.loops.layers.uv.new("UV_Lightmap")
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * j / n_seg), r * math.sin(2 * math.pi * j / n_seg), z)) for j in range(n_seg)] for r, z in profile_rz]
    n_p = len(profile_rz)
    for i in range(n_p):
        inext = (i + 1) % n_p
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[inext][jn], rings[inext][j]))
            u0, u1, v0, v1 = j / n_seg, (j + 1) / n_seg, i / n_p, (i + 1) / n_p
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)
            for k in range(4): f.loops[k][uv_lm].uv = f.loops[k][uv_layer].uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj); obj.parent = parent
    obj.data.materials.append(mat)
    for p in obj.data.polygons: p.use_smooth = True
    if bevel_width > 0.0:
        bev = obj.modifiers.new("Bevel", type='BEVEL')
        bev.width = bevel_width; bev.segments = 2; bev.limit_method = 'ANGLE'; bev.angle_limit = math.radians(32.0)
    return obj


def create_disk_object(name, radius, z_top, thickness, n_seg, mat, col, parent, bevel_width=0.0015):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uv_lm = bm.loops.layers.uv.new("UV_Lightmap")
    z_bot = z_top - thickness
    n_rings = 6
    top_r = [[bm.verts.new((radius * ir / n_rings * math.cos(2 * math.pi * j / n_seg), radius * ir / n_rings * math.sin(2 * math.pi * j / n_seg), z_top)) for j in range(n_seg)] for ir in range(1, n_rings + 1)]
    bot_r = [[bm.verts.new((radius * ir / n_rings * math.cos(2 * math.pi * j / n_seg), radius * ir / n_rings * math.sin(2 * math.pi * j / n_seg), z_bot)) for j in range(n_seg)] for ir in range(1, n_rings + 1)]
    ct = bm.verts.new((0.0, 0.0, z_top))
    cb = bm.verts.new((0.0, 0.0, z_bot))

    def set_uv(f):
        for lp in f.loops:
            u = lp.vert.co.x / (2 * radius) + 0.5
            v = lp.vert.co.y / (2 * radius) + 0.5
            lp[uv_layer].uv = (u, v); lp[uv_lm].uv = (u, v)

    for j in range(n_seg):
        jn = (j + 1) % n_seg
        set_uv(bm.faces.new((ct, top_r[0][j], top_r[0][jn])))
        set_uv(bm.faces.new((cb, bot_r[0][jn], bot_r[0][j])))
    for ir in range(n_rings - 1):
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            set_uv(bm.faces.new((top_r[ir][j], top_r[ir + 1][j], top_r[ir + 1][jn], top_r[ir][jn])))
            set_uv(bm.faces.new((bot_r[ir][jn], bot_r[ir + 1][jn], bot_r[ir + 1][j], bot_r[ir][j])))
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        set_uv(bm.faces.new((bot_r[-1][j], bot_r[-1][jn], top_r[-1][jn], top_r[-1][j])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj); obj.parent = parent
    obj.data.materials.append(mat)
    for p in obj.data.polygons: p.use_smooth = True
    if bevel_width > 0.0:
        bev = obj.modifiers.new("Bevel", type='BEVEL')
        bev.width = bevel_width; bev.segments = 3; bev.limit_method = 'ANGLE'; bev.angle_limit = math.radians(35.0)
    return obj


def build_dual_ring_platform(mats):
    pcol = ensure_collection("Platform_Hero")
    for o in list(pcol.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    proot = bpy.data.objects.new("GEO-Platform_Root", None)
    proot.empty_display_type = 'PLAIN_AXES'
    pcol.objects.link(proot)
    n_seg = 96

    # 1. Polished obsidian black glass top disk (94 cm dia, 1.2 cm thick, top flush at Z = 0.0)
    create_disk_object("GEO-Platform_TopGlass", 47.0 * CM, 0.0, 1.2 * CM, n_seg, mats["platform_glass"], pcol, proot, bevel_width=0.16 * CM)

    # 2. Chamfered bright crystal glass lip
    create_lathe_object("GEO-Platform_GlassEdgeLip", [
        (46.82 * CM, -0.22 * CM), (47.18 * CM, -0.22 * CM),
        (47.18 * CM, 0.02 * CM), (46.82 * CM, 0.02 * CM),
    ], n_seg, mats["glass_edge"], pcol, proot, bevel_width=0.04 * CM)

    # 3. Bold 3.0 cm dark titanium beveled outer ring (R = 47.0 .. 50.0 cm)
    create_lathe_object("GEO-Platform_OuterMetalRing", [
        (47.00 * CM, -2.85 * CM), (49.35 * CM, -2.85 * CM),
        (50.00 * CM, -2.00 * CM), (50.00 * CM, -0.30 * CM),
        (49.50 * CM, 0.06 * CM), (47.20 * CM, 0.06 * CM),
        (47.00 * CM, -0.15 * CM),
    ], n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.12 * CM)

    # 4. Outer luminous pink-white energy rim (recessed channel visible at oblique angles)
    create_lathe_object("GEO-Platform_EnergyRing_Outer", [
        (49.68 * CM, -1.65 * CM), (50.04 * CM, -1.65 * CM),
        (50.04 * CM, -1.32 * CM), (49.68 * CM, -1.32 * CM),
    ], n_seg, mats["energy"], pcol, proot)

    # 5. Recessed inner concentric backing plate & 2 illuminated channels under top glass
    create_disk_object("GEO-Platform_BackingPlate", 46.8 * CM, -1.25 * CM, 2.15 * CM, n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.14 * CM)
    for idx, (r0, r1) in enumerate([(33.0, 33.65), (16.5, 17.1)], start=1):
        create_lathe_object(f"GEO-Platform_EnergyChannel_{idx:02d}", [
            (r0 * CM, -1.28 * CM), (r1 * CM, -1.28 * CM),
            (r1 * CM, -1.14 * CM), (r0 * CM, -1.14 * CM),
        ], n_seg, mats["energy"], pcol, proot)

    # 6. Upper sculpted titanium collar ring (Z = -3.6 .. -5.6 cm)
    create_lathe_object("GEO-Platform_MechCradleRing", [
        (41.5 * CM, -5.6 * CM), (46.8 * CM, -5.6 * CM),
        (48.2 * CM, -4.5 * CM), (47.9 * CM, -3.5 * CM),
        (42.0 * CM, -3.5 * CM),
    ], n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.14 * CM)

    # 7. Sweeping lower chrome/titanium floating ring (visible architectural arc matching reference!)
    create_lathe_object("GEO-Platform_LowerSupportRing", [
        (38.0 * CM, -11.4 * CM), (47.2 * CM, -11.4 * CM),
        (48.8 * CM, -10.1 * CM), (48.0 * CM, -8.5 * CM),
        (39.4 * CM, -8.5 * CM),
    ], n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.16 * CM)

    # 8. Secondary pink-white energy accent tucked into lower ring seam
    create_lathe_object("GEO-Platform_EnergyRing_Lower", [
        (47.95 * CM, -9.95 * CM), (48.72 * CM, -9.95 * CM),
        (48.72 * CM, -9.62 * CM), (47.95 * CM, -9.62 * CM),
    ], n_seg, mats["energy"], pcol, proot)

    # 9. Central pedestal hub (Z = -12.0 .. -3.4 cm)
    create_lathe_object("GEO-Platform_CenterHub", [
        (0.5 * CM, -12.0 * CM), (32.0 * CM, -12.0 * CM),
        (35.5 * CM, -10.5 * CM), (35.5 * CM, -8.2 * CM),
        (29.5 * CM, -5.8 * CM), (29.5 * CM, -3.4 * CM),
        (0.5 * CM, -3.4 * CM),
    ], n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.12 * CM)

    # 10. 8 beveled angled structural struts bridging top cradle -> lower ring -> center hub
    for k in range(8):
        ang = math.radians(k * 45.0)
        bm_s = bmesh.new()
        uv_s = bm_s.loops.layers.uv.new("UVMap")
        uv_lm = bm_s.loops.layers.uv.new("UV_Lightmap")
        bmesh.ops.create_cube(bm_s, size=1.0)
        for v in bm_s.verts:
            v.co.x = (38.2 + v.co.x * 19.5) * CM
            v.co.y = v.co.y * 2.8 * CM
            v.co.z = (-7.0 + v.co.z * 5.2) * CM
        bmesh.ops.rotate(bm_s, verts=bm_s.verts, matrix=Matrix.Rotation(ang, 3, 'Z'))
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        for f in bm_s.faces:
            for lp in f.loops:
                lp[uv_s].uv = (0.5, 0.5); lp[uv_lm].uv = (0.5, 0.5)
        me_s = bpy.data.meshes.new(f"GEO-Platform_Strut_{k+1:02d}_Mesh")
        bm_s.to_mesh(me_s); bm_s.free()
        obj_s = bpy.data.objects.new(f"GEO-Platform_Strut_{k+1:02d}", me_s)
        pcol.objects.link(obj_s); obj_s.parent = proot
        obj_s.data.materials.append(mats["platform_metal"])
        bev = obj_s.modifiers.new("Bevel", type='BEVEL')
        bev.width = 0.16 * CM; bev.segments = 2

    return pcol


def setup_hero_lighting_and_softboxes():
    # Remove inspection lights
    for cname in ("Inspection_Lights", "Hero_Lighting"):
        col = bpy.data.collections.get(cname)
        if col:
            for o in list(col.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(col)

    scol = ensure_collection("Hero_Lighting")
    world = bpy.context.scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_linear("#08080C")
        bg.inputs["Strength"].default_value = 0.28

    def add_area(name, loc, target, energy, size, col_hex):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy; ld.size = size; ld.color = hex_to_linear(col_hex)[:3]
        lo = bpy.data.objects.new(name, ld)
        scol.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        return lo

    fl = (0.075, -0.01, 0.68)
    mid = (0.04, 0.0, 0.44)
    add_area("LGT-Key_WhitePink", (0.48, -1.18, 1.38), fl, 88.0, 0.90, "#FFE3E8")
    add_area("LGT-Rim_Left", (-1.15, 0.35, 0.92), mid, 68.0, 0.55, "#F29AAE")
    add_area("LGT-Rim_Right", (1.20, 0.30, 0.88), mid, 68.0, 0.55, "#FFF2F5")
    add_area("LGT-Back_Transmission", (0.08, 1.15, 0.82), fl, 125.0, 0.72, "#F6A3C0")
    add_area("LGT-Front_SoftFill", (-0.35, -1.30, 0.20), (0.0, 0.0, 0.12), 26.0, 0.95, "#D8D0DE")
    add_area("LGT-Platform_UpGlow", (0.0, -0.04, 0.03), (0.04, 0.0, 0.42), 14.0, 0.52, "#F6A3C0")

    # Camera-invisible bright studio softbox reflection cards for sparkling glass rims!
    def add_softbox_card(name, loc, target, sx, sy, col_hex, strength):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        for v in bm.verts:
            v.co.x *= sx; v.co.y *= sy
        me = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(me); bm.free()
        obj = bpy.data.objects.new(name, me)
        scol.objects.link(obj)
        obj.location = Vector(loc)
        obj.rotation_euler = (Vector(target) - obj.location).normalized().to_track_quat('Z', 'Y').to_euler()
        obj.visible_camera = False
        mat = bpy.data.materials.new(name + "_Mat")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hex_to_linear(col_hex)
        em.inputs["Strength"].default_value = strength
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        obj.data.materials.append(mat)

    add_softbox_card("SB_LeftStrip", (-0.92, -0.25, 0.65), fl, 0.18, 1.05, "#FFF0F4", 9.0)
    add_softbox_card("SB_RightStrip", (0.98, -0.22, 0.65), fl, 0.18, 1.05, "#FFFFFF", 9.5)
    add_softbox_card("SB_TopStrip", (0.05, -0.20, 1.48), fl, 0.90, 0.28, "#FFE3E8", 7.0)


def render_view(scene, cam, name, loc, target, rx=720, ry=900, lens=50.0, samples=48):
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.cycles.samples = samples
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).normalized().to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(RENDER_DIR, f"{name}.png")
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
    scene = bpy.context.scene
    mats = build_all_materials()
    update_rose_uvs_and_float(mats)
    pcol = build_dual_ring_platform(mats)
    setup_hero_lighting_and_softboxes()

    cam = scene.camera
    cam.data.lens = 50.0
    cam.location = Vector((-0.26, -1.48, 0.68))
    cam.rotation_euler = (Vector((0.03, 0.0, 0.22)) - cam.location).normalized().to_track_quat('-Z', 'Y').to_euler()

    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()

    def eval_bbox(objs):
        xs, ys, zs = [], [], []
        for o in objs:
            eo = o.evaluated_get(deps)
            me = eo.to_mesh()
            mw = eo.matrix_world
            for v in me.vertices:
                p = mw @ v.co
                xs.append(p.x); ys.append(p.y); zs.append(p.z)
            eo.to_mesh_clear()
        return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))

    plat_objs = [o for o in pcol.objects if o.type == 'MESH']
    rose_objs = [o for o in bpy.data.collections["Rose_Hero"].objects if o.type == 'MESH']
    (px0, px1), (py0, py1), (pz0, pz1) = eval_bbox(plat_objs)
    (rx0, rx1), (ry0, ry1), (rz0, rz1) = eval_bbox(rose_objs)

    summary = {
        "platform_dia_x_cm": round((px1 - px0) / CM, 2),
        "platform_dia_y_cm": round((py1 - py0) / CM, 2),
        "platform_height_cm": round((pz1 - pz0) / CM, 2),
        "rose_clearance_cm": round((rz0 - pz1) / CM, 2),
        "rose_top_z_cm": round(rz1 / CM, 2),
    }
    print("MASTER_V2_AUDIT=" + json.dumps(summary))

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)

    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.glossy_bounces = 4

    render_view(scene, cam, "v2_hero_3q", (-0.28, -1.52, 0.70), (0.03, 0.0, 0.24), 640, 800, 50.0, 48)
    render_view(scene, cam, "v2_flower_optical_closeup", (0.02, -0.44, 0.80), (0.075, -0.01, 0.67), 640, 640, 55.0, 48)
    render_view(scene, cam, "v2_side_backlit", (1.35, -0.10, 0.44), (0.04, 0.0, 0.36), 640, 640, 50.0, 36)
    render_view(scene, cam, "v2_platform_detail", (-0.36, -1.32, 0.24), (0.0, 0.0, 0.00), 640, 480, 45.0, 40)
    print("MASTER_V2_RENDERS_DONE")


if __name__ == "__main__":
    main()
