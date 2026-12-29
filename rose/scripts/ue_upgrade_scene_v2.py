import json
import os
import sys
import unreal

sys.path.insert(0, r"D:\UE_5.8\Engine\Plugins\Experimental\Toolsets\EditorToolset\Content\Python")
from editor_toolset.toolsets.static_mesh import StaticMeshTools

LAYOUT_PATH = r"D:\art work\rose\exports\rose_layout.json"
HDR_SRC = r"D:\art work\rose\exports\T_StudioGlassRefl.hdr"
eal = unreal.EditorAssetLibrary
ell = unreal.EditorLevelLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
aes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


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


def import_studio_hdr():
    tex_path = "/Game/Textures/T_StudioGlassRefl"
    if not eal.does_asset_exist(tex_path):
        task = unreal.AssetImportTask()
        task.filename = HDR_SRC
        task.destination_path = "/Game/Textures"
        task.destination_name = "T_StudioGlassRefl"
        task.replace_existing = True
        task.automated = True
        task.save = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.load_asset(tex_path)
    if tex:
        safe_set(tex, "srgb", False)
        safe_set(tex, "compression_settings", unreal.TextureCompressionSettings.TC_HDR)
        safe_set(tex, "mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        eal.save_asset(tex.get_path_name(), only_if_is_dirty=False)
        print(f"HDR_IMPORTED={tex.get_path_name()} ({tex.get_class().get_name()})")
    return tex


def update_rose_bp_and_camera():
    with open(LAYOUT_PATH, "r", encoding="utf-8") as f:
        layout = json.load(f)

    # 1. Update BP_HolographicRose petal transforms & ShadowProxy via SubobjectDataSubsystem
    bp_rose = unreal.load_asset("/Game/Blueprints/BP_HolographicRose")
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    sdf = unreal.SubobjectDataBlueprintFunctionLibrary
    if bp_rose and sds:
        handles = sds.k2_gather_subobject_data_for_blueprint(bp_rose)
        petal_map = {f"Petal{p['index']:02d}": p for p in layout["petals"]}
        float_pivot_handle = None
        has_proxy = False
        updated_petals = 0
        for h in handles:
            data = sdf.get_data(h)
            obj = sdf.get_object(data)
            if obj is None:
                continue
            cname = obj.get_name().replace("_GEN_VARIABLE", "")
            if cname == "FloatPivot":
                float_pivot_handle = h
            elif cname == "RoseShadowProxy":
                has_proxy = True
                sm_proxy = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_ShadowProxy")
                if sm_proxy:
                    obj.set_static_mesh(sm_proxy)
                safe_set(obj, "hidden_in_game", True)
                safe_set(obj, "cast_hidden_shadow", True)
                safe_set(obj, "cast_shadow", True)
                safe_set(obj, "collision_enabled", unreal.CollisionEnabled.NO_COLLISION)
            elif cname in petal_map:
                pinfo = petal_map[cname]
                px, py, pz = pinfo["pivot_cm"]
                yaw = pinfo["yaw_deg"]
                obj.set_editor_property("relative_location", unreal.Vector(px, py, pz))
                # UE Python Rotator signature is Rotator(roll, pitch, yaw)!
                obj.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
                sm_p = unreal.load_asset(f"/Game/Meshes/Rose/Petals/{pinfo['name']}")
                if sm_p:
                    obj.set_static_mesh(sm_p)
                safe_set(obj, "cast_shadow", False)
                updated_petals += 1
            elif cname == "StemMesh":
                sm_s = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_Stem")
                if sm_s: obj.set_static_mesh(sm_s)
                safe_set(obj, "cast_shadow", True)
            elif cname == "LeavesMesh":
                sm_l = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_Leaves")
                if sm_l: obj.set_static_mesh(sm_l)
                safe_set(obj, "cast_shadow", True)

        if not has_proxy and float_pivot_handle is not None:
            sm_proxy = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_ShadowProxy")
            if sm_proxy:
                params = unreal.AddNewSubobjectParams(
                    parent_handle=float_pivot_handle,
                    new_class=unreal.StaticMeshComponent,
                    blueprint_context=bp_rose,
                )
                new_h, fail_reason = sds.add_new_subobject(params)
                if sdf.is_handle_valid(new_h):
                    sds.rename_subobject(new_h, unreal.Text("RoseShadowProxy"))
                    p_obj = sdf.get_object(sdf.get_data(new_h))
                    p_obj.set_static_mesh(sm_proxy)
                    safe_set(p_obj, "hidden_in_game", True)
                    safe_set(p_obj, "cast_hidden_shadow", True)
                    safe_set(p_obj, "cast_shadow", True)
                    print("ADDED_ROSE_SHADOW_PROXY=True")
                else:
                    print(f"WARN_ADD_PROXY={fail_reason}")

        unreal.BlueprintEditorLibrary.compile_blueprint(bp_rose)
        eal.save_asset(bp_rose.get_path_name(), only_if_is_dirty=False)
        print(f"BP_HOLOGRAPHIC_ROSE_UPDATED petals={updated_petals}")

    # 2. Update BP_DisplayPlatform mesh reference cleanly
    bp_plat = unreal.load_asset("/Game/Blueprints/BP_DisplayPlatform")
    if bp_plat and sds:
        sm_plat = unreal.load_asset("/Game/Meshes/Platform/SM_CircularPlatform")
        for h in sds.k2_gather_subobject_data_for_blueprint(bp_plat):
            obj = sdf.get_object(sdf.get_data(h))
            if obj and "PlatformMesh" in obj.get_name() and sm_plat:
                obj.set_static_mesh(sm_plat)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_plat)
        eal.save_asset(bp_plat.get_path_name(), only_if_is_dirty=False)

    # 3. Update BP_RoseInteraction camera (~50mm FOV 42 deg, generous headroom for full rose + dual-ring platform + reflection)
    bp_cam = unreal.load_asset("/Game/Blueprints/BP_RoseInteraction")
    if bp_cam and sds:
        for h in sds.k2_gather_subobject_data_for_blueprint(bp_cam):
            obj = sdf.get_object(sdf.get_data(h))
            if obj is None:
                continue
            cn = obj.get_name()
            if "OrbitPivot" in cn:
                safe_set(obj, "relative_location", unreal.Vector(3.0, 0.0, 32.0))
            elif "CameraBoom" in cn:
                safe_set(obj, "target_arm_length", 238.0)
                safe_set(obj, "relative_rotation", unreal.Rotator(roll=0.0, pitch=-20.0, yaw=-18.0))
                safe_set(obj, "do_collision_test", False)
            elif "ShowcaseCamera" in cn or "Camera" in cn and isinstance(obj, unreal.CameraComponent):
                safe_set(obj, "field_of_view", 42.0)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_cam)
        eal.save_asset(bp_cam.get_path_name(), only_if_is_dirty=False)
        print("BP_ROSE_INTERACTION_CAMERA_UPDATED=True")


def upgrade_level_lighting_and_postprocess(hdr_tex):
    world = aes.get_editor_world()
    actors = {a.get_actor_label(): a for a in ell.get_all_level_actors()}
    print("EXISTING_ACTORS=" + str(sorted(actors.keys())))

    # Helper: spawn or reuse actor
    def get_or_spawn(label, cls, loc, rot=(0.0, 0.0, 0.0)):
        act = actors.get(label)
        if act is not None and not isinstance(act, cls):
            ell.destroy_actor(act)
            act = None
        if act is None:
            act = ell.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(*rot))
            act.set_actor_label(label)
            actors[label] = act
        else:
            act.set_actor_location(unreal.Vector(*loc), False, False)
            act.set_actor_rotation(unreal.Rotator(*rot), False)
        return act

    def aim_actor(act, target_xyz):
        loc = act.get_actor_location()
        rot = unreal.MathLibrary.find_look_at_rotation(loc, unreal.Vector(*target_xyz))
        act.set_actor_rotation(rot, False)

    # 1. Soft overhead SpotLight (calibrated studio lumens, NO circular glare on obsidian mirror!)
    key_act = get_or_spawn("KeyLight_Studio", unreal.SpotLight, (55.0, -118.0, 155.0))
    aim_actor(key_act, (4.0, 0.0, 52.0))
    kc = key_act.light_component
    safe_set(kc, "intensity_units", unreal.LightUnits.LUMENS)
    safe_set(kc, "intensity", 340.0)
    safe_set(kc, "light_color", unreal.Color(255, 232, 240, 255))
    safe_set(kc, "source_radius", 3.5)
    safe_set(kc, "soft_source_radius", 6.0)
    safe_set(kc, "inner_cone_angle", 28.0)
    safe_set(kc, "outer_cone_angle", 55.0)
    safe_set(kc, "attenuation_radius", 520.0)
    safe_set(kc, "cast_shadows", True)
    safe_set(kc, "contact_shadow_length", 0.14)
    safe_set(kc, "specular_scale", 0.04)

    # 2. Left Rim Light (pink-white crystal edge separation)
    lrim = get_or_spawn("LeftRimLight", unreal.SpotLight, (-125.0, 25.0, 96.0))
    aim_actor(lrim, (4.0, 0.0, 50.0))
    lc = lrim.light_component
    safe_set(lc, "intensity_units", unreal.LightUnits.LUMENS)
    safe_set(lc, "intensity", 320.0)
    safe_set(lc, "light_color", unreal.Color(246, 163, 192, 255))
    safe_set(lc, "source_radius", 8.0)
    safe_set(lc, "inner_cone_angle", 30.0)
    safe_set(lc, "outer_cone_angle", 58.0)
    safe_set(lc, "attenuation_radius", 480.0)
    safe_set(lc, "cast_shadows", False)
    safe_set(lc, "specular_scale", 0.75)

    # 3. Right Rim Light (crisp cool-white crystal rim)
    rrim = get_or_spawn("RightRimLight", unreal.SpotLight, (128.0, 22.0, 94.0))
    aim_actor(rrim, (4.0, 0.0, 50.0))
    rc = rrim.light_component
    safe_set(rc, "intensity_units", unreal.LightUnits.LUMENS)
    safe_set(rc, "intensity", 350.0)
    safe_set(rc, "light_color", unreal.Color(255, 245, 250, 255))
    safe_set(rc, "source_radius", 8.0)
    safe_set(rc, "inner_cone_angle", 30.0)
    safe_set(rc, "outer_cone_angle", 58.0)
    safe_set(rc, "attenuation_radius", 480.0)
    safe_set(rc, "cast_shadows", False)
    safe_set(rc, "specular_scale", 0.75)

    # 4. Rear Transmission Backlight (reveals internal ruby crystal depth)
    back = get_or_spawn("BackTransmissionLight", unreal.SpotLight, (10.0, 125.0, 86.0))
    aim_actor(back, (6.0, 0.0, 62.0))
    bc = back.light_component
    safe_set(bc, "intensity_units", unreal.LightUnits.LUMENS)
    safe_set(bc, "intensity", 680.0)
    safe_set(bc, "light_color", unreal.Color(255, 181, 196, 255))
    safe_set(bc, "source_radius", 10.0)
    safe_set(bc, "inner_cone_angle", 30.0)
    safe_set(bc, "outer_cone_angle", 60.0)
    safe_set(bc, "attenuation_radius", 520.0)
    safe_set(bc, "cast_shadows", False)
    safe_set(bc, "specular_scale", 0.80)

    # 5. Soft Front Fill (keeps dark crimson heart & titanium platform readable!)
    fill = get_or_spawn("FrontFillLight", unreal.PointLight, (-38.0, -140.0, 32.0))
    fc = fill.light_component
    safe_set(fc, "intensity_units", unreal.LightUnits.LUMENS)
    safe_set(fc, "intensity", 85.0)
    safe_set(fc, "light_color", unreal.Color(216, 208, 228, 255))
    safe_set(fc, "source_radius", 18.0)
    safe_set(fc, "attenuation_radius", 450.0)
    safe_set(fc, "cast_shadows", False)
    safe_set(fc, "specular_scale", 0.12)

    # 6. Platform Specular Accent (lights dual-ring titanium bezel from below-front)
    plat_acc = get_or_spawn("PlatformSpecularLight", unreal.PointLight, (0.0, -78.0, -8.0))
    pc = plat_acc.light_component
    safe_set(pc, "intensity_units", unreal.LightUnits.LUMENS)
    safe_set(pc, "intensity", 95.0)
    safe_set(pc, "light_color", unreal.Color(246, 163, 192, 255))
    safe_set(pc, "source_radius", 10.0)
    safe_set(pc, "attenuation_radius", 260.0)
    safe_set(pc, "cast_shadows", False)
    safe_set(pc, "specular_scale", 0.40)

    # 7. SkyLight with custom studio softbox HDR cubemap (invisible dark background, dazzling glass reflections!)
    sky = get_or_spawn("SkyLight_StudioRefl", unreal.SkyLight, (0.0, 0.0, 180.0))
    sc = sky.light_component
    if hdr_tex and isinstance(hdr_tex, unreal.TextureCube):
        safe_set(sc, "source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        safe_set(sc, "cubemap", hdr_tex)
    safe_set(sc, "intensity", 0.42)
    safe_set(sc, "cast_shadows", False)
    safe_set(sc, "real_time_capture", False)

    # 8. SphereReflectionCapture centered near bloom
    rcap = get_or_spawn("StudioReflectionCapture", unreal.SphereReflectionCapture, (0.0, 0.0, 50.0))
    safe_set(rcap.capture_component, "influence_radius", 450.0)

    # 9. PlanarReflection on obsidian disk (real-time inverted full rose reflection!)
    pr = get_or_spawn("PlatformPlanarReflection", unreal.PlanarReflection, (0.0, 0.0, 0.08))
    prc = pr.planar_reflection_component
    safe_set(prc, "screen_percentage", 100)
    safe_set(prc, "normal_distortion_strength", 0.004)
    safe_set(prc, "angle_from_plane_fade_start", 82.0)
    safe_set(prc, "angle_from_plane_fade_end", 90.0)
    safe_set(prc, "show_preview_plane", False)
    safe_set(prc, "capture_on_movement", True)

    # 10. PostProcessVolume: ZERO blur (DoF off, MotionBlur 0), sharp TSR, calibrated exposure & restrained bloom!
    pp = actors.get("ShowcasePostProcess")
    if pp:
        s = pp.settings
        safe_set(s, "override_depth_of_field_fstop", False)
        safe_set(s, "override_depth_of_field_focal_distance", False)
        safe_set(s, "override_motion_blur_amount", True)
        safe_set(s, "motion_blur_amount", 0.0)
        safe_set(s, "override_bloom_intensity", True)
        safe_set(s, "bloom_intensity", 0.24)
        safe_set(s, "override_bloom_threshold", True)
        safe_set(s, "bloom_threshold", 1.25)
        safe_set(s, "override_auto_exposure_apply_physical_camera_exposure", True)
        safe_set(s, "auto_exposure_apply_physical_camera_exposure", False)
        safe_set(s, "override_auto_exposure_method", True)
        safe_set(s, "auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
        safe_set(s, "override_auto_exposure_bias", True)
        safe_set(s, "auto_exposure_bias", -1.65)
        safe_set(s, "override_vignette_intensity", True)
        safe_set(s, "vignette_intensity", 0.22)
        safe_set(s, "override_scene_fringe_intensity", True)
        safe_set(s, "scene_fringe_intensity", 0.0)
        pp.settings = s

    # Refresh reflections & save level
    try:
        unreal.EditorLevelLibrary.save_current_level()
    except Exception:
        les.save_current_level()
    print("LEVEL_UPGRADE_V2_OK")


def main():
    hdr_tex = import_studio_hdr()
    update_rose_bp_and_camera()
    upgrade_level_lighting_and_postprocess(hdr_tex)


if __name__ == "__main__":
    main()
