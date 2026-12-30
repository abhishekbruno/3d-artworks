"""V7.1 Step 3: Build Infinity_Floral_Eye_V7_1.blend, extract real 3D SM_Ruby_DetachedPetal,
export FBX + GLB v71, render 12 required animation tests + 6 camera angles + 144-frame Cycles sequence.

Does NOT overwrite Living_Infinity_Floral_Eye_V7.blend or V7 prototypes.
"""
from __future__ import annotations

import json
import math
import shutil
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = Path(r"D:\3d-artworks\eye")
SCRIPT_DIR = ROOT / "scripts"
DET_DIR = ROOT / "03_ANIMATION" / "DETACHMENT_SYSTEM"
for p in (SCRIPT_DIR, DET_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from botanical_utils import build_thick_petal_bmesh, finalize_bmesh_object, hex_rgba, make_camera_y_up, new_collection
from build_proto_spider_lily import _make_spider_petal_funcs
from v6_build_prototypes import bake_v6_vertex_colors

V7_BLEND = ROOT / "03_MASTER_SCULPTURE" / "Living_Infinity_Floral_Eye_V7.blend"
V71_BLEND = ROOT / "03_MASTER_SCULPTURE" / "Infinity_Floral_Eye_V7_1.blend"
SIM_JSON = DET_DIR / "v71_detachment_sim.json"
OUT_UE_FBX = ROOT / "06_EXPORTS" / "ue5_fbx_v7"
UE_MESH_DIR = ROOT / "ue5_project" / "SourceAssets" / "Meshes"
OUT_GLB = ROOT / "06_EXPORTS" / "living_floral_eye_v71.glb"
VIEWER_MODELS = ROOT / "viewer" / "public" / "models"
OUT_VAL = ROOT / "09_VALIDATION" / "v71_cycles"
OUT_TESTS = OUT_VAL / "tests"
OUT_ANGLES = OUT_VAL / "angles"
OUT_FRAMES = OUT_VAL / "frames"

for d in (OUT_TESTS, OUT_ANGLES, OUT_FRAMES, OUT_UE_FBX, UE_MESH_DIR):
    d.mkdir(parents=True, exist_ok=True)


def create_detached_petal_mesh(col: bpy.types.Collection) -> bpy.types.Object:
    """Create real manifold curved 3D thick Higanbana petal pivoted at its attachment base."""
    mat = bpy.data.materials.get("MAT_Ruby_ScarletTip") or bpy.data.materials.get("MAT_Ruby_Deep")
    bm = bmesh.new()
    D = 0.074
    em, eh = _make_spider_petal_funcs(
        length=D * 0.56, max_width=D * 0.120,
        recurve_deg=118.0, lift_z=0.10,
        wave_amp=D * 0.020, wave_freq=3.8,
        twist_deg=14.0, base_thick=D * 0.014, tip_thick=D * 0.006, phase=0.6,
    )
    build_thick_petal_bmesh(bm, 24, 10, em, eh, mat_index=0)
    obj = finalize_bmesh_object("SM_Ruby_DetachedPetal", bm, [mat], col)
    bake_v6_vertex_colors(obj, "ruby", 0.90)
    return obj


def export_petal_fbx_and_v71_glb(petal_obj: bpy.types.Object) -> None:
    """Export SM_Ruby_DetachedPetal.fbx + append petal mesh to updated living_floral_eye_v71.glb."""
    proto_lc = None
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_V7":
            proto_lc = lc
            proto_lc.exclude = False

    bpy.ops.object.select_all(action="DESELECT")
    petal_obj.select_set(True)
    bpy.context.view_layer.objects.active = petal_obj
    fbx = OUT_UE_FBX / "SM_Ruby_DetachedPetal.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx), use_selection=True, apply_unit_scale=True, global_scale=1.0,
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True,
    )
    shutil.copy2(fbx, UE_MESH_DIR / "SM_Ruby_DetachedPetal.fbx")
    print(f"EXPORTED_PETAL_FBX={fbx} ({fbx.stat().st_size} B)")

    # Re-export WebGL GLB including ALL V7 prototypes + core meshes + SM_Ruby_DetachedPetal (COLOR_0!)
    proto_col = bpy.data.collections.get("00_PROTOTYPES_V7")
    core_col = bpy.data.collections.get("01_EYEBALL_ANATOMY")

    def dec_ratio(pname: str) -> float:
        if pname.startswith("SM_Ruby_Hero_"): return 0.60
        if pname.startswith("SM_Ruby_Med_"): return 0.44
        if pname.startswith("SM_Ruby_Sup_"): return 0.38
        if pname.startswith("SM_PearlRose_Hero_"): return 0.48
        if pname.startswith("SM_PearlRose_Medium_"): return 0.40
        if pname.startswith("SM_PearlRose_Small_"): return 0.36
        if pname.startswith(("SM_Iris_HeroGold_", "SM_Iris_InnerCup_", "SM_Iris_InnerRosette_")): return 0.64
        return 0.44

    temps = []
    if proto_col:
        for o in proto_col.objects:
            if o.type != "MESH":
                continue
            dup = o.copy()
            dup.data = o.data.copy()
            dup.name = o.name
            bpy.context.scene.collection.objects.link(dup)
            r = dec_ratio(o.name)
            if r < 0.99:
                m = dup.modifiers.new("DEC", "DECIMATE")
                m.ratio = r
                bpy.ops.object.select_all(action="DESELECT")
                dup.select_set(True)
                bpy.context.view_layer.objects.active = dup
                bpy.ops.object.modifier_apply(modifier=m.name)
            temps.append(dup)
    if core_col:
        for o in core_col.objects:
            if o.type != "MESH":
                continue
            dup = o.copy()
            dup.data = o.data.copy()
            dup.name = o.name
            bpy.context.scene.collection.objects.link(dup)
            temps.append(dup)
    pdup = petal_obj.copy()
    pdup.data = petal_obj.data.copy()
    pdup.name = "SM_Ruby_DetachedPetal"
    bpy.context.scene.collection.objects.link(pdup)
    temps.append(pdup)

    bpy.ops.object.select_all(action="DESELECT")
    for o in temps:
        o.select_set(True)
    bpy.context.view_layer.objects.active = temps[0]
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB), export_format="GLB", use_selection=True,
        export_yup=False, export_apply=True, export_normals=True, export_attributes=True,
        export_vertex_color="ACTIVE", export_all_vertex_colors=True, export_materials="EXPORT",
    )
    shutil.copy2(OUT_GLB, VIEWER_MODELS / "infinity_floral_eye_assets.glb")
    for o in temps:
        bpy.data.objects.remove(o, do_unlink=True)
    if proto_lc:
        proto_lc.exclude = True

    b = OUT_GLB.read_bytes()
    clen = struct.unpack_from("<I", b, 12)[0]
    gj = json.loads(b[20 : 20 + clen])
    has_col = sum(1 for m in gj.get("meshes", []) for p in m.get("primitives", []) if "COLOR_0" in p.get("attributes", {}))
    tot_p = sum(len(m.get("primitives", [])) for m in gj.get("meshes", []))
    print(f"EXPORTED_V71_GLB={OUT_GLB} BYTES={OUT_GLB.stat().st_size} COLOR0={has_col}/{tot_p}")


def make_dissolvable_material(src_mat: bpy.types.Material, slot_id: int) -> bpy.types.Material:
    """Wrap material non-destructively with smooth tip-to-base dissolve to Transparent BSDF."""
    new_m = src_mat.copy()
    new_m.name = f"{src_mat.name}_V71_Slot{slot_id}"
    new_m.use_nodes = True
    nt = new_m.node_tree

    # Find existing output node & linked surface shader
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None or not out.inputs["Surface"].is_linked:
        return new_m
    orig_sock = out.inputs["Surface"].links[0].from_socket

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    val = nt.nodes.new("ShaderNodeValue")
    val.name = "DissolveAmount"
    val.outputs[0].default_value = 0.0

    # Organic tip-to-base dissolve gradient using object coordinates length + subtle noise
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vlen = nt.nodes.new("ShaderNodeVectorMath")
    vlen.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], vlen.inputs[0])

    mp = nt.nodes.new("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value = 0.0
    mp.inputs["From Max"].default_value = 0.055
    mp.inputs["To Min"].default_value = 0.15
    mp.inputs["To Max"].default_value = 0.0
    nt.links.new(vlen.outputs["Value"], mp.inputs["Value"])

    # Combine uniform dissolve progress with radial gradient so tips vanish gracefully first!
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    nt.links.new(val.outputs[0], sub.inputs[0])
    nt.links.new(mp.outputs["Result"], sub.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(sub.outputs["Value"], ramp.inputs["Fac"])

    # Keep 100% opaque when DissolveAmount == 0.0
    nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(orig_sock, mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return new_m


def add_shared_wind_gn(obj: bpy.types.Object, amp: float = 0.006, is_detached: bool = False) -> None:
    """Non-destructive Geometry Nodes modifier reading frame driver for coherent travelling wind + flex."""
    mod = obj.modifiers.new("GN_V71_SharedWind", "NODES")
    ng = bpy.data.node_groups.new(f"NG_Wind_{obj.name}", "GeometryNodeTree")
    mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    n_sp = ng.nodes.new("GeometryNodeSetPosition")
    n_pos = ng.nodes.new("GeometryNodeInputPosition")
    n_time = ng.nodes.new("GeometryNodeInputSceneTime")

    n_sep = ng.nodes.new("ShaderNodeSeparateXYZ")
    ng.links.new(n_pos.outputs["Position"], n_sep.inputs["Vector"])

    # travelling wave: sin(pos.x * 3.1 + time * 1.15)
    m_kx = ng.nodes.new("ShaderNodeMath")
    m_kx.operation = "MULTIPLY"
    m_kx.inputs[1].default_value = 4.2 if not is_detached else 36.0
    ng.links.new(n_sep.outputs["X"], m_kx.inputs[0])

    m_wt = ng.nodes.new("ShaderNodeMath")
    m_wt.operation = "MULTIPLY"
    m_wt.inputs[1].default_value = 1.45 if not is_detached else 2.25
    ng.links.new(n_time.outputs["Seconds"], m_wt.inputs[0])

    m_ph = ng.nodes.new("ShaderNodeMath")
    m_ph.operation = "SUBTRACT"
    ng.links.new(m_kx.outputs["Value"], m_ph.inputs[0])
    ng.links.new(m_wt.outputs["Value"], m_ph.inputs[1])

    m_sin = ng.nodes.new("ShaderNodeMath")
    m_sin.operation = "SINE"
    ng.links.new(m_ph.outputs["Value"], m_sin.inputs[0])

    # Flex weight proportional to radial distance from attachment base (0 at stem/root!)
    m_len = ng.nodes.new("ShaderNodeVectorMath")
    m_len.operation = "LENGTH"
    ng.links.new(n_pos.outputs["Position"], m_len.inputs[0])

    m_flex = ng.nodes.new("ShaderNodeMapRange")
    m_flex.inputs["From Min"].default_value = 0.005 if is_detached else 0.0
    m_flex.inputs["From Max"].default_value = 0.055 if is_detached else 0.55
    m_flex.inputs["To Min"].default_value = 0.0
    m_flex.inputs["To Max"].default_value = amp
    ng.links.new(m_len.outputs["Value"], m_flex.inputs["Value"])

    m_disp = ng.nodes.new("ShaderNodeMath")
    m_disp.operation = "MULTIPLY"
    ng.links.new(m_sin.outputs["Value"], m_disp.inputs[0])
    ng.links.new(m_flex.outputs["Result"], m_disp.inputs[1])

    n_comb = ng.nodes.new("ShaderNodeCombineXYZ")
    m_dy = ng.nodes.new("ShaderNodeMath")
    m_dy.operation = "MULTIPLY"
    m_dy.inputs[1].default_value = 0.42
    ng.links.new(m_disp.outputs["Value"], m_dy.inputs[0])
    ng.links.new(m_disp.outputs["Value"], n_comb.inputs["X"])
    ng.links.new(m_dy.outputs["Value"], n_comb.inputs["Y"])
    m_dz = ng.nodes.new("ShaderNodeMath")
    m_dz.operation = "MULTIPLY"
    m_dz.inputs[1].default_value = 0.35
    ng.links.new(m_disp.outputs["Value"], m_dz.inputs[0])
    ng.links.new(m_dz.outputs["Value"], n_comb.inputs["Z"])

    ng.links.new(n_in.outputs["Geometry"], n_sp.inputs["Geometry"])
    ng.links.new(n_comb.outputs["Vector"], n_sp.inputs["Offset"])
    ng.links.new(n_sp.outputs["Geometry"], n_out.inputs["Geometry"])


def remove_point_closest_to(layer_obj: bpy.types.Object, target_pos: tuple[float, float, float]) -> float:
    """Remove single point from GN point cloud so pooled detached object replaces it cleanly (0 double-render)."""
    me = layer_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    tp = Vector(target_pos)
    best_v = min(bm.verts, key=lambda v: (v.co - tp).length)
    best_d = (best_v.co - tp).length
    # Save attribute arrays excluding best_v.index
    rm_idx = best_v.index
    keep = [i for i in range(len(me.vertices)) if i != rm_idx]

    rot_arr = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    scl_arr = np.zeros(len(me.vertices), dtype=np.float32)
    idx_arr = np.zeros(len(me.vertices), dtype=np.int32)
    me.attributes["inst_rot"].data.foreach_get("vector", rot_arr)
    me.attributes["inst_scale"].data.foreach_get("value", scl_arr)
    me.attributes["inst_idx"].data.foreach_get("value", idx_arr)
    rot_arr = rot_arr.reshape((-1, 3))[keep].reshape(-1)
    scl_arr = scl_arr[keep]
    idx_arr = idx_arr[keep]
    pts = [tuple(me.vertices[i].co) for i in keep]
    bm.free()

    new_me = bpy.data.meshes.new(me.name + "_V71")
    new_me.from_pydata(pts, [], [])
    new_me.update()
    ar = new_me.attributes.new("inst_rot", "FLOAT_VECTOR", "POINT")
    asc = new_me.attributes.new("inst_scale", "FLOAT", "POINT")
    ai = new_me.attributes.new("inst_idx", "INT", "POINT")
    ar.data.foreach_set("vector", rot_arr.tolist())
    asc.data.foreach_set("value", scl_arr.tolist())
    ai.data.foreach_set("value", idx_arr.tolist())
    layer_obj.data = new_me
    return best_d


def make_mote_material(hex_c: str, name: str) -> bpy.types.Material:
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_rgba(hex_c)
    em.inputs["Strength"].default_value = 2.2
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(V7_BLEND))
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 0
    scene.frame_end = 359
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.use_denoising = True

    sim = json.loads(SIM_JSON.read_text(encoding="utf-8"))
    col_pool = new_collection("04_DETACHED_FLOWERS_POOL")
    col_parts = new_collection("05_DISSOLUTION_PARTICLES")
    col_proto = bpy.data.collections.get("00_PROTOTYPES_V7")

    # 1. Create real 3D thick curved single petal + export FBX & V7.1 GLB
    petal_proto = create_detached_petal_mesh(col_proto)
    export_petal_fbx_and_v71_glb(petal_proto)

    # 2. Add subtle coherent shared wind GN to attached eyelid layers (non-destructive!)
    for lname, amp in (("EYELIDS_HeroLilies", 0.008), ("EYELIDS_MediumLilies", 0.006), ("EYELIDS_SupportClusters", 0.005)):
        lo = bpy.data.objects.get(lname)
        if lo:
            add_shared_wind_gn(lo, amp=amp, is_detached=False)

    # 3. Build pooled detached objects (linked mesh copies with independent DissolveAmount materials!)
    for it in sim["items"]:
        sid = it["slot_id"]
        pname = it["proto"]
        src = bpy.data.objects.get(pname)
        if src is None:
            raise RuntimeError(f"Prototype object missing: {pname}")

        if not it["is_petal"]:
            layer_obj = bpy.data.objects.get(it["layer"])
            if layer_obj:
                d_err = remove_point_closest_to(layer_obj, tuple(it["rest_pos"]))
                print(f"DETACH_SLOT={sid} REMOVED_PT_FROM={it['layer']} MATCH_ERR={d_err:.5f}m")

        obj = src.copy()
        # Unique mesh datablock ONLY for per-slot material override (still light, 4 flowers + 1 petal!)
        obj.data = src.data.copy()
        obj.name = f"DETACH_Slot{sid}_{pname}"
        obj.rotation_mode = "QUATERNION"
        obj.scale = Vector((it["rest_scale"], it["rest_scale"], it["rest_scale"]))
        col_pool.objects.link(obj)
        add_shared_wind_gn(obj, amp=0.0022 if not it["is_petal"] else 0.0018, is_detached=True)

        # Wrap material slots with independent DissolveAmount value driver
        d_vals = []
        for mi, slot in enumerate(obj.material_slots):
            if slot.material:
                dm = make_dissolvable_material(slot.material, sid * 10 + mi)
                slot.material = dm
                vn = dm.node_tree.nodes.get("DissolveAmount")
                if vn:
                    d_vals.append(vn.outputs[0])

        # Keyframe transform, visibility & smooth dissolve across all 360 frames (every 2 frames + endpoints)
        samples = it["samples"]
        for s in samples:
            f = s["f"]
            if f % 2 != 0 and f not in (0, 323, 324, 359):
                continue
            obj.location = Vector(s["pos"])
            obj.rotation_quaternion = Quaternion(s["quat"])
            vis = s["visible"]
            sc = it["rest_scale"] if vis else 0.0
            obj.scale = Vector((sc, sc, sc))
            obj.keyframe_insert(data_path="location", frame=f)
            obj.keyframe_insert(data_path="rotation_quaternion", frame=f)
            obj.keyframe_insert(data_path="scale", frame=f)
            for dv in d_vals:
                dv.default_value = s["dissolve"]
                dv.keyframe_insert(data_path="default_value", frame=f)

    # 4. Sparse dissolution particle motes (shared smooth icosphere mesh!)
    bm_m = bmesh.new()
    bmesh.ops.create_icosphere(bm_m, subdivisions=2, radius=1.0)
    mote_mesh = bpy.data.meshes.new("SM_DissolutionMote_Unit")
    bm_m.to_mesh(mote_mesh)
    bm_m.free()
    mote_mats = {
        "#F6EFE2": make_mote_material("#F6EFE2", "MAT_Mote_WarmWhite"),
        "#D4A24E": make_mote_material("#D4A24E", "MAT_Mote_MutedGold"),
        "#A81E26": make_mote_material("#A81E26", "MAT_Mote_SubtleRuby"),
    }
    for pm in sim["particles"]:
        mo = bpy.data.objects.new(pm["id"], mote_mesh.copy())
        mo.data.materials.append(mote_mats.get(pm["color"], mote_mats["#F6EFE2"]))
        col_parts.objects.link(mo)
        for tr in pm["track"]:
            f = tr["f"]
            if f % 3 != 0 and f not in (0, 324, 359):
                continue
            mo.location = Vector(tr["p"])
            sc = tr["s"]
            mo.scale = Vector((sc, sc, sc))
            mo.keyframe_insert(data_path="location", frame=f)
            mo.keyframe_insert(data_path="scale", frame=f)

    # 5. Save V7.1 Blender master scene (V7 untouched!)
    bpy.ops.wm.save_as_mainfile(filepath=str(V71_BLEND))
    print(f"SAVED_V71_BLEND={V71_BLEND}")

    # Hide halo on rear/side renders
    halo = bpy.data.objects.get("ENV_V7_ObsidianHalo")
    col_studio = bpy.data.collections.get("03_LIGHTING_AND_FLOOR") or scene.collection

    cam_main = make_camera_y_up("CAM_V71_Main", (0.28, -0.04, 2.25), (0.04, -0.02, 0.0), lens=62.0, col=col_studio)
    cam_close = make_camera_y_up("CAM_V71_CloseDetach", (0.58, 0.14, 0.72), (0.38, 0.08, 0.04), lens=72.0, col=col_studio)

    # Render all 12 required animation test stills
    tests = [
        ("01_rest.png",               0,   cam_main),
        ("02_gentle_wind.png",        18,  cam_main),
        ("03_outer_bend.png",         36,  cam_main),
        ("04_release_start.png",      40,  cam_close),
        ("05_full_separation.png",    52,  cam_close),
        ("06_curved_drift.png",       84,  cam_main),
        ("07_natural_rotation.png",   100, cam_close),
        ("08_petal_secondary.png",    98,  make_camera_y_up("CAM_V71_Petal", (-0.36, 0.24, 0.68), (-0.30, 0.22, 0.08), lens=72.0, col=col_studio)),
        ("09_sparse_particles.png",   128, cam_main),
        ("10_gradual_dissolve.png",   156, cam_main),
        ("11_multiple_drifting.png",  136, cam_main),
        ("12_reversible_reset.png",   336, cam_main),
    ]
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.cycles.samples = 24
    for fname, fr, cam in tests:
        scene.frame_set(fr)
        scene.camera = cam
        if halo:
            halo.hide_render = False
        scene.render.filepath = str(OUT_TESTS / fname)
        bpy.ops.render.render(write_still=True)
    print("V71_CYCLES_12_TESTS_COMPLETE")

    # Render all 6 required angles during active multi-flower detachment (frame=128)
    scene.frame_set(128)
    scene.cycles.samples = 28
    angles = [
        ("front.png",               (0.0, 0.0, 2.25),      (0.0, 0.0, 0.02),  64.0, False),
        ("three_quarter.png",       (1.38, 0.18, 1.48),    (0.04, 0.0, 0.0),  60.0, False),
        ("pure_side.png",           (-2.15, 0.0, -0.04),   (0.0, 0.0, -0.04), 56.0, True),
        ("rear.png",                (0.0, 0.0, -2.25),     (0.0, 0.0, -0.08), 58.0, True),
        ("closeup_detachment.png",  (0.68, 0.14, 0.85),    (0.42, 0.10, 0.02), 68.0, False),
        ("env_reflective_floor.png",(0.58, -0.08, 2.38),   (0.0, -0.14, 0.0), 54.0, False),
    ]
    for fname, loc, tgt, lens, hide_h in angles:
        if halo:
            halo.hide_render = hide_h
        cam = make_camera_y_up(f"CAM_V71_Ang_{fname}", loc, tgt, lens=lens, col=col_studio)
        scene.camera = cam
        scene.render.filepath = str(OUT_ANGLES / fname)
        bpy.ops.render.render(write_still=True)
    if halo:
        halo.hide_render = False
    print("V71_CYCLES_6_ANGLES_COMPLETE")

    # Render 144-frame continuous normal-speed sequence (stride 2 across 0..240 + reset hold -> 0..143)
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.cycles.samples = 12
    scene.camera = cam_main
    for idx in range(144):
        src_fr = min(358, int(round(idx * 2.45))) if idx < 136 else 336
        scene.frame_set(src_fr)
        scene.render.filepath = str(OUT_FRAMES / f"frame_{idx:04d}.png")
        bpy.ops.render.render(write_still=True)
    print("V71_CYCLES_144_FRAMES_COMPLETE")


if __name__ == "__main__":
    main()
