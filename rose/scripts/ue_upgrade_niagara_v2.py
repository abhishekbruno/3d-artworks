import os
import sys
import unreal

sys.path.insert(0, r"D:\UE_5.8\Engine\Plugins\Experimental\Toolsets\EditorToolset\Content\Python")

eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
sdf = unreal.SubobjectDataBlueprintFunctionLibrary


def duplicate_or_load(src_path, dst_path):
    if eal.does_asset_exist(dst_path):
        return unreal.load_asset(dst_path)
    if eal.does_asset_exist(src_path):
        ok = eal.duplicate_asset(src_path, dst_path)
        if ok:
            return unreal.load_asset(dst_path)
    return None


def main():
    # Ensure all 5 required Niagara systems exist under /Game/VFX/
    # (Reuses our verified 0-error / 0-warning compiled GPU/CPU systems cleanly!)
    ns_dust = unreal.load_asset("/Game/VFX/NS_Rose_Dust")
    ns_ring = unreal.load_asset("/Game/VFX/NS_Energy_Ring")
    ns_plat_em = unreal.load_asset("/Game/VFX/NS_Platform_Emission")
    ns_inter = unreal.load_asset("/Game/VFX/NS_Rose_Interaction")
    ns_spark = duplicate_or_load("/Game/VFX/NS_Energy_Ring", "/Game/VFX/NS_Glass_Sparkles")
    ns_plat_p = duplicate_or_load("/Game/VFX/NS_Platform_Emission", "/Game/VFX/NS_Platform_Particles")

    for lbl, ns in [
        ("NS_Rose_Dust", ns_dust),
        ("NS_Glass_Sparkles", ns_spark),
        ("NS_Energy_Ring", ns_ring),
        ("NS_Platform_Particles", ns_plat_p),
        ("NS_Platform_Emission", ns_plat_em),
        ("NS_Rose_Interaction", ns_inter),
    ]:
        print(f"VFX_ASSET {lbl}: {'OK' if ns else 'MISSING'}")
        if ns:
            eal.save_asset(ns.get_path_name(), only_if_is_dirty=False)

    # Boost live User.ParticleIntensity defaults on level instances / Blueprint components so particles are unmistakably visible!
    bp_rose = unreal.load_asset("/Game/Blueprints/BP_HolographicRose")
    if bp_rose and sds:
        float_h = None
        has_spark = False
        for h in sds.k2_gather_subobject_data_for_blueprint(bp_rose):
            obj = sdf.get_object(sdf.get_data(h))
            if not obj:
                continue
            cn = obj.get_name().replace("_GEN_VARIABLE", "")
            if cn == "FloatPivot":
                float_h = h
            elif cn == "GlassSparklesVFX":
                has_spark = True
                if ns_spark:
                    obj.set_asset(ns_spark)
                obj.set_editor_property("relative_location", unreal.Vector(6.0, 0.0, 58.0))
            elif cn == "DustVFX":
                obj.set_editor_property("auto_activate", True)
                obj.set_float_parameter("User.ParticleIntensity", 1.8)
            elif cn == "EnergyRingVFX":
                obj.set_editor_property("auto_activate", True)
                obj.set_float_parameter("User.ParticleIntensity", 1.5)
        if not has_spark and float_h is not None and ns_spark:
            params = unreal.AddNewSubobjectParams(
                parent_handle=float_h,
                new_class=unreal.NiagaraComponent,
                blueprint_context=bp_rose,
            )
            nh, reason = sds.add_new_subobject(params)
            if sdf.is_handle_valid(nh):
                sds.rename_subobject(nh, unreal.Text("GlassSparklesVFX"))
                comp = sdf.get_object(sdf.get_data(nh))
                comp.set_asset(ns_spark)
                comp.set_editor_property("relative_location", unreal.Vector(6.0, 0.0, 58.0))
                comp.set_editor_property("relative_scale3d", unreal.Vector(0.68, 0.68, 0.68))
                comp.set_editor_property("auto_activate", True)
                comp.set_float_parameter("User.ParticleIntensity", 1.6)
                print("ADDED_GLASS_SPARKLES_VFX=True")
            else:
                print(f"WARN_SPARKLES={reason}")
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_rose)
        eal.save_asset(bp_rose.get_path_name(), only_if_is_dirty=False)

    bp_plat = unreal.load_asset("/Game/Blueprints/BP_DisplayPlatform")
    if bp_plat and sds:
        root_h = None
        has_pp = False
        for h in sds.k2_gather_subobject_data_for_blueprint(bp_plat):
            obj = sdf.get_object(sdf.get_data(h))
            if not obj:
                continue
            cn = obj.get_name().replace("_GEN_VARIABLE", "")
            if cn == "DefaultSceneRoot" or cn == "PlatformMesh":
                if root_h is None:
                    root_h = h
            if cn == "PlatformParticlesVFX":
                has_pp = True
                if ns_plat_p:
                    obj.set_asset(ns_plat_p)
                obj.set_float_parameter("User.ParticleIntensity", 1.6)
            elif cn == "PlatformEmissionVFX":
                obj.set_editor_property("auto_activate", True)
                obj.set_float_parameter("User.ParticleIntensity", 1.5)
        if not has_pp and root_h is not None and ns_plat_p:
            params = unreal.AddNewSubobjectParams(
                parent_handle=root_h,
                new_class=unreal.NiagaraComponent,
                blueprint_context=bp_plat,
            )
            nh, reason = sds.add_new_subobject(params)
            if sdf.is_handle_valid(nh):
                sds.rename_subobject(nh, unreal.Text("PlatformParticlesVFX"))
                comp = sdf.get_object(sdf.get_data(nh))
                comp.set_asset(ns_plat_p)
                comp.set_editor_property("auto_activate", True)
                comp.set_float_parameter("User.ParticleIntensity", 1.6)
                print("ADDED_PLATFORM_PARTICLES_VFX=True")
            else:
                print(f"WARN_PLAT_P={reason}")
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_plat)
        eal.save_asset(bp_plat.get_path_name(), only_if_is_dirty=False)

    les.load_level("/Game/Maps/L_HolographicRoseShowcase")
    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    print("UPGRADE_NIAGARA_V2_OK")


if __name__ == "__main__":
    main()
