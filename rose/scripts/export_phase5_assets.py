import bpy
import bmesh
import json
import math
import os
from mathutils import Vector, Matrix

# ==============================================================================
# PHASE 5 EXPORT: Clean FBX & GLB Asset Packaging for Unreal Engine 5.8.4
# Reads the active rose_master.blend scene without mutating the hero scene.
# ==============================================================================

EXPORT_DIR = r"D:\art work\rose\exports"
PETAL_DIR = os.path.join(EXPORT_DIR, "petals")
os.makedirs(EXPORT_DIR, exist_ok=True)
os.makedirs(PETAL_DIR, exist_ok=True)

CM = 0.01
M_TO_CM = 100.0


def eval_copy_mesh(src_obj, name, target_world_mat=None, scale_to_cm=False):
    """Create a temporary evaluated copy of src_obj with modifiers applied."""
    deps = bpy.context.evaluated_depsgraph_get()
    eo = src_obj.evaluated_get(deps)
    me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=True, depsgraph=deps)
    me.name = name + "_Mesh"
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = src_obj.matrix_world.copy()
    if target_world_mat is not None:
        inv = target_world_mat.inverted()
        local_mat = inv @ obj.matrix_world
        me.transform(local_mat)
        obj.matrix_world = Matrix.Identity(4)
    if scale_to_cm:
        me.transform(Matrix.Scale(M_TO_CM, 4))
    return obj


def join_temp_objects(objs, final_name):
    """Join a list of temporary mesh objects into one named object."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = final_name
    if joined.data:
        joined.data.name = final_name + "_Mesh"
    return joined


def export_fbx_objects(objs, filepath):
    orig_scale = bpy.context.scene.unit_settings.scale_length
    bpy.context.scene.unit_settings.scale_length = 0.01  # 1 BU = 1 cm -> FBX UnitScaleFactor = 1.0
    try:
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.fbx(
            filepath=filepath,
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


def cleanup_temp(objs):
    for o in objs:
        if o and o.name in bpy.data.objects:
            me = o.data if o.type == 'MESH' else None
            bpy.data.objects.remove(o, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me)


# 1. EXPORT FULL SCENE GLB (Deliverable 2)
glb_path = os.path.join(EXPORT_DIR, "HolographicRubyRose_Full.glb")
bpy.ops.object.select_all(action='DESELECT')
for col_name in ("Rose_Hero", "Platform_Hero"):
    col = bpy.data.collections.get(col_name)
    if col:
        for o in col.objects:
            if o.type == 'MESH':
                o.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=glb_path,
    export_format='GLB',
    use_selection=True,
    export_apply=True,
    export_materials='EXPORT',
    export_yup=True,
    export_normals=True,
)


# 2. EXPORT CIRCULAR PLATFORM + UCX COLLISION (scaled to exact 1 UU = 1 cm)
plat_col = bpy.data.collections["Platform_Hero"]
plat_srcs = [o for o in plat_col.objects if o.type == 'MESH']
plat_temps = [eval_copy_mesh(o, f"TMP_Plat_{i}", Matrix.Identity(4), scale_to_cm=True) for i, o in enumerate(plat_srcs)]
sm_plat = join_temp_objects(plat_temps, "SM_CircularPlatform")

# Create convex cylinder collision hull UCX_SM_CircularPlatform_01 (100 cm dia, 12 cm high: Z=-12..0 cm)
bm_col = bmesh.new()
bmesh.ops.create_cone(bm_col, cap_ends=True, cap_tris=False, segments=24, radius1=50.0, radius2=50.0, depth=12.0)
bmesh.ops.translate(bm_col, verts=bm_col.verts, vec=(0.0, 0.0, -6.0))
me_col = bpy.data.meshes.new("UCX_SM_CircularPlatform_01_Mesh")
bm_col.to_mesh(me_col)
bm_col.free()
ucx_plat = bpy.data.objects.new("UCX_SM_CircularPlatform_01", me_col)
bpy.context.scene.collection.objects.link(ucx_plat)

plat_fbx = os.path.join(EXPORT_DIR, "SM_CircularPlatform.fbx")
export_fbx_objects([sm_plat, ucx_plat], plat_fbx)
plat_tris = sum(len(p.vertices) - 2 for p in sm_plat.data.polygons)
cleanup_temp([sm_plat, ucx_plat])


# 3. EXPORT ROSE STEM + SEPALS + THORNS + PETIOLES (Rose-local frame: stem base at 0,0,0, cm scale)
rose_root = bpy.data.objects["GEO-Rose_Root"]
rose_mat = rose_root.matrix_world.copy()
rose_col = bpy.data.collections["Rose_Hero"]

stem_srcs = [
    o for o in rose_col.objects
    if o.type == 'MESH'
    and not o.name.startswith("GEO-Rose_Petal_")
    and not o.name.startswith("GEO-Rose_Leaf_")
]
stem_temps = [eval_copy_mesh(o, f"TMP_Stem_{i}", rose_mat, scale_to_cm=True) for i, o in enumerate(stem_srcs)]
sm_stem = join_temp_objects(stem_temps, "SM_Rose_Stem")
stem_fbx = os.path.join(EXPORT_DIR, "SM_Rose_Stem.fbx")
export_fbx_objects([sm_stem], stem_fbx)
stem_tris = sum(len(p.vertices) - 2 for p in sm_stem.data.polygons)
cleanup_temp([sm_stem])


# 4. EXPORT ROSE LEAVES (cm scale, SubSurf=0 -> 33,376 tris)
leaf_srcs = sorted([o for o in rose_col.objects if o.type == 'MESH' and o.name.startswith("GEO-Rose_Leaf_")], key=lambda o: o.name)
leaf_temps = []
for i, o in enumerate(leaf_srcs):
    sub = o.modifiers.get("SubSurf")
    orig_lvl = sub.levels if sub else 1
    if sub:
        sub.levels = 0
    leaf_temps.append(eval_copy_mesh(o, f"TMP_Leaf_{i}", rose_mat, scale_to_cm=True))
    if sub:
        sub.levels = orig_lvl

sm_leaves = join_temp_objects(leaf_temps, "SM_Rose_Leaves")
leaves_fbx = os.path.join(EXPORT_DIR, "SM_Rose_Leaves.fbx")
export_fbx_objects([sm_leaves], leaves_fbx)
leaves_tris = sum(len(p.vertices) - 2 for p in sm_leaves.data.polygons)
cleanup_temp([sm_leaves])


# 5. EXPORT 32 INDIVIDUAL PETALS WITH LOCAL BASE PIVOTS + LAYOUT MANIFEST
# Find flower center in rose-local space (from receptacle top/center)
receptacle = bpy.data.objects["GEO-Rose_Receptacle"]
rec_local_pos = rose_mat.inverted() @ Vector(receptacle.matrix_world.translation)
# Note: receptacle mesh vertices are in world coords, so use its bbox center
deps = bpy.context.evaluated_depsgraph_get()
eo_rec = receptacle.evaluated_get(deps)
me_rec = eo_rec.to_mesh()
rec_pts = [rose_mat.inverted() @ (receptacle.matrix_world @ v.co) for v in me_rec.vertices]
eo_rec.to_mesh_clear()
flower_center_xy = Vector((sum(p.x for p in rec_pts) / len(rec_pts), sum(p.y for p in rec_pts) / len(rec_pts), 0.0))

petal_srcs = sorted([o for o in rose_col.objects if o.type == 'MESH' and o.name.startswith("GEO-Rose_Petal_")], key=lambda o: o.name)
petal_manifest = []
total_petal_tris = 0

for idx, p_obj in enumerate(petal_srcs):
    # Copy evaluated mesh in Rose-local space
    tmp = eval_copy_mesh(p_obj, f"TMP_P_{idx}", rose_mat)
    verts = tmp.data.vertices

    # Find base attachment pivot: average of lowest-Z vertices (bottom 15% of Z span)
    zs = [v.co.z for v in verts]
    z_min, z_max = min(zs), max(zs)
    base_pts = [v.co for v in verts if v.co.z <= z_min + (z_max - z_min) * 0.08]
    pivot = sum(base_pts, Vector()) / len(base_pts)

    # Radial azimuth from flower center so local +X points radially outward (pitch around +Y opens/closes petal!)
    rad_vec = Vector((pivot.x - flower_center_xy.x, pivot.y - flower_center_xy.y, 0.0))
    if rad_vec.length < 1e-5:
        rad_vec = Vector((1.0, 0.0, 0.0))
    yaw = math.atan2(rad_vec.y, rad_vec.x)

    # Transform mesh vertices into petal's own pivot frame (m), then scale to cm
    inv_frame = Matrix.Scale(M_TO_CM, 4) @ Matrix.Rotation(-yaw, 4, 'Z') @ Matrix.Translation(-pivot)
    tmp.data.transform(inv_frame)

    short_name = p_obj.name.replace("GEO-Rose_", "SM_Rose_")
    tmp.name = short_name
    tmp.data.name = short_name + "_Mesh"

    p_fbx = os.path.join(PETAL_DIR, f"{short_name}.fbx")
    export_fbx_objects([tmp], p_fbx)

    tris = sum(len(p.vertices) - 2 for p in tmp.data.polygons)
    total_petal_tris += tris

    ring_tag = p_obj.name.split("_")[-1]
    petal_manifest.append({
        "index": idx + 1,
        "name": short_name,
        "ring": ring_tag,
        "fbx_path": p_fbx,
        "pivot_cm": [round(pivot.x * M_TO_CM, 4), round(pivot.y * M_TO_CM, 4), round(pivot.z * M_TO_CM, 4)],
        "yaw_deg": round(math.degrees(yaw), 4),
        "triangles": tris,
    })
    cleanup_temp([tmp])

# 6. EXPORT SIMPLIFIED SHADOW PROXY FOR UE 5.8 VSM SHADOW CASTING
proxy_temps = []
for i, o in enumerate(stem_srcs + leaf_srcs + petal_srcs):
    sub = o.modifiers.get("SubSurf")
    orig_lvl = sub.levels if sub else 1
    if sub:
        sub.levels = 0
    proxy_temps.append(eval_copy_mesh(o, f"TMP_Proxy_{i}", rose_mat, scale_to_cm=True))
    if sub:
        sub.levels = orig_lvl
sm_proxy = join_temp_objects(proxy_temps, "SM_Rose_ShadowProxy")
dec = sm_proxy.modifiers.new("Decimate", type='DECIMATE')
dec.ratio = 0.14
bpy.context.view_layer.objects.active = sm_proxy
bpy.ops.object.modifier_apply(modifier="Decimate")
proxy_fbx = os.path.join(EXPORT_DIR, "SM_Rose_ShadowProxy.fbx")
export_fbx_objects([sm_proxy], proxy_fbx)
proxy_tris = sum(len(p.vertices) - 2 for p in sm_proxy.data.polygons)
cleanup_temp([sm_proxy])

manifest = {
    "rose_clearance_cm": 10.0,
    "flower_center_cm": [round(flower_center_xy.x * M_TO_CM, 4), round(flower_center_xy.y * M_TO_CM, 4), 53.0],
    "glb_full": glb_path,
    "platform": {"name": "SM_CircularPlatform", "fbx_path": plat_fbx, "triangles": plat_tris},
    "stem": {"name": "SM_Rose_Stem", "fbx_path": stem_fbx, "triangles": stem_tris},
    "leaves": {"name": "SM_Rose_Leaves", "fbx_path": leaves_fbx, "triangles": leaves_tris},
    "shadow_proxy": {"name": "SM_Rose_ShadowProxy", "fbx_path": proxy_fbx, "triangles": proxy_tris},
    "petals": petal_manifest,
    "total_triangles_ue": plat_tris + stem_tris + leaves_tris + total_petal_tris,
}

manifest_path = os.path.join(EXPORT_DIR, "rose_layout.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

result = {
    "manifest_path": manifest_path,
    "glb_bytes": os.path.getsize(glb_path),
    "platform_tris": plat_tris,
    "stem_tris": stem_tris,
    "leaves_tris": leaves_tris,
    "petals_tris": total_petal_tris,
    "proxy_tris": proxy_tris,
    "total_ue_tris": manifest["total_triangles_ue"],
}
print("EXPORT_PHASE5_DONE=" + json.dumps(result))
