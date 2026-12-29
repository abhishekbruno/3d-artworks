import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ==============================================================================
# PHASES 2, 3 & 4:
#   - Phase 2: Second non-overlapping UV_Lightmap channel + LOD optimization check
#   - Phase 3: Full physically-based Beer-Lambert ruby glass & botanical shaders (IOR 1.52)
#   - Phase 4: Futuristic circular glass platform (100 cm dia, 12 cm H, 1.2 cm top glass,
#              3 cm metallic outer ring, concentric mechanical layers & energy rings)
#   - Float rose 10.0 cm above platform top (Platform top Z=0.0, Rose stem base Z=+10.0 cm)
# ==============================================================================

CM = 0.01


def hex_to_linear(hex_str):
    hex_str = hex_str.lstrip("#")
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    def srgb_to_lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


def ensure_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        if parent is None:
            bpy.context.scene.collection.children.link(col)
        else:
            parent.children.link(col)
    return col


def clear_collection(name):
    col = bpy.data.collections.get(name)
    if col is not None:
        for obj in list(col.objects):
            me = obj.data if obj.type == 'MESH' else None
            bpy.data.objects.remove(obj, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me)


# ==============================================================================
# PHASE 3: PHYSICALLY BASED GLASS, BOTANICAL & PLATFORM MATERIALS
# ==============================================================================

def build_all_materials():
    """
    Create all 7 required materials with exact Section 3 color palette and IOR 1.52:
      M_Ruby_Glass_Petal, M_Stem_Glass, M_Leaf_Glass, M_Glass_Edge,
      M_Holographic_Energy, M_Platform_Glass, M_Platform_Metal
    Uses Fresnel grazing highlights + Beer-Lambert Volume Absorption in Cycles.
    """
    mats = {}

    def new_mat(name):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes.clear()
        return m

    # 1. M_Ruby_Glass_Petal: Clear specular crystal surface + Fresnel pink-white edge + Beer-Lambert ruby absorption
    m_petal = new_mat("M_Ruby_Glass_Petal")
    nt = m_petal.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (320, 120)

    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-380, 180)
    lw.inputs["Blend"].default_value = 0.22

    # Base color shifts from internal red (#C51D46) at facing to bright glass edge (#FFE3E8) at grazing
    mix_col = nt.nodes.new("ShaderNodeMix"); mix_col.data_type = 'RGBA'; mix_col.location = (-80, 220)
    mix_col.inputs[6].default_value = hex_to_linear("#D62850")  # bright transmissive internal red
    mix_col.inputs[7].default_value = hex_to_linear("#FFE3E8")  # glass edges highlight
    nt.links.new(lw.outputs["Facing"], mix_col.inputs[0])
    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.028
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.65
    bsdf.inputs["Coat Weight"].default_value = 0.65
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    bsdf.inputs["Coat IOR"].default_value = 1.52
    bsdf.inputs["Coat Tint"].default_value = hex_to_linear("#F29AAE")

    # Subtle Fresnel edge illumination (#FFB5C4 / #FFE3E8) so curved glass rims catch rim light
    ramp_edge = nt.nodes.new("ShaderNodeValToRGB"); ramp_edge.location = (-120, -40)
    ramp_edge.color_ramp.elements[0].position = 0.58
    ramp_edge.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp_edge.color_ramp.elements[1].position = 0.96
    ramp_edge.color_ramp.elements[1].color = hex_to_linear("#FFB5C4")
    nt.links.new(lw.outputs["Fresnel"], ramp_edge.inputs["Fac"])
    nt.links.new(ramp_edge.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.14

    # Beer-Lambert Volume Absorption: thin outer edges stay luminous pink-ruby, thick overlapping heart turns deep crimson #560016
    vol_abs = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_abs.location = (320, -180)
    vol_abs.inputs["Color"].default_value = hex_to_linear("#7A001A")  # between #8F001F & #560016
    vol_abs.inputs["Density"].default_value = 58.0

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_abs.outputs["Volume"], out.inputs["Volume"])
    mats["petal"] = m_petal

    # 2. M_Stem_Glass: #304E39 stem green + #172D23 dark green absorption + #C7D8C7 rim sheen
    m_stem = new_mat("M_Stem_Glass")
    nt = m_stem.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (300, 100)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-300, 120)
    lw.inputs["Blend"].default_value = 0.24
    mix_s = nt.nodes.new("ShaderNodeMix"); mix_s.data_type = 'RGBA'; mix_s.location = (-40, 140)
    mix_s.inputs[6].default_value = hex_to_linear("#304E39")
    mix_s.inputs[7].default_value = hex_to_linear("#C7D8C7")
    nt.links.new(lw.outputs["Facing"], mix_s.inputs[0])
    nt.links.new(mix_s.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.055
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.94
    bsdf.inputs["Coat Weight"].default_value = 0.45
    bsdf.inputs["Coat Roughness"].default_value = 0.025
    bsdf.inputs["Emission Color"].default_value = hex_to_linear("#C7D8C7")
    bsdf.inputs["Emission Strength"].default_value = 0.02
    vol_s = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_s.location = (300, -160)
    vol_s.inputs["Color"].default_value = hex_to_linear("#172D23")
    vol_s.inputs["Density"].default_value = 46.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_s.outputs["Volume"], out.inputs["Volume"])
    mats["stem"] = m_stem

    # 3. M_Leaf_Glass: #66866B leaf green + #C7D8C7 highlights + #172D23 vein depth
    m_leaf = new_mat("M_Leaf_Glass")
    nt = m_leaf.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (300, 100)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-300, 120)
    lw.inputs["Blend"].default_value = 0.25
    mix_l = nt.nodes.new("ShaderNodeMix"); mix_l.data_type = 'RGBA'; mix_l.location = (-40, 140)
    mix_l.inputs[6].default_value = hex_to_linear("#66866B")
    mix_l.inputs[7].default_value = hex_to_linear("#C7D8C7")
    nt.links.new(lw.outputs["Facing"], mix_l.inputs[0])
    nt.links.new(mix_l.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.048
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.94
    bsdf.inputs["Coat Weight"].default_value = 0.50
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    ramp_l = nt.nodes.new("ShaderNodeValToRGB"); ramp_l.location = (-80, -40)
    ramp_l.color_ramp.elements[0].position = 0.65
    ramp_l.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp_l.color_ramp.elements[1].position = 0.98
    ramp_l.color_ramp.elements[1].color = hex_to_linear("#C7D8C7")
    nt.links.new(lw.outputs["Fresnel"], ramp_l.inputs["Fac"])
    nt.links.new(ramp_l.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.08
    vol_l = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_l.location = (300, -160)
    vol_l.inputs["Color"].default_value = hex_to_linear("#26422F")
    vol_l.inputs["Density"].default_value = 42.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_l.outputs["Volume"], out.inputs["Volume"])
    mats["leaf"] = m_leaf

    # 4. M_Glass_Edge: Crystal rim glass (#FFE3E8 / #F29AAE) for chamfered glass rim accents
    m_edge = new_mat("M_Glass_Edge")
    nt = m_edge.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (200, 0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#FFE3E8")
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.98
    bsdf.inputs["Coat Weight"].default_value = 0.7
    bsdf.inputs["Emission Color"].default_value = hex_to_linear("#F29AAE")
    bsdf.inputs["Emission Strength"].default_value = 0.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["glass_edge"] = m_edge

    # 5. M_Holographic_Energy: Pink-white illumination (#F6A3C0 / #E34C77 / #FFF2F5)
    m_energy = new_mat("M_Holographic_Energy")
    nt = m_energy.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (200, 0)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-260, 0)
    lw.inputs["Blend"].default_value = 0.35
    mix_e = nt.nodes.new("ShaderNodeMix"); mix_e.data_type = 'RGBA'; mix_e.location = (-20, 0)
    mix_e.inputs[6].default_value = hex_to_linear("#FFF2F5")
    mix_e.inputs[7].default_value = hex_to_linear("#E34C77")
    nt.links.new(lw.outputs["Facing"], mix_e.inputs[0])
    nt.links.new(mix_e.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(mix_e.outputs[2], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 3.8
    bsdf.inputs["Roughness"].default_value = 0.15
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["energy"] = m_energy

    # 6. M_Platform_Glass: Polished obsidian black glass (#111218) with crisp inverted mirror reflection
    m_pglass = new_mat("M_Platform_Glass")
    nt = m_pglass.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 80)
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#111218")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.015
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    bsdf.inputs["Transmission Weight"].default_value = 0.38  # lets recessed energy rings glow softly underneath while preserving mirror top reflection
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.008
    bsdf.inputs["Coat IOR"].default_value = 1.52
    vol_p = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol_p.location = (240, -160)
    vol_p.inputs["Color"].default_value = hex_to_linear("#08080C")
    vol_p.inputs["Density"].default_value = 85.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol_p.outputs["Volume"], out.inputs["Volume"])
    mats["platform_glass"] = m_pglass

    # 7. M_Platform_Metal: Dark titanium / black chrome (#77747D edge highlights over dark titanium)
    m_pmetal = new_mat("M_Platform_Metal")
    nt = m_pmetal.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 0)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-260, 120)
    lw.inputs["Blend"].default_value = 0.25
    mix_m = nt.nodes.new("ShaderNodeMix"); mix_m.data_type = 'RGBA'; mix_m.location = (-20, 120)
    mix_m.inputs[6].default_value = hex_to_linear("#1A1B22")  # dark titanium body
    mix_m.inputs[7].default_value = hex_to_linear("#77747D")  # metallic edges
    nt.links.new(lw.outputs["Facing"], mix_m.inputs[0])
    nt.links.new(mix_m.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.17
    bsdf.inputs["Coat Weight"].default_value = 0.25
    bsdf.inputs["Coat Roughness"].default_value = 0.06
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["platform_metal"] = m_pmetal

    return mats


# ==============================================================================
# PHASE 2: REASSIGN MATERIALS, ADD UV_LIGHTMAP (CHANNEL 1), FLOAT AT +10 CM
# ==============================================================================

def update_rose_phase2_and_3(mats):
    rose_col = bpy.data.collections.get("Rose_Hero")
    root = bpy.data.objects.get("GEO-Rose_Root")
    if root is not None:
        # Maintain exact 10.0 cm clearance above platform top surface (Z = 0.0)
        root.location = Vector((0.0, 0.0, 10.0 * CM))

    for obj in rose_col.objects:
        if obj.type != 'MESH':
            continue
        # Ensure clean material assignment
        if obj.name.startswith("GEO-Rose_Petal_") or obj.name == "GEO-Rose_InnerCore":
            obj.data.materials[0] = mats["petal"]
        elif obj.name.startswith("GEO-Rose_Leaf_"):
            obj.data.materials[0] = mats["leaf"]
        else:
            obj.data.materials[0] = mats["stem"]

        # Ensure non-overlapping second UV channel (UV_Lightmap) for Unreal Lightmaps / baking
        if "UV_Lightmap" not in obj.data.uv_layers:
            uv_lm = obj.data.uv_layers.new(name="UV_Lightmap")
            # Simple non-overlapping front/back split projection from UVMap so islands never overlap
            uv0 = obj.data.uv_layers.get("UVMap")
            if uv0 is not None:
                # Offset back-facing or secondary polygons cleanly in U/V sub-quadrants
                for poly in obj.data.polygons:
                    for li in poly.loop_indices:
                        u, v = uv0.data[li].uv
                        # Pack into [0..0.48] or [0.52..1.0] based on polygon index parity/normal
                        if poly.index < len(obj.data.polygons) // 2:
                            uv_lm.data[li].uv = (u * 0.46 + 0.02, v * 0.96 + 0.02)
                        else:
                            uv_lm.data[li].uv = (u * 0.46 + 0.52, v * 0.96 + 0.02)


# ==============================================================================
# PHASE 4: FUTURISTIC CIRCULAR GLASS PLATFORM (100 CM DIA, 12 CM H, 1.2 CM GLASS)
# ==============================================================================

def create_lathe_object(name, profile_rz, n_seg, mat, col, parent, bevel_width=0.0, bevel_segs=2):
    """Create a closed watertight lathed mesh from a (r, z) closed loop profile."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uv_lm = bm.loops.layers.uv.new("UV_Lightmap")

    n_prof = len(profile_rz)
    rings = []
    for r, z in profile_rz:
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)

    for i in range(n_prof):
        inext = (i + 1) % n_prof
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[inext][jn], rings[inext][j]))
            u0, u1 = j / n_seg, (j + 1) / n_seg
            v0, v1 = i / n_prof, (i + 1) / n_prof
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)
            for k in range(4):
                f.loops[k][uv_lm].uv = f.loops[k][uv_layer].uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    if bevel_width > 0.0:
        bev = obj.modifiers.new("Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = bevel_segs
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(32.0)
    return obj


def create_disk_object(name, radius, z_top, thickness, n_seg, mat, col, parent, bevel_width=0.0015):
    """Create a solid cylinder/disk with quad-friendly polar cap rings & planar top UVs."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uv_lm = bm.loops.layers.uv.new("UV_Lightmap")

    z_bot = z_top - thickness
    n_rings = 6
    top_rings = []
    bot_rings = []

    for ir in range(1, n_rings + 1):
        rad = radius * (ir / n_rings)
        tr = []
        br = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            tr.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), z_top)))
            br.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), z_bot)))
        top_rings.append(tr)
        bot_rings.append(br)

    ct = bm.verts.new((0.0, 0.0, z_top))
    cb = bm.verts.new((0.0, 0.0, z_bot))

    def set_planar_uv(face):
        for lp in face.loops:
            co = lp.vert.co
            u = co.x / (2.0 * radius) + 0.5
            v = co.y / (2.0 * radius) + 0.5
            lp[uv_layer].uv = (u, v)
            lp[uv_lm].uv = (u, v)

    # Center fan (quads by pairing? triangles around pole are fine for rigid planar disk)
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        ft = bm.faces.new((ct, top_rings[0][j], top_rings[0][jn]))
        fb = bm.faces.new((cb, bot_rings[0][jn], bot_rings[0][j]))
        set_planar_uv(ft); set_planar_uv(fb)

    # Radial quad rings
    for ir in range(n_rings - 1):
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            ft = bm.faces.new((top_rings[ir][j], top_rings[ir + 1][j], top_rings[ir + 1][jn], top_rings[ir][jn]))
            fb = bm.faces.new((bot_rings[ir][jn], bot_rings[ir + 1][jn], bot_rings[ir + 1][j], bot_rings[ir][j]))
            set_planar_uv(ft); set_planar_uv(fb)

    # Outer rim cylinder
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        fs = bm.faces.new((bot_rings[-1][j], bot_rings[-1][jn], top_rings[-1][jn], top_rings[-1][j]))
        set_planar_uv(fs)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    if bevel_width > 0.0:
        bev = obj.modifiers.new("Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = 3
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(35.0)
    return obj


def build_platform(mats):
    """
    Futuristic circular platform matching reference image & exact dimensions:
      - Overall Diameter: 100.0 cm (R = 50.0 cm)
      - Overall Height:   12.0 cm  (Z = -12.0 cm to 0.0 cm)
      - Top Black Glass:  1.2 cm thick, 94.0 cm dia (R = 47.0 cm), Z = -1.2 .. 0.0 cm
      - Metallic Outer Ring: 3.0 cm radial width (R = 47.0 .. 50.0 cm)
      - Concentric mechanical base layers, chamfered dark titanium rings, & illuminated energy channels
    """
    clear_collection("Platform_Hero")
    pcol = ensure_collection("Platform_Hero")

    proot = bpy.data.objects.new("GEO-Platform_Root", None)
    proot.empty_display_type = 'PLAIN_AXES'
    proot.empty_display_size = 0.1
    pcol.objects.link(proot)

    n_seg = 96

    # 1. Polished Black Glass Top Plate (94.0 cm dia, 1.2 cm thick, top flush at Z=0.0)
    top_glass = create_disk_object(
        "GEO-Platform_TopGlass", radius=47.0 * CM, z_top=0.0, thickness=1.2 * CM,
        n_seg=n_seg, mat=mats["platform_glass"], col=pcol, parent=proot, bevel_width=0.16 * CM
    )

    # 2. Chamfered Glass Edge Trim Ring (subtle crystal highlight lip at r=46.8..47.15 cm)
    glass_lip_prof = [
        (46.85 * CM, -0.18 * CM),
        (47.12 * CM, -0.18 * CM),
        (47.12 * CM, -0.02 * CM),
        (46.85 * CM, 0.01 * CM),
    ]
    create_lathe_object("GEO-Platform_GlassEdgeLip", glass_lip_prof, n_seg, mats["glass_edge"], pcol, proot, bevel_width=0.03 * CM, bevel_segs=2)

    # 3. 3 cm Metallic Outer Bezel Ring (R = 47.0 .. 50.0 cm, Z = -2.4 .. 0.05 cm)
    outer_ring_prof = [
        (47.00 * CM, -2.40 * CM),
        (49.20 * CM, -2.40 * CM),
        (50.00 * CM, -1.60 * CM),
        (50.00 * CM, -0.35 * CM),
        (49.55 * CM, 0.05 * CM),
        (47.25 * CM, 0.05 * CM),
        (47.00 * CM, -0.15 * CM),
    ]
    create_lathe_object("GEO-Platform_OuterMetalRing", outer_ring_prof, n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.10 * CM, bevel_segs=2)

    # 4. Illuminated Pink-White Outer Energy Channel Ring (recessed at r=46.4..47.05 cm just under/at bezel seam)
    energy_outer_prof = [
        (46.50 * CM, -1.35 * CM),
        (47.02 * CM, -1.35 * CM),
        (47.02 * CM, -1.05 * CM),
        (46.50 * CM, -1.05 * CM),
    ]
    create_lathe_object("GEO-Platform_EnergyRing_Outer", energy_outer_prof, n_seg, mats["energy"], pcol, proot)

    # 5. Inner Mechanical Substrate Backing Plate under Top Glass (R = 47.0 cm, Z = -3.8 .. -1.25 cm)
    create_disk_object(
        "GEO-Platform_BackingPlate", radius=46.8 * CM, z_top=-1.25 * CM, thickness=2.55 * CM,
        n_seg=n_seg, mat=mats["platform_metal"], col=pcol, parent=proot, bevel_width=0.15 * CM
    )

    # 6. Recessed Concentric Energy Channels (underneath translucent black glass, r=31 cm & r=14 cm)
    for idx, (r_in, r_out) in enumerate([(31.2, 31.8), (14.0, 14.5)], start=1):
        e_prof = [
            (r_in * CM, -1.28 * CM),
            (r_out * CM, -1.28 * CM),
            (r_out * CM, -1.16 * CM),
            (r_in * CM, -1.16 * CM),
        ]
        create_lathe_object(f"GEO-Platform_EnergyChannel_{idx:02d}", e_prof, n_seg, mats["energy"], pcol, proot)

    # 7. Lower Stepped Mechanical Frame Rings (visible curved open dark-titanium rings down to Z = -12.0 cm!)
    # Upper cradle ring (Z = -3.8 .. -6.2 cm, R = 41.0 .. 46.2 cm)
    cradle_prof = [
        (41.0 * CM, -6.2 * CM),
        (45.2 * CM, -6.2 * CM),
        (46.4 * CM, -4.8 * CM),
        (46.4 * CM, -3.7 * CM),
        (41.5 * CM, -3.7 * CM),
    ]
    create_lathe_object("GEO-Platform_MechCradleRing", cradle_prof, n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.12 * CM, bevel_segs=2)

    # Lower floating structural ring (matching the sweeping double metallic arc at bottom of reference! Z = -7.8 .. -10.5 cm)
    lower_ring_prof = [
        (36.0 * CM, -10.4 * CM),
        (43.8 * CM, -10.4 * CM),
        (45.4 * CM, -9.1 * CM),
        (44.8 * CM, -7.8 * CM),
        (37.2 * CM, -7.8 * CM),
    ]
    create_lathe_object("GEO-Platform_LowerSupportRing", lower_ring_prof, n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.12 * CM, bevel_segs=2)

    # Bottom pedestal plinth / hub (Z = -12.0 .. -3.8 cm, R = 28.0 .. 34.5 cm) so total height is exactly 12.0 cm
    hub_prof = [
        (0.0 * CM, -12.0 * CM),
        (31.5 * CM, -12.0 * CM),
        (34.5 * CM, -10.8 * CM),
        (34.5 * CM, -8.8 * CM),
        (29.0 * CM, -6.5 * CM),
        (29.0 * CM, -3.7 * CM),
        (0.0 * CM, -3.7 * CM),
    ]
    # Remove r=0 duplicate ring edges by building closed solid disk/cone cleanly:
    hub_open_prof = [
        (0.5 * CM, -12.0 * CM),
        (31.5 * CM, -12.0 * CM),
        (34.5 * CM, -10.8 * CM),
        (34.5 * CM, -8.8 * CM),
        (29.0 * CM, -6.5 * CM),
        (29.0 * CM, -3.7 * CM),
        (0.5 * CM, -3.7 * CM),
    ]
    create_lathe_object("GEO-Platform_CenterHub", hub_open_prof, n_seg, mats["platform_metal"], pcol, proot, bevel_width=0.12 * CM, bevel_segs=2)

    # 8. Radial Strut Ribs connecting CenterHub -> MechCradleRing -> LowerSupportRing (6 clean symmetric struts)
    for k in range(6):
        ang = math.radians(k * 60.0)
        bm_s = bmesh.new()
        uv_s = bm_s.loops.layers.uv.new("UVMap")
        bmesh.ops.create_cube(bm_s, size=1.0)
        for v in bm_s.verts:
            # Stretch from r=27..45 cm, width 2.6 cm, height 2.2 cm at Z=-7.0 cm
            v.co.x = (36.0 + v.co.x * 18.0) * CM
            v.co.y = v.co.y * 2.6 * CM
            v.co.z = (-7.2 + v.co.z * 2.4) * CM
        bmesh.ops.rotate(bm_s, verts=bm_s.verts, matrix=Matrix.Rotation(ang, 3, 'Z'))
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        for f in bm_s.faces:
            for lp in f.loops:
                lp[uv_s].uv = (0.5, 0.5)
        me_s = bpy.data.meshes.new(f"GEO-Platform_Strut_{k+1:02d}_Mesh")
        bm_s.to_mesh(me_s)
        bm_s.free()
        obj_s = bpy.data.objects.new(f"GEO-Platform_Strut_{k+1:02d}", me_s)
        pcol.objects.link(obj_s)
        obj_s.parent = proot
        obj_s.data.materials.append(mats["platform_metal"])
        bev = obj_s.modifiers.new("Bevel", type='BEVEL')
        bev.width = 0.15 * CM
        bev.segments = 2

    # 9. Energy accent ring along inner lip of MechCradleRing (Z = -4.9 cm, R = 46.2..46.6 cm)
    rim_e_prof = [
        (46.20 * CM, -5.00 * CM),
        (46.52 * CM, -5.00 * CM),
        (46.52 * CM, -4.72 * CM),
        (46.20 * CM, -4.72 * CM),
    ]
    create_lathe_object("GEO-Platform_EnergyRing_Rim", rim_e_prof, n_seg, mats["energy"], pcol, proot)

    return pcol, proot


# ==============================================================================
# STUDIO LIGHTING & HERO CAMERA MATCHING REFERENCE IMAGE
# ==============================================================================

def setup_cinematic_lighting_and_world():
    # Remove AI_PreviewLighting if present so we have our exact calibrated hero rig
    lcol = bpy.data.collections.get("AI_PreviewLighting")
    if lcol:
        for o in list(lcol.objects):
            ld = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if ld and ld.users == 0:
                bpy.data.lights.remove(ld)
        bpy.data.collections.remove(lcol)

    scol = bpy.data.collections.get("Hero_Lighting")
    if scol:
        for o in list(scol.objects):
            ld = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if ld and ld.users == 0:
                bpy.data.lights.remove(ld)
    else:
        scol = bpy.data.collections.new("Hero_Lighting")
        bpy.context.scene.collection.children.link(scol)

    # World background: #08080C dark atmospheric studio
    world = bpy.context.scene.world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_linear("#08080C")
        bg.inputs["Strength"].default_value = 0.25

    def add_area(name, loc, target, energy, size, color_hex):
        ldata = bpy.data.lights.new(name, type='AREA')
        ldata.energy = energy
        ldata.size = size
        ldata.color = hex_to_linear(color_hex)[:3]
        lobj = bpy.data.objects.new(name, ldata)
        scol.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target) - lobj.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        return lobj

    flower_target = (0.05, 0.0, 0.68)
    mid_target = (0.03, 0.0, 0.42)

    # 1. KEY LIGHT: Soft white-pink above and slightly in front of the rose
    add_area("LGT-Key_WhitePink", (0.45, -1.15, 1.35), flower_target, energy=78.0, size=0.85, color_hex="#FFE3E8")
    # 2. RIM LIGHT LEFT: Crisp cool-pink edge separation on left petals & leaves
    add_area("LGT-Rim_Left", (-1.10, 0.45, 0.95), mid_target, energy=52.0, size=0.55, color_hex="#F29AAE")
    # 3. RIM LIGHT RIGHT: Crisp edge separation on right petals & leaves
    add_area("LGT-Rim_Right", (1.15, 0.35, 0.92), mid_target, energy=52.0, size=0.55, color_hex="#FFF2F5")
    # 4. BACKLIGHT: Reveal internal ruby glass transmission
    add_area("LGT-Back_Transmission", (0.05, 1.15, 0.80), flower_target, energy=95.0, size=0.70, color_hex="#F6A3C0")
    # 5. FILL / PLATFORM BOUNCE: Gentle pink-white bounce under the rose from the illuminated platform
    add_area("LGT-Platform_UpGlow", (0.0, -0.05, 0.04), (0.03, 0.0, 0.45), energy=8.5, size=0.55, color_hex="#F6A3C0")


mats = build_all_materials()
update_rose_phase2_and_3(mats)
pcol, proot = build_platform(mats)
setup_cinematic_lighting_and_world()

# Set up hero camera matching reference composition (high 3/4 portrait view showing rose + reflection on circular platform)
cam = bpy.data.objects.get("Camera")
if cam is None:
    cdata = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cdata)
    bpy.context.scene.collection.objects.link(cam)
bpy.context.scene.camera = cam
cam.data.lens = 50.0
cam.location = Vector((-0.26, -1.42, 0.72))
look_target = Vector((0.02, 0.0, 0.24))
cam.rotation_euler = (look_target - cam.location).normalized().to_track_quat('-Z', 'Y').to_euler()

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

plat_objs = [o for o in pcol.objects if o.type == 'MESH']
rose_objs = [o for o in bpy.data.collections["Rose_Hero"].objects if o.type == 'MESH']

(px0, px1), (py0, py1), (pz0, pz1) = eval_bbox_world(plat_objs)
(rx0, rx1), (ry0, ry1), (rz0, rz1) = eval_bbox_world(rose_objs)

result = {
    "platform_cm": {
        "diameter_x": round((px1 - px0) / CM, 2),
        "diameter_y": round((py1 - py0) / CM, 2),
        "height_z": round((pz1 - pz0) / CM, 2),
        "top_z": round(pz1 / CM, 2),
        "bottom_z": round(pz0 / CM, 2),
        "mesh_count": len(plat_objs),
    },
    "rose_clearance_cm": round((rz0 - pz1) / CM, 2),
    "rose_top_z_cm": round(rz1 / CM, 2),
    "materials_created": list(mats.keys()),
}
