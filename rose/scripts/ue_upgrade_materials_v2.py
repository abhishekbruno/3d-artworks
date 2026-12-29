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


def rebuild_mat_graph(folder, name):
    """Recreate material cleanly when ThinTranslucent output might be orphaned, avoiding duplicate custom output nodes."""
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        mat = unreal.load_asset(path)
        try:
            # Remove all expressions via MaterialEditingLibrary; if any ThinTranslucentMaterialOutput remains, delete & recreate
            safe_set(mat, "shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
            mel.delete_all_material_expressions(mat)
            # Force clean recreation for glass materials to guarantee 0 orphaned custom output nodes
            if name in ("M_Ruby_Glass_Petal", "M_Stem_Glass", "M_Leaf_Glass", "M_Glass_Edge"):
                eal.delete_asset(path)
                mat = MaterialTools.create_material(folder, name)
        except Exception:
            eal.delete_asset(path)
            mat = MaterialTools.create_material(folder, name)
    else:
        mat = MaterialTools.create_material(folder, name)
    return mat


def expr(mat, cls, x, y):
    return mel.create_material_expression(mat, cls, node_pos_x=x, node_pos_y=y)


def scalar_param(mat, name, default, x, y):
    e = expr(mat, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", float(default))
    return e


def vector_param(mat, name, hex_col, x, y):
    e = expr(mat, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", hex_lin(hex_col))
    return e


def const1(mat, val, x, y):
    e = expr(mat, unreal.MaterialExpressionConstant, x, y)
    e.set_editor_property("r", float(val))
    return e


def const3(mat, hex_col, x, y):
    e = expr(mat, unreal.MaterialExpressionConstant3Vector, x, y)
    e.set_editor_property("constant", hex_lin(hex_col))
    return e


def mpc_param(mat, mpc, param_name, x, y):
    e = expr(mat, unreal.MaterialExpressionCollectionParameter, x, y)
    e.set_editor_property("collection", mpc)
    e.set_editor_property("parameter_name", param_name)
    return e


def mpc_vec3(mat, mpc, param_name, x, y):
    """Mask MPC vector parameter from float4 to float3 so arithmetic with VectorParameter/Constant3Vector compiles on SM6."""
    e = mpc_param(mat, mpc, param_name, x - 160, y)
    m = expr(mat, unreal.MaterialExpressionComponentMask, x, y)
    m.set_editor_property("r", True)
    m.set_editor_property("g", True)
    m.set_editor_property("b", True)
    m.set_editor_property("a", False)
    conn(e, "", m, "")
    return m


def conn(src, out_pin, dst, in_pin):
    mel.connect_material_expressions(src, out_pin, dst, in_pin)


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception as ex:
        print(f"WARN_PROP {prop}: {ex}")
        return False


def main():
    # Ensure MPC_RoseState exists and has expected params
    mpc_path = "/Game/Materials/MPC_RoseState"
    mpc = unreal.load_asset(mpc_path)
    if mpc is None:
        mpc = MaterialTools.create_parameter_collection("/Game/Materials", "MPC_RoseState")
        scalars = unreal.Array(unreal.CollectionScalarParameter)
        for pname, val in [("HologramAmount", 0.0), ("EnergyIntensity", 1.0), ("ScanlineSpeed", 0.8), ("ScanlineDensity", 0.55), ("GlassIOR", 1.52)]:
            sp = unreal.CollectionScalarParameter()
            sp.set_editor_property("parameter_name", pname)
            sp.set_editor_property("default_value", val)
            scalars.append(sp)
        mpc.set_editor_property("scalar_parameters", scalars)
        vectors = unreal.Array(unreal.CollectionVectorParameter)
        for pname, hcol in [("EnergyPrimaryColor", "#F6A3C0"), ("EnergySecondaryColor", "#E34C77"), ("WhiteIllumColor", "#FFF2F5")]:
            vp = unreal.CollectionVectorParameter()
            vp.set_editor_property("parameter_name", pname)
            vp.set_editor_property("default_value", hex_lin(hcol))
            vectors.append(vp)
        mpc.set_editor_property("vector_parameters", vectors)
        eal.save_asset(mpc.get_path_name(), only_if_is_dirty=False)

    # Check if Thin Translucent Shading Model exists in this UE 5.8 build
    thin_enum = getattr(unreal.MaterialShadingModel, "MSM_THIN_TRANSLUCENT", None)
    thin_out_cls = getattr(unreal, "MaterialExpressionThinTranslucentMaterialOutput", None)
    use_thin = (thin_enum is not None and thin_out_cls is not None)
    print(f"THIN_TRANSLUCENT_AVAILABLE={use_thin}")

    def build_crystal_glass_mat(name, core_hex, int_hex, edge_hex, trans_hex, base_op, edge_op, rough, emit_rim):
        mat = rebuild_mat_graph("/Game/Materials", name)
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        if use_thin:
            mat.set_editor_property("shading_model", thin_enum)
        tlm = getattr(unreal.TranslucencyLightingMode, "TLM_SURFACE_PER_PIXEL_LIGHTING", None) or getattr(unreal.TranslucencyLightingMode, "TLM_SURFACE", None)
        if tlm is not None:
            safe_set(mat, "translucency_lighting_mode", tlm)
        mat.set_editor_property("two_sided", True)
        safe_set(mat, "allow_front_layer_translucency", True)
        rm = getattr(unreal, "RefractionMode", None)
        if rm is not None and hasattr(rm, "RM_INDEX_OF_REFRACTION"):
            safe_set(mat, "refraction_method", rm.RM_INDEX_OF_REFRACTION)

        p_core = vector_param(mat, "CoreColor", core_hex, -1000, -420)
        p_int = vector_param(mat, "InternalColor", int_hex, -1000, -250)
        p_edge = vector_param(mat, "EdgeColor", edge_hex, -1000, -80)
        p_trans = vector_param(mat, "TransmissionColor", trans_hex, -1000, 100)
        p_base_op = scalar_param(mat, "BaseOpacity", base_op, -760, 260)
        p_edge_op = scalar_param(mat, "EdgeOpacity", edge_op, -760, 360)
        p_ior = scalar_param(mat, "RefractionIOR", 1.52, -760, 520)
        p_rough = scalar_param(mat, "RoughnessVal", rough, -460, 400)

        # CustomPrimitiveData[0] for zero-MID per-petal highlight
        cpd = expr(mat, unreal.MaterialExpressionPerInstanceCustomData, -760, 680) if False else None
        p_cpd = expr(mat, unreal.MaterialExpressionCustomPrimitiveData, -760, 680) if hasattr(unreal, "MaterialExpressionCustomPrimitiveData") else None
        if p_cpd is not None:
            p_cpd.set_editor_property("primitive_data_index", 0)
            hl_src = p_cpd
        else:
            hl_src = scalar_param(mat, "HighlightAmount", 0.0, -760, 680)

        p_holo = mpc_param(mat, mpc, "HologramAmount", -1000, 820)
        p_en_int = mpc_param(mat, mpc, "EnergyIntensity", -1000, 920)
        p_holo_pri = mpc_vec3(mat, mpc, "EnergyPrimaryColor", -1000, 1020)
        p_holo_sec = mpc_vec3(mat, mpc, "EnergySecondaryColor", -1000, 1140)
        p_holo_wht = mpc_vec3(mat, mpc, "WhiteIllumColor", -1000, 1260)

        fres = expr(mat, unreal.MaterialExpressionFresnel, -680, -140)
        fres.set_editor_property("exponent", 3.4)
        fres.set_editor_property("base_reflect_fraction", 0.045)

        tc = expr(mat, unreal.MaterialExpressionTextureCoordinate, -1040, -580)
        mask_v = expr(mat, unreal.MaterialExpressionComponentMask, -840, -580)
        mask_v.set_editor_property("r", False)
        mask_v.set_editor_property("g", True)
        conn(tc, "", mask_v, "")

        # Depth gradient: base rich crimson -> mid ruby -> grazing crystal rim
        lerp_d = expr(mat, unreal.MaterialExpressionLinearInterpolate, -560, -340)
        conn(p_core, "", lerp_d, "A")
        conn(p_int, "", lerp_d, "B")
        conn(mask_v, "", lerp_d, "Alpha")

        lerp_base = expr(mat, unreal.MaterialExpressionLinearInterpolate, -300, -220)
        conn(lerp_d, "", lerp_base, "A")
        conn(p_edge, "", lerp_base, "B")
        conn(fres, "", lerp_base, "Alpha")

        # Keep BaseColor low-reflection-contamination in glass mode so speculars stay crisp white-pink!
        lerp_holo_bc = expr(mat, unreal.MaterialExpressionLinearInterpolate, -60, -180)
        conn(lerp_base, "", lerp_holo_bc, "A")
        conn(p_holo_pri, "", lerp_holo_bc, "B")
        conn(p_holo, "", lerp_holo_bc, "Alpha")
        mel.connect_material_property(lerp_holo_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

        c_met = const1(mat, 0.0, -240, 210)
        mel.connect_material_property(c_met, "", unreal.MaterialProperty.MP_METALLIC)
        c_spec = const1(mat, 0.72, -240, 290)
        mel.connect_material_property(c_spec, "", unreal.MaterialProperty.MP_SPECULAR)
        mel.connect_material_property(p_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

        # Opacity: crisp transparent interior, glossy solid Fresnel crystal edge
        lerp_op = expr(mat, unreal.MaterialExpressionLinearInterpolate, -340, 280)
        conn(p_base_op, "", lerp_op, "A")
        conn(p_edge_op, "", lerp_op, "B")
        conn(fres, "", lerp_op, "Alpha")
        mel.connect_material_property(lerp_op, "", unreal.MaterialProperty.MP_OPACITY)

        # Physical Thin Translucent transmittance color (absorbs green/blue cleanly while transmitting ruby!)
        if use_thin:
            lerp_tc = expr(mat, unreal.MaterialExpressionLinearInterpolate, -340, 80)
            conn(p_trans, "", lerp_tc, "A")
            conn(p_edge, "", lerp_tc, "B")
            conn(mask_v, "", lerp_tc, "Alpha")
            thin_out = expr(mat, thin_out_cls, 220, 80)
            conn(lerp_tc, "", thin_out, "")

        # Refraction (subtle IOR 1.52 shift toward edges to avoid harsh distortion)
        c_one = const1(mat, 1.0, -480, 480)
        lerp_ior = expr(mat, unreal.MaterialExpressionLinearInterpolate, -200, 500)
        conn(c_one, "", lerp_ior, "A")
        conn(p_ior, "", lerp_ior, "B")
        conn(fres, "", lerp_ior, "Alpha")
        mel.connect_material_property(lerp_ior, "", unreal.MaterialProperty.MP_REFRACTION)

        # 3D Hologram scanlines along WorldPosition.Z
        wpos = expr(mat, unreal.MaterialExpressionWorldPosition, -1100, 1400)
        wpos_z = expr(mat, unreal.MaterialExpressionComponentMask, -900, 1400)
        wpos_z.set_editor_property("r", False); wpos_z.set_editor_property("g", False); wpos_z.set_editor_property("b", True)
        conn(wpos, "", wpos_z, "")
        tm = expr(mat, unreal.MaterialExpressionTime, -1100, 1520)
        c_spd = const1(mat, 0.75, -1100, 1600)
        mul_t = expr(mat, unreal.MaterialExpressionMultiply, -900, 1520)
        conn(tm, "", mul_t, "A"); conn(c_spd, "", mul_t, "B")
        c_frq = const1(mat, 0.50, -900, 1440)
        mul_z = expr(mat, unreal.MaterialExpressionMultiply, -720, 1400)
        conn(wpos_z, "", mul_z, "A"); conn(c_frq, "", mul_z, "B")
        add_s = expr(mat, unreal.MaterialExpressionAdd, -560, 1440)
        conn(mul_z, "", add_s, "A"); conn(mul_t, "", add_s, "B")
        sin_s = expr(mat, unreal.MaterialExpressionSine, -420, 1440)
        conn(add_s, "", sin_s, "")
        bs_s = expr(mat, unreal.MaterialExpressionConstantBiasScale, -280, 1440)
        bs_s.set_editor_property("bias", 1.25); bs_s.set_editor_property("scale", 0.45)
        conn(sin_s, "", bs_s, "")

        # Emissive: very delicate crystal rim sheen in glass mode (NOT milky plastic!), rich luminous 3D hologram in holo mode
        mul_rim = expr(mat, unreal.MaterialExpressionMultiply, -200, 620)
        conn(p_edge, "", mul_rim, "A"); conn(fres, "", mul_rim, "B")
        c_eb = const1(mat, emit_rim, -200, 720)
        mul_rim_s = expr(mat, unreal.MaterialExpressionMultiply, -40, 640)
        conn(mul_rim, "", mul_rim_s, "A"); conn(c_eb, "", mul_rim_s, "B")

        # Subtle internal red transmission glow so heart glows like backlit ruby crystal
        mul_int_g = expr(mat, unreal.MaterialExpressionMultiply, -200, 820)
        conn(p_int, "", mul_int_g, "A"); conn(mask_v, "", mul_int_g, "B")
        c_ig = const1(mat, 0.05 if "Petal" in name else 0.02, -200, 900)
        mul_int_s = expr(mat, unreal.MaterialExpressionMultiply, -40, 820)
        conn(mul_int_g, "", mul_int_s, "A"); conn(c_ig, "", mul_int_s, "B")

        lerp_hc = expr(mat, unreal.MaterialExpressionLinearInterpolate, -280, 1080)
        conn(p_holo_sec, "", lerp_hc, "A"); conn(p_holo_wht, "", lerp_hc, "B"); conn(fres, "", lerp_hc, "Alpha")
        mul_h1 = expr(mat, unreal.MaterialExpressionMultiply, -80, 1140)
        conn(lerp_hc, "", mul_h1, "A"); conn(bs_s, "", mul_h1, "B")
        mul_h2 = expr(mat, unreal.MaterialExpressionMultiply, 80, 1100)
        conn(mul_h1, "", mul_h2, "A"); conn(p_holo, "", mul_h2, "B")
        mul_h3 = expr(mat, unreal.MaterialExpressionMultiply, 220, 1100)
        conn(mul_h2, "", mul_h3, "A"); conn(p_en_int, "", mul_h3, "B")
        c_hb = const1(mat, 2.8, 220, 1200)
        mul_h4 = expr(mat, unreal.MaterialExpressionMultiply, 360, 1120)
        conn(mul_h3, "", mul_h4, "A"); conn(c_hb, "", mul_h4, "B")

        # Per-petal selection highlight
        mul_hl1 = expr(mat, unreal.MaterialExpressionMultiply, 140, 720)
        conn(p_holo_wht, "", mul_hl1, "A"); conn(hl_src, "", mul_hl1, "B")
        c_hlb = const1(mat, 2.6, 140, 820)
        mul_hl2 = expr(mat, unreal.MaterialExpressionMultiply, 280, 740)
        conn(mul_hl1, "", mul_hl2, "A"); conn(c_hlb, "", mul_hl2, "B")

        add1 = expr(mat, unreal.MaterialExpressionAdd, 420, 680)
        conn(mul_rim_s, "", add1, "A"); conn(mul_int_s, "", add1, "B")
        add2 = expr(mat, unreal.MaterialExpressionAdd, 540, 780)
        conn(add1, "", add2, "A"); conn(mul_h4, "", add2, "B")
        add3 = expr(mat, unreal.MaterialExpressionAdd, 680, 780)
        conn(add2, "", add3, "A"); conn(mul_hl2, "", add3, "B")
        mel.connect_material_property(add3, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        mel.recompile_material(mat)
        n_expr = mel.get_num_material_expressions(mat)
        print(f"MAT_COMPILED {name} thin={use_thin} exprs={n_expr}")
        eal.save_asset(mat.get_path_name(), only_if_is_dirty=False)
        return mat

    # 1-4. Crystal Glass Materials (Deep transparent ruby crystal & emerald botanical glass!)
    m_petal = build_crystal_glass_mat("M_Ruby_Glass_Petal", "#2E000A", "#8F001F", "#FFE3E8", "#78001A", 0.42, 0.90, 0.030, emit_rim=0.18)
    m_stem = build_crystal_glass_mat("M_Stem_Glass", "#0E1F16", "#26422F", "#C7D8C7", "#1F3B29", 0.56, 0.90, 0.052, emit_rim=0.08)
    m_leaf = build_crystal_glass_mat("M_Leaf_Glass", "#12261B", "#4B6E52", "#D8E8D8", "#3B5E44", 0.48, 0.88, 0.042, emit_rim=0.10)
    m_edge = build_crystal_glass_mat("M_Glass_Edge", "#F29AAE", "#FFE3E8", "#FFFFFF", "#FFB5C4", 0.22, 0.95, 0.018, emit_rim=0.35)

    # Ring Material Instances (inner deep crimson #30000A, outer luminous ruby #A81034)
    ring_mi = {}
    for rname, c_h, i_h, e_h, t_h, b_op, e_op, rough in [
        ("Central", "#240008", "#5E0016", "#FFB5C4", "#4A0012", 0.56, 0.92, 0.035),
        ("Inner",   "#38000D", "#7A001C", "#FFC2D1", "#680018", 0.48, 0.90, 0.032),
        ("Middle",  "#560016", "#9E0F32", "#FFE3E8", "#880828", 0.38, 0.88, 0.028),
        ("Outer",   "#6E0822", "#C01840", "#FFF0F4", "#A41236", 0.30, 0.85, 0.025),
    ]:
        mi_path = f"/Game/Materials/Instances/MI_Ruby_Petal_{rname}"
        if eal.does_asset_exist(mi_path):
            mi = unreal.load_asset(mi_path)
            mi.set_editor_property("parent", m_petal)
        else:
            mi = MaterialInstanceTools.create("/Game/Materials/Instances", f"MI_Ruby_Petal_{rname}", m_petal)
        mel.set_material_instance_vector_parameter_value(mi, "CoreColor", hex_lin(c_h))
        mel.set_material_instance_vector_parameter_value(mi, "InternalColor", hex_lin(i_h))
        mel.set_material_instance_vector_parameter_value(mi, "EdgeColor", hex_lin(e_h))
        mel.set_material_instance_vector_parameter_value(mi, "TransmissionColor", hex_lin(t_h))
        mel.set_material_instance_scalar_parameter_value(mi, "BaseOpacity", b_op)
        mel.set_material_instance_scalar_parameter_value(mi, "EdgeOpacity", e_op)
        mel.set_material_instance_scalar_parameter_value(mi, "RoughnessVal", rough)
        eal.save_asset(mi.get_path_name(), only_if_is_dirty=False)
        ring_mi[rname] = mi

    # 5. M_Platform_Glass: True glossy obsidian black mirror (#111218) + subtle rose-pink caustics!
    m_pg = rebuild_mat_graph("/Game/Materials", "M_Platform_Glass")
    m_pg.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    c_pg_col = expr(m_pg, unreal.MaterialExpressionConstant3Vector, -420, -240)
    c_pg_col.set_editor_property("constant", unreal.LinearColor(0.028, 0.024, 0.032, 1.0))
    c_pg_met = const1(m_pg, 0.88, -420, -80)
    c_pg_spec = const1(m_pg, 1.0, -420, 0)
    c_pg_rough = const1(m_pg, 0.014, -420, 80)

    # Procedural caustic petals/ripples centered at (0,0) in world XY beneath the floating stem
    wp = expr(m_pg, unreal.MaterialExpressionWorldPosition, -1180, 320)
    wp_xy = expr(m_pg, unreal.MaterialExpressionComponentMask, -980, 320)
    wp_xy.set_editor_property("r", True); wp_xy.set_editor_property("g", True); wp_xy.set_editor_property("b", False)
    conn(wp, "", wp_xy, "")
    c_zero2 = expr(m_pg, unreal.MaterialExpressionConstant2Vector, -980, 440)
    c_zero2.set_editor_property("r", 0.0); c_zero2.set_editor_property("g", 0.0)
    dist_c = expr(m_pg, unreal.MaterialExpressionDistance, -780, 320)
    conn(wp_xy, "", dist_c, "A"); conn(c_zero2, "", dist_c, "B")

    # Normalize radius to 0..1 across 44 cm
    div_r = expr(m_pg, unreal.MaterialExpressionDivide, -620, 320)
    c_rad = const1(m_pg, 44.0, -780, 440)
    conn(dist_c, "", div_r, "A"); conn(c_rad, "", div_r, "B")
    om_r = expr(m_pg, unreal.MaterialExpressionOneMinus, -460, 320)
    conn(div_r, "", om_r, "")
    cl_r = expr(m_pg, unreal.MaterialExpressionClamp, -320, 320)
    conn(om_r, "", cl_r, "")
    pw_r = expr(m_pg, unreal.MaterialExpressionPower, -180, 320)
    conn(cl_r, "", pw_r, "Base"); conn(const1(m_pg, 2.2, -320, 420), "", pw_r, "Exp")

    # Radial ripple waves expanding gently with time
    tm_p = expr(m_pg, unreal.MaterialExpressionTime, -980, 560)
    mul_rp = expr(m_pg, unreal.MaterialExpressionMultiply, -620, 520)
    conn(dist_c, "", mul_rp, "A"); conn(const1(m_pg, 0.38, -780, 540), "", mul_rp, "B")
    mul_tp = expr(m_pg, unreal.MaterialExpressionMultiply, -780, 620)
    conn(tm_p, "", mul_tp, "A"); conn(const1(m_pg, -1.6, -980, 640), "", mul_tp, "B")
    add_rp = expr(m_pg, unreal.MaterialExpressionAdd, -460, 540)
    conn(mul_rp, "", add_rp, "A"); conn(mul_tp, "", add_rp, "B")
    sin_rp = expr(m_pg, unreal.MaterialExpressionSine, -320, 540)
    conn(add_rp, "", sin_rp, "")
    bs_rp = expr(m_pg, unreal.MaterialExpressionConstantBiasScale, -180, 540)
    bs_rp.set_editor_property("bias", 1.15); bs_rp.set_editor_property("scale", 0.45)
    conn(sin_rp, "", bs_rp, "")
    pw_rp = expr(m_pg, unreal.MaterialExpressionPower, -40, 540)
    conn(bs_rp, "", pw_rp, "Base"); conn(const1(m_pg, 2.4, -180, 640), "", pw_rp, "Exp")

    mul_cmask = expr(m_pg, unreal.MaterialExpressionMultiply, 100, 400)
    conn(pw_r, "", mul_cmask, "A"); conn(pw_rp, "", mul_cmask, "B")
    p_en_p = mpc_param(m_pg, mpc, "EnergyIntensity", -40, 680)
    mul_cint = expr(m_pg, unreal.MaterialExpressionMultiply, 240, 420)
    conn(mul_cmask, "", mul_cint, "A"); conn(p_en_p, "", mul_cint, "B")
    c_cglow = const3(m_pg, "#F29AAE", 100, 260)
    mul_cem = expr(m_pg, unreal.MaterialExpressionMultiply, 380, 360)
    conn(c_cglow, "", mul_cem, "A"); conn(mul_cint, "", mul_cem, "B")
    mul_cboost = expr(m_pg, unreal.MaterialExpressionMultiply, 520, 360)
    conn(mul_cem, "", mul_cboost, "A"); conn(const1(m_pg, 0.52, 380, 460), "", mul_cboost, "B")

    mel.connect_material_property(c_pg_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c_pg_met, "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(c_pg_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(c_pg_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(mul_cboost, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m_pg)
    eal.save_asset(m_pg.get_path_name(), only_if_is_dirty=False)

    # 6. M_Platform_Metal: Brushed dark titanium with crisp metallic edges (#77747D)
    m_pm = rebuild_mat_graph("/Game/Materials", "M_Platform_Metal")
    m_pm.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    c_md = const3(m_pm, "#1A1B22", -520, -140)
    c_me = const3(m_pm, "#77747D", -520, 20)
    fr_m = expr(m_pm, unreal.MaterialExpressionFresnel, -520, 180)
    fr_m.set_editor_property("exponent", 2.4)
    lr_m = expr(m_pm, unreal.MaterialExpressionLinearInterpolate, -240, -40)
    conn(c_md, "", lr_m, "A"); conn(c_me, "", lr_m, "B"); conn(fr_m, "", lr_m, "Alpha")
    mel.connect_material_property(lr_m, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(const1(m_pm, 0.94, -240, 140), "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(const1(m_pm, 0.16, -240, 220), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m_pm)
    eal.save_asset(m_pm.get_path_name(), only_if_is_dirty=False)

    # 7. M_Rose_ParticleGlow: Bright crisp pinpoint/star glow for Niagara sprites!
    m_pt = rebuild_mat_graph("/Game/Materials", "M_Rose_ParticleGlow")
    m_pt.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m_pt.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m_pt.set_editor_property("used_with_niagara_sprites", True)
    pc = expr(m_pt, unreal.MaterialExpressionParticleColor, -520, -140)
    tc = expr(m_pt, unreal.MaterialExpressionTextureCoordinate, -780, 80)
    ch = expr(m_pt, unreal.MaterialExpressionConstant2Vector, -780, 200)
    ch.set_editor_property("r", 0.5); ch.set_editor_property("g", 0.5)
    dst = expr(m_pt, unreal.MaterialExpressionDistance, -580, 120)
    conn(tc, "", dst, "A"); conn(ch, "", dst, "B")
    m2 = expr(m_pt, unreal.MaterialExpressionMultiply, -420, 120)
    conn(dst, "", m2, "A"); conn(const1(m_pt, 2.0, -580, 240), "", m2, "B")
    om = expr(m_pt, unreal.MaterialExpressionOneMinus, -260, 120)
    conn(m2, "", om, "")
    cl = expr(m_pt, unreal.MaterialExpressionClamp, -120, 120)
    conn(om, "", cl, "")
    pw = expr(m_pt, unreal.MaterialExpressionPower, 20, 120)
    conn(cl, "", pw, "Base"); conn(const1(m_pt, 3.0, -120, 240), "", pw, "Exp")
    me1 = expr(m_pt, unreal.MaterialExpressionMultiply, 180, -40)
    conn(pc, "RGB", me1, "A"); conn(pw, "", me1, "B")
    me2 = expr(m_pt, unreal.MaterialExpressionMultiply, 340, -40)
    conn(me1, "", me2, "A"); conn(const1(m_pt, 14.0, 180, 80), "", me2, "B")
    mo = expr(m_pt, unreal.MaterialExpressionMultiply, 180, 180)
    conn(pc, "A", mo, "A"); conn(pw, "", mo, "B")
    mel.connect_material_property(me2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(mo, "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(m_pt)
    eal.save_asset(m_pt.get_path_name(), only_if_is_dirty=False)

    # 8. Re-assign materials to all imported v2 StaticMeshes
    m_energy = unreal.load_asset("/Game/Materials/M_Holographic_Energy")
    sm_plat = unreal.load_asset("/Game/Meshes/Platform/SM_CircularPlatform")
    if sm_plat:
        for s in StaticMeshTools.get_material_slots(sm_plat):
            sl = s.lower()
            if "platform_glass" in sl: StaticMeshTools.set_material(sm_plat, s, m_pg)
            elif "platform_metal" in sl: StaticMeshTools.set_material(sm_plat, s, m_pm)
            elif "glass_edge" in sl: StaticMeshTools.set_material(sm_plat, s, m_edge)
            elif "holographic_energy" in sl and m_energy: StaticMeshTools.set_material(sm_plat, s, m_energy)
        eal.save_asset(sm_plat.get_path_name(), only_if_is_dirty=False)

    sm_stem = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_Stem")
    if sm_stem:
        for s in StaticMeshTools.get_material_slots(sm_stem):
            StaticMeshTools.set_material(sm_stem, s, m_stem)
        eal.save_asset(sm_stem.get_path_name(), only_if_is_dirty=False)

    sm_leaves = unreal.load_asset("/Game/Meshes/Rose/SM_Rose_Leaves")
    if sm_leaves:
        for s in StaticMeshTools.get_material_slots(sm_leaves):
            StaticMeshTools.set_material(sm_leaves, s, m_leaf)
        eal.save_asset(sm_leaves.get_path_name(), only_if_is_dirty=False)

    for p_path in eal.list_assets("/Game/Meshes/Rose/Petals", recursive=False):
        pmesh = unreal.load_asset(p_path)
        if pmesh:
            rtag = pmesh.get_name().split("_")[-1]
            target_mi = ring_mi.get(rtag, m_petal)
            for s in StaticMeshTools.get_material_slots(pmesh):
                StaticMeshTools.set_material(pmesh, s, target_mi)
            eal.save_asset(pmesh.get_path_name(), only_if_is_dirty=False)

    print(f"UPGRADE_MATERIALS_V2_OK | THIN_TRANSLUCENT={use_thin}")


if __name__ == "__main__":
    main()
