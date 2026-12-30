"""Export real-time GLB assets + instance manifest from Infinity_Floral_Eye.blend.

Outputs (NEVER modifies Infinity_Floral_Eye.blend):
  - D:\\3d-artworks\\eye\\viewer\\public\\models\\infinity_floral_eye_assets.glb
  - D:\\3d-artworks\\eye\\viewer\\public\\models\\infinity_floral_eye_instances.json
  - D:\\3d-artworks\\eye\\exports\\Infinity_Floral_Eye.glb  (standalone full-assembly GLB)

Also bakes COLOR_0 (RGBA botanical motion weights) on CORNER domain per mesh:
  R = tip flexibility [0..1]
  G = element secondary-motion tier [0..1] (core=0.12, rose=0.32, petal=0.55, stamen=0.85, anther=1.00)
  B = azimuthal per-petal/stamen phase [0..1]
  A = botanical family amplitude weight [0..1] (lily=1.0, lash=0.45, iris=0.28, rose=0.16)
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

ROOT = Path(r"D:\3d-artworks\eye")
SRC_BLEND = ROOT / "Infinity_Floral_Eye.blend"
VIEWER_MODELS = ROOT / "viewer" / "public" / "models"
EXPORT_DIR = ROOT / "exports"
ASSETS_GLB = VIEWER_MODELS / "infinity_floral_eye_assets.glb"
INSTANCES_JSON = VIEWER_MODELS / "infinity_floral_eye_instances.json"
STANDALONE_GLB = EXPORT_DIR / "Infinity_Floral_Eye.glb"

VIEWER_MODELS.mkdir(parents=True, exist_ok=True)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

CORE_NAMES = [
    "CORE_Concealed_Backing",
    "PUPIL_Obsidian_Center",
    "PUPIL_Gold_TransitionRing",
    "IRIS_Limbal_ShadowRing",
    "MESH_Eyelashes_Obsidian",
]

GN_LAYERS = [
    ("EYELIDS_Inner_Folds", "ruby", "inner_folds"),
    ("EYELIDS_Mid_SpiderLilies", "ruby", "mid_lids"),
    ("EYELIDS_Outer_Hero_SpiderLilies", "ruby", "outer_heroes"),
    ("EYELIDS_Outer_Feathered_Accents", "ruby", "feathers"),
    ("IRIS_GoldenStarburst_Crown", "iris", "starburst"),
    ("IRIS_MidAmber_Flowers", "iris", "mid_amber"),
    ("IRIS_OuterBronze_Wreath", "iris", "outer_bronze"),
    ("IRIS_Radial_Filigrees", "iris", "filigrees"),
    ("SCLERA_PearlGardenRoses", "rose", "sclera_roses"),
]


def mat_element_tier(mat_name: str, is_lash: bool = False) -> float:
    if is_lash:
        return 0.72
    if mat_name == "MAT_RubyAnther_Tip":
        return 1.00
    if mat_name == "MAT_RubyStamen_Filament":
        return 0.85
    if mat_name in ("MAT_PearlCore_Shadow", "MAT_RubyGlass_BurgundySatin", "MAT_Concealed_Core", "MAT_Obsidian_Pupil"):
        return 0.12
    if mat_name in ("MAT_PearlCrystal_Ivory", "MAT_CrystalWhite_Clear", "MAT_FrostedCrystal_Silver"):
        return 0.32
    if mat_name in ("MAT_HoneyAmber_Glass", "MAT_AntiqueGold_Metal", "MAT_PolishedCopper_Crystal", "MAT_DeepBronze_Glass"):
        return 0.52
    return 0.55


def family_from_proto(name: str) -> tuple[str, float]:
    if name.startswith("SM_RubySpiderLily_"):
        return "ruby", 1.00
    if name.startswith("SM_PearlGardenRose_"):
        return "rose", 0.16
    if name.startswith("SM_Iris_"):
        return "iris", 0.28
    if name == "MESH_Eyelashes_Obsidian":
        return "lash", 0.45
    return "core", 0.0


def decimate_ratio_for(name: str) -> float | None:
    if name.startswith("SM_PearlGardenRose_"):
        return 0.45
    if name.startswith("SM_RubySpiderLily_"):
        return 0.60
    if name.startswith("SM_Iris_Amber") or name.startswith("SM_Iris_Bronze"):
        return 0.60
    return None


def bake_motion_vertex_colors(obj: bpy.types.Object) -> None:
    """Bake COLOR_0 (CORNER domain, FLOAT_COLOR) botanical motion weights."""
    me = obj.data
    is_lash = obj.name == "MESH_Eyelashes_Obsidian"
    fam, fam_amp = family_from_proto(obj.name)

    # Clear existing color attributes so COLOR_0 is strictly our motion data
    while len(me.color_attributes) > 0:
        me.color_attributes.remove(me.color_attributes[0])
    ca = me.color_attributes.new(name="COLOR_0", type="FLOAT_COLOR", domain="CORNER")

    if fam == "core":
        # Anchored static core parts
        vals = [0.0, 0.0, 0.0, 0.0] * len(me.loops)
        ca.data.foreach_set("color", vals)
        return

    if is_lash:
        # Lashes root along eyelid rim; tips project outward along +Z
        zs = [v.co.z for v in me.vertices]
        z_min = min(zs) if zs else 0.0
        z_span = max(1e-5, (max(zs) - z_min) if zs else 1.0)
        vals = [0.0] * (len(me.loops) * 4)
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                tip = max(0.0, min(1.0, (v.z - z_min) / z_span))
                phase = (math.atan2(v.y, v.x) / math.tau) % 1.0
                off = li * 4
                vals[off] = tip ** 1.25
                vals[off + 1] = 0.72
                vals[off + 2] = phase
                vals[off + 3] = fam_amp
        ca.data.foreach_set("color", vals)
        return

    # Flower prototypes: base/receptacle near origin (0,0,0), tips/anthers furthest out
    dists = [v.co.length for v in me.vertices]
    d_max = max(1e-5, max(dists) if dists else 1.0)
    mat_names = [m.name if m else "" for m in me.materials]
    is_filigree = "Filigree" in obj.name or "Starburst" in obj.name

    vals = [0.0] * (len(me.loops) * 4)
    for poly in me.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        tier = mat_element_tier(mname, is_lash=False)
        if is_filigree and tier < 0.80:
            # Radial iris sprigs & gold starburst lancets respond subtly along their outer tips
            tier = 0.68
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            r_norm = max(0.0, min(1.0, v.length / d_max))
            # Soft curve so base receptacle stays rigidly seated while tips sway gracefully
            flex = r_norm ** 1.35 if tier >= 0.45 else r_norm ** 1.8
            if tier <= 0.15:
                flex *= 0.25
            phase = (math.atan2(v.y, v.x) / math.tau) % 1.0
            off = li * 4
            vals[off] = flex
            vals[off + 1] = tier
            vals[off + 2] = phase
            vals[off + 3] = fam_amp
    ca.data.foreach_set("color", vals)


def extract_instances() -> tuple[list[dict], dict[str, bpy.types.Object]]:
    """Read exact GN point-cloud instances from Infinity_Floral_Eye.blend."""
    rng = random.Random(2026)
    instances: list[dict] = []
    proto_map: dict[str, bpy.types.Object] = {}

    for obj_name, fam, layer_key in GN_LAYERS:
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            raise RuntimeError(f"Missing GN layer object: {obj_name}")
        mod = next((m for m in obj.modifiers if m.type == "NODES"), None)
        if mod is None or mod.node_group is None:
            raise RuntimeError(f"Missing Geometry Nodes modifier on: {obj_name}")
        col_node = next((n for n in mod.node_group.nodes if n.type == "COLLECTION_INFO"), None)
        if col_node is None or col_node.inputs["Collection"].default_value is None:
            raise RuntimeError(f"Missing Collection Info node on: {obj_name}")

        pcol = col_node.inputs["Collection"].default_value
        # Blender CollectionInfo(Separate Children=True) orders children alphabetically by object name
        sorted_protos = sorted(list(pcol.objects), key=lambda o: o.name)
        for p in sorted_protos:
            proto_map[p.name] = p

        me = obj.data
        n = len(me.vertices)
        rot_flat = [0.0] * (n * 3)
        scl_flat = [1.0] * n
        var_flat = [0] * n
        me.attributes["inst_rot"].data.foreach_get("vector", rot_flat)
        me.attributes["inst_scale"].data.foreach_get("value", scl_flat)
        me.attributes["inst_variant"].data.foreach_get("value", var_flat)

        for i in range(n):
            v = me.vertices[i].co
            rx, ry, rz = rot_flat[i * 3], rot_flat[i * 3 + 1], rot_flat[i * 3 + 2]
            sc = scl_flat[i]
            vi = var_flat[i] % len(sorted_protos)
            pname = sorted_protos[vi].name
            instances.append({
                "proto": pname,
                "family": fam,
                "layer": layer_key,
                "position": [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)],
                "euler": [round(float(rx), 5), round(float(ry), 5), round(float(rz), 5)],
                "scale": round(float(sc), 5),
                "phase": round(rng.uniform(0.0, math.tau), 4),
                "gust": round(rng.uniform(0.72, 1.32), 4),
            })
    return instances, proto_map


def prepare_export_copy(src_obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = src_obj.name
    dup.location = Vector((0.0, 0.0, 0.0))
    dup.rotation_euler = (0.0, 0.0, 0.0)
    dup.scale = (1.0, 1.0, 1.0)
    dup.hide_render = False
    dup.hide_viewport = False
    col.objects.link(dup)

    ratio = decimate_ratio_for(src_obj.name)
    if ratio is not None:
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        mod = dup.modifiers.new("DECIMATE_RT", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = False
        bpy.ops.object.modifier_apply(modifier=mod.name)

    bake_motion_vertex_colors(dup)
    return dup


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
    scene = bpy.context.scene

    # Ensure prototype collections are un-excluded so modifier apply works smoothly
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_GN_REF":
            lc.exclude = False

    instances, proto_map = extract_instances()
    print(f"EXTRACTED_INSTANCES={len(instances)} PROTOTYPES={len(proto_map)}")

    # Build clean export collection with 15 optimized prototypes + 5 core/lash meshes
    exp_col = bpy.data.collections.new("GLTF_EXPORT_TEMP")
    scene.collection.children.link(exp_col)

    export_objs: list[bpy.types.Object] = []
    # Keep core objects at their exact world transforms (already origin-centered)
    for cname in CORE_NAMES:
        src = bpy.data.objects.get(cname)
        if src is None:
            raise RuntimeError(f"Missing core object: {cname}")
        cp = prepare_export_copy(src, exp_col)
        export_objs.append(cp)

    proto_copies: dict[str, bpy.types.Object] = {}
    stats = {}
    for pname in sorted(proto_map.keys()):
        cp = prepare_export_copy(proto_map[pname], exp_col)
        cp.data.calc_loop_triangles()
        stats[pname] = len(cp.data.loop_triangles)
        proto_copies[pname] = cp
        export_objs.append(cp)

    print("OPTIMIZED_PROTO_TRIS=" + json.dumps(stats))

    # 1. Write instance manifest JSON
    manifest = {
        "sourceBlend": str(SRC_BLEND),
        "coordinateSystem": "X=horizontal, Y=vertical (+Y up), Z=forward (+Z toward viewer)",
        "totalInstances": len(instances),
        "prototypeTriangles": stats,
        "instances": instances,
    }
    INSTANCES_JSON.write_text(json.dumps(manifest), encoding="utf-8")
    print(f"WROTE_MANIFEST={INSTANCES_JSON} ({INSTANCES_JSON.stat().st_size} B)")

    # 2. Export real-time assets GLB (15 prototypes + 5 core/lash meshes, export_yup=False => exact 1:1 XYZ!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = export_objs[0]

    bpy.ops.export_scene.gltf(
        filepath=str(ASSETS_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=False,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    print(f"WROTE_ASSETS_GLB={ASSETS_GLB} ({ASSETS_GLB.stat().st_size} B)")

    # 3. Export standalone full-assembly GLB sharing linked mesh datablocks (compact file size, full 3D scene!)
    asm_col = bpy.data.collections.new("STANDALONE_GLB_SCENE")
    scene.collection.children.link(asm_col)
    asm_objs: list[bpy.types.Object] = []

    for cname in CORE_NAMES:
        src = bpy.data.objects.get(cname)
        co = bpy.data.objects.new(f"ASM_{cname}", proto_copies.get(cname, src).data)
        asm_col.objects.link(co)
        # Use baked copy mesh
        for eo in export_objs:
            if eo.name == cname:
                co.data = eo.data
                break
        asm_objs.append(co)

    for idx, rec in enumerate(instances):
        src_p = proto_copies[rec["proto"]]
        inst_obj = bpy.data.objects.new(f"{rec['layer']}_{idx:03d}_{rec['proto']}", src_p.data)
        inst_obj.location = Vector(rec["position"])
        inst_obj.rotation_euler = Euler(rec["euler"], "XYZ")
        s = rec["scale"]
        inst_obj.scale = Vector((s, s, s))
        asm_col.objects.link(inst_obj)
        asm_objs.append(inst_obj)

    bpy.ops.object.select_all(action="DESELECT")
    for o in asm_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = asm_objs[0]

    bpy.ops.export_scene.gltf(
        filepath=str(STANDALONE_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    print(f"WROTE_STANDALONE_GLB={STANDALONE_GLB} ({STANDALONE_GLB.stat().st_size} B)")
    print("EXPORT_ALL_OK")


if __name__ == "__main__":
    main()
