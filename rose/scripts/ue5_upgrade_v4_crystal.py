import json
import os
import sys
import unreal

sys.path.insert(0, r"D:\UE_5.8\Engine\Plugins\Experimental\Toolsets\EditorToolset\Content\Python")

eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
sdf = unreal.SubobjectDataBlueprintFunctionLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()

PETAL_DIR = r"D:\art work\rose\exports\petals"
LEVEL_PATH = "/Game/Maps/L_RoseCinematicFloor"


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception as ex:
        oname = obj.get_name() if hasattr(obj, "get_name") else type(obj).__name__
        print(f"WARN_SET {oname}.{prop}: {ex}")
        return False


def hex_lin(h):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(lin(r), lin(g), lin(b), 1.0)


def reimport_crystal_petals():
    """Re-import all 32 upgraded crystal-edge petal FBXs preserving material slots."""
    fbxs = sorted(f for f in os.listdir(PETAL_DIR) if f.startswith("SM_Rose_Petal_") and f.endswith(".fbx"))
    ok_count = 0
    for fn in fbxs:
        name = os.path.splitext(fn)[0]
        dst = f"/Game/Meshes/Rose/Petals/{name}"
        saved_mats = []
        old_sm = unreal.load_asset(dst) if eal.does_asset_exist(dst) else None
        if old_sm:
            try:
                saved_mats = [m.material_interface for m in old_sm.get_editor_property("static_materials")]
            except Exception:
                pass
        task = unreal.AssetImportTask()
        task.filename = os.path.join(PETAL_DIR, fn)
        task.destination_path = "/Game/Meshes/Rose/Petals"
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = False
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = False
        opts.static_mesh_import_data.convert_scene = True
        task.options = opts
        at.import_asset_tasks([task])

        new_sm = unreal.load_asset(dst)
        if new_sm:
            if saved_mats:
                for i, mi in enumerate(saved_mats):
                    if mi:
                        new_sm.set_material(i, mi)
            eal.save_asset(new_sm.get_path_name(), only_if_is_dirty=False)
            ok_count += 1
    print(f"V4_PETALS_REIMPORTED={ok_count}/32")


def tune_ruby_crystal_instances():
    """§4: Tune Central/Inner/Middle/Outer Material Instances to exact v4 ruby crystal palette."""
    specs = {
        "MI_Ruby_Petal_Central": ("#560016", "#FFE3E8", 0.032, 0.045),
        "MI_Ruby_Petal_Inner":   ("#7C102D", "#FFE3E8", 0.028, 0.035),
        "MI_Ruby_Petal_Middle":  ("#8F001F", "#FFF9FF", 0.022, 0.028),
        "MI_Ruby_Petal_Outer":   ("#C51D46", "#FFF9FF", 0.018, 0.022),
    }
    for name, (base_hex, edge_hex, rough, emit) in specs.items():
        path = f"/Game/Materials/Instances/{name}"
        mi = unreal.load_asset(path)
        if not mi:
            print(f"WARN_MI_MISSING={path}")
            continue
        for pname in ("RubyBaseColor", "BaseColor", "Tint", "DeepColor"):
            try:
                mel.set_material_instance_vector_parameter_value(mi, pname, hex_lin(base_hex))
            except Exception:
                pass
        for pname in ("EdgeColor", "RimColor", "HighlightColor"):
            try:
                mel.set_material_instance_vector_parameter_value(mi, pname, hex_lin(edge_hex))
            except Exception:
                pass
        for pname in ("Roughness", "BaseRoughness"):
            try:
                mel.set_material_instance_scalar_parameter_value(mi, pname, rough)
            except Exception:
                pass
        for pname in ("EmissiveIntensity", "InternalGlow"):
            try:
                mel.set_material_instance_scalar_parameter_value(mi, pname, emit)
            except Exception:
                pass
        mel.update_material_instance(mi)
        eal.save_asset(mi.get_path_name(), only_if_is_dirty=False)
        print(f"MI_TUNED={name}")


def ensure_star_glint_material():
    """Analytical 4-point optical star glint shader (zero texture dependency, SM6/SM5 safe)."""
    path = "/Game/Materials/M_Crystal_StarGlint"
    mat = unreal.load_asset(path) if eal.does_asset_exist(path) else at.create_asset("M_Crystal_StarGlint", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    safe_set(mat, "blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    safe_set(mat, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    safe_set(mat, "two_sided", True)

    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -420, 0)
    custom = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -140, 0)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property(
        "code",
        "float2 uv = UV - 0.5;\n"
        "float d = length(uv);\n"
        "float core = exp(-d*d*52.0);\n"
        "float sH = exp(-abs(uv.y)*48.0) * exp(-abs(uv.x)*7.5);\n"
        "float sV = exp(-abs(uv.x)*48.0) * exp(-abs(uv.y)*7.5);\n"
        "float star = clamp(core*1.15 + (sH+sV)*0.95, 0.0, 1.5);\n"
        "return float3(1.0, 0.88, 0.94) * (star * 2.8);"
    )
    inp = unreal.CustomInput()
    inp.set_editor_property("input_name", "UV")
    custom.set_editor_property("inputs", [inp])
    mel.connect_material_expressions(tc, "", custom, "UV")
    mel.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"MAT_READY={mat.get_path_name()}")
    return mat


def ensure_v4_niagara_systems():
    """§5: Ensure all 4 requested Niagara systems exist & are wired onto BP_HolographicRose."""
    mapping = [
        ("NS_Ruby_Fairy_Dust",  "/Game/VFX/NS_Rose_Dust",            (0.0, 0.0, 46.0), 1.0, 1.25),
        ("NS_Crystal_Sparkles", "/Game/VFX/NS_Crystal_Petal_Sparkles", (6.0, 0.0, 58.0), 0.72, 1.45),
        ("NS_Petal_Glint",      "/Game/VFX/NS_Energy_Ring",          (6.0, 0.0, 58.0), 0.52, 1.15),
        ("NS_Floating_Motes",   "/Game/VFX/NS_Rose_Dust",            (0.0, 0.0, 32.0), 1.35, 0.85),
    ]
    loaded = {}
    for name, src, _, _, _ in mapping:
        dst = f"/Game/VFX/{name}"
        if eal.does_asset_exist(dst):
            ns = unreal.load_asset(dst)
        elif eal.does_asset_exist(src):
            eal.duplicate_asset(src, dst)
            ns = unreal.load_asset(dst)
        else:
            ns = None
        if ns:
            eal.save_asset(ns.get_path_name(), only_if_is_dirty=False)
            loaded[name] = ns
            print(f"VFX_V4_READY={dst}")

    bp_rose = unreal.load_asset("/Game/Blueprints/BP_HolographicRose")
    if bp_rose and sds:
        float_h = None
        existing = {}
        for h in sds.k2_gather_subobject_data_for_blueprint(bp_rose):
            obj = sdf.get_object(sdf.get_data(h))
            if not obj:
                continue
            cn = obj.get_name().replace("_GEN_VARIABLE", "")
            if cn == "FloatPivot":
                float_h = h
            existing[cn] = obj
        for name, _, loc, scl, inten in mapping:
            cname = f"{name}_VFX"
            ns = loaded.get(name)
            if not ns:
                continue
            if cname in existing:
                comp = existing[cname]
            elif float_h is not None:
                params = unreal.AddNewSubobjectParams(parent_handle=float_h, new_class=unreal.NiagaraComponent, blueprint_context=bp_rose)
                nh, reason = sds.add_new_subobject(params)
                if not sdf.is_handle_valid(nh):
                    print(f"WARN_ADD_{cname}={reason}")
                    continue
                sds.rename_subobject(nh, unreal.Text(cname))
                comp = sdf.get_object(sdf.get_data(nh))
            else:
                continue
            comp.set_asset(ns)
            safe_set(comp, "relative_location", unreal.Vector(*loc))
            safe_set(comp, "relative_scale3d", unreal.Vector(scl, scl, scl))
            safe_set(comp, "auto_activate", True)
            try:
                comp.set_float_parameter("User.ParticleIntensity", inten)
            except Exception:
                pass
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_rose)
        eal.save_asset(bp_rose.get_path_name(), only_if_is_dirty=False)
        print("BP_ROSE_V4_VFX_SAVED=True")


def upgrade_floor_and_clean_level():
    # §2: Seamless #020204 dielectric obsidian mirror (Roughness 0.032, Metallic 0.0)
    m_path = "/Game/Materials/M_ReflectiveFloor"
    mat = unreal.load_asset(m_path)
    mel.delete_all_material_expressions(mat)
    safe_set(mat, "blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    safe_set(mat, "shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    cb = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    cb.set_editor_property("constant", hex_lin("#020204"))
    mel.connect_material_property(cb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    cm = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 0)
    cm.set_editor_property("r", 0.0)
    mel.connect_material_property(cm, "", unreal.MaterialProperty.MP_METALLIC)
    cr = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 90)
    cr.set_editor_property("r", 0.032)
    mel.connect_material_property(cr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    cs = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 180)
    cs.set_editor_property("r", 0.85)
    mel.connect_material_property(cs, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    eal.save_asset(mat.get_path_name(), only_if_is_dirty=False)

    les.load_level(LEVEL_PATH)
    removed = []
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        cls_n = a.get_class().get_name()
        # Remove duplicate SkyLight, Fog (eliminates dark purple floor glow!), any circular platform, and old closeup cam
        if (
            lbl in ("SkyLight", "ExponentialHeightFog", "CAM_Cinematic_Landscape", "CAM_Cinematic_Portrait", "CAM_Crystal_Closeup")
            or "DisplayPlatform" in cls_n
            or lbl.startswith("BP_DisplayPlatform")
        ):
            eas.destroy_actor(a)
            removed.append(lbl)
    print(f"V4_CLEAN_REMOVED={removed}")

    amap = {a.get_actor_label(): a for a in eas.get_all_level_actors()}

    # Pure #020204 infinite mirror floor
    floor = amap.get("Cinematic_ReflectiveFloor")
    if floor:
        floor.set_actor_scale3d(unreal.Vector(36.0, 36.0, 1.0))
        floor.static_mesh_component.set_material(0, mat)

    # Zero purple floor tint from SkyLight_StudioRefl
    sky = amap.get("SkyLight_StudioRefl")
    if sky and hasattr(sky, "light_component"):
        safe_set(sky.light_component, "intensity", 0.22)
        safe_set(sky.light_component, "light_color", unreal.Color(245, 240, 246, 255))

    # Suppress ALL bright circular/streak specular reflections on the obsidian floor!
    light_tuning = {
        "KeyLight_Studio":       (unreal.Color(255, 249, 255, 255), 290.0, 0.02, 0.0),
        "LeftRimLight":          (unreal.Color(255, 216, 234, 255), 260.0, 0.14, 0.0),
        "RightRimLight":         (unreal.Color(242, 246, 255, 255), 280.0, 0.14, 0.0),
        "BackTransmissionLight": (unreal.Color(255, 181, 196, 255), 540.0, 0.05, 0.0),
        "FrontFillLight":        (unreal.Color(218, 212, 224, 255), 72.0,  0.00, 0.0),
    }
    for lname, (col, inten, spec_sc, src_r) in light_tuning.items():
        la = amap.get(lname)
        if la and hasattr(la, "light_component"):
            lc = la.light_component
            safe_set(lc, "light_color", col)
            safe_set(lc, "intensity", inten)
            safe_set(lc, "specular_scale", spec_sc)
            safe_set(lc, "source_radius", src_r)
            safe_set(lc, "soft_source_radius", 0.0)

    # Tighten PlanarReflection for razor-clean reflection with zero distortion
    pr = amap.get("PlatformPlanarReflection")
    if pr and hasattr(pr, "planar_reflection_component"):
        prc = pr.planar_reflection_component
        safe_set(prc, "screen_percentage", 100)
        safe_set(prc, "normal_distortion_strength", 0.0)
        safe_set(prc, "capture_on_movement", True)
        safe_set(prc, "show_preview_plane", False)

    # 3 crisp inspection/presentation cameras
    def spawn_cam(lbl, loc, tgt, fov):
        c = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc))
        c.set_actor_label(lbl)
        c.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*loc), unreal.Vector(*tgt)), False)
        safe_set(c.camera_component, "field_of_view", fov)
        safe_set(c.camera_component, "constrain_aspect_ratio", False)
        return c

    spawn_cam("CAM_Cinematic_Landscape", (-52.0, -214.0, 72.0), (3.0, 0.0, 32.0), 40.0)
    spawn_cam("CAM_Cinematic_Portrait",  (-42.0, -168.0, 66.0), (3.0, 0.0, 28.0), 44.0)
    spawn_cam("CAM_Crystal_Closeup",     (-14.0, -38.0,  76.0), (7.0, -1.0, 67.0), 38.0)

    # Crisp exposure + restrained bloom + ZERO blur
    pp = amap.get("ShowcasePostProcess")
    if pp:
        s = pp.settings
        safe_set(s, "override_depth_of_field_fstop", False)
        safe_set(s, "override_motion_blur_amount", True)
        safe_set(s, "motion_blur_amount", 0.0)
        safe_set(s, "override_bloom_intensity", True)
        safe_set(s, "bloom_intensity", 0.22)
        safe_set(s, "override_bloom_threshold", True)
        safe_set(s, "bloom_threshold", 1.35)
        safe_set(s, "override_auto_exposure_method", True)
        safe_set(s, "auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
        safe_set(s, "override_auto_exposure_bias", True)
        safe_set(s, "auto_exposure_bias", -1.55)
        safe_set(s, "override_vignette_intensity", True)
        safe_set(s, "vignette_intensity", 0.20)
        pp.settings = s

    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    print("UPGRADE_V4_CRYSTAL_OK")


def main():
    reimport_crystal_petals()
    tune_ruby_crystal_instances()
    ensure_star_glint_material()
    ensure_v4_niagara_systems()
    upgrade_floor_and_clean_level()


if __name__ == "__main__":
    main()
