import sys
import unreal

sys.path.insert(0, r"D:\UE_5.8\Engine\Plugins\Experimental\Toolsets\EditorToolset\Content\Python")
from editor_toolset.toolsets.material import MaterialTools
from editor_toolset.toolsets.material_instance import MaterialInstanceTools
from editor_toolset.toolsets.static_mesh import StaticMeshTools

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

def hex_lin(h):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(lin(r), lin(g), lin(b), 1.0)

def ensure_clean_mat(folder, name):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return MaterialTools.create_material(folder, name)

def add_expr(mat, cls, x, y):
    return mel.create_material_expression(mat, cls, node_pos_x=x, node_pos_y=y)

def scalar_param(mat, name, default, x, y):
    e = add_expr(mat, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", float(default))
    return e

def vector_param(mat, name, hex_col, x, y):
    e = add_expr(mat, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", hex_lin(hex_col))
    return e

def mpc_param(mat, mpc, param_name, is_vector, x, y):
    cls = unreal.MaterialExpressionCollectionParameter
    e = add_expr(mat, cls, x, y)
    e.set_editor_property("collection", mpc)
    e.set_editor_property("parameter_name", param_name)
    return e

def conn(src, out_pin, dst, in_pin):
    mel.connect_material_expressions(src, out_pin, dst, in_pin)

def conn_prop(src, out_pin, mat, prop):
    mel.connect_material_property(src, out_pin, prop)

# 1. MaterialParameterCollection: MPC_RoseState
mpc_path = "/Game/Materials/MPC_RoseState"
if eal.does_asset_exist(mpc_path):
    eal.delete_asset(mpc_path)
mpc = MaterialTools.create_parameter_collection("/Game/Materials", "MPC_RoseState")

scalars = unreal.Array(unreal.CollectionScalarParameter)
for pname, val in [
    ("HologramAmount", 0.0),
    ("EnergyIntensity", 1.0),
    ("ScanlineSpeed", 1.2),
    ("ScanlineDensity", 1.8),
    ("GlassIOR", 1.52),
]:
    sp = unreal.CollectionScalarParameter()
    sp.set_editor_property("parameter_name", pname)
    sp.set_editor_property("default_value", val)
    scalars.append(sp)
mpc.set_editor_property("scalar_parameters", scalars)

vectors = unreal.Array(unreal.CollectionVectorParameter)
for pname, hcol in [
    ("EnergyPrimaryColor", "#F6A3C0"),
    ("EnergySecondaryColor", "#E34C77"),
    ("WhiteIllumColor", "#FFF2F5"),
]:
    vp = unreal.CollectionVectorParameter()
    vp.set_editor_property("parameter_name", pname)
    vp.set_editor_property("default_value", hex_lin(hcol))
    vectors.append(vp)
mpc.set_editor_property("vector_parameters", vectors)
eal.save_asset(mpc.get_path_name(), only_if_is_dirty=False)


# Helper: build translucent glass + hologram shader (shared architecture for Petal, Stem, Leaf, Edge)
def build_glass_hologram_material(name, core_hex, edge_hex, internal_hex, base_op, edge_op, rough, emit_base=0.08):
    mat = ensure_clean_mat("/Game/Materials", name)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL)
    mat.set_editor_property("two_sided", True)

    # Parameters
    p_core = vector_param(mat, "CoreColor", core_hex, -900, -400)
    p_int = vector_param(mat, "InternalColor", internal_hex, -900, -240)
    p_edge = vector_param(mat, "EdgeColor", edge_hex, -900, -80)
    p_base_op = scalar_param(mat, "BaseOpacity", base_op, -700, 120)
    p_edge_op = scalar_param(mat, "EdgeOpacity", edge_op, -700, 220)
    p_ior = scalar_param(mat, "RefractionIOR", 1.52, -700, 480)
    p_rough = scalar_param(mat, "RoughnessVal", rough, -400, 320)
    p_hl = scalar_param(mat, "HighlightAmount", 0.0, -700, 620)

    p_holo = mpc_param(mat, mpc, "HologramAmount", False, -900, 740)
    p_en_int = mpc_param(mat, mpc, "EnergyIntensity", False, -900, 840)
    p_holo_pri = mpc_param(mat, mpc, "EnergyPrimaryColor", True, -900, 940)
    p_holo_sec = mpc_param(mat, mpc, "EnergySecondaryColor", True, -900, 1060)
    p_holo_wht = mpc_param(mat, mpc, "WhiteIllumColor", True, -900, 1180)

    # Fresnel (Exponent=3.0)
    fres = add_expr(mat, unreal.MaterialExpressionFresnel, -650, -150)
    fres.set_editor_property("exponent", 3.0)
    fres.set_editor_property("base_reflect_fraction", 0.04)

    # UV V gradient (base rich/dark -> tip translucent/bright)
    texcoord = add_expr(mat, unreal.MaterialExpressionTextureCoordinate, -950, -560)
    mask_v = add_expr(mat, unreal.MaterialExpressionComponentMask, -760, -560)
    mask_v.set_editor_property("r", False)
    mask_v.set_editor_property("g", True)
    conn(texcoord, "", mask_v, "")

    lerp_depth = add_expr(mat, unreal.MaterialExpressionLinearInterpolate, -520, -340)
    conn(p_core, "", lerp_depth, "A")
    conn(p_int, "", lerp_depth, "B")
    conn(mask_v, "", lerp_depth, "Alpha")

    lerp_col = add_expr(mat, unreal.MaterialExpressionLinearInterpolate, -280, -220)
    conn(lerp_depth, "", lerp_col, "A")
    conn(p_edge, "", lerp_col, "B")
    conn(fres, "", lerp_col, "Alpha")

    # Hologram 3D WorldPosition Z scanlines
    wpos = add_expr(mat, unreal.MaterialExpressionWorldPosition, -1100, 1340)
    wpos_z = add_expr(mat, unreal.MaterialExpressionComponentMask, -900, 1340)
    wpos_z.set_editor_property("r", False)
    wpos_z.set_editor_property("g", False)
    wpos_z.set_editor_property("b", True)
    conn(wpos, "", wpos_z, "")

    time_node = add_expr(mat, unreal.MaterialExpressionTime, -1100, 1480)
    mul_t = add_expr(mat, unreal.MaterialExpressionMultiply, -900, 1480)
    c_spd = add_expr(mat, unreal.MaterialExpressionConstant, -1100, 1580)
    c_spd.set_editor_property("r", 12.0)
    conn(time_node, "", mul_t, "A")
    conn(c_spd, "", mul_t, "B")

    mul_z = add_expr(mat, unreal.MaterialExpressionMultiply, -720, 1340)
    c_freq = add_expr(mat, unreal.MaterialExpressionConstant, -900, 1410)
    c_freq.set_editor_property("r", 1.8)
    conn(wpos_z, "", mul_z, "A")
    conn(c_freq, "", mul_z, "B")

    add_scan = add_expr(mat, unreal.MaterialExpressionAdd, -560, 1380)
    conn(mul_z, "", add_scan, "A")
    conn(mul_t, "", add_scan, "B")

    sine_scan = add_expr(mat, unreal.MaterialExpressionSine, -420, 1380)
    conn(add_scan, "", sine_scan, "")
    # Remap [-1,1] -> [0.15, 1.0]
    bias_scan = add_expr(mat, unreal.MaterialExpressionConstantBiasScale, -280, 1380)
    bias_scan.set_editor_property("bias", 1.0)
    bias_scan.set_editor_property("scale", 0.45)
    conn(sine_scan, "", bias_scan, "")

    # Hologram color = Lerp(SecondaryEnergy, WhiteIllum, Fresnel) * scanline
    lerp_holo_col = add_expr(mat, unreal.MaterialExpressionLinearInterpolate, -280, 1020)
    conn(p_holo_sec, "", lerp_holo_col, "A")
    conn(p_holo_wht, "", lerp_holo_col, "B")
    conn(fres, "", lerp_holo_col, "Alpha")

    # Blend glass base color with holo tint when HologramAmount > 0
    lerp_final_col = add_expr(mat, unreal.MaterialExpressionLinearInterpolate, -40, -120)
    conn(lerp_col, "", lerp_final_col, "A")
    conn(p_holo_pri, "", lerp_final_col, "B")
    conn(p_holo, "", lerp_final_col, "Alpha")
    mel.connect_material_property(lerp_final_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Metallic = 0, Specular = 0.92, Roughness
    c_spec = add_expr(mat, unreal.MaterialExpressionConstant, -200, 220)
    c_spec.set_editor_property("r", 0.92)
    mel.connect_material_property(c_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(p_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Opacity = Lerp(BaseOpacity, EdgeOpacity, Fresnel)
    lerp_op = add_expr(mat, unreal.MaterialExpressionLinearInterpolate, -320, 140)
    conn(p_base_op, "", lerp_op, "A")
    conn(p_edge_op, "", lerp_op, "B")
    conn(fres, "", lerp_op, "Alpha")
    mel.connect_material_property(lerp_op, "", unreal.MaterialProperty.MP_OPACITY)

    # Refraction = Lerp(1.0, IOR, Clamp(Fresnel + 0.35))
    c_one = add_expr(mat, unreal.MaterialExpressionConstant, -460, 440)
    c_one.set_editor_property("r", 1.0)
    lerp_ior = add_expr(mat, unreal.MaterialExpressionLinearInterpolate, -200, 460)
    conn(c_one, "", lerp_ior, "A")
    conn(p_ior, "", lerp_ior, "B")
    conn(fres, "", lerp_ior, "Alpha")
    mel.connect_material_property(lerp_ior, "", unreal.MaterialProperty.MP_REFRACTION)

    # Emissive = Glass subtle edge rim + Hologram emission + Selection Highlight
    mul_rim_e = add_expr(mat, unreal.MaterialExpressionMultiply, -220, 620)
    conn(p_edge, "", mul_rim_e, "A")
    conn(fres, "", mul_rim_e, "B")
    c_ebase = add_expr(mat, unreal.MaterialExpressionConstant, -220, 720)
    c_ebase.set_editor_property("r", emit_base)
    mul_rim_s = add_expr(mat, unreal.MaterialExpressionMultiply, -60, 660)
    conn(mul_rim_e, "", mul_rim_s, "A")
    conn(c_ebase, "", mul_rim_s, "B")

    # Holo emissive
    mul_holo_scan = add_expr(mat, unreal.MaterialExpressionMultiply, -80, 1140)
    conn(lerp_holo_col, "", mul_holo_scan, "A")
    conn(bias_scan, "", mul_holo_scan, "B")
    mul_holo_amt = add_expr(mat, unreal.MaterialExpressionMultiply, 80, 1080)
    conn(mul_holo_scan, "", mul_holo_amt, "A")
    conn(p_holo, "", mul_holo_amt, "B")
    mul_holo_en = add_expr(mat, unreal.MaterialExpressionMultiply, 220, 1080)
    conn(mul_holo_amt, "", mul_holo_en, "A")
    conn(p_en_int, "", mul_holo_en, "B")
    c_hboost = add_expr(mat, unreal.MaterialExpressionConstant, 220, 1180)
    c_hboost.set_editor_property("r", 2.4)
    mul_holo_final = add_expr(mat, unreal.MaterialExpressionMultiply, 360, 1100)
    conn(mul_holo_en, "", mul_holo_final, "A")
    conn(c_hboost, "", mul_holo_final, "B")

    # Highlight emission (individual petal selection)
    mul_hl_col = add_expr(mat, unreal.MaterialExpressionMultiply, 140, 720)
    conn(p_holo_wht, "", mul_hl_col, "A")
    conn(p_hl, "", mul_hl_col, "B")
    c_hl_boost = add_expr(mat, unreal.MaterialExpressionConstant, 140, 820)
    c_hl_boost.set_editor_property("r", 2.2)
    mul_hl_final = add_expr(mat, unreal.MaterialExpressionMultiply, 300, 740)
    conn(mul_hl_col, "", mul_hl_final, "A")
    conn(c_hl_boost, "", mul_hl_final, "B")

    add_e1 = add_expr(mat, unreal.MaterialExpressionAdd, 460, 820)
    conn(mul_rim_s, "", add_e1, "A")
    conn(mul_holo_final, "", add_e1, "B")
    add_e2 = add_expr(mat, unreal.MaterialExpressionAdd, 600, 820)
    conn(add_e1, "", add_e2, "A")
    conn(mul_hl_final, "", add_e2, "B")
    mel.connect_material_property(add_e2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    eal.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


m_petal = build_glass_hologram_material("M_Ruby_Glass_Petal", "#560016", "#FFE3E8", "#C51D46", 0.48, 0.88, 0.04, emit_base=0.18)
m_stem = build_glass_hologram_material("M_Stem_Glass", "#172D23", "#C7D8C7", "#304E39", 0.62, 0.90, 0.08, emit_base=0.06)
m_leaf = build_glass_hologram_material("M_Leaf_Glass", "#172D23", "#C7D8C7", "#66866B", 0.56, 0.88, 0.06, emit_base=0.10)
m_edge = build_glass_hologram_material("M_Glass_Edge", "#F29AAE", "#FFE3E8", "#FFB5C4", 0.35, 0.92, 0.02, emit_base=0.35)

# Material Instances per Petal Ring (inner darker/richer, outer more transmissive)
ring_mi = {}
for rname, c_hex, i_hex, e_hex, b_op, e_op in [
    ("Central", "#560016", "#8F001F", "#FFB5C4", 0.72, 0.92),
    ("Inner",   "#6E001A", "#A81034", "#FFB5C4", 0.60, 0.90),
    ("Middle",  "#8F001F", "#C51D46", "#FFE3E8", 0.48, 0.86),
    ("Outer",   "#A41236", "#D6335C", "#FFE3E8", 0.38, 0.82),
]:
    mi_name = f"MI_Ruby_Petal_{rname}"
    mi_path = f"/Game/Materials/Instances/{mi_name}"
    if eal.does_asset_exist(mi_path):
        eal.delete_asset(mi_path)
    mi = MaterialInstanceTools.create("/Game/Materials/Instances", mi_name, m_petal)
    mel.set_material_instance_vector_parameter_value(mi, "CoreColor", hex_lin(c_hex))
    mel.set_material_instance_vector_parameter_value(mi, "InternalColor", hex_lin(i_hex))
    mel.set_material_instance_vector_parameter_value(mi, "EdgeColor", hex_lin(e_hex))
    mel.set_material_instance_scalar_parameter_value(mi, "BaseOpacity", b_op)
    mel.set_material_instance_scalar_parameter_value(mi, "EdgeOpacity", e_op)
    eal.save_asset(mi.get_path_name(), only_if_is_dirty=False)
    ring_mi[rname] = mi


# 5. M_Holographic_Energy: Illuminated pink-white platform & energy channels
m_energy = ensure_clean_mat("/Game/Materials", "M_Holographic_Energy")
m_energy.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
p_epri = mpc_param(m_energy, mpc, "EnergyPrimaryColor", True, -600, -100)
p_esec = mpc_param(m_energy, mpc, "EnergySecondaryColor", True, -600, 40)
p_ewht = mpc_param(m_energy, mpc, "WhiteIllumColor", True, -600, 180)
p_eint = mpc_param(m_energy, mpc, "EnergyIntensity", False, -600, 320)

fres_e = add_expr(m_energy, unreal.MaterialExpressionFresnel, -560, 460)
fres_e.set_editor_property("exponent", 2.0)
lerp_e = add_expr(m_energy, unreal.MaterialExpressionLinearInterpolate, -280, 60)
conn(p_ewht, "", lerp_e, "A")
conn(p_epri, "", lerp_e, "B")
conn(fres_e, "", lerp_e, "Alpha")

c_emul = add_expr(m_energy, unreal.MaterialExpressionConstant, -280, 260)
c_emul.set_editor_property("r", 4.5)
mul_e1 = add_expr(m_energy, unreal.MaterialExpressionMultiply, -80, 160)
conn(lerp_e, "", mul_e1, "A")
conn(c_emul, "", mul_e1, "B")
mul_e2 = add_expr(m_energy, unreal.MaterialExpressionMultiply, 100, 180)
conn(mul_e1, "", mul_e2, "A")
conn(p_eint, "", mul_e2, "B")

mel.connect_material_property(p_esec, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(mul_e2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m_energy)
eal.save_asset(m_energy.get_path_name(), only_if_is_dirty=False)


# 6. M_Platform_Glass: Polished obsidian black mirror glass (#111218) for PlanarReflection
m_pglass = ensure_clean_mat("/Game/Materials", "M_Platform_Glass")
m_pglass.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
c_pcol = add_expr(m_pglass, unreal.MaterialExpressionConstant3Vector, -360, -100)
c_pcol.set_editor_property("constant", hex_lin("#111218"))
c_pmet = add_expr(m_pglass, unreal.MaterialExpressionConstant, -360, 60)
c_pmet.set_editor_property("r", 0.04)
c_pspec = add_expr(m_pglass, unreal.MaterialExpressionConstant, -360, 150)
c_pspec.set_editor_property("r", 1.0)
c_progh = add_expr(m_pglass, unreal.MaterialExpressionConstant, -360, 240)
c_progh.set_editor_property("r", 0.015)

mel.connect_material_property(c_pcol, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(c_pmet, "", unreal.MaterialProperty.MP_METALLIC)
mel.connect_material_property(c_pspec, "", unreal.MaterialProperty.MP_SPECULAR)
mel.connect_material_property(c_progh, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(m_pglass)
eal.save_asset(m_pglass.get_path_name(), only_if_is_dirty=False)


# 7. M_Platform_Metal: Brushed dark titanium / black chrome (#77747D edge highlights)
m_pmetal = ensure_clean_mat("/Game/Materials", "M_Platform_Metal")
m_pmetal.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
c_mdark = add_expr(m_pmetal, unreal.MaterialExpressionConstant3Vector, -520, -140)
c_mdark.set_editor_property("constant", hex_lin("#1A1B22"))
c_medge = add_expr(m_pmetal, unreal.MaterialExpressionConstant3Vector, -520, 20)
c_medge.set_editor_property("constant", hex_lin("#77747D"))
fres_m = add_expr(m_pmetal, unreal.MaterialExpressionFresnel, -520, 180)
fres_m.set_editor_property("exponent", 3.5)
lerp_m = add_expr(m_pmetal, unreal.MaterialExpressionLinearInterpolate, -240, -40)
conn(c_mdark, "", lerp_m, "A")
conn(c_medge, "", lerp_m, "B")
conn(fres_m, "", lerp_m, "Alpha")

c_mmet = add_expr(m_pmetal, unreal.MaterialExpressionConstant, -240, 140)
c_mmet.set_editor_property("r", 1.0)
c_mrogh = add_expr(m_pmetal, unreal.MaterialExpressionConstant, -240, 230)
c_mrogh.set_editor_property("r", 0.18)

mel.connect_material_property(lerp_m, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(c_mmet, "", unreal.MaterialProperty.MP_METALLIC)
mel.connect_material_property(c_mrogh, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(m_pmetal)
eal.save_asset(m_pmetal.get_path_name(), only_if_is_dirty=False)


# 8. Niagara Particle Additive Glow Sprite Material (M_Rose_ParticleGlow)
m_part = ensure_clean_mat("/Game/Materials", "M_Rose_ParticleGlow")
m_part.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m_part.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m_part.set_editor_property("used_with_niagara_sprites", True)

p_col = add_expr(m_part, unreal.MaterialExpressionParticleColor, -520, -140)
tc = add_expr(m_part, unreal.MaterialExpressionTextureCoordinate, -760, 80)
c_half = add_expr(m_part, unreal.MaterialExpressionConstant2Vector, -760, 200)
c_half.set_editor_property("r", 0.5)
c_half.set_editor_property("g", 0.5)
dist = add_expr(m_part, unreal.MaterialExpressionDistance, -560, 120)
conn(tc, "", dist, "A")
conn(c_half, "", dist, "B")
mul_r = add_expr(m_part, unreal.MaterialExpressionMultiply, -400, 120)
c_two = add_expr(m_part, unreal.MaterialExpressionConstant, -560, 240)
c_two.set_editor_property("r", 2.0)
conn(dist, "", mul_r, "A")
conn(c_two, "", mul_r, "B")
om = add_expr(m_part, unreal.MaterialExpressionOneMinus, -240, 120)
conn(mul_r, "", om, "")
clmp = add_expr(m_part, unreal.MaterialExpressionClamp, -100, 120)
conn(om, "", clmp, "")
pwr = add_expr(m_part, unreal.MaterialExpressionPower, 40, 120)
c_p2 = add_expr(m_part, unreal.MaterialExpressionConstant, -100, 240)
c_p2.set_editor_property("r", 2.4)
conn(clmp, "", pwr, "Base")
conn(c_p2, "", pwr, "Exp")

mul_pem = add_expr(m_part, unreal.MaterialExpressionMultiply, 200, -40)
conn(p_col, "RGB", mul_pem, "A")
conn(pwr, "", mul_pem, "B")

mul_pop = add_expr(m_part, unreal.MaterialExpressionMultiply, 200, 120)
conn(p_col, "A", mul_pop, "A")
conn(pwr, "", mul_pop, "B")

mel.connect_material_property(mul_pem, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.connect_material_property(mul_pop, "", unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(m_part)
eal.save_asset(m_part.get_path_name(), only_if_is_dirty=False)


# 9. Assign Materials to Imported StaticMeshes if already imported
sm_plat = unreal.load_asset("/Game/Meshes/Platform/SM_CircularPlatform")
if sm_plat:
    slots = StaticMeshTools.get_material_slots(sm_plat)
    for s in slots:
        sl = s.lower()
        if "platform_glass" in sl:
            StaticMeshTools.set_material(sm_plat, s, m_pglass)
        elif "platform_metal" in sl:
            StaticMeshTools.set_material(sm_plat, s, m_pmetal)
        elif "glass_edge" in sl:
            StaticMeshTools.set_material(sm_plat, s, m_edge)
        elif "holographic_energy" in sl:
            StaticMeshTools.set_material(sm_plat, s, m_energy)
    eal.save_asset(sm_plat.get_path_name(), only_if_is_dirty=False)

sm_stem = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_Stem")
if sm_stem:
    for s in StaticMeshTools.get_material_slots(sm_stem):
        if "ruby" in s.lower() or "petal" in s.lower():
            StaticMeshTools.set_material(sm_stem, s, ring_mi["Central"])
        else:
            StaticMeshTools.set_material(sm_stem, s, m_stem)
    eal.save_asset(sm_stem.get_path_name(), only_if_is_dirty=False)

sm_leaves = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_Leaves")
if sm_leaves:
    for s in StaticMeshTools.get_material_slots(sm_leaves):
        StaticMeshTools.set_material(sm_leaves, s, m_leaf)
    eal.save_asset(sm_leaves.get_path_name(), only_if_is_dirty=False)

for p_asset_path in eal.list_assets("/Game/Meshes/Rose/Petals", recursive=False):
    pmesh = unreal.load_asset(p_asset_path)
    if pmesh:
        pname = pmesh.get_name()
        rtag = pname.split("_")[-1]
        mi_target = ring_mi.get(rtag, m_petal)
        for s in StaticMeshTools.get_material_slots(pmesh):
            StaticMeshTools.set_material(pmesh, s, mi_target)
        eal.save_asset(pmesh.get_path_name(), only_if_is_dirty=False)

print("PHASE6_MATERIALS_OK")
