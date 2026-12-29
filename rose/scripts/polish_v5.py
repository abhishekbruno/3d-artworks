import bpy, os, math, shutil, time
from mathutils import Vector

bpy.ops.wm.open_mainfile(filepath=r'D:\art work\rose\rose_master_v5.blend')
scene = bpy.context.scene

# 1. Replace chunky Voronoi caustic tiles with wispy noise-distorted pink-crimson filaments!
mc = bpy.data.materials.get('M_Rose_Caustics')
if mc:
    nt = mc.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = 0.55
    mix = nt.nodes.new('ShaderNodeMixShader')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    # Heavy organic Noise warp so Voronoi becomes wispy silk-like caustics!
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 11.0
    noise.inputs['Detail'].default_value = 5.0
    noise.inputs['Roughness'].default_value = 0.58
    mix_v = nt.nodes.new('ShaderNodeMix')
    mix_v.data_type = 'VECTOR'
    mix_v.inputs['Factor'].default_value = 0.42
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    nt.links.new(tc.outputs['Object'], mix_v.inputs['A'])
    nt.links.new(noise.outputs['Color'], mix_v.inputs['B'])

    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 18.0
    nt.links.new(mix_v.outputs['Result'], vor.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.95, 0.28, 0.44, 1.0)
    ramp.color_ramp.elements[1].position = 0.30
    ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor.outputs['Distance'], ramp.inputs['Fac'])

    vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], vm.inputs[0])
    rmr = nt.nodes.new('ShaderNodeMapRange')
    rmr.inputs['From Min'].default_value = 0.01
    rmr.inputs['From Max'].default_value = 0.145
    rmr.inputs['To Min'].default_value = 1.0
    rmr.inputs['To Max'].default_value = 0.0
    rmr.clamp = True
    nt.links.new(vm.outputs['Value'], rmr.inputs['Value'])

    sc_col = nt.nodes.new('ShaderNodeVectorMath'); sc_col.operation = 'SCALE'
    nt.links.new(ramp.outputs['Color'], sc_col.inputs[0])
    nt.links.new(rmr.outputs['Result'], sc_col.inputs['Scale'])
    nt.links.new(sc_col.outputs['Vector'], em.inputs['Color'])

    m_a = nt.nodes.new('ShaderNodeMath'); m_a.operation = 'MULTIPLY'
    nt.links.new(ramp.outputs['Color'], m_a.inputs[0])
    nt.links.new(rmr.outputs['Result'], m_a.inputs[1])
    nt.links.new(m_a.outputs['Value'], mix.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix.inputs[1])
    nt.links.new(em.outputs['Emission'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])

# 2. Lift pinpoint glint lights so no twin white orbs reflect on front lip of mirror disc!
for nm, loc in (('Glint_LipA', (-0.18, -0.34, 0.56)), ('Glint_LipB', (0.24, -0.28, 0.52))):
    lo = bpy.data.objects.get(nm)
    if lo:
        lo.location = Vector(loc)

# 3. Raise petiole pitch slightly downward so tip meets terminal leaflet cleanly!
for p_nm in ('GEO-V5_Petiole_01', 'GEO-V5_Petiole_02'):
    po = bpy.data.objects.get(p_nm)
    if po:
        po.rotation_euler.y = math.radians(12.0)

bpy.ops.wm.save_as_mainfile(filepath=r'D:\art work\rose\rose_master_v5.blend')

# Re-export updated GLB cleanly
rcol = bpy.data.collections['Rose_Master_V5']
bpy.ops.object.select_all(action='DESELECT')
for o in rcol.objects:
    o.select_set(True)
glb_p = r'D:\art work\rose\exports\v5_master\HolographicRubyRose_MasterV5.glb'
bpy.ops.export_scene.gltf(
    filepath=glb_p, export_format='GLB', use_selection=True,
    export_apply=False, export_morph=True, export_morph_normal=True,
    export_materials='EXPORT', export_yup=True, export_normals=True
)
shutil.copy2(glb_p, r'D:\art work\rose\web\public\models\HolographicRubyRose_MasterV5.glb')

rd = r'D:\art work\rose\renders\v5_master'
for fn, cn, f, rx, ry in [
    ('01_complete_rose.png', 'C_Hero', 330, 1280, 720),
    ('09_leaf_venation.png', 'C_Leaf', 330, 1280, 720),
    ('11_obsidian_reflection.png', 'C_Refl', 330, 1280, 720),
    ('12_pink_caustics.png', 'C_Caustic', 330, 1280, 720),
    ('15_final_cinematic_composition.png', 'C_Port', 330, 720, 1280),
]:
    scene.frame_set(f); scene.camera = bpy.data.objects[cn]
    scene.render.resolution_x = rx; scene.render.resolution_y = ry
    scene.render.filepath = os.path.join(rd, fn)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f'POLISH_V5_OK {fn} {time.time()-t0:.1f}s {os.path.getsize(scene.render.filepath)}B')
