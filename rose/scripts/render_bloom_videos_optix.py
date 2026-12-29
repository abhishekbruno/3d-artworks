import bpy
import json
import os
import time

VIDEO_DIR = r"D:\art work\rose\videos"
os.makedirs(VIDEO_DIR, exist_ok=True)
scene = bpy.context.scene

# Ensure Cycles OptiX GPU + H.264 MP4 + ~90 deg shutter motion blur (sharp rose, gentle sparkle streaks)
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')

scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.denoiser = 'OPTIX'
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.06
scene.cycles.max_bounces = 6
scene.cycles.transmission_bounces = 6
scene.cycles.glossy_bounces = 3
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.25
scene.render.fps = 30
if hasattr(scene.render.image_settings, 'media_type'):
    scene.render.image_settings.media_type = 'VIDEO'
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'HIGH'
scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
scene.render.ffmpeg.gopsize = 15

# Guarantee zero white rectangular rim glare on obsidian floor
lcol = bpy.data.collections.get('Hero_Lighting')
if lcol:
    for o in lcol.objects:
        if o.type == 'LIGHT':
            o.visible_glossy = False

cam_l = bpy.data.objects['CAM_Cinematic_Landscape']
cam_p = bpy.data.objects['CAM_Cinematic_Portrait']

jobs = [
    ("HolographicRubyRose_1080p_Landscape.mp4", cam_l, 1920, 1080, 1, 600, 6),
    ("HolographicRubyRose_1080p_Portrait.mp4",  cam_p, 1080, 1920, 1, 600, 6),
    ("HolographicRubyRose_4K_Landscape.mp4",    cam_l, 3840, 2160, 285, 435, 6),
]

report = {}
for fname, cam, rx, ry, fs, fe, spp in jobs:
    out_path = os.path.join(VIDEO_DIR, fname)
    scene.camera = cam
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.render.resolution_percentage = 100
    scene.frame_start = fs
    scene.frame_end = fe
    scene.frame_step = 1
    scene.cycles.samples = spp
    scene.render.filepath = out_path
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    dt = round(time.time() - t0, 1)
    sz = os.path.getsize(out_path) if os.path.exists(out_path) else 0
    report[fname] = {
        "path": out_path,
        "resolution": f"{rx}x{ry}",
        "fps": 30,
        "frames": f"{fs}-{fe} ({fe - fs + 1} frames, {(fe - fs + 1)/30.0:.1f}s)",
        "engine": f"CYCLES_OPTIX_{spp}SPP",
        "render_time_s": dt,
        "bytes": sz,
    }
    print(f"VIDEO_EXPORT_OK {fname} {rx}x{ry} {fe-fs+1}f {dt}s {sz}B")

with open(os.path.join(VIDEO_DIR, "video_export_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)
print("ALL_VIDEOS_COMPLETE")
