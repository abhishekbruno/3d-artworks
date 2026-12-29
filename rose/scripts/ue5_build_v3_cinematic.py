import json
import os
import sys
import unreal

sys.path.insert(0, r"D:\UE_5.8\Engine\Plugins\Experimental\Toolsets\EditorToolset\Content\Python")

eal = unreal.EditorAssetLibrary
ell = unreal.EditorLevelLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
aes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
sdf = unreal.SubobjectDataBlueprintFunctionLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()

SRC_MAP = "/Game/Maps/L_HolographicRoseShowcase"
DST_MAP = "/Game/Maps/L_RoseCinematicFloor"


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception as ex:
        oname = obj.get_name() if hasattr(obj, "get_name") else type(obj).__name__
        print(f"WARN_SET {oname}.{prop}: {ex}")
        return False


def ensure_crystal_sparkles_vfx():
    src = "/Game/VFX/NS_Glass_Sparkles"
    dst = "/Game/VFX/NS_Crystal_Petal_Sparkles"
    if eal.does_asset_exist(dst):
        ns = unreal.load_asset(dst)
    elif eal.does_asset_exist(src):
        eal.duplicate_asset(src, dst)
        ns = unreal.load_asset(dst)
    else:
        ns = None
    if ns:
        eal.save_asset(ns.get_path_name(), only_if_is_dirty=False)
        print(f"VFX_READY={ns.get_path_name()}")
    else:
        print("WARN_VFX_MISSING=NS_Crystal_Petal_Sparkles")
    return ns


def ensure_reflective_floor_material():
    mat_path = "/Game/Materials/M_ReflectiveFloor"
    if eal.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
    else:
        mat = at.create_asset("M_ReflectiveFloor", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Failed to create/load /Game/Materials/M_ReflectiveFloor")

    mel.delete_all_material_expressions(mat)
    safe_set(mat, "blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    safe_set(mat, "shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    safe_set(mat, "two_sided", False)

    # Dielectric obsidian black glass (#07070B -> linear ~0.002, 0.002, 0.004)
    # Metallic MUST be 0.0 so UE5 does NOT tint/darken planar reflections by BaseColor!
    c_base = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    c_base.set_editor_property("constant", unreal.LinearColor(0.002, 0.002, 0.004, 1.0))
    mel.connect_material_property(c_base, "", unreal.MaterialProperty.MP_BASE_COLOR)

    c_met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 0)
    c_met.set_editor_property("r", 0.0)
    mel.connect_material_property(c_met, "", unreal.MaterialProperty.MP_METALLIC)

    c_rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 90)
    c_rough.set_editor_property("r", 0.008)
    mel.connect_material_property(c_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    c_spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 180)
    c_spec.set_editor_property("r", 1.0)
    mel.connect_material_property(c_spec, "", unreal.MaterialProperty.MP_SPECULAR)

    mel.recompile_material(mat)
    eal.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"MAT_READY={mat.get_path_name()}")
    return mat


def update_rose_bp_with_crystal_sparkles(ns_crystal):
    bp_rose = unreal.load_asset("/Game/Blueprints/BP_HolographicRose")
    if not bp_rose or not sds:
        print("WARN_NO_BP_ROSE")
        return

    float_h = None
    has_cs = False
    petal_count = 0
    for h in sds.k2_gather_subobject_data_for_blueprint(bp_rose):
        obj = sdf.get_object(sdf.get_data(h))
        if not obj:
            continue
        cn = obj.get_name().replace("_GEN_VARIABLE", "")
        if cn == "FloatPivot":
            float_h = h
        elif cn.startswith("Petal"):
            petal_count += 1
        elif cn == "CrystalSparklesVFX":
            has_cs = True
            if ns_crystal:
                obj.set_asset(ns_crystal)
            safe_set(obj, "relative_location", unreal.Vector(6.0, 0.0, 56.0))
            safe_set(obj, "relative_scale3d", unreal.Vector(0.75, 0.75, 0.75))
            safe_set(obj, "auto_activate", True)
            try:
                obj.set_float_parameter("User.ParticleIntensity", 1.6)
            except Exception as ex:
                print(f"WARN_SET_PARAM={ex}")

    if not has_cs and float_h is not None and ns_crystal is not None:
        params = unreal.AddNewSubobjectParams(
            parent_handle=float_h,
            new_class=unreal.NiagaraComponent,
            blueprint_context=bp_rose,
        )
        nh, reason = sds.add_new_subobject(params)
        if sdf.is_handle_valid(nh):
            sds.rename_subobject(nh, unreal.Text("CrystalSparklesVFX"))
            comp = sdf.get_object(sdf.get_data(nh))
            comp.set_asset(ns_crystal)
            safe_set(comp, "relative_location", unreal.Vector(6.0, 0.0, 56.0))
            safe_set(comp, "relative_scale3d", unreal.Vector(0.75, 0.75, 0.75))
            safe_set(comp, "auto_activate", True)
            try:
                comp.set_float_parameter("User.ParticleIntensity", 1.6)
            except Exception as ex:
                print(f"WARN_NEW_PARAM={ex}")
            print("ADDED_CRYSTAL_SPARKLES_VFX=True")
        else:
            print(f"WARN_ADD_CS={reason}")

    # Log Blueprint variables for honest audit (avoid mutating K2 graphs blindly)
    bp_vars = []
    for attr in ("new_variables",):
        try:
            vs = bp_rose.get_editor_property(attr)
            bp_vars = [str(v.var_name) for v in vs] if vs else []
        except Exception:
            pass
    unreal.BlueprintEditorLibrary.compile_blueprint(bp_rose)
    eal.save_asset(bp_rose.get_path_name(), only_if_is_dirty=False)
    print(f"BP_ROSE_SAVED petals={petal_count} existing_vars={bp_vars}")

    bp_ctrl = unreal.load_asset("/Game/Blueprints/BP_RoseController")
    if bp_ctrl:
        ctrl_vars = []
        try:
            vs = bp_ctrl.get_editor_property("new_variables")
            ctrl_vars = [str(v.var_name) for v in vs] if vs else []
        except Exception:
            pass
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_ctrl)
        eal.save_asset(bp_ctrl.get_path_name(), only_if_is_dirty=False)
        print(f"BP_CTRL_SAVED existing_vars={ctrl_vars}")


def build_cinematic_floor_map(mat_floor):
    if not eal.does_asset_exist(DST_MAP):
        ok = eal.duplicate_asset(SRC_MAP, DST_MAP)
        if not ok:
            raise RuntimeError(f"Failed to duplicate {SRC_MAP} to {DST_MAP}")
        print(f"DUPLICATED_MAP={DST_MAP}")
    else:
        print(f"REUSING_MAP={DST_MAP}")

    les.load_level(DST_MAP)
    actors = list(eas.get_all_level_actors())
    removed = []

    # Remove ONLY the circular display platform & its pedestal bezel accent light!
    # Keep L_HolographicRoseShowcase completely untouched!
    for a in actors:
        lbl = a.get_actor_label()
        cls_name = a.get_class().get_name()
        is_platform = (
            "DisplayPlatform" in cls_name
            or lbl in ("BP_DisplayPlatform", "DisplayPlatform", "CircularPlatform", "PlatformSpecularLight", "Cinematic_ReflectiveFloor", "CAM_Cinematic_Landscape", "CAM_Cinematic_Portrait")
            or lbl.startswith("BP_DisplayPlatform")
        )
        if is_platform:
            eas.destroy_actor(a)
            removed.append(f"{lbl}({cls_name})")
    print(f"REMOVED_ACTORS={removed}")

    # Refresh remaining actor map
    amap = {a.get_actor_label(): a for a in eas.get_all_level_actors()}

    # Seamless infinite obsidian black reflective floor (NO circular pedestal!)
    plane_mesh = unreal.load_asset("/Engine/BasicShapes/Plane")
    floor_actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    floor_actor.set_actor_label("Cinematic_ReflectiveFloor")
    floor_actor.set_actor_scale3d(unreal.Vector(24.0, 24.0, 1.0))
    sm_comp = floor_actor.static_mesh_component
    sm_comp.set_static_mesh(plane_mesh)
    sm_comp.set_material(0, mat_floor)
    safe_set(sm_comp, "cast_shadow", False)
    safe_set(sm_comp, "receive_decals", False)
    print("SPAWNED_FLOOR=Cinematic_ReflectiveFloor scale=(24,24,1)")

    # PlanarReflection covering seamless mirror floor (100% real-time inverted rose reflection!)
    pr = amap.get("PlatformPlanarReflection")
    if pr is None or not isinstance(pr, unreal.PlanarReflection):
        pr = eas.spawn_actor_from_class(unreal.PlanarReflection, unreal.Vector(0.0, 0.0, 0.08), unreal.Rotator(0.0, 0.0, 0.0))
        pr.set_actor_label("PlatformPlanarReflection")
    pr.set_actor_location(unreal.Vector(0.0, 0.0, 0.08), False, False)
    pr.set_actor_rotation(unreal.Rotator(0.0, 0.0, 0.0), False)
    pr.set_actor_scale3d(unreal.Vector(16.0, 16.0, 1.0))
    prc = pr.planar_reflection_component
    safe_set(prc, "screen_percentage", 100)
    safe_set(prc, "normal_distortion_strength", 0.0)
    safe_set(prc, "distance_from_plane_fadeout_start", 10000.0)
    safe_set(prc, "distance_from_plane_fadeout_end", 12000.0)
    safe_set(prc, "angle_from_plane_fade_start", 88.0)
    safe_set(prc, "angle_from_plane_fade_end", 90.0)
    safe_set(prc, "show_preview_plane", False)
    safe_set(prc, "capture_on_movement", True)

    # Confirm rose floats cleanly 10 cm above z=0 mirror floor
    rose = None
    for lbl, a in amap.items():
        if "HolographicRose" in a.get_class().get_name() or lbl == "BP_HolographicRose":
            rose = a
            break
    if rose:
        rose.set_actor_location(unreal.Vector(0.0, 0.0, 10.0), False, False)
        print(f"ROSE_ACTOR_PLACED={rose.get_actor_label()} loc=(0,0,10)")
    else:
        print("WARN_NO_ROSE_ACTOR_IN_LEVEL")

    # Dedicated Landscape & Portrait Cinematic Cameras matching verified 3/4 composition
    def spawn_cam(label, loc, tgt, fov):
        c = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc))
        c.set_actor_label(label)
        rot = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*loc), unreal.Vector(*tgt))
        c.set_actor_rotation(rot, False)
        safe_set(c.camera_component, "field_of_view", fov)
        safe_set(c.camera_component, "constrain_aspect_ratio", False)
        return c

    cam_l = spawn_cam("CAM_Cinematic_Landscape", (-64.0, -258.0, 82.0), (3.0, 0.0, 32.0), 42.0)
    cam_p = spawn_cam("CAM_Cinematic_Portrait",  (-44.0, -172.0, 72.0), (3.0, 0.0, 26.0), 46.0)
    print(f"CAMERAS_SPAWNED={cam_l.get_actor_label()},{cam_p.get_actor_label()}")

    # Suppress bright circular specular light orbs on the dielectric obsidian mirror
    # while keeping crisp ruby crystal rim sparkle on the petals!
    key_act = amap.get("KeyLight_Studio")
    if key_act and hasattr(key_act, "light_component"):
        safe_set(key_act.light_component, "specular_scale", 0.02)
        safe_set(key_act.light_component, "source_radius", 0.0)
        safe_set(key_act.light_component, "soft_source_radius", 0.0)
    for lname in ("LeftRimLight", "RightRimLight", "BackTransmissionLight"):
        la = amap.get(lname)
        if la and hasattr(la, "light_component"):
            safe_set(la.light_component, "source_radius", 0.0)
            safe_set(la.light_component, "soft_source_radius", 0.0)
    fill_act = amap.get("FrontFillLight")
    if fill_act and hasattr(fill_act, "light_component"):
        safe_set(fill_act.light_component, "specular_scale", 0.0)
        safe_set(fill_act.light_component, "source_radius", 0.0)

    # Confirm clean ShowcasePostProcess (DoF off, MotionBlur 0, Manual Exposure -1.65, Bloom 0.24)
    pp = amap.get("ShowcasePostProcess")
    if pp:
        s = pp.settings
        safe_set(s, "override_depth_of_field_fstop", False)
        safe_set(s, "override_motion_blur_amount", True)
        safe_set(s, "motion_blur_amount", 0.0)
        safe_set(s, "override_bloom_intensity", True)
        safe_set(s, "bloom_intensity", 0.24)
        safe_set(s, "override_auto_exposure_method", True)
        safe_set(s, "auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
        safe_set(s, "override_auto_exposure_bias", True)
        safe_set(s, "auto_exposure_bias", -1.65)
        pp.settings = s

    # Refresh remaining actor list audit
    final_actors = sorted(a.get_actor_label() for a in eas.get_all_level_actors())
    print("FINAL_ACTORS_V3=" + json.dumps(final_actors))

    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    print("BUILD_V3_CINEMATIC_OK")


def main():
    ns_crystal = ensure_crystal_sparkles_vfx()
    mat_floor = ensure_reflective_floor_material()
    update_rose_bp_with_crystal_sparkles(ns_crystal)
    build_cinematic_floor_map(mat_floor)


if __name__ == "__main__":
    main()
