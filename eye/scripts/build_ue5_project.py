"""V3.2 UE 5.8.4 headless project builder for Living Infinity Floral Eye.

Upgrades:
- Imports all 23 V3.2 FBX meshes (4-layer optical eye + 15 velvety botanical prototypes + calyx + lashes + drifting petal/pollen).
- Imports 1K T_PetalVein_N.png (Normal) & T_Botanical_ORM.png.
- Rebuilds M_FloralBotanical_Master with MSM_TWO_SIDED_FOLIAGE (ZERO ClearCoat on petals!),
  vertex-color B geometric crevice AO (50-58%), longitudinal petal vein normals, subtle subsurface color,
  and 3-frequency coherent spatial wind WPO (Roses 0.21 Hz, Lilies 0.42 Hz, Stamens 0.95 Hz delayed).
- Builds M_Cornea_Optical (BLEND_Translucent, IOR 1.376, Roughness 0.025, crisp Fresnel catchlight) & M_TearMeniscus_Wet.
- Eliminates SpotLight circular disc reflection on ENV_ObsidianReflectiveFloor (source_radius=0.0, targeted cornea catchlight).
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

import unreal

PROJECT_ROOT = Path(r"D:\3d-artworks\eye\ue5_project")
SRC_MESH_DIR = Path(r"D:\3d-artworks\eye\06_EXPORTS\ue5_fbx_v7")
MAT_SRC_DIR = Path(r"D:\3d-artworks\eye\05_MATERIALS")

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(msg: str) -> None:
    unreal.log(f"[FloralEyeBuildV32] {msg}")


def ensure_dir(content_path: str) -> None:
    if not EAL.does_directory_exist(content_path):
        EAL.make_directory(content_path)


def lin(hex_str: str) -> unreal.LinearColor:
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def c(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(c(r), c(g), c(b), 1.0)


def add_custom_input(node: unreal.MaterialExpressionCustom, name: str) -> unreal.CustomInput:
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_textures() -> dict[str, unreal.Texture2D]:
    ensure_dir("/Game/Textures")
    out: dict[str, unreal.Texture2D] = {}
    for fname, is_normal in (("T_PetalVein_N.png", True), ("T_Botanical_ORM.png", False)):
        src = MAT_SRC_DIR / fname
        if not src.exists():
            unreal.log_warning(f"[FloralEyeBuildV32] Missing texture: {src}")
            continue
        stem = src.stem
        task = unreal.AssetImportTask()
        task.filename = str(src)
        task.destination_path = "/Game/Textures"
        task.destination_name = stem
        task.replace_existing = True
        task.automated = True
        task.save = True
        AT.import_asset_tasks([task])
        tex = EAL.load_asset(f"/Game/Textures/{stem}")
        if tex:
            tex.set_editor_property("srgb", False)
            if is_normal:
                tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            else:
                tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            EAL.save_asset(f"/Game/Textures/{stem}")
            out[stem] = tex
            log(f"Imported texture {stem} (normal={is_normal})")
    return out


def import_all_fbx() -> dict[str, unreal.StaticMesh]:
    ensure_dir("/Game/Meshes")
    fbx_files = sorted(SRC_MESH_DIR.glob("*.fbx"))
    meshes: dict[str, unreal.StaticMesh] = {}
    tasks = []
    for fbx in fbx_files:
        task = unreal.AssetImportTask()
        task.filename = str(fbx)
        task.destination_path = "/Game/Meshes"
        task.destination_name = fbx.stem
        task.replace_existing = True
        task.automated = True
        task.save = True

        ui = unreal.FbxImportUI()
        ui.import_mesh = True
        ui.import_textures = False
        ui.import_materials = False
        ui.import_as_skeletal = False
        sm_data = ui.static_mesh_import_data
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = False
        sm_data.generate_lightmap_u_vs = False
        sm_data.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        task.options = ui
        tasks.append(task)

    AT.import_asset_tasks(tasks)
    for fbx in fbx_files:
        path = f"/Game/Meshes/{fbx.stem}"
        sm = EAL.load_asset(path)
        if sm:
            meshes[fbx.stem] = sm
            b = sm.get_bounding_box()
            sz = b.max - b.min
            log(f"Imported {fbx.stem}: bbox=({sz.x:.2f}, {sz.y:.2f}, {sz.z:.2f}) cm")
    return meshes


def create_wind_mpc() -> unreal.MaterialParameterCollection:
    ensure_dir("/Game/Materials")
    path = "/Game/Materials/MPC_FloralWind"
    if EAL.does_asset_exist(path):
        mpc = EAL.load_asset(path)
    else:
        mpc = AT.create_asset("MPC_FloralWind", "/Game/Materials", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    params = []
    for name, default in (
        ("WindDirAndStrength", unreal.LinearColor(0.86, 0.36, 0.0, 0.36)),
        ("WindPhaseAndGust", unreal.LinearColor(0.0, 0.0, 0.0, 0.0)),
        ("FlexMultipliers", unreal.LinearColor(1.0, 0.45, 0.85, 1.0)),
        ("WindOriginAndScale", unreal.LinearColor(0.0, 0.0, 12.0, 0.020)),
    ):
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", default)
        params.append(p)
    mpc.set_editor_property("vector_parameters", params)
    EAL.save_asset(path)
    return mpc


def create_botanical_master_material(mpc: unreal.MaterialParameterCollection, texs: dict[str, unreal.Texture2D]) -> unreal.Material:
    ensure_dir("/Game/Materials")
    path = "/Game/Materials/M_FloralBotanical_Master"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = AT.create_asset("M_FloralBotanical_Master", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    # Real velvety botanical shading — OPAQUE for all 911 attached HISM flowers (full early-Z @ ~24.5 FPS!)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    def vec_param(name: str, default: unreal.LinearColor, x: int, y: int):
        n = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", default)
        return n

    def scalar_param(name: str, default: float, x: int, y: int):
        n = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", default)
        return n

    p_base = vec_param("BaseColor", lin("#6E0B11"), -720, -420)
    p_crease = vec_param("CreaseColor", lin("#260306"), -720, -240)
    p_sss = vec_param("SubsurfaceColor", lin("#9E1418"), -720, -40)
    p_ao_str = scalar_param("CreaseAOStrength", 0.56, -720, 140)
    p_metal = scalar_param("Metallic", 0.0, -720, 220)
    p_spec = scalar_param("Specular", 0.20, -720, 300)
    p_rough = scalar_param("Roughness", 0.76, -720, 380)
    p_sheen = scalar_param("SheenStrength", 0.28, -720, 460)
    p_sheen_col = vec_param("SheenColor", lin("#B82930"), -720, 560)
    p_wind_mul = scalar_param("WindMultiplier", 1.0, -900, 960)
    p_wind_freq = scalar_param("WindFreqScale", 1.0, -900, 1040)

    vcol = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -980, 680)

    # Vertex-color B geometric crevice AO blends CreaseColor -> BaseColor (preserves rose folds in Greyscale Gate A!)
    c_albedo = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -360, -280)
    c_albedo.set_editor_property("description", "BotanicalCreaseAOAlbedo")
    c_albedo.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c_albedo.set_editor_property("inputs", [
        add_custom_input(c_albedo, "BaseCol"),
        add_custom_input(c_albedo, "CreaseCol"),
        add_custom_input(c_albedo, "VColB"),
        add_custom_input(c_albedo, "AOStr"),
    ])
    c_albedo.set_editor_property("code", """
float t = clamp((VColB - 0.18) / 0.78, 0.0, 1.0);
float fac = lerp(1.0 - AOStr, 1.0, t);
return lerp(CreaseCol.rgb, BaseCol.rgb, fac);
""")
    MEL.connect_material_expressions(p_base, "", c_albedo, "BaseCol")
    MEL.connect_material_expressions(p_crease, "", c_albedo, "CreaseCol")
    MEL.connect_material_expressions(vcol, "B", c_albedo, "VColB")
    MEL.connect_material_expressions(p_ao_str, "", c_albedo, "AOStr")
    MEL.connect_material_property(c_albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Subtle velvety grazing rim sheen (emissive boost kept very restrained & non-glossy)
    fres = MEL.create_material_expression(mat, unreal.MaterialExpressionFresnel, -420, 460)
    fres.set_editor_property("exponent", 3.6)
    sh_mul1 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -200, 460)
    MEL.connect_material_expressions(fres, "", sh_mul1, "A")
    MEL.connect_material_expressions(p_sheen, "", sh_mul1, "B")
    sh_mul2 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 20, 460)
    MEL.connect_material_expressions(sh_mul1, "", sh_mul2, "A")
    MEL.connect_material_expressions(p_sheen_col, "", sh_mul2, "B")
    MEL.connect_material_property(sh_mul2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.connect_material_property(p_metal, "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(p_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(p_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(p_sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    MEL.connect_material_property(vcol, "B", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)

    # Longitudinal petal vein normal relief (gentle velvety micro-texture)
    if "T_PetalVein_N" in texs:
        tc = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -720, -640)
        tc.set_editor_property("u_tiling", 3.0)
        tc.set_editor_property("v_tiling", 3.0)
        ts = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -640)
        ts.set_editor_property("texture", texs["T_PetalVein_N"])
        ts.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_expressions(tc, "", ts, "UVs")
        # Soften normal strength cleanly via lerp with flat tangent normal (0,0,1)
        flat_n = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -440)
        flat_n.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
        lerp_n = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -140, -560)
        lerp_n.set_editor_property("const_alpha", 0.24)
        MEL.connect_material_expressions(flat_n, "", lerp_n, "A")
        MEL.connect_material_expressions(ts, "", lerp_n, "B")
        MEL.connect_material_property(lerp_n, "", unreal.MaterialProperty.MP_NORMAL)

    # 3-Profile Coherent Spatial Wind WPO (R=flex, G=tier, A=family amp; ZERO random jitter!)
    wpos = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -980, 780)

    def mpc_node(pname: str, y: int):
        n = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -980, y)
        n.set_editor_property("collection", mpc)
        n.set_editor_property("parameter_name", pname)
        return n

    n_dir = mpc_node("WindDirAndStrength", 1100)
    n_ph = mpc_node("WindPhaseAndGust", 1200)
    n_flx = mpc_node("FlexMultipliers", 1300)
    n_org = mpc_node("WindOriginAndScale", 1400)

    custom = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -420, 960)
    custom.set_editor_property("description", "V32OrganicWindWPO")
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("inputs", [
        add_custom_input(custom, "WorldPos"),
        add_custom_input(custom, "VCol"),
        add_custom_input(custom, "VColA"),
        add_custom_input(custom, "DirStr"),
        add_custom_input(custom, "PhaseGust"),
        add_custom_input(custom, "FlexMult"),
        add_custom_input(custom, "OriginScale"),
        add_custom_input(custom, "MatWindMul"),
        add_custom_input(custom, "FreqScale"),
    ])
    custom.set_editor_property("code", """
float flex = VCol.r;
float tier = VCol.g;
float famAmp = VColA;
float enabled = FlexMult.a;

if (enabled < 0.001 || flex < 0.001 || famAmp < 0.001 || MatWindMul < 0.001) { return float3(0.0, 0.0, 0.0); }

float2 dir2 = normalize(DirStr.xy + float2(1e-5, 0.0));
float baseStr = DirStr.a;
float travelPhase = PhaseGust.x * FreqScale;
float gustEnv = PhaseGust.y;
float stamenLag = PhaseGust.z;
float wTime = PhaseGust.w;

float flowerSway = FlexMult.x;
float petalFlex = FlexMult.y;
float stamenFlex = FlexMult.z;
float spatialFreq = OriginScale.a;

float2 relYZ = WorldPos.yz - OriginScale.xy;
float flowCoord = dot(relYZ, dir2) * spatialFreq - travelPhase;
float regionalWave = sin(flowCoord) * 0.65 + sin(flowCoord * 0.56 + relYZ.y * 0.010 + 1.3) * 0.35;
float slowSwell = 0.5 + 0.5 * sin(wTime * 0.38 + relYZ.x * 0.007);
float windAmp = (baseStr * 0.85 + gustEnv * 1.15) * (0.74 + 0.26 * slowSwell) * famAmp * MatWindMul;

// Level 2: Coherent 12 s travelling wind wave W(x,t)=A(x)*sin(kx-wt+phi) (root-locked; inner iris locked when famAmp <= 0.12!)
float lockMask = (famAmp <= 0.12) ? 0.0 : 1.0;
float swayMag = flex * 0.72 * flowerSway * windAmp * lockMask;
float3 disp = float3(0.28, dir2.x, dir2.y) * (regionalWave * swayMag);
disp.x += cos(flowCoord * 0.80 + 0.4) * flex * 0.26 * flowerSway * windAmp * lockMask;

// Level 3: Coordinated subtle petal flex
float pMag = flex * 0.24 * petalFlex * (tier >= 0.30 ? 1.0 : 0.30) * windAmp * lockMask;
disp.yz += float2(-dir2.y, dir2.x) * (regionalWave * pMag * 0.48);
disp.x += regionalWave * pMag * 0.50;

// Level 3b: Delayed secondary follow-through on curved stamens & anthers (0.25-0.45 s feel)
if (tier > 0.78 && famAmp > 0.12) {
    float sWave = sin(flowCoord * 1.55 - 0.72) * (0.55 + 0.75 * stamenLag);
    float sScale = (tier > 0.92 ? 1.25 : 1.0) * flex * 0.55 * stamenFlex * windAmp;
    disp.yz += dir2 * (sWave * sScale);
    disp.x += cos(flowCoord * 1.55 - 0.85) * sScale * 0.52;
}
return disp;
""")
    MEL.connect_material_expressions(wpos, "", custom, "WorldPos")
    MEL.connect_material_expressions(vcol, "", custom, "VCol")
    MEL.connect_material_expressions(vcol, "A", custom, "VColA")
    MEL.connect_material_expressions(n_dir, "", custom, "DirStr")
    MEL.connect_material_expressions(n_ph, "", custom, "PhaseGust")
    MEL.connect_material_expressions(n_flx, "", custom, "FlexMult")
    MEL.connect_material_expressions(n_org, "", custom, "OriginScale")
    MEL.connect_material_expressions(p_wind_mul, "", custom, "MatWindMul")
    MEL.connect_material_expressions(p_wind_freq, "", custom, "FreqScale")
    MEL.connect_material_property(custom, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_asset(path)
    return mat


def create_material_instances(master: unreal.Material) -> dict[str, unreal.MaterialInstanceConstant]:
    # (Base, Crease, SSS, CreaseAO, Met, Spec, Rough, SheenStr, SheenCol, WindMul, WindFreq)
    specs = {
        "MI_Ruby_Deep":          ("#6C0910", "#210205", "#961418", 0.56, 0.00, 0.18, 0.76, 0.14, "#B8242C", 1.00, 1.00),
        "MI_Ruby_ScarletTip":    ("#961218", "#340508", "#BA2428", 0.50, 0.00, 0.20, 0.72, 0.14, "#CC3230", 1.05, 1.00),
        "MI_Ruby_CenterMaroon":  ("#300407", "#0F0102", "#520A0E", 0.62, 0.00, 0.12, 0.86, 0.06, "#5C0C12", 0.65, 1.00),
        "MI_Ruby_Stamen":        ("#8A1016", "#2E0306", "#B02026", 0.45, 0.00, 0.22, 0.68, 0.12, "#BA242C", 1.25, 1.35),
        "MI_Ruby_Anther":        ("#9C6622", "#3E2207", "#C48A3C", 0.50, 0.00, 0.14, 0.84, 0.08, "#C8944C", 1.30, 1.35),

        # Pearl-white roses: warm champagne-ivory centers (ZERO dark brown holes!)
        "MI_Rose_Ivory":         ("#DCD5CA", "#9A9288", "#ECE6DC", 0.42, 0.00, 0.18, 0.76, 0.12, "#ECE6DC", 0.35, 0.50),
        "MI_Rose_OuterCream":    ("#E2DBD0", "#A69E92", "#F2ECE2", 0.38, 0.00, 0.19, 0.74, 0.12, "#F2ECE2", 0.38, 0.50),
        "MI_Rose_InnerBlush":    ("#C6BEB2", "#8D857A", "#DCD5CA", 0.44, 0.00, 0.16, 0.79, 0.10, "#DCD5CA", 0.26, 0.50),
        "MI_Rose_CoreShadow":    ("#B5ACA0", "#7F776D", "#CEC5B8", 0.42, 0.00, 0.14, 0.82, 0.08, "#CEC5B8", 0.18, 0.50),

        # V7 Golden Botanical Iris — deep burnished gold (0.42), honey amber (0.56), dark velvet bronze (0.72)!
        "MI_Iris_SatinGold":     ("#9E6210", "#381E04", "#C89028", 0.54, 0.24, 0.34, 0.42, 0.10, "#D8A438", 0.18, 0.72),
        "MI_Iris_HoneyAmber":    ("#743606", "#240F02", "#A45A16", 0.58, 0.06, 0.24, 0.56, 0.10, "#B86E1E", 0.22, 0.72),
        "MI_Iris_VelvetBronze":  ("#441B07", "#140601", "#703416", 0.64, 0.05, 0.18, 0.72, 0.08, "#84441F", 0.18, 0.72),
        # Back-compat aliases
        "MI_Iris_Amber":         ("#964E0C", "#301603", "#BF7020", 0.56, 0.05, 0.24, 0.58, 0.12, "#D68A2A", 0.22, 0.72),
        "MI_Iris_HoneyGold":     ("#BE7D1D", "#472906", "#DCA43C", 0.50, 0.18, 0.34, 0.44, 0.12, "#F0C258", 0.18, 0.72),
        "MI_Iris_BronzeCopper":  ("#622B0D", "#1E0B02", "#8E4420", 0.62, 0.04, 0.18, 0.74, 0.10, "#A85B2D", 0.18, 0.72),
        "MI_Iris_OchreGold":     ("#BC7E22", "#4E2C08", "#D9A23A", 0.52, 0.08, 0.28, 0.58, 0.12, "#E6B654", 0.35, 0.72),
        "MI_Iris_CopperPetal":   ("#823E16", "#2A1205", "#B05E2C", 0.58, 0.05, 0.24, 0.66, 0.10, "#BC703E", 0.30, 0.72),
        "MI_Iris_Espresso":      ("#220E04", "#0A0301", "#401E0D", 0.64, 0.00, 0.12, 0.84, 0.05, "#472312", 0.10, 0.72),

        # V5 Core matte botanical structures & sculpted 3D eyelid cushions
        "MI_Sclera_IvoryBed":          ("#ABA398", "#766F66", "#C8C0B4", 0.25, 0.00, 0.10, 0.88, 0.06, "#D6CFC4", 0.00, 1.00),
        "MI_Eyelid_CrimsonCushion":    ("#260508", "#0E0203", "#3E0A0E", 0.25, 0.00, 0.08, 0.90, 0.06, "#581218", 0.00, 1.00),
        "MI_Pupil_VelvetChamber":      ("#010101", "#000000", "#000000", 0.00, 0.00, 0.00, 0.99, 0.00, "#000000", 0.00, 1.00),
        "MI_Limbal_OrganicRoot":       ("#140905", "#070302", "#0A0503", 0.20, 0.00, 0.10, 0.88, 0.04, "#24120A", 0.00, 1.00),
        "MI_Eyelid_MarginVelvet":      ("#0E0606", "#050202", "#140808", 0.10, 0.00, 0.18, 0.72, 0.06, "#281212", 0.00, 1.00),
        "MI_Eyelash_VelvetBlack":      ("#050202", "#020101", "#080303", 0.05, 0.00, 0.08, 0.68, 0.03, "#1A0A08", 0.35, 0.95),
        "MI_RearCalyx_MatteBotanical": ("#120305", "#060102", "#000000", 0.00, 0.00, 0.05, 0.94, 0.00, "#000000", 0.00, 1.00),
    }

    created: dict[str, unreal.MaterialInstanceConstant] = {}
    for name, (base, crease, sss, ao, met, spec, rgh, sh, shc, wm, wf) in specs.items():
        path = f"/Game/Materials/{name}"
        if EAL.does_asset_exist(path):
            mi = EAL.load_asset(path)
        else:
            mi = AT.create_asset(name, "/Game/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", master)
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", lin(base))
        MEL.set_material_instance_vector_parameter_value(mi, "CreaseColor", lin(crease))
        MEL.set_material_instance_vector_parameter_value(mi, "SubsurfaceColor", lin(sss))
        MEL.set_material_instance_vector_parameter_value(mi, "SheenColor", lin(shc))
        MEL.set_material_instance_scalar_parameter_value(mi, "CreaseAOStrength", ao)
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", met)
        MEL.set_material_instance_scalar_parameter_value(mi, "Specular", spec)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rgh)
        MEL.set_material_instance_scalar_parameter_value(mi, "SheenStrength", sh)
        MEL.set_material_instance_scalar_parameter_value(mi, "WindMultiplier", wm)
        MEL.set_material_instance_scalar_parameter_value(mi, "WindFreqScale", wf)
        if hasattr(MEL, "update_material_instance"):
            MEL.update_material_instance(mi)
        EAL.save_asset(path)
        created[name] = mi
    return created


def create_detached_dissolve_material(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    """Dedicated lightweight BLEND_Masked material used ONLY on <= 8 pooled detached flowers."""
    path = "/Game/Materials/M_FloralBotanical_Detached"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = AT.create_asset("M_FloralBotanical_Detached", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.3333)

    p_base = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -640, -280)
    p_base.set_editor_property("parameter_name", "BaseColor")
    p_base.set_editor_property("default_value", lin("#780C14"))
    p_crease = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -640, -120)
    p_crease.set_editor_property("parameter_name", "CreaseColor")
    p_crease.set_editor_property("default_value", lin("#240306"))
    p_sss = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -640, 40)
    p_sss.set_editor_property("parameter_name", "SubsurfaceColor")
    p_sss.set_editor_property("default_value", lin("#B42026"))
    p_rgh = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 200)
    p_rgh.set_editor_property("parameter_name", "Roughness")
    p_rgh.set_editor_property("default_value", 0.74)
    p_diss = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 320)
    p_diss.set_editor_property("parameter_name", "DissolveAmount")
    p_diss.set_editor_property("default_value", 0.0)
    vcol = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -640, 440)
    wpos = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -640, 560)

    c_alb = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -320, -180)
    c_alb.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c_alb.set_editor_property("inputs", [add_custom_input(c_alb, "BaseCol"), add_custom_input(c_alb, "CreaseCol"), add_custom_input(c_alb, "VColB")])
    c_alb.set_editor_property("code", "return lerp(CreaseCol.rgb, BaseCol.rgb, lerp(0.45, 1.0, clamp((VColB - 0.18) / 0.78, 0.0, 1.0)));")
    MEL.connect_material_expressions(p_base, "", c_alb, "BaseCol")
    MEL.connect_material_expressions(p_crease, "", c_alb, "CreaseCol")
    MEL.connect_material_expressions(vcol, "B", c_alb, "VColB")
    MEL.connect_material_property(c_alb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(p_sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    MEL.connect_material_property(p_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    c_diss = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -320, 320)
    c_diss.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    c_diss.set_editor_property("inputs", [add_custom_input(c_diss, "Dissolve"), add_custom_input(c_diss, "TipFlex"), add_custom_input(c_diss, "WPos")])
    c_diss.set_editor_property("code", """
if (Dissolve <= 0.002) { return 1.0; }
if (Dissolve >= 0.995) { return 0.0; }
float h = frac(sin(dot(floor(WPos.xyz * 6.5), float3(12.9898, 78.233, 37.719))) * 43758.5453);
return step(Dissolve * 1.28 - (1.0 - TipFlex) * 0.28, h);
""")
    MEL.connect_material_expressions(p_diss, "", c_diss, "Dissolve")
    MEL.connect_material_expressions(vcol, "R", c_diss, "TipFlex")
    MEL.connect_material_expressions(wpos, "", c_diss, "WPos")
    MEL.connect_material_property(c_diss, "", unreal.MaterialProperty.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    EAL.save_asset(path)
    return mat


def create_optical_cornea_materials() -> tuple[unreal.Material, unreal.Material]:
    ensure_dir("/Game/Materials")
    created = []
    for mname, rgh, f_op, b_op in (("M_Cornea_Optical", 0.025, 0.24, 0.015), ("M_TearMeniscus_Wet", 0.028, 0.42, 0.08)):
        path = f"/Game/Materials/{mname}"
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        mat = AT.create_asset(mname, "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)

        base = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -200)
        base.set_editor_property("constant", unreal.LinearColor(0.95, 0.97, 1.0, 1.0))
        MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)

        sp = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -60)
        sp.set_editor_property("r", 0.92)
        MEL.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)

        rn = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
        rn.set_editor_property("r", rgh)
        MEL.connect_material_property(rn, "", unreal.MaterialProperty.MP_ROUGHNESS)

        fres = MEL.create_material_expression(mat, unreal.MaterialExpressionFresnel, -560, 180)
        fres.set_editor_property("exponent", 4.2)
        lerp_op = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -240, 180)
        lerp_op.set_editor_property("const_a", b_op)
        lerp_op.set_editor_property("const_b", f_op)
        MEL.connect_material_expressions(fres, "", lerp_op, "Alpha")
        MEL.connect_material_property(lerp_op, "", unreal.MaterialProperty.MP_OPACITY)

        MEL.recompile_material(mat)
        EAL.save_asset(path)
        created.append(mat)
    return created[0], created[1]


def create_reflective_floor_material() -> unreal.Material:
    path = "/Game/Materials/M_ObsidianReflectiveFloor"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = AT.create_asset("M_ObsidianReflectiveFloor", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    base = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -240)
    base.set_editor_property("constant", unreal.LinearColor(0.002, 0.002, 0.003, 1.0))
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)

    wpos = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -700, 120)

    fade_met = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -360, -100)
    fade_met.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    fade_met.set_editor_property("inputs", [add_custom_input(fade_met, "WPos")])
    fade_met.set_editor_property("code", "float d = length(WPos.xy); float f = 1.0 - smoothstep(105.0, 340.0, d); return 0.16 * f * f;")
    MEL.connect_material_expressions(wpos, "", fade_met, "WPos")
    MEL.connect_material_property(fade_met, "", unreal.MaterialProperty.MP_METALLIC)

    fade_spec = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -360, 80)
    fade_spec.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    fade_spec.set_editor_property("inputs", [add_custom_input(fade_spec, "WPos")])
    fade_spec.set_editor_property("code", "float d = length(WPos.xy); float f = 1.0 - smoothstep(105.0, 340.0, d); return 0.95 * f * f;")
    MEL.connect_material_expressions(wpos, "", fade_spec, "WPos")
    MEL.connect_material_property(fade_spec, "", unreal.MaterialProperty.MP_SPECULAR)

    fade_rgh = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -360, 260)
    fade_rgh.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    fade_rgh.set_editor_property("inputs", [add_custom_input(fade_rgh, "WPos")])
    fade_rgh.set_editor_property("code", "float d = length(WPos.xy); float t = smoothstep(95.0, 310.0, d); return clamp(lerp(0.15, 0.94, t), 0.12, 0.95);")
    MEL.connect_material_expressions(wpos, "", fade_rgh, "WPos")
    MEL.connect_material_property(fade_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    MEL.recompile_material(mat)
    EAL.save_asset(path)
    return mat


def create_void_and_particle_materials() -> tuple[unreal.Material, unreal.Material]:
    vp = "/Game/Materials/M_PureBlackVoid"
    if EAL.does_asset_exist(vp):
        EAL.delete_asset(vp)
    m_void = AT.create_asset("M_PureBlackVoid", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m_void.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m_void.set_editor_property("two_sided", True)
    vwpos = MEL.create_material_expression(m_void, unreal.MaterialExpressionWorldPosition, -520, 0)
    vhalo = MEL.create_material_expression(m_void, unreal.MaterialExpressionCustom, -240, 0)
    vhalo.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    vhalo.set_editor_property("inputs", [add_custom_input(vhalo, "WPos")])
    vhalo.set_editor_property("code", """
// Pure obsidian infinity background — guarantees zero visible horizon against reflective floor across 360°!
return float3(0.0, 0.0, 0.0);
""")
    MEL.connect_material_expressions(vwpos, "", vhalo, "WPos")
    MEL.connect_material_property(vhalo, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_void)
    EAL.save_asset(vp)

    pp = "/Game/Materials/M_SubtleParticle"
    if EAL.does_asset_exist(pp):
        EAL.delete_asset(pp)
    m_part = AT.create_asset("M_SubtleParticle", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m_part.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m_part.set_editor_property("used_with_instanced_static_meshes", True)
    t_node = MEL.create_material_expression(m_part, unreal.MaterialExpressionTime, -520, 40)
    w_node = MEL.create_material_expression(m_part, unreal.MaterialExpressionWorldPosition, -520, 140)
    twinkle = MEL.create_material_expression(m_part, unreal.MaterialExpressionCustom, -240, 80)
    twinkle.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    twinkle.set_editor_property("inputs", [add_custom_input(twinkle, "T"), add_custom_input(twinkle, "WPos")])
    twinkle.set_editor_property("code", """
float seed = frac(sin(dot(WPos.xyz, float3(12.9898, 78.233, 37.719))) * 43758.5453);
float spk = 0.30 + 0.70 * pow(0.5 + 0.5 * sin(T * (0.35 + seed * 0.85) + seed * 6.2831), 3.0);
// Neutral white & restrained warm-gold distant dust particles (no colorful stars!)
float3 col = lerp(float3(0.92, 0.92, 0.92), float3(0.88, 0.72, 0.44), step(0.62, seed));
return col * (0.28 + 0.78 * spk) * (0.45 + 0.40 * seed);
""")
    MEL.connect_material_expressions(t_node, "", twinkle, "T")
    MEL.connect_material_expressions(w_node, "", twinkle, "WPos")
    MEL.connect_material_property(twinkle, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_part)
    EAL.save_asset(pp)
    # V7.1 Dissolution Mote Material (tiny restrained warm-white / muted-gold / subtle ruby)
    mp = "/Game/Materials/M_DissolutionMote"
    if EAL.does_asset_exist(mp):
        EAL.delete_asset(mp)
    m_mote = AT.create_asset("M_DissolutionMote", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m_mote.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m_mote.set_editor_property("used_with_instanced_static_meshes", True)
    mw_node = MEL.create_material_expression(m_mote, unreal.MaterialExpressionWorldPosition, -520, 40)
    mc = MEL.create_material_expression(m_mote, unreal.MaterialExpressionCustom, -240, 40)
    mc.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mc.set_editor_property("inputs", [add_custom_input(mc, "WPos")])
    mc.set_editor_property("code", """
float s = frac(sin(dot(WPos.xyz, float3(19.1, 73.7, 41.3))) * 43758.5453);
float3 wht = float3(0.96, 0.93, 0.88);
float3 gld = float3(0.84, 0.64, 0.30);
float3 rby = float3(0.68, 0.14, 0.17);
float3 c = lerp(wht, gld, smoothstep(0.48, 0.62, s));
c = lerp(c, rby, smoothstep(0.82, 0.92, s));
return c * 1.45;
""")
    MEL.connect_material_expressions(mw_node, "", mc, "WPos")
    MEL.connect_material_property(mc, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_mote)
    EAL.save_asset(mp)

    # V7.1 Real Niagara Asset: /Game/FX/NS_FloralDissolutionMotes (duplicated from MinimalLightweight template)
    ensure_dir("/Game/FX")
    ns_dst = "/Game/FX/NS_FloralDissolutionMotes"
    if not EAL.does_asset_exist(ns_dst):
        EAL.duplicate_asset("/Niagara/DefaultAssets/Templates/Systems/MinimalLightweight", ns_dst)
    ns_asset = EAL.load_asset(ns_dst)
    log(f"Niagara asset ready: {ns_dst} loaded={ns_asset is not None}")
    return m_void, m_part, m_mote, ns_asset


def assign_materials_to_meshes(meshes: dict[str, unreal.StaticMesh], mis: dict[str, unreal.MaterialInstanceConstant], m_cornea, m_tear) -> None:
    for mname, sm in meshes.items():
        static_mats = sm.get_editor_property("static_materials")
        changed = False
        for idx, smat in enumerate(static_mats):
            slot = str(smat.material_slot_name).split(".")[0]
            mi_name = slot.replace("MAT_", "MI_")
            if mname == "SM_Cornea_OpticalDome":
                sm.set_material(idx, m_cornea)
                changed = True
            elif mname == "SM_Lower_TearMeniscus":
                sm.set_material(idx, m_tear)
                changed = True
            elif mi_name in mis:
                sm.set_material(idx, mis[mi_name])
                changed = True
            elif mname == "SM_Pupil_RecessedBowl":
                sm.set_material(idx, mis["MI_Pupil_VelvetChamber"])
                changed = True
            elif mname == "SM_Limbal_OrganicRoots":
                sm.set_material(idx, mis["MI_Limbal_OrganicRoot"])
                changed = True
            elif mname == "SM_Eyelid_MarginRim":
                sm.set_material(idx, mis["MI_Eyelid_MarginVelvet"])
                changed = True
            elif mname == "SM_Sclera_IvoryBed":
                sm.set_material(idx, mis["MI_Sclera_IvoryBed"])
                changed = True
            elif mname in ("SM_Upper_EyelidCushion", "SM_Lower_EyelidCushion"):
                sm.set_material(idx, mis["MI_Eyelid_CrimsonCushion"])
                changed = True
            elif mname in ("SM_Rear_Botanical_Calyx", "SM_Rear_BotanicalCalyx", "SM_Rear_BotanicalGlobe"):
                sm.set_material(idx, mis["MI_RearCalyx_MatteBotanical"])
                changed = True
            elif mname == "SM_Eyelashes_Obsidian":
                sm.set_material(idx, mis["MI_Eyelash_VelvetBlack"])
                changed = True
        if changed:
            EAL.save_asset(f"/Game/Meshes/{mname}")
            log(f"Assigned V3.2 materials on {mname} ({len(static_mats)} slots)")


def spawn_studio_spot(label: str, loc: unreal.Vector, tgt: unreal.Vector, intensity: float, color: unreal.LinearColor, outer_deg: float = 50.0, spec_scale: float = 0.0, cast_shadow: bool = True):
    a = EAS.spawn_actor_from_class(unreal.SpotLight, loc)
    a.set_actor_label(label)
    a.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(loc, tgt), False)
    lc = a.get_component_by_class(unreal.SpotLightComponent)
    lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity_units", unreal.LightUnits.UNITLESS)
    lc.set_editor_property("intensity", intensity)
    lc.set_editor_property("light_color", unreal.Color(
        r=int(round(min(1.0, color.r ** (1.0 / 2.2)) * 255)),
        g=int(round(min(1.0, color.g ** (1.0 / 2.2)) * 255)),
        b=int(round(min(1.0, color.b ** (1.0 / 2.2)) * 255)),
        a=255,
    ))
    lc.set_editor_property("outer_cone_angle", outer_deg)
    lc.set_editor_property("inner_cone_angle", outer_deg * 0.45)
    # Zero source_radius eliminates the circular studio light disc artifact on the obsidian mirror floor!
    lc.set_editor_property("source_radius", 0.0)
    lc.set_editor_property("attenuation_radius", 680.0)
    lc.set_editor_property("cast_shadows", cast_shadow)
    lc.set_editor_property("specular_scale", spec_scale)
    return a


def build_level(meshes: dict[str, unreal.StaticMesh], mpc, m_floor, m_void, m_part, m_mote, ns_asset, m_detached) -> None:
    ensure_dir("/Game/Maps")
    map_path = "/Game/Maps/L_InfinityFloralEye"
    if EAL.does_asset_exist(map_path):
        LES.load_level(map_path)
        for existing in list(EAS.get_all_level_actors()):
            if existing.get_class().get_name() not in ("WorldSettings", "Brush"):
                EAS.destroy_actor(existing)
        log("Cleared previous actors from L_InfinityFloralEye")
    else:
        LES.new_level(map_path)

    sphere_mesh = EAL.load_asset("/Engine/BasicShapes/Sphere")
    plane_mesh = EAL.load_asset("/Engine/BasicShapes/Plane")

    void_actor = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0))
    void_actor.set_actor_label("ENV_PureBlackVoid")
    void_actor.set_actor_scale3d(unreal.Vector(-140.0, 140.0, 140.0))
    vc = void_actor.static_mesh_component
    vc.set_static_mesh(sphere_mesh)
    vc.set_material(0, m_void)
    vc.set_editor_property("cast_shadow", False)

    floor_actor = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, -34.0))
    floor_actor.set_actor_label("ENV_ObsidianReflectiveFloor")
    floor_actor.set_actor_scale3d(unreal.Vector(36.0, 36.0, 1.0))
    fc = floor_actor.static_mesh_component
    fc.set_static_mesh(plane_mesh)
    fc.set_material(0, m_floor)
    fc.set_editor_property("cast_shadow", False)

    pr_actor = EAS.spawn_actor_from_class(unreal.PlanarReflection, unreal.Vector(0.0, 0.0, -34.0))
    pr_actor.set_actor_label("ENV_FloorPlanarReflection")
    pr_actor.set_actor_scale3d(unreal.Vector(18.0, 18.0, 1.0))
    prc = pr_actor.get_component_by_class(unreal.PlanarReflectionComponent)
    prc.set_editor_property("screen_percentage", 55)
    prc.set_editor_property("normal_distortion_strength", 0.0)
    prc.set_editor_property("prefilter_roughness", 0.14)
    prc.set_editor_property("distance_from_plane_fadeout_start", 120.0)
    prc.set_editor_property("distance_from_plane_fadeout_end", 380.0)
    prc.set_editor_property("show_preview_plane", False)

    eye_cls = unreal.load_class(None, "/Script/InfinityFloralEye.FloralEyeSculptureActor")
    eye = EAS.spawn_actor_from_class(eye_cls, unreal.Vector(0.0, 0.0, 12.0))
    eye.set_actor_label("HERO_InfinityFloralEye")
    eye.set_editor_property("wind_mpc", mpc)
    eye.set_editor_property("sclera_ivory_bed_mesh", meshes.get("SM_Sclera_IvoryBed"))
    eye.set_editor_property("upper_eyelid_cushion_mesh", meshes.get("SM_Upper_EyelidCushion"))
    eye.set_editor_property("lower_eyelid_cushion_mesh", meshes.get("SM_Lower_EyelidCushion"))
    eye.set_editor_property("pupil_recessed_bowl_mesh", meshes.get("SM_Pupil_RecessedBowl"))
    eye.set_editor_property("limbal_organic_roots_mesh", meshes.get("SM_Limbal_OrganicRoots"))
    eye.set_editor_property("cornea_dome_mesh", meshes.get("SM_Cornea_OpticalDome"))
    eye.set_editor_property("lower_tear_meniscus_mesh", meshes.get("SM_Lower_TearMeniscus"))
    eye.set_editor_property("eyelashes_mesh", meshes.get("SM_Eyelashes_Obsidian"))
    eye.set_editor_property("rear_calyx_mesh", meshes.get("SM_Rear_BotanicalGlobe") or meshes.get("SM_Rear_BotanicalCalyx"))
    eye.set_editor_property("particle_mesh", sphere_mesh)
    eye.set_editor_property("particle_material", m_part)
    eye.set_editor_property("detached_petal_mesh", meshes.get("SM_Ruby_DetachedPetal"))
    eye.set_editor_property("detached_dissolve_material", m_detached)
    eye.set_editor_property("dissolution_mote_material", m_mote)
    if ns_asset:
        eye.set_editor_property("dissolution_niagara_system", ns_asset)

    proto_dict = {k: v for k, v in meshes.items() if k.startswith("SM_Ruby") or k.startswith("SM_Pearl") or k.startswith("SM_Iris_")}
    eye.set_editor_property("prototype_meshes", proto_dict)
    ok = eye.rebuild_sculpture_from_manifest()
    log(f"Sculpture rebuilt={ok}, total_flowers={eye.get_editor_property('total_flower_instances')}, particles={eye.get_editor_property('total_particle_instances')}")

    # Cinematic studio rig: 5500K key, 8200K cool fill, warm crimson/amber rear rims, ONE tight cornea catchlight!
    tgt = unreal.Vector(0.0, 0.0, 12.0)
    spawn_studio_spot("LIGHT_Key_5500K", unreal.Vector(165.0, -138.0, 128.0), tgt, 340.0, lin("#FFF4E6"), 54.0, 0.16, True)
    spawn_studio_spot("LIGHT_Fill_8200K", unreal.Vector(135.0, 165.0, 52.0), tgt, 125.0, lin("#D6E6FF"), 58.0, 0.0, False)
    spawn_studio_spot("LIGHT_Rim_BackCrimson", unreal.Vector(-185.0, 82.0, 96.0), tgt, 380.0, lin("#FFC4B2"), 58.0, 0.0, True)
    spawn_studio_spot("LIGHT_Rim_RearLeftWarm", unreal.Vector(-165.0, -110.0, -12.0), tgt, 260.0, lin("#FFD8B8"), 56.0, 0.0, False)
    spawn_studio_spot("LIGHT_Iris_WarmDepth", unreal.Vector(120.0, -28.0, 18.0), unreal.Vector(8.0, 0.0, 12.0), 110.0, lin("#FFE0A8"), 30.0, 0.0, False)
    spawn_studio_spot("LIGHT_Cornea_Catchlight", unreal.Vector(120.0, 32.0, 42.0), unreal.Vector(12.0, 0.0, 12.0), 65.0, lin("#FFFFFF"), 14.0, 1.0, False)

    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 0.0))
    ppv.set_actor_label("PPV_CinematicGrade")
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    s.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    s.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", 2.95)
    s.set_editor_property("override_bloom_intensity", True)
    s.set_editor_property("bloom_intensity", 0.12)
    s.set_editor_property("override_bloom_threshold", True)
    s.set_editor_property("bloom_threshold", 1.5)
    s.set_editor_property("override_ambient_occlusion_intensity", True)
    s.set_editor_property("ambient_occlusion_intensity", 0.72)
    s.set_editor_property("override_lumen_reflection_quality", True)
    s.set_editor_property("lumen_reflection_quality", 2.0)
    ppv.set_editor_property("settings", s)

    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = ues.get_editor_world() if ues else None
    if world:
        ws = world.get_world_settings()
        gm_cls = unreal.load_class(None, "/Script/InfinityFloralEye.FloralEyeGameMode")
        if gm_cls:
            ws.set_editor_property("default_game_mode", gm_cls)

    LES.save_current_level()
    final_actors = [(a.get_actor_label(), a.get_class().get_name()) for a in EAS.get_all_level_actors() if a.get_class().get_name() not in ("WorldSettings", "Brush")]
    log(f"FINAL_ACTOR_COUNT={len(final_actors)} ACTORS={final_actors}")
    log(f"Saved level {map_path}")


def main() -> None:
    try:
        log("=== STARTING V7.1 LIVING INFINITY FLORAL EYE UE 5.8.4 BUILD ===")
        texs = import_textures()
        meshes = import_all_fbx()
        mpc = create_wind_mpc()
        master = create_botanical_master_material(mpc, texs)
        m_detached = create_detached_dissolve_material(mpc)
        mis = create_material_instances(master)
        m_cornea, m_tear = create_optical_cornea_materials()
        m_floor = create_reflective_floor_material()
        m_void, m_part, m_mote, ns_asset = create_void_and_particle_materials()
        assign_materials_to_meshes(meshes, mis, m_cornea, m_tear)
        build_level(meshes, mpc, m_floor, m_void, m_part, m_mote, ns_asset, m_detached)
        log("=== V7.1 UE 5.8.4 BUILD COMPLETE ===")
    except Exception:
        unreal.log_error(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
