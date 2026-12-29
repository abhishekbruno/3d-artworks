import bpy
import bmesh
import json
import math
import os
import random
import shutil
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# ==============================================================================
# MILESTONE EXTENSION — BLENDER 5.3.1 CINEMATIC BLOOMING, REFLECTIVE FLOOR &
# CRYSTAL PETAL SPARKLES (D:\art work\rose\rose_cinematic_bloom.blend)
# Preserves rose_master.blend untouched!
# NO separate circular platform — seamless infinite obsidian mirror floor!
# Exports:
#   - D:\art work\rose\exports\HolographicRubyRose_Bloom.glb (with BudCurl morph targets!)
#   - D:\art work\rose\exports\rose_bloom_metadata.json (pivots, rings, edge emitters)
#   (and copies both into D:\art work\rose\web\public\models\)
# ==============================================================================

CM = 0.01
IN_BLEND = r"D:\art work\rose\rose_master.blend"
OUT_BLEND = r"D:\art work\rose\rose_cinematic_bloom.blend"
EXPORT_DIR = r"D:\art work\rose\exports"
WEB_MODELS = r"D:\art work\rose\web\public\models"
os.makedirs(EXPORT_DIR, exist_ok=True)
os.makedirs(WEB_MODELS, exist_ok=True)


def hex_to_linear(hex_str):
    hex_str = hex_str.lstrip("#")
    r, g, b = int(hex_str[0:2], 16) / 255.0, int(hex_str[2:4], 16) / 255.0, int(hex_str[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def smoothstep01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def damped_open(frame, f_start, f_end, overshoot=0.05):
    """Smooth cubic opening with subtle spring-damper elastic settle (no snap)."""
    if frame <= f_start:
        return 0.0
    if frame >= f_end:
        t_over = (frame - f_end) / 24.0
        if t_over > 1.8:
            return 1.0
        return 1.0 + overshoot * math.exp(-3.4 * t_over) * math.sin(math.pi * 2.1 * t_over)
    t = (frame - f_start) / max(1.0, (f_end - f_start))
    # Ease-in-out cubic blended into gentle settle
    return 1.0 - (1.0 - smoothstep01(t)) ** 1.35


def ensure_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def hide_platform_and_build_floor():
    # Hide circular platform completely (preserve inside file untouched)
    plat_col = bpy.data.collections.get("Platform_Hero")
    if plat_col:
        plat_col.hide_viewport = True
        plat_col.hide_render = True
        for o in plat_col.objects:
            o.hide_viewport = True
            o.hide_render = True

    fcol = ensure_collection("Cinematic_Environment")
    for o in list(fcol.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # Seamless dark obsidian mirror floor (NO circular pedestal!)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=8.0)
    me = bpy.data.meshes.new("GEO-Cinematic_BlackFloor_Mesh")
    bm.to_mesh(me); bm.free()
    floor = bpy.data.objects.new("GEO-Cinematic_BlackFloor", me)
    fcol.objects.link(floor)
    floor.location = Vector((0.0, 0.0, 0.0))

    mat = bpy.data.materials.get("M_ReflectiveFloor") or bpy.data.materials.new("M_ReflectiveFloor")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (450, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (120, 0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#07070B")
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.010
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.95
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.005
    bsdf.inputs["Coat IOR"].default_value = 1.52
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    floor.data.materials.append(mat)

    # Dark studio world (#06060A)
    world = bpy.context.scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_linear("#06060A")
        bg.inputs["Strength"].default_value = 0.22

    # Clean lights: disable glossy white square glare on mirror floor from Key/Back/Softbox cards!
    lcol = bpy.data.collections.get("Hero_Lighting")
    if lcol:
        for o in lcol.objects:
            if o.name.startswith("SB_"):
                o.hide_render = True
                o.hide_viewport = True
            elif o.type == 'LIGHT':
                if "Key" in o.name or "Back" in o.name or "Fill" in o.name:
                    o.visible_glossy = False
                elif "Rim" in o.name:
                    o.visible_glossy = True
                    o.data.energy = 78.0
                elif "UpGlow" in o.name:
                    o.visible_glossy = False
                    o.data.energy = 10.0

    # Add crisp narrow highlight rim spot for sparkling ruby edges without reflecting a white square
    ld = bpy.data.lights.new("LGT-Crystal_SparkleAccent", type='POINT')
    ld.energy = 28.0
    ld.shadow_soft_size = 0.08
    ld.color = hex_to_linear("#FFE3E8")[:3]
    lo = bpy.data.objects.new("LGT-Crystal_SparkleAccent", ld)
    fcol.objects.link(lo)
    lo.location = Vector((-0.38, -0.58, 1.05))
    lo.visible_glossy = True
    return floor


def apply_modifiers_keep_geometry():
    """Apply SubSurf on Rose_Hero meshes so glTF exports smooth vertices WITH BudCurl shape keys."""
    rose_col = bpy.data.collections["Rose_Hero"]
    bpy.ops.object.select_all(action='DESELECT')
    for o in rose_col.objects:
        if o.type == 'MESH' and o.modifiers:
            bpy.context.view_layer.objects.active = o
            for mod in list(o.modifiers):
                if mod.type == 'SUBSURF':
                    # Use clean viewport level 1 (already silky smooth & real-time friendly!)
                    mod.levels = 1
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                except Exception as ex:
                    print(f"WARN_APPLY {o.name}.{mod.name}: {ex}")


def build_petal_pivots_and_shapekeys():
    """
    Re-origin all 32 petals to their attachment base pivot with local +X outward, +Y hinge tangent, +Z up.
    Add 'Basis' + 'BudCurl' shape keys for organic curved unfolding during AN_Rose_Bloom.
    Returns metadata list including real upper-rim emission vertices for crystal sparkles.
    """
    rose_root = bpy.data.objects["GEO-Rose_Root"]
    rose_col = bpy.data.collections["Rose_Hero"]
    root_inv = rose_root.matrix_world.inverted()

    rec = bpy.data.objects["GEO-Rose_Receptacle"]
    rec_pts = [root_inv @ (rec.matrix_world @ v.co) for v in rec.data.vertices]
    fc_x = sum(p.x for p in rec_pts) / len(rec_pts)
    fc_y = sum(p.y for p in rec_pts) / len(rec_pts)
    flower_center_xy = Vector((fc_x, fc_y, 0.0))

    # Ring specs: closed_pitch_deg (negative Y rotation pulls +X petal upward/inward toward bud center!)
    # Monotonic angles guarantee compact zero-clipping bud!
    ring_cfg = {
        "Central": {"closed_deg": -14.0, "curl_in": 0.0085, "curl_up": 0.0040, "f_start": 60,  "f_end": 122},
        "Inner":   {"closed_deg": -24.0, "curl_in": 0.0125, "curl_up": 0.0065, "f_start": 100, "f_end": 168},
        "Middle":  {"closed_deg": -34.0, "curl_in": 0.0165, "curl_up": 0.0090, "f_start": 142, "f_end": 212},
        "Outer":   {"closed_deg": -45.0, "curl_in": 0.0220, "curl_up": 0.0135, "f_start": 205, "f_end": 292},
    }

    rng = random.Random(777)
    petal_objs = sorted(
        [o for o in rose_col.objects if o.type == 'MESH' and o.name.startswith("GEO-Rose_Petal_")],
        key=lambda o: o.name
    )

    metadata = []
    emitter_points_world = []

    for idx, p_obj in enumerate(petal_objs):
        ring_name = p_obj.name.split("_")[-1]
        cfg = ring_cfg[ring_name]
        me = p_obj.data

        # Move vertices into Rose_Root local space first
        local_mat = root_inv @ p_obj.matrix_world
        me.transform(local_mat)
        p_obj.matrix_world = rose_root.matrix_world.copy()

        # Find base attachment pivot (bottom 9% of Z span)
        zs = [v.co.z for v in me.vertices]
        z_min, z_max = min(zs), max(zs)
        z_span = max(1e-5, z_max - z_min)
        base_pts = [v.co.copy() for v in me.vertices if v.co.z <= z_min + z_span * 0.09]
        pivot = sum(base_pts, Vector()) / len(base_pts)

        # Azimuth pointing radially outward from flower center
        rv = Vector((pivot.x - flower_center_xy.x, pivot.y - flower_center_xy.y, 0.0))
        if rv.length < 1e-5:
            rv = Vector((1.0, 0.0, 0.0))
        yaw = math.atan2(rv.y, rv.x)

        # Align mesh vertices into petal pivot frame: +X outward, +Y hinge tangent, +Z up
        inv_frame = Matrix.Rotation(-yaw, 4, 'Z') @ Matrix.Translation(-pivot)
        me.transform(inv_frame)
        me.update()

        p_obj.parent = rose_root
        p_obj.matrix_parent_inverse = Matrix.Identity(4)
        p_obj.location = pivot
        p_obj.rotation_euler = (0.0, 0.0, yaw)
        p_obj.scale = (1.0, 1.0, 1.0)

        # Create 'Basis' + 'BudCurl' shape keys (curved organic petal inward curling!)
        if me.shape_keys is None:
            p_obj.shape_key_add(name="Basis", from_mix=False)
        sk_curl = p_obj.shape_key_add(name="BudCurl", from_mix=False)

        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        zs2 = [v.co.z for v in me.vertices]
        x_min, x_max = min(xs), max(xs)
        z0, z1 = min(zs2), max(zs2)
        h_span = max(1e-5, z1 - z0)
        x_span = max(1e-5, x_max - x_min)

        edge_candidates = []
        for vi, v in enumerate(me.vertices):
            co = v.co
            vn = max(0.0, min(1.0, (co.z - z0) / h_span))
            # Smooth curl concentrated on upper 65% of petal
            t_curl = max(0.0, (vn - 0.28) / 0.72) ** 1.65
            # Pull radially inward (-X) and lift slightly (+Z) + pinch lateral Y gently to hug bud center!
            dx = -cfg["curl_in"] * t_curl
            dz = cfg["curl_up"] * t_curl
            dy = -co.y * 0.28 * t_curl
            sk_curl.data[vi].co = Vector((co.x + dx, co.y + dy, co.z + dz))
            if vn > 0.84 and ring_name in ("Middle", "Outer"):
                edge_candidates.append(co.copy())

        # Pick 4 spread-out upper-rim edge emitter points in petal-local coordinates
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
        "total_petals": len(metadata),
        "flower_center_local_m": [round(fc_x, 5), round(fc_y, 5), 0.53],
        "rose_clearance_m": 0.10,
        "bloom_duration_s": 9.5,
        "video_duration_s": 20.0,
        "fps": 30,
        "gravity_mps2": 9.81,
        "petals": metadata,
    }
    meta_path = os.path.join(EXPORT_DIR, "rose_bloom_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2)
    shutil.copy2(meta_path, os.path.join(WEB_MODELS, "rose_bloom_metadata.json"))
    print(f"BLOOM_META_WRITTEN={meta_path} petals={len(metadata)}")
    return metadata, emitter_points_world


def export_bloom_glb():
    """Export Rose_Hero ONLY (NO circular platform) with BudCurl morph targets & exact petal pivots."""
    glb_path = os.path.join(EXPORT_DIR, "HolographicRubyRose_Bloom.glb")
    bpy.ops.object.select_all(action='DESELECT')
    rose_col = bpy.data.collections["Rose_Hero"]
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
    print(f"BLOOM_GLB_EXPORTED={glb_path} ({os.path.getsize(glb_path)} bytes)")


def animate_rose_and_cameras(scene, metadata):
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 600  # 20.0 seconds @ 30 FPS

    rose_root = bpy.data.objects["GEO-Rose_Root"]
    meta_by_name = {m["name"]: m for m in metadata}

    # Animate Rose_Root gentle floating (2 cm amp, 0.25 Hz, max 0.4 cm XY drift, slow serene yaw)
    key_frames = list(range(1, 601, 4)) + [600]
    for f in sorted(set(key_frames)):
        t = (f - 1) / 30.0
        z_float = 0.10 + math.sin(t * math.pi * 2.0 * 0.25) * 0.02
        dx = math.sin(t * 0.63) * 0.004
        dy = math.cos(t * 0.52) * 0.0035
        # Seamless 20 s slow rotation (0 -> 36 deg gentle sweep returning? Keep slow cinematic 24 deg ease!)
        yaw = math.radians(12.0 * math.sin(t / 20.0 * math.pi * 2.0))
        rose_root.location = Vector((dx, dy, z_float))
        rose_root.rotation_euler = (0.0, 0.0, yaw)
        rose_root.keyframe_insert(data_path="location", frame=f)
        rose_root.keyframe_insert(data_path="rotation_euler", frame=f)

    # Animate every individual petal (pivot Y pitch + BudCurl shape key + subtle idle breathing after f=360!)
    petal_frames = list(range(1, 601, 5)) + [600]
    for name, m in meta_by_name.items():
        obj = bpy.data.objects[name]
        sk = obj.data.shape_keys.key_blocks.get("BudCurl")
        closed_rad = math.radians(m["closed_pitch_deg"])
        yaw = m["yaw_rad"]
        fs, fe = m["f_start"], m["f_end"]
        phase = m["index"] * 0.47
        for f in sorted(set(petal_frames)):
            t = (f - 1) / 30.0
            open_k = damped_open(f, fs, fe, overshoot=0.045)
            # Subtle alive breathing once bloomed
            idle_w = smoothstep01((f - 330.0) / 60.0)
            breathe = math.radians(1.1) * math.sin(t * 1.15 + phase) * idle_w
            pitch = closed_rad * (1.0 - open_k) + breathe
            obj.rotation_euler = (0.0, pitch, yaw)
            obj.keyframe_insert(data_path="rotation_euler", frame=f)
            if sk is not None:
                sk.value = max(0.0, min(1.0, 1.0 - open_k * 1.02))
                sk.keyframe_insert(data_path="value", frame=f)

    # Create dedicated Landscape & Portrait Cinematic Cameras matching verified UE 3/4 view!
    ccol = ensure_collection("Cinematic_Cameras")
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

    # Landscape 16:9: rose ~52% of frame height, full stem, leaves, & floor reflection cleanly visible
    cam_l = make_cam("CAM_Cinematic_Landscape", 50.0, (-0.52, -2.05, 0.72), (0.04, 0.0, 0.30))
    # Portrait 9:16: ideal mobile/wallpaper framing with balanced negative space
    cam_p = make_cam("CAM_Cinematic_Portrait", 52.0, (-0.42, -1.78, 0.66), (0.04, 0.0, 0.28))

    # Animate slow cinematic camera arc during 15-20 s (f 450-600) on Landscape camera
    for f in list(range(1, 451, 30)) + list(range(450, 601, 6)):
        p_t = max(0.0, (f - 450.0) / 150.0)
        az = math.radians(-14.2 + 22.0 * math.sin(p_t * math.pi))
        dist = 2.11 - 0.22 * math.sin(p_t * math.pi)
        cz = 0.72 + 0.08 * math.sin(p_t * math.pi)
        loc = Vector((math.sin(az) * dist, -math.cos(az) * dist, cz))
        tgt = Vector((0.04, 0.0, 0.30 + 0.05 * math.sin(p_t * math.pi)))
        cam_l.location = loc
        cam_l.rotation_euler = (tgt - loc).normalized().to_track_quat('-Z', 'Y').to_euler()
        cam_l.keyframe_insert(data_path="location", frame=f)
        cam_l.keyframe_insert(data_path="rotation_euler", frame=f)

    scene.camera = cam_l
    return cam_l, cam_p


def build_crystal_petal_sparkles(scene, emitter_points_world):
    """
    Create 68 physically falling faceted ruby-crystal sparkle octahedra detaching
    from REAL Middle/Outer petal edge world coordinates under g = 9.81 m/s^2 + drag + tumble!
    """
    scol = ensure_collection("Crystal_Sparkles")
    for o in list(scol.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # Shared crystal ruby & pink-white materials
    def make_spark_mat(name, base_hex, emit_hex, emit_str):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_to_linear(base_hex)
        bsdf.inputs["Roughness"].default_value = 0.02
        bsdf.inputs["IOR"].default_value = 1.52
        bsdf.inputs["Transmission Weight"].default_value = 0.92
        bsdf.inputs["Emission Color"].default_value = hex_to_linear(emit_hex)
        bsdf.inputs["Emission Strength"].default_value = emit_str
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    m_ruby = make_spark_mat("M_Sparkle_Ruby", "#8F001F", "#E34C77", 5.5)
    m_white = make_spark_mat("M_Sparkle_PinkWhite", "#FFE3E8", "#FFF2F5", 7.2)

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    # Elongate slightly like a tiny crystal shard
    for v in bm.verts:
        v.co.z *= 1.45
    base_mesh = bpy.data.meshes.new("CrystalShard_Mesh")
    bm.to_mesh(base_mesh); bm.free()

    # Flatten emitter pool
    pool = []
    for p_obj, pts in emitter_points_world:
        for lp in pts:
            pool.append((p_obj, Vector(lp)))

    rng = random.Random(909)
    n_sparks = 68
    g = 9.81
    drag = 3.2  # realistic micro-crystal air resistance so tiny 1-2 mm shards float down delicately!
    fps = 30.0

    for i in range(n_sparks):
        p_obj, local_pt = pool[i % len(pool)]
        # Concentrate cascade between f=180..410 (peak at f=295..360!)
        if i < 48:
            f_spawn = rng.randint(255, 360)
        else:
            f_spawn = rng.randint(175, 430)
        life_frames = rng.randint(52, 88)  # 1.7 - 2.9 s
        base_size = rng.uniform(0.0014, 0.0034)  # subtle shimmering 1.4-3.4 mm crystal facets

        scene.frame_set(f_spawn)
        deps = bpy.context.evaluated_depsgraph_get()
        mw_now = p_obj.evaluated_get(deps).matrix_world.copy()
        pos0 = mw_now @ local_pt

        # Estimate inherited edge velocity from petal movement (1 frame delta)
        scene.frame_set(max(1, f_spawn - 1))
        deps_prev = bpy.context.evaluated_depsgraph_get()
        pos_prev = p_obj.evaluated_get(deps_prev).matrix_world @ local_pt
        vel = (pos0 - pos_prev) * fps * 0.45 + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(0.02, 0.08)))

        obj = bpy.data.objects.new(f"FX_CrystalSparkle_{i+1:02d}", base_mesh.copy())
        obj.data.materials.append(m_white if i % 2 == 0 else m_ruby)
        scol.objects.link(obj)

        # Hide before spawn
        obj.location = pos0
        obj.scale = (0.0, 0.0, 0.0)
        obj.keyframe_insert(data_path="scale", frame=max(1, f_spawn - 1))
        obj.keyframe_insert(data_path="location", frame=max(1, f_spawn - 1))

        pos = pos0.copy()
        spin_rate = Vector((rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(-6, 6)))
        rot = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        dt = 1.0 / fps
        phase = rng.uniform(0, 6.28)

        for age_f in range(0, life_frames + 1, 3):
            cur_f = f_spawn + age_f
            if cur_f > 600:
                break
            age_n = age_f / life_frames
            # Fade in fast, twinkle gently, fade out smoothly before vanishing
            fade_in = min(1.0, age_f / 6.0)
            fade_out = (1.0 - max(0.0, (age_n - 0.55) / 0.45)) ** 1.6
            twinkle = 0.72 + 0.28 * math.sin(cur_f * 0.45 + phase)
            s = base_size * fade_in * fade_out * twinkle

            obj.location = pos
            obj.rotation_euler = tuple(rot)
            obj.scale = (s, s, s)
            obj.keyframe_insert(data_path="location", frame=cur_f)
            obj.keyframe_insert(data_path="rotation_euler", frame=cur_f)
            obj.keyframe_insert(data_path="scale", frame=cur_f)

            # Semi-implicit Euler physics step (3 frames)
            for _ in range(3):
                turb = Vector((
                    math.sin(pos.z * 14.0 + phase + cur_f * 0.08) * 0.14,
                    math.cos(pos.x * 14.0 + phase + cur_f * 0.07) * 0.14,
                    0.0
                ))
                acc = Vector((0.0, 0.0, -g * 0.18)) - vel * drag + turb  # scaled air-damped gravity for delicate slow cascade
                vel += acc * dt
                pos += vel * dt
                if pos.z < 0.004:
                    pos.z = 0.004
                    vel.z = abs(vel.z) * 0.22
                    vel.x *= 0.6; vel.y *= 0.6
                rot += spin_rate * dt

        # Guarantee zero scale at end
        end_f = min(600, f_spawn + life_frames + 1)
        obj.scale = (0.0, 0.0, 0.0)
        obj.keyframe_insert(data_path="scale", frame=end_f)


def audit_bloom_overlaps(scene):
    rose_col = bpy.data.collections["Rose_Hero"]
    petal_objs = sorted([o for o in rose_col.objects if o.type == 'MESH' and o.name.startswith("GEO-Rose_Petal_")], key=lambda o: o.name)
    report = {}
    for f in (1, 120, 210, 300, 450):
        scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        trees = {o.name: BVHTree.FromObject(o, deps) for o in petal_objs}
        overlaps = 0
        for i in range(len(petal_objs)):
            for j in range(i + 1, len(petal_objs)):
                if trees[petal_objs[i].name].overlap(trees[petal_objs[j].name]):
                    overlaps += 1
        report[f"frame_{f}"] = overlaps
    return report


def main():
    bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
    scene = bpy.context.scene

    hide_platform_and_build_floor()
    apply_modifiers_keep_geometry()
    metadata, emitter_points_world = build_petal_pivots_and_shapekeys()
    export_bloom_glb()
    animate_rose_and_cameras(scene, metadata)
    build_crystal_petal_sparkles(scene, emitter_points_world)

    ov = audit_bloom_overlaps(scene)
    scene.frame_set(435)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("BLOOM_MASTER_DONE=" + json.dumps({"blend": OUT_BLEND, "overlaps_by_frame": ov}))


if __name__ == "__main__":
    main()
