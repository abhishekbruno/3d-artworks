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

EXPORT_DIR = r"D:\art work\rose\exports\v5_master"
PETAL_DIR = os.path.join(EXPORT_DIR, "petals")
META_PATH = os.path.join(EXPORT_DIR, "rose_v5_metadata.json")
MAP_PATH = "/Game/Maps/L_MasterCrystalRose"
MAT_DIR = "/Game/Materials/V5"
MESH_DIR = "/Game/Meshes/V5_Master"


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


def ensure_mat(name):
    p = f"{MAT_DIR}/{name}"
    if eal.does_asset_exist(p):
        m = unreal.load_asset(p)
    else:
        m = at.create_asset(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    return m


def build_v5_materials():
    """§5: All 8 authoritative V5 materials + wispy M_Rose_Caustics (zero compile errors!)."""
    def mk_glass(name, base_h, edge_h, rough, opacity, emit_mul, two_sided=True):
        m = ensure_mat(name)
        safe_set(m, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        safe_set(m, "shading_model", unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT)
        tlm = getattr(unreal.TranslucencyLightingMode, "TLM_SURFACE_PER_PIXEL_LIGHTING", unreal.TranslucencyLightingMode.TLM_SURFACE)
        safe_set(m, "translucency_lighting_mode", tlm)
        safe_set(m, "two_sided", two_sided)

        c_b = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -420, -140)
        c_b.set_editor_property("constant", hex_lin(base_h))
        mel.connect_material_property(c_b, "", unreal.MaterialProperty.MP_BASE_COLOR)

        c_r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -420, -20)
        c_r.set_editor_property("r", rough)
        mel.connect_material_property(c_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

        c_s = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -420, 60)
        c_s.set_editor_property("r", 0.92)
        mel.connect_material_property(c_s, "", unreal.MaterialProperty.MP_SPECULAR)

        # Fresnel grazing rim opacity + subtle ruby/pink crystal edge highlight
        fr = mel.create_material_expression(m, unreal.MaterialExpressionFresnel, -420, 180)
        fr.set_editor_property("exponent", 3.2)
        fr.set_editor_property("base_reflect_fraction", 0.08)

        op_lerp = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -140, 180)
        op_lerp.set_editor_property("const_a", opacity)
        op_lerp.set_editor_property("const_b", 0.96)
        mel.connect_material_expressions(fr, "", op_lerp, "Alpha")
        mel.connect_material_property(op_lerp, "", unreal.MaterialProperty.MP_OPACITY)

        c_e = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -420, 320)
        c_e.set_editor_property("constant", hex_lin(edge_h))
        mul_e = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -140, 300)
        sc_e = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -320, 390)
        sc_e.set_editor_property("r", emit_mul)
        mel.connect_material_expressions(c_e, "", mul_e, "A")
        mel.connect_material_expressions(fr, "", mul_e, "B")
        mul_e2 = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, 40, 300)
        mel.connect_material_expressions(mul_e, "", mul_e2, "A")
        mel.connect_material_expressions(sc_e, "", mul_e2, "B")
        mel.connect_material_property(mul_e2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

        tt = mel.create_material_expression(m, unreal.MaterialExpressionThinTranslucentMaterialOutput, 120, -140)
        mel.connect_material_expressions(c_b, "", tt, "TransmittanceColor")

        mel.recompile_material(m)
        eal.save_asset(m.get_path_name(), only_if_is_dirty=False)
        print(f"V5_MAT_READY={m.get_path_name()}")
        return m

    mats = {
        "M_Inner_Crimson_Crystal": mk_glass("M_Inner_Crimson_Crystal", "#560016", "#FFB5C4", 0.028, 0.72, 0.16),
        "M_Ruby_Glass_Petal":      mk_glass("M_Ruby_Glass_Petal",      "#8F001F", "#FFE3E8", 0.022, 0.56, 0.22),
        "M_Outer_Clear_Crystal":   mk_glass("M_Outer_Clear_Crystal",   "#C51D46", "#FFF9FF", 0.016, 0.44, 0.28),
        "M_Emerald_Glass_Stem":    mk_glass("M_Emerald_Glass_Stem",    "#2B5038", "#C7DEC9", 0.032, 0.78, 0.08, two_sided=False),
        "M_Crystal_Leaf":          mk_glass("M_Crystal_Leaf",          "#5B8062", "#D8EAD9", 0.028, 0.68, 0.10),
        "M_Crystal_Thorn":         mk_glass("M_Crystal_Thorn",         "#3B242B", "#EED0D6", 0.024, 0.80, 0.06, two_sided=False),
        "M_Glass_Sepal":           mk_glass("M_Glass_Sepal",           "#2F553C", "#CBE0CD", 0.026, 0.72, 0.08),
    }

    # M_Obsidian_Mirror (dielectric #050508, Metallic 0, Roughness 0.048, Specular 0.90)
    mo = ensure_mat("M_Obsidian_Mirror")
    safe_set(mo, "blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    safe_set(mo, "shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    cb = mel.create_material_expression(mo, unreal.MaterialExpressionConstant3Vector, -360, -100)
    cb.set_editor_property("constant", hex_lin("#050508"))
    mel.connect_material_property(cb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    cm = mel.create_material_expression(mo, unreal.MaterialExpressionConstant, -360, 20)
    cm.set_editor_property("r", 0.0)
    mel.connect_material_property(cm, "", unreal.MaterialProperty.MP_METALLIC)
    cr = mel.create_material_expression(mo, unreal.MaterialExpressionConstant, -360, 100)
    cr.set_editor_property("r", 0.048)
    mel.connect_material_property(cr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    cs = mel.create_material_expression(mo, unreal.MaterialExpressionConstant, -360, 180)
    cs.set_editor_property("r", 0.90)
    mel.connect_material_property(cs, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mo)
    eal.save_asset(mo.get_path_name(), only_if_is_dirty=False)
    mats["M_Obsidian_Mirror"] = mo
    print(f"V5_MAT_READY={mo.get_path_name()}")

    # M_Rose_Caustics (RTX 2050-friendly projected wispy pink-crimson caustic pattern!)
    mc = ensure_mat("M_Rose_Caustics")
    safe_set(mc, "blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    safe_set(mc, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    safe_set(mc, "two_sided", False)
    tc = mel.create_material_expression(mc, unreal.MaterialExpressionTextureCoordinate, -460, -40)
    tm = mel.create_material_expression(mc, unreal.MaterialExpressionTime, -460, 120)
    custom = mel.create_material_expression(mc, unreal.MaterialExpressionCustom, -140, 0)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property(
        "code",
        "float2 p = (UV - 0.5) * 2.0;\n"
        "float r = length(p);\n"
        "float mask = exp(-r*r*3.6) * smoothstep(1.0, 0.2, r);\n"
        "float2 uv = p * 7.5;\n"
        "float w1 = sin(uv.x*1.4 + T*0.45 + sin(uv.y*1.2 - T*0.35));\n"
        "float w2 = cos(uv.y*1.7 - T*0.38 + cos(uv.x*1.3 + T*0.28));\n"
        "float w3 = sin((uv.x+uv.y)*1.1 + T*0.31);\n"
        "float f = abs(w1 + w2*0.8 + w3*0.5) / 2.3;\n"
        "float c = pow(clamp(1.0 - f, 0.0, 1.0), 4.2) * mask;\n"
        "return lerp(float3(0.45, 0.04, 0.16), float3(1.0, 0.72, 0.84), c) * (c * 1.15);"
    )
    i1 = unreal.CustomInput(); i1.set_editor_property("input_name", "UV")
    i2 = unreal.CustomInput(); i2.set_editor_property("input_name", "T")
    custom.set_editor_property("inputs", [i1, i2])
    mel.connect_material_expressions(tc, "", custom, "UV")
    mel.connect_material_expressions(tm, "", custom, "T")
    mel.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mc)
    eal.save_asset(mc.get_path_name(), only_if_is_dirty=False)
    mats["M_Rose_Caustics"] = mc
    print(f"V5_MAT_READY={mc.get_path_name()}")
    return mats


def import_fbx(src, dest_dir, name, mat=None):
    task = unreal.AssetImportTask()
    task.filename = src
    task.destination_path = dest_dir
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
    sm = unreal.load_asset(f"{dest_dir}/{name}")
    if sm and mat:
        for i in range(max(1, sm.get_num_sections(0))):
            sm.set_material(i, mat)
        eal.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    elif sm:
        eal.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    return sm


def build_bp_and_level(mats, meta):
    sm_disc = import_fbx(os.path.join(EXPORT_DIR, "SM_V5_MirrorDisc.fbx"), MESH_DIR, "SM_V5_MirrorDisc", mats["M_Obsidian_Mirror"])
    sm_stem = import_fbx(os.path.join(EXPORT_DIR, "SM_V5_StemAndCalyx.fbx"), MESH_DIR, "SM_V5_StemAndCalyx", mats["M_Emerald_Glass_Stem"])
    sm_leaf = import_fbx(os.path.join(EXPORT_DIR, "SM_V5_Leaves.fbx"), MESH_DIR, "SM_V5_Leaves", mats["M_Crystal_Leaf"])
    sm_prox = import_fbx(os.path.join(EXPORT_DIR, "SM_V5_ShadowProxy.fbx"), MESH_DIR, "SM_V5_ShadowProxy", None)

    petal_sms = {}
    for pm in meta["petals"]:
        pn = pm["name"]
        fp = os.path.join(PETAL_DIR, f"{pn}.fbx")
        petal_sms[pn] = import_fbx(fp, f"{MESH_DIR}/Petals", pn, mats[pm["material"]])
    print(f"V5_MESHES_IMPORTED petals={len(petal_sms)}")

    # Build BP_MasterRubyRose
    bp_path = "/Game/Blueprints/BP_MasterRubyRose"
    if eal.does_asset_exist(bp_path):
        bp = unreal.load_asset(bp_path)
    else:
        bf = unreal.BlueprintFactory()
        bf.set_editor_property("parent_class", unreal.Actor)
        bp = at.create_asset("BP_MasterRubyRose", "/Game/Blueprints", unreal.Blueprint, bf)

    if sds:
        handles = sds.k2_gather_subobject_data_for_blueprint(bp)
        root_h = handles[0]
        existing = {}
        for h in handles:
            o = sdf.get_object(sdf.get_data(h))
            if o:
                existing[o.get_name().replace("_GEN_VARIABLE", "")] = (h, o)

        def get_or_add(parent_h, cname, cls):
            if cname in existing:
                return existing[cname]
            params = unreal.AddNewSubobjectParams(parent_handle=parent_h, new_class=cls, blueprint_context=bp)
            nh, reason = sds.add_new_subobject(params)
            if not sdf.is_handle_valid(nh):
                print(f"WARN_ADD {cname}: {reason}")
                return (None, None)
            sds.rename_subobject(nh, unreal.Text(cname))
            obj = sdf.get_object(sdf.get_data(nh))
            existing[cname] = (nh, obj)
            return (nh, obj)

        fp_h, _ = get_or_add(root_h, "FloatPivot", unreal.SceneComponent)
        if fp_h:
            _, c_stem = get_or_add(fp_h, "StemAndCalyx", unreal.StaticMeshComponent)
            if c_stem and sm_stem: c_stem.set_static_mesh(sm_stem); safe_set(c_stem, "cast_shadow", True)
            _, c_leaf = get_or_add(fp_h, "Leaves", unreal.StaticMeshComponent)
            if c_leaf and sm_leaf: c_leaf.set_static_mesh(sm_leaf); safe_set(c_leaf, "cast_shadow", True)
            _, c_prox = get_or_add(fp_h, "ShadowProxy", unreal.StaticMeshComponent)
            if c_prox and sm_prox:
                c_prox.set_static_mesh(sm_prox)
                safe_set(c_prox, "hidden_in_game", True)
                safe_set(c_prox, "render_in_main_pass", False)
                safe_set(c_prox, "render_in_depth_pass", False)
                safe_set(c_prox, "cast_hidden_shadow", True)
                safe_set(c_prox, "cast_shadow", True)

            for pm in meta["petals"]:
                pn = pm["name"]
                _, cp = get_or_add(fp_h, f"Petal{pm['index']:02d}", unreal.StaticMeshComponent)
                if cp and petal_sms.get(pn):
                    cp.set_static_mesh(petal_sms[pn])
                    px, py, pz = pm["pivot_cm"]
                    cp.set_editor_property("relative_location", unreal.Vector(px, py, pz))
                    cp.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=pm["yaw_deg"]))
                    safe_set(cp, "cast_shadow", False)

            for vfx_n, loc, scl in [
                ("NS_Ruby_Fairy_Dust",  (3.0, 0.0, 18.0), 0.45),
                ("NS_Crystal_Sparkles", (4.0, 0.0, 22.0), 0.35),
                ("NS_Petal_Glint",      (4.0, 0.0, 22.0), 0.28),
                ("NS_Floating_Motes",   (2.0, 0.0, 14.0), 0.55),
            ]:
                ns = unreal.load_asset(f"/Game/VFX/{vfx_n}")
                if ns:
                    _, cv = get_or_add(fp_h, f"{vfx_n}_VFX", unreal.NiagaraComponent)
                    if cv:
                        cv.set_asset(ns)
                        safe_set(cv, "relative_location", unreal.Vector(*loc))
                        safe_set(cv, "relative_scale3d", unreal.Vector(scl, scl, scl))
                        safe_set(cv, "auto_activate", True)

    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_asset(bp.get_path_name(), only_if_is_dirty=False)
    print("BP_MASTER_RUBY_ROSE_SAVED=True")

    # Build NEW clean map /Game/Maps/L_MasterCrystalRose (keeps v2 & v3/v4 maps untouched!)
    if not eal.does_asset_exist(MAP_PATH):
        les.new_level(MAP_PATH)
    else:
        les.load_level(MAP_PATH)
        for a in list(eas.get_all_level_actors()):
            if a.get_actor_label() not in ("WorldSettings",):
                eas.destroy_actor(a)

    # 360 mm x 10 mm bevelled obsidian mirror disc at Z=0
    disc_a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    disc_a.set_actor_label("SM_V5_MirrorDisc")
    disc_a.static_mesh_component.set_static_mesh(sm_disc)
    disc_a.static_mesh_component.set_material(0, mats["M_Obsidian_Mirror"])
    d_orig, d_ext = disc_a.get_actor_bounds(False)
    disc_top_z = d_orig.z + d_ext.z
    print(f"V5_DISC_BOUNDS orig=({d_orig.x:.2f},{d_orig.y:.2f},{d_orig.z:.2f}) ext=({d_ext.x:.2f},{d_ext.y:.2f},{d_ext.z:.2f}) top_z={disc_top_z:.2f}")

    # Projected wispy pink-crimson caustic sheet just above actual disc top surface!
    c_plane = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, disc_top_z + 0.08), unreal.Rotator(0, 0, 0))
    c_plane.set_actor_label("FX_V5_CausticDecal")
    c_plane.set_actor_scale3d(unreal.Vector(0.32, 0.32, 1.0))
    c_plane.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    c_plane.static_mesh_component.set_material(0, mats["M_Rose_Caustics"])
    safe_set(c_plane.static_mesh_component, "cast_shadow", False)

    # Master Ruby Rose hovering 3.0 cm above disc top, tilted 20 deg clockwise (verified visually: pitch=+20 leans top-right!).
    rose_cls = bp.generated_class()
    rose_a = eas.spawn_actor_from_class(rose_cls, unreal.Vector(0.0, 0.0, disc_top_z + 3.0), unreal.Rotator(roll=0.0, pitch=20.0, yaw=0.0))
    rose_a.set_actor_label("BP_MasterRubyRose")
    r_orig, r_ext = rose_a.get_actor_bounds(False)
    print(f"V5_ROSE_BOUNDS orig=({r_orig.x:.2f},{r_orig.y:.2f},{r_orig.z:.2f}) ext=({r_ext.x:.2f},{r_ext.y:.2f},{r_ext.z:.2f})")

    # RTX 2050 4 GB VRAM-optimized PlanarReflection (75% res, live update!)
    pr = eas.spawn_actor_from_class(unreal.PlanarReflection, unreal.Vector(0, 0, disc_top_z + 0.04), unreal.Rotator(0, 0, 0))
    pr.set_actor_label("MirrorPlanarReflection")
    pr.set_actor_scale3d(unreal.Vector(0.42, 0.42, 1.0))
    prc = pr.planar_reflection_component
    safe_set(prc, "screen_percentage", 75)
    safe_set(prc, "normal_distortion_strength", 0.0)
    safe_set(prc, "angle_from_plane_fade_start", 82.0)
    safe_set(prc, "angle_from_plane_fade_end", 90.0)
    safe_set(prc, "capture_on_movement", True)
    safe_set(prc, "show_preview_plane", False)

    # SphereReflectionCapture centered near bloom
    rcap = eas.spawn_actor_from_class(unreal.SphereReflectionCapture, unreal.Vector(0.0, 0.0, 18.0))
    rcap.set_actor_label("StudioReflectionCapture")
    safe_set(rcap.capture_component, "influence_radius", 280.0)

    # 3-point rim-dominant studio lighting (cm scale for 25 cm rose!)
    def spawn_spot(lbl, loc, tgt, lumens, r, g, b, spec_s, cast_sh=False, src_r=0.0):
        a = eas.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(*loc))
        a.set_actor_label(lbl)
        a.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*loc), unreal.Vector(*tgt)), False)
        lc = a.light_component
        safe_set(lc, "intensity_units", unreal.LightUnits.LUMENS)
        safe_set(lc, "intensity", lumens)
        safe_set(lc, "light_color", unreal.Color(r, g, b, 255))
        safe_set(lc, "source_radius", src_r)
        safe_set(lc, "soft_source_radius", src_r)
        safe_set(lc, "inner_cone_angle", 28.0)
        safe_set(lc, "outer_cone_angle", 54.0)
        safe_set(lc, "attenuation_radius", 260.0)
        safe_set(lc, "specular_scale", spec_s)
        safe_set(lc, "cast_shadows", cast_sh)
        return a

    spawn_spot("Key_OverheadNeutral", (14.0, -52.0, 76.0), (0.0, 0.0, 18.0), 165.0, 255, 249, 255, 0.00, True, 0.0)
    spawn_spot("Rim_LeftPalePink",    (-68.0, 8.0,  38.0), (0.0, 0.0, 18.0), 180.0, 255, 216, 234, 0.08, False, 0.0)
    spawn_spot("Rim_RightCoolWhite",  (72.0,  8.0,  40.0), (0.0, 0.0, 18.0), 190.0, 242, 246, 255, 0.08, False, 0.0)
    spawn_spot("Back_Transmission",   (6.0,   64.0, 34.0), (0.0, 0.0, 20.0), 340.0, 255, 130, 160, 0.00, False, 0.0)
    spawn_spot("Fill_CentralDetail",  (-20.0, -60.0, 22.0), (0.0, 0.0, 18.0), 32.0, 220, 214, 226, 0.00, False, 0.0)

    hdr_tex = unreal.load_asset("/Game/Textures/T_StudioGlassRefl")
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 120))
    sky.set_actor_label("SkyLight_StudioRefl")
    if hdr_tex and isinstance(hdr_tex, unreal.TextureCube):
        safe_set(sky.light_component, "source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        safe_set(sky.light_component, "cubemap", hdr_tex)
    safe_set(sky.light_component, "intensity", 0.14)
    safe_set(sky.light_component, "real_time_capture", False)
    safe_set(sky.light_component, "cast_shadows", False)

    # ACES Filmic PostProcessVolume (unbounded, DoF off on hero, MotionBlur 0)
    pp = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 20))
    pp.set_actor_label("MasterPostProcess")
    safe_set(pp, "unbound", True)
    s = pp.settings
    safe_set(s, "override_auto_exposure_apply_physical_camera_exposure", True)
    safe_set(s, "auto_exposure_apply_physical_camera_exposure", False)
    safe_set(s, "override_auto_exposure_method", True)
    safe_set(s, "auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    safe_set(s, "override_auto_exposure_bias", True)
    safe_set(s, "auto_exposure_bias", -2.55)
    safe_set(s, "override_bloom_intensity", True)
    safe_set(s, "bloom_intensity", 0.18)
    safe_set(s, "override_bloom_threshold", True)
    safe_set(s, "bloom_threshold", 1.55)
    safe_set(s, "override_motion_blur_amount", True)
    safe_set(s, "motion_blur_amount", 0.0)
    safe_set(s, "override_vignette_intensity", True)
    safe_set(s, "vignette_intensity", 0.22)
    safe_set(s, "override_scene_fringe_intensity", True)
    safe_set(s, "scene_fringe_intensity", 0.0)
    pp.settings = s

    # Presentation Cameras (1 UU = 1 cm)
    def cam(lbl, loc, tgt, fov):
        c = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc))
        c.set_actor_label(lbl)
        c.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*loc), unreal.Vector(*tgt)), False)
        safe_set(c.camera_component, "field_of_view", fov)
        safe_set(c.camera_component, "constrain_aspect_ratio", False)

    cam("CAM_Master_Hero",     (-24.0, -86.0, 32.0), (-2.0, 0.0, 12.0), 40.0)
    cam("CAM_Master_Portrait", (-20.0, -76.0, 28.0), (-2.0, 0.0, 12.0), 44.0)
    cam("CAM_Master_Closeup",  (-12.0, -24.0, 30.0), (-4.0, 0.0, 22.0), 38.0)

    # PlayerStart + save level & packages
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(-24.0, -86.0, 32.0))
    ps.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(-24.0, -86.0, 32.0), unreal.Vector(-2.0, 0.0, 12.0)), False)

    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    print("UE5_MASTER_V5_OK")


def main():
    with open(META_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)
    mats = build_v5_materials()
    build_bp_and_level(mats, meta)


if __name__ == "__main__":
    main()
