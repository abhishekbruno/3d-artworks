import os
import sys
import unreal

SCRIPTS = r"D:\art work\rose\scripts"
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def hex_lin(h):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(lin(r), lin(g), lin(b), 1.0)


def update_mat_params(path, vec_map=None, scal_map=None):
    mat = unreal.load_asset(path)
    if not mat:
        print(f"MISSING_MAT={path}")
        return
    vec_map = vec_map or {}
    scal_map = scal_map or {}
    n = mel.get_num_material_expressions(mat)
    # Iterate expressions cleanly using MaterialTools or editor_only_data
    changed = 0
    for i in range(n):
        e = mel.get_material_expression_by_index(mat, i) if hasattr(mel, "get_material_expression_by_index") else None
        if e is None:
            break
        if isinstance(e, unreal.MaterialExpressionVectorParameter):
            pn = str(e.get_editor_property("parameter_name"))
            if pn in vec_map:
                e.set_editor_property("default_value", vec_map[pn])
                changed += 1
        elif isinstance(e, unreal.MaterialExpressionScalarParameter):
            pn = str(e.get_editor_property("parameter_name"))
            if pn in scal_map:
                e.set_editor_property("default_value", float(scal_map[pn]))
                changed += 1
    if changed:
        mel.recompile_material(mat)
        eal.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"UPDATED_MAT {path} changed={changed}")


# 1. Load showcase level
les.load_level("/Game/Maps/L_HolographicRoseShowcase")

# 2. Update the 4 ring Material Instances to rich deep ruby crystal (#240008 -> #C01840)
for rname, c_h, i_h, e_h, t_h, b_op, e_op, rough in [
    ("Central", "#240008", "#5E0016", "#FFB5C4", "#4A0012", 0.56, 0.92, 0.035),
    ("Inner",   "#38000D", "#7A001C", "#FFC2D1", "#680018", 0.48, 0.90, 0.032),
    ("Middle",  "#560016", "#9E0F32", "#FFE3E8", "#880828", 0.38, 0.88, 0.028),
    ("Outer",   "#6E0822", "#C01840", "#FFF0F4", "#A41236", 0.30, 0.85, 0.025),
]:
    mi = unreal.load_asset(f"/Game/Materials/Instances/MI_Ruby_Petal_{rname}")
    if mi:
        mel.set_material_instance_vector_parameter_value(mi, "CoreColor", hex_lin(c_h))
        mel.set_material_instance_vector_parameter_value(mi, "InternalColor", hex_lin(i_h))
        mel.set_material_instance_vector_parameter_value(mi, "EdgeColor", hex_lin(e_h))
        mel.set_material_instance_vector_parameter_value(mi, "TransmissionColor", hex_lin(t_h))
        mel.set_material_instance_scalar_parameter_value(mi, "BaseOpacity", b_op)
        mel.set_material_instance_scalar_parameter_value(mi, "EdgeOpacity", e_op)
        mel.set_material_instance_scalar_parameter_value(mi, "RoughnessVal", rough)
        eal.save_asset(mi.get_path_name(), only_if_is_dirty=False)
        print(f"UPDATED_MI {rname}")

# 3. Rebuild ONLY M_Platform_Glass & M_Platform_Metal (opaque — zero ThinTranslucent issue!)
m_pg = unreal.load_asset("/Game/Materials/M_Platform_Glass")
if m_pg:
    mel.delete_all_material_expressions(m_pg)
    def ex(cls, x, y): return mel.create_material_expression(m_pg, cls, node_pos_x=x, node_pos_y=y)
    def cn(s, sp, d, dp): mel.connect_material_expressions(s, sp, d, dp)
    def c1(v, x, y):
        e = ex(unreal.MaterialExpressionConstant, x, y); e.set_editor_property("r", float(v)); return e
    c_col = ex(unreal.MaterialExpressionConstant3Vector, -420, -240)
    c_col.set_editor_property("constant", unreal.LinearColor(0.022, 0.019, 0.026, 1.0))
    mel.connect_material_property(c_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c1(0.88, -420, -80), "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(c1(1.0, -420, 0), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(c1(0.014, -420, 80), "", unreal.MaterialProperty.MP_ROUGHNESS)

    wp = ex(unreal.MaterialExpressionWorldPosition, -1080, 300)
    wxy = ex(unreal.MaterialExpressionComponentMask, -880, 300)
    wxy.set_editor_property("r", True); wxy.set_editor_property("g", True); wxy.set_editor_property("b", False)
    cn(wp, "", wxy, "")
    z2 = ex(unreal.MaterialExpressionConstant2Vector, -880, 420)
    z2.set_editor_property("r", 0.0); z2.set_editor_property("g", 0.0)
    dc = ex(unreal.MaterialExpressionDistance, -700, 300)
    cn(wxy, "", dc, "A"); cn(z2, "", dc, "B")
    dr = ex(unreal.MaterialExpressionDivide, -540, 300)
    cn(dc, "", dr, "A"); cn(c1(44.0, -700, 420), "", dr, "B")
    om = ex(unreal.MaterialExpressionOneMinus, -380, 300); cn(dr, "", om, "")
    cl = ex(unreal.MaterialExpressionClamp, -240, 300); cn(om, "", cl, "")
    pw = ex(unreal.MaterialExpressionPower, -100, 300); cn(cl, "", pw, "Base"); cn(c1(2.2, -240, 400), "", pw, "Exp")
    cg = ex(unreal.MaterialExpressionConstant3Vector, -100, 180)
    cg.set_editor_property("constant", hex_lin("#E34C77"))
    me = ex(unreal.MaterialExpressionMultiply, 80, 260); cn(cg, "", me, "A"); cn(pw, "", me, "B")
    mb = ex(unreal.MaterialExpressionMultiply, 240, 260); cn(me, "", mb, "A"); cn(c1(0.42, 80, 380), "", mb, "B")
    mel.connect_material_property(mb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m_pg)
    eal.save_asset(m_pg.get_path_name(), only_if_is_dirty=False)
    print("PLATFORM_OBSIDIAN_UPDATED=True")

# 4. Run ue_upgrade_scene_v2.py (applies Rotator(roll=0, pitch=0, yaw=yaw) + -1.65 EV + soft lumens!)
scene_script = os.path.join(SCRIPTS, "ue_upgrade_scene_v2.py")
with open(scene_script, "r", encoding="utf-8") as f:
    exec(compile(f.read(), scene_script, "exec"), {"__name__": "__main__", "__file__": scene_script})

unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
print("TUNE_LOOK_V2_COMPLETE")
