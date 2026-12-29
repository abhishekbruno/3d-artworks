import json
import os
import sys
import unreal

sys.path.insert(0, r"D:\UE_5.8\Engine\Plugins\Experimental\Toolsets\EditorToolset\Content\Python")
from editor_toolset.toolsets.static_mesh import StaticMeshTools

LAYOUT_PATH = r"D:\art work\rose\exports\rose_layout.json"
REPORT_PATH = r"D:\art work\rose\scripts\ue_phase5_import_report.json"

with open(LAYOUT_PATH, "r", encoding="utf-8") as f:
    layout = json.load(f)

eal = unreal.EditorAssetLibrary


def get_collision_count(mesh):
    smes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if smes is not None:
        try:
            return smes.get_simple_collision_count(mesh)
        except Exception:
            pass
    bs = mesh.get_editor_property("body_setup")
    if not bs:
        return 0
    agg = bs.get_editor_property("agg_geom")
    if not agg:
        return 0
    total = 0
    for attr in ("convex_elems", "box_elems", "sphere_elems", "sphyl_elems"):
        try:
            total += len(agg.get_editor_property(attr))
        except Exception:
            pass
    return total


def import_and_setup(fbx_path, folder, name, lod_percents, disable_nanite=True):
    # Remove existing asset if re-importing cleanly
    asset_path = f"{folder}/{name}"
    if eal.does_asset_exist(asset_path):
        eal.delete_asset(asset_path)

    assets = StaticMeshTools.import_file(
        folder_path=folder,
        asset_name=name,
        source_file=fbx_path,
        import_materials=False,
        import_textures=False,
        combine_meshes=True,
    )
    mesh = unreal.StaticMesh.cast(assets[0])
    assert mesh is not None, f"Failed to import {fbx_path}"

    smes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    # Ensure Nanite is off for translucent/interactive glass assets
    if disable_nanite and smes is not None and StaticMeshTools.is_nanite_enabled(mesh):
        StaticMeshTools.set_nanite_enabled(mesh, False)

    # Generate LODs (LOD0=100%, LOD1, LOD2)
    if lod_percents and smes is not None:
        StaticMeshTools.generate_lods(mesh, lod_percents)

    # Ensure simple box/convex collision exists on petals/stem for line-trace selection!
    num_prims = get_collision_count(mesh)
    if num_prims == 0 and smes is not None:
        StaticMeshTools.generate_convex_collisions(mesh, hull_count=1, max_hull_verts=16, hull_precision=50000)

    bounds = StaticMeshTools.get_bounds(mesh)
    size = bounds.max - bounds.min
    slots = StaticMeshTools.get_material_slots(mesh)
    tris_lod0 = StaticMeshTools.get_triangle_count(mesh, 0)
    lod_count = StaticMeshTools.get_lod_count(mesh) if smes is not None else 1

    eal.save_asset(mesh.get_path_name(), only_if_is_dirty=False)
    return {
        "asset_path": mesh.get_path_name(),
        "size_cm": [round(size.x, 2), round(size.y, 2), round(size.z, 2)],
        "tris_lod0": tris_lod0,
        "lod_count": lod_count,
        "slots": [str(s) for s in slots],
        "collision_prims": get_collision_count(mesh),
    }

report = {"platform": None, "stem": None, "leaves": None, "shadow_proxy": None, "petals": []}

report["platform"] = import_and_setup(
    layout["platform"]["fbx_path"], "/Game/Meshes/Platform", "SM_CircularPlatform", [0.55, 0.28]
)
report["stem"] = import_and_setup(
    layout["stem"]["fbx_path"], "/Game/Meshes/Rose", "SM_Rose_Stem", [0.55, 0.28]
)
report["leaves"] = import_and_setup(
    layout["leaves"]["fbx_path"], "/Game/Meshes/Rose", "SM_Rose_Leaves", [0.55, 0.28]
)
if "shadow_proxy" in layout:
    report["shadow_proxy"] = import_and_setup(
        layout["shadow_proxy"]["fbx_path"], "/Game/Meshes/Rose", "SM_Rose_ShadowProxy", []
    )

for p in layout["petals"]:
    res = import_and_setup(
        p["fbx_path"], "/Game/Meshes/Rose/Petals", p["name"], [0.50, 0.25]
    )
    res["index"] = p["index"]
    res["ring"] = p["ring"]
    report["petals"].append(res)

with open(REPORT_PATH, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)

print(f"PHASE5_IMPORT_OK: platform={report['platform']['size_cm']}, stem={report['stem']['size_cm']}, petals={len(report['petals'])}")
