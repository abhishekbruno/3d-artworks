"""Export 360° Unreal Engine 5.8.4 FBX meshes + instance manifest from Infinity_Floral_Eye.blend.

READ-ONLY on Infinity_Floral_Eye.blend — never overwrites existing validated assets.

Outputs:
  D:\\3d-artworks\\eye\\ue5_project\\SourceAssets\\Meshes\\<MeshName>.fbx  (20 FBX files, Z-up cm)
  D:\\3d-artworks\\eye\\ue5_project\\Content\\Data\\floral_eye_instances_ue5.json  (~870 flowers incl. 360° rear!)

Coordinate convention in Unreal Engine 5.8 (cm, Z-up, eye faces +X):
  X_ue = +Z_blender * 100  (depth: +X forward toward front viewer, -X rear botanical calyx)
  Y_ue = +X_blender * 100  (horizontal: -Y nasal inner canthus, +Y temporal outer canthus)
  Z_ue = +Y_blender * 100  (vertical: +Z upper brow/lid, -Z lower cheek/lid)
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = Path(r"D:\3d-artworks\eye")
SRC_BLEND = ROOT / "Infinity_Floral_Eye.blend"
OUT_MESH_DIR = ROOT / "ue5_project" / "SourceAssets" / "Meshes"
OUT_MANIFEST = ROOT / "ue5_project" / "Content" / "Data" / "floral_eye_instances_ue5.json"

OUT_MESH_DIR.mkdir(parents=True, exist_ok=True)
OUT_MANIFEST.parent.mkdir(parents=True, exist_ok=True)

# Right-handed basis permutation matrix B: (x_b, y_b, z_b) -> (z_b, x_b, y_b), det(B) = +1
B_ROT = Matrix((
    (0.0, 0.0, 1.0, 0.0),
    (1.0, 0.0, 0.0, 0.0),
    (0.0, 1.0, 0.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))

# Blender default FBX export with axis_forward='-Y', axis_up='Z' maps Blender (X, Y, Z) -> UE (X, -Y, Z).
# Pre-negating Y on static core/rear meshes guarantees UE lands at exact (X_ue, +Y_ue, Z_ue)!
CORE_PRE_YFLIP = Matrix((
    (1.0, 0.0, 0.0, 0.0),
    (0.0, -1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))

CORE_MAP = {
    "PUPIL_Obsidian_Center": "SM_Pupil_Obsidian",
    "PUPIL_Gold_TransitionRing": "SM_Pupil_GoldRing",
    "IRIS_Limbal_ShadowRing": "SM_Iris_LimbalRing",
    "MESH_Eyelashes_Obsidian": "SM_Eyelashes_Obsidian",
}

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
    if mat_name in ("MAT_PearlCore_Shadow", "MAT_RubyGlass_BurgundySatin", "MAT_Concealed_Core", "MAT_Obsidian_Pupil", "MAT_RearCalyx_DarkRubyBronze"):
        return 0.12
    if mat_name in ("MAT_PearlCrystal_Ivory", "MAT_CrystalWhite_Clear", "MAT_FrostedCrystal_Silver"):
        return 0.32
    if mat_name in ("MAT_HoneyAmber_Glass", "MAT_AntiqueGold_Metal", "MAT_PolishedCopper_Crystal", "MAT_DeepBronze_Glass"):
        return 0.50
    return 0.55


def family_from_proto(name: str) -> tuple[str, float]:
    if name.startswith("SM_RubySpiderLily_"):
        return "ruby", 1.00
    if name.startswith("SM_PearlGardenRose_"):
        return "rose", 0.14
    if name.startswith("SM_Iris_"):
        return "iris", 0.24
    if "Eyelashes" in name:
        return "lash", 0.42
    return "core", 0.0


def decimate_ratio_for(name: str) -> float | None:
    if name.startswith("SM_PearlGardenRose_"):
        return 0.42
    if name.startswith("SM_RubySpiderLily_"):
        return 0.56
    if name.startswith("SM_Iris_Amber") or name.startswith("SM_Iris_Bronze"):
        return 0.56
    return None


def bake_motion_vertex_colors(obj: bpy.types.Object) -> None:
    me = obj.data
    is_lash = "Eyelashes" in obj.name
    fam, fam_amp = family_from_proto(obj.name)

    while len(me.color_attributes) > 0:
        me.color_attributes.remove(me.color_attributes[0])
    ca = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")

    if fam == "core":
        ca.data.foreach_set("color", [0.0, 0.0, 0.0, 0.0] * len(me.loops))
        return

    if is_lash:
        xs = [v.co.x for v in me.vertices]
        x_min = min(xs) if xs else 0.0
        x_span = max(1e-5, (max(xs) - x_min) if xs else 1.0)
        vals = [0.0] * (len(me.loops) * 4)
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                tip = max(0.0, min(1.0, (v.x - x_min) / x_span))
                phase = (math.atan2(v.z, v.y) / math.tau) % 1.0
                o = li * 4
                vals[o] = tip ** 1.3
                vals[o + 1] = 0.72
                vals[o + 2] = phase
                vals[o + 3] = fam_amp
        ca.data.foreach_set("color", vals)
        return

    dists = [v.co.length for v in me.vertices]
    d_max = max(1e-5, max(dists) if dists else 1.0)
    mat_names = [m.name if m else "" for m in me.materials]
    is_filigree = "Filigree" in obj.name or "Starburst" in obj.name

    vals = [0.0] * (len(me.loops) * 4)
    for poly in me.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        tier = mat_element_tier(mname, is_lash=False)
        if is_filigree and tier < 0.80:
            tier = 0.65
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            r_norm = max(0.0, min(1.0, v.length / d_max))
            flex = r_norm ** 1.4 if tier >= 0.45 else r_norm ** 1.85
            if tier <= 0.15:
                flex *= 0.20
            phase = (math.atan2(v.y, v.x) / math.tau) % 1.0
            o = li * 4
            vals[o] = flex
            vals[o + 1] = tier
            vals[o + 2] = phase
            vals[o + 3] = fam_amp
    ca.data.foreach_set("color", vals)


def b_to_ue_transform(pos_b: Vector, euler_b: tuple[float, float, float], scale: float) -> tuple[list[float], list[float], float]:
    """Convert Blender instance (pos, euler_xyz, scale) into UE5 world (Location_cm, Quat_xyzw, scale)."""
    # Location: X_ue = Z_b*100, Y_ue = X_b*100, Z_ue = Y_b*100
    loc_u = [round(pos_b.z * 100.0, 4), round(pos_b.x * 100.0, 4), round(pos_b.y * 100.0, 4)]
    # Rotation: map Blender local-to-world basis through B_ROT (det = +1)
    r_b = Euler(euler_b, "XYZ").to_matrix().to_4x4()
    r_u = (B_ROT @ r_b).to_3x3()
    q_u = r_u.to_quaternion().normalized()
    return loc_u, [round(q_u.x, 6), round(q_u.y, 6), round(q_u.z, 6), round(q_u.w, 6)], round(scale, 5)


def ue_quat_from_bloom_dir(bloom_dir_ue: Vector, spin_rad: float) -> list[float]:
    """Align prototype local +Z bloom axis onto bloom_dir_ue in UE world space with axial spin."""
    z_dir = bloom_dir_ue.normalized()
    q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(z_dir)
    q_spin = Quaternion((0.0, 0.0, 1.0), spin_rad)
    q = (q_align @ q_spin).normalized()
    return [round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6)]


def build_rear_botanical_calyx(col: bpy.types.Collection) -> bpy.types.Object:
    """Organic sculpted 3D botanical calyx dome behind the eye (UE coords: X_ue depth, Y_ue horiz, Z_ue vert)."""
    bm = bmesh.new()
    rings = 18
    segs = 56
    verts_front = []
    verts_back = []
    # Smooth sculpted almond calyx receptacle shell with subtle radial botanical ribbing
    for ir in range(rings + 1):
        t = ir / rings  # 0=center, 1=outer rim
        rf_row, rb_row = [], []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ca, sa = math.cos(a), math.sin(a)
            rib = 1.0 + 0.04 * math.cos(a * 14.0) * math.sin(t * math.pi)
            # Almond profile in (Y_ue horiz, Z_ue vert)
            y_u = ca * 44.0 * t * rib
            z_u = sa * 24.5 * t * (0.94 + 0.06 * abs(sa)) * rib
            # Dome sweeps gently backward along -X_ue (-0.5 cm rim -> -7.5 cm sculpted central crest)
            x_back = -0.6 - 7.2 * ((1.0 - t * t) ** 0.78) - 0.6 * math.cos(a * 14.0) * (t * (1.0 - t))
            x_front = x_back + 1.4
            if ir == 0:
                if s == 0:
                    verts_front.append([bm.verts.new((x_front, 0.0, 0.0))])
                    verts_back.append([bm.verts.new((x_back, 0.0, 0.0))])
            else:
                rf_row.append(bm.verts.new((x_front, y_u, z_u)))
                rb_row.append(bm.verts.new((x_back, y_u, z_u)))
        if ir > 0:
            verts_front.append(rf_row)
            verts_back.append(rb_row)

    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((verts_front[0][0], verts_front[1][s], verts_front[1][sn]))
        bm.faces.new((verts_back[0][0], verts_back[1][sn], verts_back[1][s]))
    for ir in range(1, rings):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((verts_front[ir][s], verts_front[ir + 1][s], verts_front[ir + 1][sn], verts_front[ir][sn]))
            bm.faces.new((verts_back[ir][s], verts_back[ir][sn], verts_back[ir + 1][sn], verts_back[ir + 1][s]))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((verts_front[rings][s], verts_back[rings][s], verts_back[rings][sn], verts_front[rings][sn]))

    # Add sculpted central stem-receptacle boss at rear center (-X_ue)
    boss_rings = 8
    boss_segs = 24
    b_rings = []
    for br in range(boss_rings + 1):
        u = br / boss_rings
        rad = 11.5 * math.sin(u * math.pi * 0.55) * (1.0 - 0.15 * u)
        x_b = -10.8 + 4.2 * u
        b_rings.append([bm.verts.new((x_b, math.cos(2 * math.pi * s / boss_segs) * max(0.8, rad), math.sin(2 * math.pi * s / boss_segs) * max(0.8, rad))) for s in range(boss_segs)])
    for br in range(boss_rings):
        for s in range(boss_segs):
            sn = (s + 1) % boss_segs
            bm.faces.new((b_rings[br][s], b_rings[br][sn], b_rings[br + 1][sn], b_rings[br + 1][s]))
    bm.faces.new(list(reversed(b_rings[0])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    me = bpy.data.meshes.new("SM_Rear_Botanical_Calyx_Mesh")
    bm.to_mesh(me)
    bm.free()

    # Pre-flip Y and convert cm -> m so Blender FBX apply_unit_scale=True lands at exact UE5 cm!
    me.transform(Matrix.Scale(0.01, 4) @ CORE_PRE_YFLIP)
    me.flip_normals()
    bmesh_fix = bmesh.new()
    bmesh_fix.from_mesh(me)
    bmesh.ops.recalc_face_normals(bmesh_fix, faces=bmesh_fix.faces)
    bmesh_fix.to_mesh(me)
    bmesh_fix.free()

    mat = bpy.data.materials.get("MAT_RearCalyx_DarkRubyBronze") or bpy.data.materials.new("MAT_RearCalyx_DarkRubyBronze")
    me.materials.append(mat)
    obj = bpy.data.objects.new("SM_Rear_Botanical_Calyx", me)
    col.objects.link(obj)
    return obj


def generate_rear_360_instances(proto_objs: dict[str, bpy.types.Object]) -> list[dict]:
    """Generate ~185 sculpted rear-facing botanical blossoms clothing the rear hemisphere seamlessly."""
    rng = random.Random(909)
    records = []

    def proto_r_cm(name: str) -> float:
        o = proto_objs[name]
        return max(1.0, max(math.hypot(v.co.x, v.co.y) for v in o.data.vertices) * 100.0)

    r_ros = proto_r_cm("SM_RubySpiderLily_Compact_Rosette")
    r_med = proto_r_cm("SM_RubySpiderLily_Medium_Arch")
    r_hero_o = proto_r_cm("SM_RubySpiderLily_Hero_Open")
    r_hero_c = proto_r_cm("SM_RubySpiderLily_Hero_Curled")
    r_brz = proto_r_cm("SM_Iris_BronzeRosette_Outer")
    r_bud = proto_r_cm("SM_RubySpiderLily_Delicate_Bud")

    # 1. Rear central ornate bronze/ruby calyx mandala (24 clusters around rear stem boss!)
    for ring_r, cnt, proto, sz, x_off in (
        (9.5, 10, "SM_Iris_BronzeRosette_Outer", 5.8, -8.4),
        (16.5, 16, "SM_RubySpiderLily_Compact_Rosette", 6.2, -7.2),
    ):
        for k in range(cnt):
            a = 2.0 * math.pi * k / cnt + rng.uniform(-0.08, 0.08)
            y_u = math.cos(a) * ring_r * 1.18
            z_u = math.sin(a) * ring_r * 0.85
            dir_u = Vector((-1.0, math.cos(a) * 0.35, math.sin(a) * 0.28)).normalized()
            ref = r_brz if "Bronze" in proto else r_ros
            records.append({
                "proto": proto,
                "family": "iris" if "Bronze" in proto else "ruby",
                "layer": "rear_calyx_blossoms",
                "location": [round(x_off + rng.uniform(-0.5, 0.5), 3), round(y_u, 3), round(z_u, 3)],
                "quat": ue_quat_from_bloom_dir(dir_u, rng.uniform(0.0, math.tau)),
                "scale": round((sz / ref) * rng.uniform(0.88, 1.16), 4),
            })

    # 2. Concentric elliptical rear crimson rosette field (clothing the entire rear dome!)
    for frac, cnt, sz_base in ((0.46, 22, 5.4), (0.66, 30, 5.6), (0.86, 36, 5.8)):
        for k in range(cnt):
            a = 2.0 * math.pi * (k + 0.5 * (frac > 0.5)) / cnt + rng.uniform(-0.06, 0.06)
            y_u = math.cos(a) * 44.0 * frac + rng.uniform(-1.6, 1.6)
            z_u = math.sin(a) * 24.5 * frac + rng.uniform(-1.2, 1.2)
            x_u = -1.2 - 6.6 * ((1.0 - min(1.0, frac * frac)) ** 0.78) + rng.uniform(-0.6, 0.8)
            proto = "SM_RubySpiderLily_Compact_Rosette" if rng.random() < 0.70 else "SM_RubySpiderLily_Medium_Arch"
            ref = r_ros if "Compact" in proto else r_med
            dir_u = Vector((-0.88, math.cos(a) * (0.28 + 0.35 * frac), math.sin(a) * (0.24 + 0.30 * frac))).normalized()
            records.append({
                "proto": proto,
                "family": "ruby",
                "layer": "rear_calyx_blossoms",
                "location": [round(x_u, 3), round(y_u, 3), round(z_u, 3)],
                "quat": ue_quat_from_bloom_dir(dir_u, rng.uniform(0.0, math.tau)),
                "scale": round((sz_base / ref) * rng.uniform(0.84, 1.18), 4),
            })

    # 3. Rear sweeping outer hero spider lilies bridging seamlessly into the front halo!
    for k in range(30):
        a = 2.0 * math.pi * k / 30.0 + rng.uniform(-0.06, 0.06)
        y_u = math.cos(a) * 46.5 + rng.uniform(-2.2, 2.2)
        z_u = math.sin(a) * 26.8 + rng.uniform(-1.6, 1.6)
        x_u = -1.8 + rng.uniform(-1.6, 1.2)
        proto = "SM_RubySpiderLily_Hero_Open" if k % 2 == 0 else "SM_RubySpiderLily_Hero_Curled"
        ref = r_hero_o if k % 2 == 0 else r_hero_c
        dir_u = Vector((-0.62, math.cos(a) * 0.66, math.sin(a) * 0.56)).normalized()
        records.append({
            "proto": proto,
            "family": "ruby",
            "layer": "rear_outer_lilies",
            "location": [round(x_u, 3), round(y_u, 3), round(z_u, 3)],
            "quat": ue_quat_from_bloom_dir(dir_u, rng.uniform(0.0, math.tau)),
            "scale": round((6.0 / ref) * rng.uniform(0.82, 1.18), 4),
        })

    # 4. Delicate outer rear feather buds rounding off side/underside/elevated silhouettes
    for _ in range(44):
        a = rng.uniform(0.0, math.tau)
        fr = rng.uniform(0.76, 1.12)
        y_u = math.cos(a) * 45.0 * fr
        z_u = math.sin(a) * 26.0 * fr
        x_u = rng.uniform(-5.5, -0.5)
        dir_u = Vector((-0.72, math.cos(a) * 0.55, math.sin(a) * 0.48)).normalized()
        records.append({
            "proto": "SM_RubySpiderLily_Delicate_Bud",
            "family": "ruby",
            "layer": "rear_outer_lilies",
            "location": [round(x_u, 3), round(y_u, 3), round(z_u, 3)],
            "quat": ue_quat_from_bloom_dir(dir_u, rng.uniform(0.0, math.tau)),
            "scale": round((rng.uniform(2.2, 3.6) / r_bud), 4),
        })

    return records


def export_single_fbx(obj: bpy.types.Object, out_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        apply_unit_scale=True,
        global_scale=1.0,
        axis_forward="-Y",
        axis_up="Z",
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
        add_leaf_bones=False,
        bake_anim=False,
    )


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
    scene = bpy.context.scene

    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name == "00_PROTOTYPES_GN_REF":
            lc.exclude = False

    exp_col = bpy.data.collections.new("UE5_FBX_EXPORT_TEMP")
    scene.collection.children.link(exp_col)

    # 1. Extract exact front-eye GN instances in UE5 cm world coordinates
    instances: list[dict] = []
    proto_map: dict[str, bpy.types.Object] = {}
    for obj_name, fam, layer_key in GN_LAYERS:
        gn_obj = bpy.data.objects.get(obj_name)
        mod = next(m for m in gn_obj.modifiers if m.type == "NODES")
        col_node = next(n for n in mod.node_group.nodes if n.type == "COLLECTION_INFO")
        pcol = col_node.inputs["Collection"].default_value
        sorted_protos = sorted(list(pcol.objects), key=lambda o: o.name)
        for p in sorted_protos:
            proto_map[p.name] = p

        me = gn_obj.data
        n = len(me.vertices)
        rot_flat = [0.0] * (n * 3)
        scl_flat = [1.0] * n
        var_flat = [0] * n
        me.attributes["inst_rot"].data.foreach_get("vector", rot_flat)
        me.attributes["inst_scale"].data.foreach_get("value", scl_flat)
        me.attributes["inst_variant"].data.foreach_get("value", var_flat)

        for i in range(n):
            v = me.vertices[i].co
            eul = (rot_flat[i * 3], rot_flat[i * 3 + 1], rot_flat[i * 3 + 2])
            loc_u, quat_u, sc = b_to_ue_transform(v, eul, scl_flat[i])
            pname = sorted_protos[var_flat[i] % len(sorted_protos)].name
            instances.append({
                "proto": pname,
                "family": fam,
                "layer": layer_key,
                "location": loc_u,
                "quat": quat_u,
                "scale": sc,
            })

    # 2. Append 360° rear botanical blossoms for complete rear/side/elevated/underside sculpture
    rear_instances = generate_rear_360_instances(proto_map)
    instances.extend(rear_instances)
    print(f"TOTAL_UE5_INSTANCES={len(instances)} (front={len(instances)-len(rear_instances)}, rear_360={len(rear_instances)})")

    # 3. Export 15 flower prototypes (scaled x100 to cm, local +Z bloom axis preserved, Color baked!)
    exported_files = []
    for pname in sorted(proto_map.keys()):
        src = proto_map[pname]
        dup = src.copy()
        dup.data = src.data.copy()
        dup.name = pname
        dup.location = Vector((0.0, 0.0, 0.0))
        dup.rotation_euler = (0.0, 0.0, 0.0)
        dup.scale = (1.0, 1.0, 1.0)
        dup.hide_viewport = False
        dup.hide_render = False
        exp_col.objects.link(dup)

        ratio = decimate_ratio_for(pname)
        if ratio is not None:
            bpy.ops.object.select_all(action="DESELECT")
            dup.select_set(True)
            bpy.context.view_layer.objects.active = dup
            mod = dup.modifiers.new("DEC_UE5", "DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = ratio
            mod.use_collapse_triangulate = False
            bpy.ops.object.modifier_apply(modifier=mod.name)

        # Keep native Blender meters — Blender FBX apply_unit_scale=True exports exact UE5 centimeters!
        bake_motion_vertex_colors(dup)
        out_p = OUT_MESH_DIR / f"{pname}.fbx"
        export_single_fbx(dup, out_p)
        exported_files.append((pname, out_p.stat().st_size))

    # 4. Export 4 static core/lash meshes transformed to UE axes (meters -> FBX auto-scales to cm!)
    for src_name, out_name in CORE_MAP.items():
        src = bpy.data.objects.get(src_name)
        dup = src.copy()
        dup.data = src.data.copy()
        dup.name = out_name
        dup.location = Vector((0.0, 0.0, 0.0))
        dup.rotation_euler = (0.0, 0.0, 0.0)
        dup.scale = (1.0, 1.0, 1.0)
        dup.hide_viewport = False
        dup.hide_render = False
        exp_col.objects.link(dup)

        # Map Blender coords -> UE axes, then pre-flip Y for FBX importer
        xform = CORE_PRE_YFLIP @ B_ROT
        dup.data.transform(xform)
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(dup.data)
        bmesh.ops.recalc_face_normals(bm_tmp, faces=bm_tmp.faces)
        bm_tmp.to_mesh(dup.data)
        bm_tmp.free()

        bake_motion_vertex_colors(dup)
        out_p = OUT_MESH_DIR / f"{out_name}.fbx"
        export_single_fbx(dup, out_p)
        exported_files.append((out_name, out_p.stat().st_size))

    # 5. Export sculpted organic rear botanical calyx dome
    calyx_obj = build_rear_botanical_calyx(exp_col)
    bake_motion_vertex_colors(calyx_obj)
    calyx_path = OUT_MESH_DIR / "SM_Rear_Botanical_Calyx.fbx"
    export_single_fbx(calyx_obj, calyx_path)
    exported_files.append(("SM_Rear_Botanical_Calyx", calyx_path.stat().st_size))

    # 6. Write instance manifest JSON
    manifest = {
        "coordinateSystem": "UE5 Z-up cm: +X forward, +Y temporal right, +Z up",
        "totalInstances": len(instances),
        "prototypes": sorted(proto_map.keys()),
        "instances": instances,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest), encoding="utf-8")
    print(f"WROTE_UE5_MANIFEST={OUT_MANIFEST} ({OUT_MANIFEST.stat().st_size} B)")
    print(f"EXPORTED_FBX_COUNT={len(exported_files)}")
    for nm, sz in exported_files:
        print(f"  {nm}.fbx  {sz} B")
    print("UE5_EXPORT_DONE")


if __name__ == "__main__":
    main()
