import bpy, os, time
from mathutils import Vector

bpy.ops.wm.open_mainfile(filepath=r'D:\art work\rose\rose_crystal_v4.blend')
scene = bpy.context.scene
rd = r'D:\art work\rose\renders\v4_redesign'

col = bpy.data.collections.get('V4_Cameras')
if col is None:
    col = bpy.data.collections.new('V4_Cameras')
    scene.collection.children.link(col)

def make_cam(name, lens, loc, tgt):
    cam = bpy.data.objects.get(name)
    if cam is None:
        cd = bpy.data.cameras.new(name)
        cam = bpy.data.objects.new(name, cd)
        col.objects.link(cam)
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).normalized().to_track_quat('-Z', 'Y').to_euler()
    return cam

cam_l = make_cam('CAM_V4_Landscape',       34.0, (-0.48, -2.30, 0.72), (0.04, 0.0, 0.34))
cam_r = make_cam('CAM_V4_FloorReflection', 31.0, (-0.50, -2.46, 0.56), (0.04, 0.0, 0.20))
cam_p = make_cam('CAM_V4_Portrait',        46.0, (-0.40, -1.78, 0.64), (0.04, 0.0, 0.30))

gc = bpy.data.objects.get('LGT-CrystalGlint_C')
if gc:
    gc.visible_glossy = False

prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')

scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.05
scene.cycles.use_auto_tile = True
scene.cycles.tile_size = 1024
scene.cycles.samples = 16
scene.cycles.max_bounces = 8
scene.cycles.transmission_bounces = 8
scene.cycles.glossy_bounces = 4
scene.render.image_settings.media_type = 'IMAGE'
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_percentage = 100
scene.render.use_motion_blur = False
scene.camera = cam_l

bpy.ops.wm.save_as_mainfile(filepath=r'D:\art work\rose\rose_crystal_v4.blend')

shots = [
    ('01_complete_rose_black.png',      cam_l, 420, 1280, 720),
    ('02_rose_floor_reflection.png',    cam_r, 420, 1280, 720),
    ('06_fairy_dust_particles.png',     cam_l, 360, 1280, 720),
    ('07_crystal_sparkles_falling.png', cam_l, 310, 1280, 720),
    ('08_fully_bloomed_rose.png',       cam_l, 450, 1280, 720),
    ('09_portrait_composition.png',     cam_p, 420, 720, 1280),
    ('10_landscape_composition.png',    cam_l, 430, 1280, 720),
]
for fn, cam, f, rx, ry in shots:
    scene.frame_set(f); scene.camera = cam
    scene.render.resolution_x = rx; scene.render.resolution_y = ry
    scene.render.filepath = os.path.join(rd, fn)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f'REFRAME_OK {fn} {time.time()-t0:.1f}s {os.path.getsize(scene.render.filepath)}B')
