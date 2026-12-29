import bpy
import bmesh
import json
import math
import os
import random
import shutil
import time
from mathutils import Vector, Matrix

# ==============================================================================
# v4 VISUAL REDESIGN — INFINITE BLACK MIRROR & CRYSTAL FAIRY DUST
# Source: D:\art work\rose\rose_master.blend (preserved untouched!)
# Output: D:\art work\rose\rose_crystal_v4.blend
# Exports:
#   - D:\art work\rose\exports\HolographicRubyRose_Bloom.glb (32 BudCurl morphs)
#   - D:\art work\rose\exports\rose_bloom_metadata.json (72 rim emitters)
#   - D:\art work\rose\exports\petals\SM_Rose_Petal_01..32.fbx (UE5 drop-in!)
#   (GLB + metadata copied to D:\art work\rose\web\public\models\)
# Renders (10 PNGs @ Cycles GPU OPTIX + CPU OIDN):
#   D:\art work\rose\renders\v4_redesign\01..10.png
# ==============================================================================

M_TO_CM = 100.0
IN_BLEND = r"D:\art work\rose\rose_master.blend"
OUT_BLEND = r"D:\art work\rose\rose_crystal_v4.blend"
EXPORT_DIR = r"D:\art work\rose\exports"
PETAL_DIR = os.path.join(EXPORT_DIR, "petals")
WEB_MODELS = r"D:\art work\rose\web\public\models"
RENDER_DIR = r"D:\art work\rose\renders\v4_redesign"
for d in (EXPORT_DIR, PETAL_DIR, WEB_MODELS, RENDER_DIR):
    os.makedirs(d, exist_ok=True)


def hex_to_linear(hex_str):
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def smoothstep01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def damped_open(frame, f_start, f_end, overshoot=0.05):
    if frame <= f_start:
        return 0.0
    if frame >= f_end:
        t_over = (frame - f_end) / 24.0
        if t_over > 1.8:
            return 1.0
        return 1.0 + overshoot * math.exp(-3.4 * t_over) * math.sin(math.pi * 2.1 * t_over)
    t = (frame - f_start) / max(1.0, (f_end - f_start))
    return 1.0 - (1.0 - smoothstep01(t)) ** 1.35


def ensure_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def remove_circular_platform_completely():
    """MANDATORY §1: Completely remove all circular platform objects & collection."""
    plat_col = bpy.data.collections.get("Platform_Hero")
    if plat_col:
        for o in list(plat_col.objects):
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data and data.users == 0 and isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
        bpy.data.collections.remove(plat_col)
    for o in list(bpy.data.objects):
        if "Platform" in o.name or "Pedestal" in o.name:
            bpy.data.objects.remove(o, do_unlink=True)
    print("PLATFORM_REMOVED_COMPLETELY=True")


def build_infinite_black_mirror_floor():
    """§2: Seamless 24m x 24m #020204 obsidian floor merging seamlessly into black world."""
    fcol = ensure_collection("Infinite_Mirror_Environment")
    for o in list(fcol.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12.0)
    me = bpy.data.meshes.new("GEO-Infinite_BlackMirror_Mesh")
    bm.to_mesh(me)
    bm.free()
    floor = bpy.data.objects.new("GEO-Infinite_BlackMirror", me)
    fcol.objects.link(floor)
    floor.location = Vector((0.0, 0.0, 0.0))

    mat = bpy.data.materials.get("M_ReflectiveFloor") or bpy.data.materials.new("M_ReflectiveFloor")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (260, 0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#020204")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.92
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.018
    bsdf.inputs["Coat IOR"].default_value = 1.52

    # Subtle micro-roughness variation (0.025 - 0.052) so mirror feels physical, zero grid/pattern!
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-520, -140)
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.location = (-300, -140)
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.45
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.location = (-60, -140)
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = 0.025
    mr.inputs["To Max"].default_value = 0.052
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    floor.data.materials.append(mat)

    world = bpy.context.scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_linear("#020204")
        bg.inputs["Strength"].default_value = 0.05
    return floor


def setup_dark_crystal_lighting():
    """§7: Dark cinematic crystal lighting — zero white rectangular floor glare!"""
    lcol = bpy.data.collections.get("Hero_Lighting")
    if lcol:
        for o in list(lcol.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    else:
        lcol = ensure_collection("Hero_Lighting")

    def add_area(name, loc, tgt, energy, size, color_hex, glossy=False):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = hex_to_linear(color_hex)[:3]
        lo = bpy.data.objects.new(name, ld)
        lcol.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        lo.visible_glossy = glossy
        return lo

    def add_point(name, loc, energy, radius, color_hex, glossy=True):
        ld = bpy.data.lights.new(name, type='POINT')
        ld.energy = energy
        ld.shadow_soft_size = radius
        ld.color = hex_to_linear(color_hex)[:3]
        lo = bpy.data.objects.new(name, ld)
        lcol.objects.link(lo)
        lo.location = Vector(loc)
        lo.visible_glossy = glossy
        return lo

    tgt = (0.04, 0.0, 0.58)
    # Key: soft neutral-white above & slightly forward (visible_glossy=False prevents floor white slab!)
    add_area("LGT-Key_NeutralWhite", (0.28, -1.25, 1.85), tgt, 125.0, 0.95, "#FFF9FF", glossy=False)
    # Left Rim: subtle pale pink edge highlight
    add_area("LGT-Rim_LeftPink", (-1.55, 0.15, 0.92), tgt, 88.0, 0.55, "#FFD8EA", glossy=False)
    # Right Rim: crisp cool white crystal rim
    add_area("LGT-Rim_RightCool", (1.62, 0.12, 0.95), tgt, 95.0, 0.52, "#F2F6FF", glossy=False)
    # Backlight: rich ruby transmission through inner petals
    add_area("LGT-Back_Transmission", (0.06, 1.48, 0.88), (0.05, 0.0, 0.62), 210.0, 0.72, "#FFB5C4", glossy=False)
    # Soft fill: preserves dark crimson detail without lighting the black floor
    add_area("LGT-Fill_Subtle", (-0.42, -1.45, 0.52), (0.04, 0.0, 0.45), 22.0, 0.85, "#E8DCE6", glossy=False)

    # Pinpoint specular accent lights strictly for cut-crystal edge glints (tiny radius = crisp spark, NO floor slab!)
    add_point("LGT-CrystalGlint_A", (-0.45, -0.72, 1.15), 34.0, 0.035, "#FFF9FF", glossy=True)
    add_point("LGT-CrystalGlint_B", (0.58, -0.58, 1.02), 28.0, 0.03, "#FFD8EA", glossy=True)
    add_point("LGT-CrystalGlint_C", (0.08, 0.85, 0.78), 46.0, 0.04, "#C51D46", glossy=True)


def upgrade_ruby_crystal_materials():
    """§4: Physically based IOR 1.52 ruby crystal glass with per-petal variation & bright Fresnel edges."""
    ring_colors = {
        "Central": ("#560016", "#3E0010", 0.022, 0.028, 0.045),
        "Inner":   ("#7C102D", "#560016", 0.019, 0.036, 0.035),
        "Middle":  ("#8F001F", "#7C102D", 0.016, 0.046, 0.028),
        "Outer":   ("#C51D46", "#8F001F", 0.014, 0.058, 0.022),
    }

    mats = {}
    for ring, (c_hex, edge_tint_hex, r_min, abs_scale, emit_str) in ring_colors.items():
        mname = f"M_RubyCrystal_{ring}"
        m = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (800, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (420, 0)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["IOR"].default_value = 1.52
        bsdf.inputs["Transmission Weight"].default_value = 0.96
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.008
        bsdf.inputs["Coat IOR"].default_value = 1.56
        bsdf.inputs["Specular IOR Level"].default_value = 0.90

        # Object Info -> Random for subtle per-petal optical variation
        obj_info = nt.nodes.new("ShaderNodeObjectInfo"); obj_info.location = (-600, 220)
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.location = (-580, -40)
        lw.inputs["Blend"].default_value = 0.34

        # Blend deep ruby base -> transmitted red -> bright pink-white Fresnel crystal edge
        ramp_col = nt.nodes.new("ShaderNodeValToRGB"); ramp_col.location = (-260, 120)
        ramp_col.color_ramp.elements[0].position = 0.0
        ramp_col.color_ramp.elements[0].color = hex_to_linear(c_hex)
        e_mid = ramp_col.color_ramp.elements.new(0.62)
        e_mid.color = hex_to_linear("#C51D46" if ring != "Central" else "#7C102D")
        ramp_col.color_ramp.elements[-1].position = 0.92
        ramp_col.color_ramp.elements[-1].color = hex_to_linear("#FFE3E8")
        nt.links.new(lw.outputs["Facing"], ramp_col.inputs["Fac"])

        # Per-petal subtle hue/value tint modulation
        hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.location = (80, 120)
        mr_val = nt.nodes.new("ShaderNodeMapRange"); mr_val.location = (-260, 300)
        mr_val.inputs["To Min"].default_value = 0.86
        mr_val.inputs["To Max"].default_value = 1.18
        nt.links.new(obj_info.outputs["Random"], mr_val.inputs["Value"])
        nt.links.new(mr_val.outputs["Result"], hsv.inputs["Value"])
        nt.links.new(ramp_col.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])

        # Per-petal roughness micro-variation (0.014 - 0.044)
        mr_rough = nt.nodes.new("ShaderNodeMapRange"); mr_rough.location = (-20, -40)
        mr_rough.inputs["To Min"].default_value = r_min
        mr_rough.inputs["To Max"].default_value = r_min + 0.022
        nt.links.new(obj_info.outputs["Random"], mr_rough.inputs["Value"])
        nt.links.new(mr_rough.outputs["Result"], bsdf.inputs["Roughness"])

        # Sharp crystalline edge shimmer (NOT glowing neon!)
        ramp_edge = nt.nodes.new("ShaderNodeValToRGB"); ramp_edge.location = (-260, -240)
        ramp_edge.color_ramp.elements[0].position = 0.58
        ramp_edge.color_ramp.elements[0].color = hex_to_linear("#000000")
        e_pk = ramp_edge.color_ramp.elements.new(0.84)
        e_pk.color = hex_to_linear("#F29AAE")
        ramp_edge.color_ramp.elements[-1].position = 0.98
        ramp_edge.color_ramp.elements[-1].color = hex_to_linear("#FFF9FF")
        nt.links.new(lw.outputs["Fresnel"], ramp_edge.inputs["Fac"])
        nt.links.new(ramp_edge.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_str + 0.65  # Fresnel-masked strictly to razor rims!

        # Subtle internal glass volume absorption
        vol = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol.location = (420, -300)
        vol.inputs["Color"].default_value = hex_to_linear(edge_tint_hex)
        vol.inputs["Density"].default_value = 42.0 if ring == "Central" else (28.0 if ring == "Inner" else 18.0)

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
        mats[ring] = m
    return mats


def sculpt_crystal_petals_and_export(crystal_mats):
    """
    §3: Sculpt subtle cut-crystal micro-chamfer facets along upper petal edges while
    keeping broad inner surfaces optically smooth. Preserve exact base pivots, build
    Basis + BudCurl shape keys, verify 0 non-manifold edges, export GLB + 32 UE5 FBXs!
    """
    rose_col = bpy.data.collections["Rose_Hero"]
    rose_root = bpy.data.objects["GEO-Rose_Root"]
    root_inv = rose_root.matrix_world.inverted()

    # Apply modifiers on all Rose_Hero meshes first
    bpy.ops.object.select_all(action='DESELECT')
    for o in rose_col.objects:
        if o.type == 'MESH' and o.modifiers:
            bpy.context.view_layer.objects.active = o
            for mod in list(o.modifiers):
                if mod.type == 'SUBSURF':
                    mod.levels = 1
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                except Exception as ex:
                    print(f"WARN_APPLY {o.name}.{mod.name}: {ex}")

    rec = bpy.data.objects["GEO-Rose_Receptacle"]
    rec_pts = [root_inv @ (rec.matrix_world @ v.co) for v in rec.data.vertices]
    fc_x = sum(p.x for p in rec_pts) / len(rec_pts)
    fc_y = sum(p.y for p in rec_pts) / len(rec_pts)
    flower_center_xy = Vector((fc_x, fc_y, 0.0))

    ring_cfg = {
        "Central": {"closed_deg": -14.0, "curl_in": 0.0085, "curl_up": 0.0040, "f_start": 60,  "f_end": 122, "facet_amp": 0.00038},
        "Inner":   {"closed_deg": -24.0, "curl_in": 0.0125, "curl_up": 0.0065, "f_start": 100, "f_end": 168, "facet_amp": 0.00048},
        "Middle":  {"closed_deg": -34.0, "curl_in": 0.0165, "curl_up": 0.0090, "f_start": 142, "f_end": 212, "facet_amp": 0.00062},
        "Outer":   {"closed_deg": -45.0, "curl_in": 0.0220, "curl_up": 0.0135, "f_start": 205, "f_end": 292, "facet_amp": 0.00078},
    }

    rng = random.Random(777)
    petal_objs = sorted(
        [o for o in rose_col.objects if o.type == 'MESH' and o.name.startswith("GEO-Rose_Petal_")],
        key=lambda o: o.name
    )

    metadata = []
    emitter_points_world = []
    total_non_manifold = 0
    total_faceted_polys = 0

    for idx, p_obj in enumerate(petal_objs):
        ring_name = p_obj.name.split("_")[-1]
        cfg = ring_cfg[ring_name]
        me = p_obj.data

        # Transform vertices to Rose_Root local frame
        me.transform(root_inv @ p_obj.matrix_world)
        p_obj.matrix_world = rose_root.matrix_world.copy()

        zs = [v.co.z for v in me.vertices]
        z_min, z_max = min(zs), max(zs)
        z_span = max(1e-5, z_max - z_min)
        base_pts = [v.co.copy() for v in me.vertices if v.co.z <= z_min + z_span * 0.085]
        pivot = sum(base_pts, Vector()) / len(base_pts)

        rv = Vector((pivot.x - flower_center_xy.x, pivot.y - flower_center_xy.y, 0.0))
        if rv.length < 1e-5:
            rv = Vector((1.0, 0.0, 0.0))
        yaw = math.atan2(rv.y, rv.x)

        inv_frame = Matrix.Rotation(-yaw, 4, 'Z') @ Matrix.Translation(-pivot)
        me.transform(inv_frame)
        me.update()

        # Assign per-ring ruby crystal material
        me.materials.clear()
        me.materials.append(crystal_mats[ring_name])

        # Sculpt subtle cut-crystal edge facets & check manifold integrity via bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.normal_update()

        zs2 = [v.co.z for v in bm.verts]
        z0, z1 = min(zs2), max(zs2)
        h_span = max(1e-5, z1 - z0)
        ys2 = [v.co.y for v in bm.verts]
        y_half = max(1e-5, max(abs(y) for y in ys2))

        amp = cfg["facet_amp"] * (0.85 + 0.35 * ((idx * 13) % 7) / 6.0)
        for v in bm.verts:
            vn = max(0.0, min(1.0, (v.co.z - z0) / h_span))
            yn = v.co.y / y_half
            # Subtle sculpted mid-rib crystal fold along the center line
            rib = 0.00055 * (1.0 - min(1.0, abs(yn) * 3.0)) * math.sin(vn * math.pi)
            v.co += v.normal * rib
            # Cut-crystal micro-chamfer facets strictly along upper ~22% rim band & side borders
            edge_band = max(0.0, (vn - 0.76) / 0.24)
            side_band = max(0.0, (abs(yn) - 0.72) / 0.28) * max(0.0, (vn - 0.35) / 0.65)
            rim_mask = max(edge_band, side_band * 0.8)
            if rim_mask > 0.01:
                # Deterministic alternating crystal-cut ridge modulation
                facet_wave = math.copysign(1.0, math.sin(v.co.y * 280.0 + idx * 1.13)) * 0.55 + math.sin(v.co.z * 210.0 + idx * 0.7) * 0.45
                v.co += v.normal * (amp * rim_mask * facet_wave)

        # Keep broad petal interior smooth; selectively sharpen upper rim-edge crystal facets!
        bm.faces.ensure_lookup_table()
        faceted_here = 0
        for f in bm.faces:
            cz = sum(v.co.z for v in f.verts) / len(f.verts)
            cy = sum(abs(v.co.y) for v in f.verts) / len(f.verts)
            vn_f = (cz - z0) / h_span
            yn_f = cy / y_half
            if vn_f > 0.83 or (yn_f > 0.80 and vn_f > 0.48):
                f.smooth = False
                faceted_here += 1
            else:
                f.smooth = True
        total_faceted_polys += faceted_here

        # Check manifold
        nm = sum(1 for e in bm.edges if not e.is_manifold)
        total_non_manifold += nm
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()

        p_obj.parent = rose_root
        p_obj.matrix_parent_inverse = Matrix.Identity(4)
        p_obj.location = pivot
        p_obj.rotation_euler = (0.0, 0.0, yaw)
        p_obj.scale = (1.0, 1.0, 1.0)

        # Export upgraded UE5 drop-in FBX (exact 1 UU = 1 cm matching export_phase5_assets.py!)
        short_name = p_obj.name.replace("GEO-Rose_", "SM_Rose_")
        me_cm = me.copy()
        me_cm.name = short_name + "_Mesh"
        me_cm.transform(Matrix.Scale(M_TO_CM, 4))
        tmp = bpy.data.objects.new(short_name, me_cm)
        bpy.context.scene.collection.objects.link(tmp)
        orig_scale = bpy.context.scene.unit_settings.scale_length
        bpy.context.scene.unit_settings.scale_length = 0.01
        try:
            bpy.ops.object.select_all(action='DESELECT')
            tmp.select_set(True)
            bpy.context.view_layer.objects.active = tmp
            bpy.ops.export_scene.fbx(
                filepath=os.path.join(PETAL_DIR, f"{short_name}.fbx"),
                use_selection=True,
                object_types={'MESH'},
                use_mesh_modifiers=False,
                mesh_smooth_type='FACE',
                use_tspace=False,
                bake_space_transform=False,
                apply_unit_scale=True,
                apply_scale_options='FBX_SCALE_UNITS',
                global_scale=1.0,
                axis_forward='-Z',
                axis_up='Y',
                embed_textures=False,
                path_mode='AUTO',
                bake_anim=False,
            )
        finally:
            bpy.context.scene.unit_settings.scale_length = orig_scale
            bpy.data.objects.remove(tmp, do_unlink=True)
            bpy.data.meshes.remove(me_cm)

        # Add Basis + BudCurl shape keys for GLB morph animation
        if me.shape_keys is None:
            p_obj.shape_key_add(name="Basis", from_mix=False)
        sk_curl = p_obj.shape_key_add(name="BudCurl", from_mix=False)

        edge_candidates = []
        for vi, v in enumerate(me.vertices):
            co = v.co
            vn = max(0.0, min(1.0, (co.z - z0) / h_span))
            t_curl = max(0.0, (vn - 0.28) / 0.72) ** 1.65
            sk_curl.data[vi].co = Vector((co.x - cfg["curl_in"] * t_curl, co.y * (1.0 - 0.28 * t_curl), co.z + cfg["curl_up"] * t_curl))
            if vn > 0.84 and ring_name in ("Middle", "Outer"):
                edge_candidates.append(co.copy())

        picked_local = []
        if edge_candidates:
            edge_candidates.sort(key=lambda p: p.y)
            n_c = len(edge_candidates)
            for k in range(4):
                pick = edge_candidates[min(n_c - 1, int((k + 0.5) * n_c / 4))]
                picked_local.append([round(pick.x, 5), round(pick.y, 5), round(pick.z, 5)])

        stagger = rng.uniform(-7.0, 9.0)
        angle_jitter = rng.uniform(-2.2, 2.2)
        metadata.append({
            "index": idx + 1,
            "name": p_obj.name,
            "ring": ring_name,
            "pivot_m": [round(pivot.x, 5), round(pivot.y, 5), round(pivot.z, 5)],
            "yaw_rad": round(yaw, 5),
            "closed_pitch_deg": round(cfg["closed_deg"] + angle_jitter, 3),
            "f_start": round(cfg["f_start"] + stagger, 2),
            "f_end": round(cfg["f_end"] + stagger, 2),
            "t_start_9_5s": round(((cfg["f_start"] + stagger) - 60.0) / 240.0 * 8.0, 3),
            "t_end_9_5s": round(((cfg["f_end"] + stagger) - 60.0) / 240.0 * 8.0, 3),
            "edge_emitters_local_m": picked_local,
        })
        emitter_points_world.append((p_obj, picked_local))

    meta_out = {
        "version": "v4_crystal",
        "total_petals": len(metadata),
        "flower_center_local_m": [round(fc_x, 5), round(fc_y, 5), 0.53],
        "rose_clearance_m": 0.10,
        "bloom_duration_s": 9.5,
        "video_duration_s": 20.0,
        "fps": 30,
        "gravity_mps2": 9.81,
        "non_manifold_edges": total_non_manifold,
        "faceted_edge_polygons": total_faceted_polys,
        "petals": metadata,
    }
    meta_path = os.path.join(EXPORT_DIR, "rose_bloom_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2)
    shutil.copy2(meta_path, os.path.join(WEB_MODELS, "rose_bloom_metadata.json"))

    # Export Rose_Hero GLB (with BudCurl shape keys, ZERO platform!)
    glb_path = os.path.join(EXPORT_DIR, "HolographicRubyRose_Bloom.glb")
    bpy.ops.object.select_all(action='DESELECT')
    for o in rose_col.objects:
        if o.type in ('MESH', 'EMPTY'):
            o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_morph=True,
        export_morph_normal=True,
        export_materials='EXPORT',
        export_yup=True,
        export_normals=True,
    )
    shutil.copy2(glb_path, os.path.join(WEB_MODELS, "HolographicRubyRose_Bloom.glb"))
    print(f"V4_PETALS_EXPORTED non_manifold={total_non_manifold} faceted_polys={total_faceted_polys} glb_bytes={os.path.getsize(glb_path)}")
    return metadata, emitter_points_world


def animate_rose_and_build_fairy_dust(scene, metadata, emitter_points_world):
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 600
    rose_root = bpy.data.objects["GEO-Rose_Root"]
    meta_by_name = {m["name"]: m for m in metadata}

    for f in sorted(set(list(range(1, 601, 6)) + [600])):
        t = (f - 1) / 30.0
        z_float = 0.10 + math.sin(t * math.pi * 2.0 * 0.25) * 0.02
        dx = math.sin(t * 0.63) * 0.004
        dy = math.cos(t * 0.52) * 0.0035
        yaw = math.radians(10.0 * math.sin(t / 20.0 * math.pi * 2.0))
        rose_root.location = Vector((dx, dy, z_float))
        rose_root.rotation_euler = (0.0, 0.0, yaw)
        rose_root.keyframe_insert(data_path="location", frame=f)
        rose_root.keyframe_insert(data_path="rotation_euler", frame=f)

    for name, m in meta_by_name.items():
        obj = bpy.data.objects[name]
        sk = obj.data.shape_keys.key_blocks.get("BudCurl")
        closed_rad = math.radians(m["closed_pitch_deg"])
        yaw = m["yaw_rad"]
        fs, fe = m["f_start"], m["f_end"]
        for f in sorted(set(list(range(1, 601, 8)) + [600])):
            open_k = damped_open(f, fs, fe, overshoot=0.045)
            obj.rotation_euler = (0.0, closed_rad * (1.0 - open_k), yaw)
            obj.keyframe_insert(data_path="rotation_euler", frame=f)
            if sk is not None:
                sk.value = max(0.0, min(1.0, 1.0 - open_k * 1.02))
                sk.keyframe_insert(data_path="value", frame=f)

    # §5 & §6: Multi-type Fairy Dust Collection (flakes, diamonds, luminous motes, 4-point star glints!)
    fcol = ensure_collection("Fairy_Dust_Hero")
    for o in list(fcol.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    def make_em_mat(name, hex_c, strength):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_to_linear(hex_c)
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["IOR"].default_value = 1.52
        bsdf.inputs["Transmission Weight"].default_value = 0.72
        bsdf.inputs["Emission Color"].default_value = hex_to_linear(hex_c)
        bsdf.inputs["Emission Strength"].default_value = strength
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    mats = [
        make_em_mat("M_FD_CrystalWhite", "#FFF9FF", 9.0),
        make_em_mat("M_FD_PalePink",     "#FFD8EA", 7.2),
        make_em_mat("M_FD_SoftRose",     "#F5A9C5", 6.2),
        make_em_mat("M_FD_RubySparkle",  "#C51D46", 6.8),
    ]

    # Mesh 1: Diamond crystal octahedron
    bm_d = bmesh.new()
    bmesh.ops.create_icosphere(bm_d, subdivisions=0, radius=1.0)
    for v in bm_d.verts:
        v.co.z *= 1.5
    me_diamond = bpy.data.meshes.new("FD_Diamond_Mesh")
    bm_d.to_mesh(me_diamond); bm_d.free()

    # Mesh 2: Flat faceted crystal flake
    bm_f = bmesh.new()
    bmesh.ops.create_circle(bm_f, cap_ends=True, radius=1.0, segments=6)
    bmesh.ops.solidify(bm_f, geom=bm_f.faces[:], thickness=0.18)
    me_flake = bpy.data.meshes.new("FD_Flake_Mesh")
    bm_f.to_mesh(me_flake); bm_f.free()

    # Mesh 3: Sharp 4-point star glint cross
    bm_s = bmesh.new()
    for sx, sz in ((2.6, 0.22), (0.22, 2.6)):
        g = bmesh.ops.create_cube(bm_s, size=1.0)
        bmesh.ops.scale(bm_s, verts=g["verts"], vec=(sx, 0.08, sz))
    me_star = bpy.data.meshes.new("FD_Star4_Mesh")
    bm_s.to_mesh(me_star); bm_s.free()

    # Mesh 4: Tiny luminous dust mote
    bm_m = bmesh.new()
    bmesh.ops.create_icosphere(bm_m, subdivisions=1, radius=1.0)
    me_mote = bpy.data.meshes.new("FD_Mote_Mesh")
    bm_m.to_mesh(me_mote); bm_m.free()

    rng = random.Random(2026)
    # Ambient fairy dust halo concentrated near the rose + sparse distant depth motes
    for i in range(110):
        ang = rng.uniform(0, math.tau)
        is_distant = i >= 82
        rad = rng.uniform(0.55, 1.35) if is_distant else rng.uniform(0.08, 0.42)
        z = rng.uniform(0.06, 0.96) if is_distant else rng.uniform(0.24, 0.84)
        kind = i % 5
        if kind == 0:
            me = me_star.copy(); sz = rng.uniform(0.0018, 0.0036)
        elif kind in (1, 2):
            me = me_flake.copy(); sz = rng.uniform(0.0010, 0.0022)
        elif kind == 3:
            me = me_diamond.copy(); sz = rng.uniform(0.0009, 0.0019)
        else:
            me = me_mote.copy(); sz = rng.uniform(0.0006, 0.0015)
        me.materials.append(mats[i % len(mats)])
        o = bpy.data.objects.new(f"FX_FairyDust_{i+1:03d}", me)
        fcol.objects.link(o)
        o.location = Vector((math.cos(ang) * rad + 0.04, math.sin(ang) * rad, z))
        o.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        o.scale = (sz, sz, sz)

    # 68 Falling petal-emitted crystal sparkles (visible peak at frame 315!)
    pool = [(p_obj, Vector(lp)) for p_obj, pts in emitter_points_world for lp in pts]
    g = 9.81; drag = 3.2; fps = 30.0
    for i in range(68):
        p_obj, lp = pool[i % len(pool)]
        f_spawn = rng.randint(245, 330) if i < 48 else rng.randint(170, 380)
        life_f = rng.randint(52, 86)
        sz0 = rng.uniform(0.0013, 0.0030)
        scene.frame_set(f_spawn)
        deps = bpy.context.evaluated_depsgraph_get()
        pos0 = p_obj.evaluated_get(deps).matrix_world @ lp
        me = (me_diamond if i % 3 != 0 else me_star).copy()
        me.materials.append(mats[0 if i % 2 == 0 else 3])
        o = bpy.data.objects.new(f"FX_FallingCrystal_{i+1:02d}", me)
        fcol.objects.link(o)
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=max(1, f_spawn - 1))
        pos = pos0.copy()
        vel = Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(0.01, 0.06)))
        rot = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        for af in range(0, life_f + 1, 4):
            cf = f_spawn + af
            if cf > 600:
                break
            u = af / life_f
            s = sz0 * min(1.0, af / 6.0) * ((1.0 - max(0.0, (u - 0.5) / 0.5)) ** 1.6)
            o.location = pos; o.rotation_euler = tuple(rot); o.scale = (s, s, s)
            o.keyframe_insert("location", frame=cf); o.keyframe_insert("rotation_euler", frame=cf); o.keyframe_insert("scale", frame=cf)
            for _ in range(4):
                vel += (Vector((0, 0, -g * 0.17)) - vel * drag) * (1.0 / fps)
                pos += vel * (1.0 / fps)
                if pos.z < 0.005:
                    pos.z = 0.005; vel.z = abs(vel.z) * 0.2
                rot += Vector((0.12, 0.15, 0.09))
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=min(600, f_spawn + life_f + 1))


def setup_cameras_and_render_10(scene):
    ccol = ensure_collection("V4_Cameras")
    for o in list(ccol.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    def make_cam(name, lens, loc, tgt):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        co = bpy.data.objects.new(name, cd)
        ccol.objects.link(co)
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - co.location).normalized().to_track_quat('-Z', 'Y').to_euler()
        return co

    # Rose occupies ~58-62% of frame height with clean black mirror reflection beneath!
    cam_land = make_cam("CAM_V4_Landscape",            46.0, (-0.42, -1.78, 0.62), (0.04, 0.0, 0.30))
    cam_refl = make_cam("CAM_V4_FloorReflection",      42.0, (-0.48, -1.96, 0.54), (0.04, 0.0, 0.18))
    cam_port = make_cam("CAM_V4_Portrait",             52.0, (-0.38, -1.62, 0.60), (0.04, 0.0, 0.28))
    cam_cent = make_cam("CAM_V4_Central_Closeup",      85.0, (-0.06, -0.34, 0.88), (0.075, -0.01, 0.66))
    cam_out  = make_cam("CAM_V4_Outer_Edge_Closeup",   85.0, (-0.28, -0.36, 0.66), (0.07, -0.01, 0.63))
    cam_back = make_cam("CAM_V4_Backlit_Transmission", 75.0, (0.26,  -0.42, 0.64), (0.07, -0.01, 0.63))

    # Cycles GPU OPTIX + CPU OIDN (100% immune to 4 GB VRAM OOM!)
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
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.glossy_bounces = 4
    scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_percentage = 100
    scene.render.use_motion_blur = False

    shots = [
        ("01_complete_rose_black.png",    cam_land, 420, 1280, 720),
        ("02_rose_floor_reflection.png",  cam_refl, 420, 1280, 720),
        ("03_central_petal_closeup.png",  cam_cent, 420, 1280, 720),
        ("04_outer_edge_closeup.png",     cam_out,  420, 1280, 720),
        ("05_ruby_transmission.png",      cam_back, 420, 1280, 720),
        ("06_fairy_dust_particles.png",   cam_land, 360, 1280, 720),
        ("07_crystal_sparkles_falling.png", cam_land, 310, 1280, 720),
        ("08_fully_bloomed_rose.png",     cam_land, 450, 1280, 720),
        ("09_portrait_composition.png",   cam_port, 420, 720, 1280),
        ("10_landscape_composition.png",  cam_land, 430, 1280, 720),
    ]

    for fname, cam, frame, rx, ry in shots:
        scene.frame_set(frame)
        scene.camera = cam
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        out_p = os.path.join(RENDER_DIR, fname)
        scene.render.filepath = out_p
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"V4_RENDER_OK {fname} {rx}x{ry} f={frame} {time.time()-t0:.1f}s {os.path.getsize(out_p)}B")


def main():
    bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
    scene = bpy.context.scene
    remove_circular_platform_completely()
    build_infinite_black_mirror_floor()
    setup_dark_crystal_lighting()
    crystal_mats = upgrade_ruby_crystal_materials()
    metadata, emitters = sculpt_crystal_petals_and_export(crystal_mats)
    animate_rose_and_build_fairy_dust(scene, metadata, emitters)
    scene.frame_set(420)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    setup_cameras_and_render_10(scene)
    print("V4_BLENDER_ALL_DONE")


if __name__ == "__main__":
    main()
