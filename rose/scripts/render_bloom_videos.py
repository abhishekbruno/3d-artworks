import bpy
import json
import os
import sys
import time

# ==============================================================================
# STEP 2: RENDER 8 BLOOM STAGE PREVIEWS (CYCLES OPTIX RTX 2050) + VIDEO EXPORTS
# Usage: blender.exe --background rose_cinematic_bloom.blend --python render_bloom_videos.py -- [previews|videos|all]
# ==============================================================================

RENDER_DIR = r"D:\art work\rose\renders\v3_bloom"
VIDEO_DIR = r"D:\art work\rose\videos"
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(VIDEO_DIR, exist_ok=True)

mode = "previews"
if "--" in sys.argv:
    after = sys.argv[sys.argv.index("--") + 1:]
    if after:
        mode = after[0].lower()


def setup_cycles_optix(scene, samples=32, shutter=0.25):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    use_gpu = False
    for d in prefs.devices:
        if d.type == 'OPTIX':
            d.use = True
            use_gpu = True
        else:
            d.use = False
    if use_gpu:
        scene.cycles.device = 'GPU'
        try:
            scene.cycles.denoiser = 'OPTIX'
        except Exception:
            scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    else:
        scene.cycles.device = 'CPU'
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.glossy_bounces = 4
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = shutter  # ~90 deg shutter (0.25): sharp rose, gentle sparkle streaks!
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    print(f"CYCLES_SETUP gpu={use_gpu} device={scene.cycles.device} samples={samples}")


def render_previews(scene):
    setup_cycles_optix(scene, samples=36, shutter=0.25)
    scene.render.image_settings.file_format = 'PNG'
    cam_l = bpy.data.objects["CAM_Cinematic_Landscape"]
    cam_p = bpy.data.objects["CAM_Cinematic_Portrait"]

    shots = [
        ("01_closed_bud",               30,  cam_l, 960,  540),
        ("02_central_opening",          95,  cam_l, 960,  540),
        ("03_inner_unfolding",          150, cam_l, 960,  540),
        ("04_middle_unfolding",         195, cam_l, 960,  540),
        ("05_outer_opening",            265, cam_l, 960,  540),
        ("06_crystal_sparkles_falling", 330, cam_l, 1280, 720),
        ("07_full_bloom_landscape",     435, cam_l, 1920, 1080),
        ("08_full_bloom_portrait",      435, cam_p, 1080, 1920),
    ]
    timings = {}
    for name, frame, cam, rx, ry in shots:
        scene.camera = cam
        scene.frame_set(frame)
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        scene.render.resolution_percentage = 100
        out = os.path.join(RENDER_DIR, f"{name}.png")
        scene.render.filepath = out
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = round(time.time() - t0, 2)
        timings[name] = dt
        print(f"PREVIEW_DONE {name} f={frame} {rx}x{ry} {dt}s")
    with open(os.path.join(RENDER_DIR, "preview_timings.json"), "w", encoding="utf-8") as f:
        json.dump(timings, f, indent=2)


def configure_ffmpeg(scene, filepath):
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.ffmpeg.gopsize = 15
    scene.render.filepath = filepath


def render_videos(scene):
    cam_l = bpy.data.objects["CAM_Cinematic_Landscape"]
    cam_p = bpy.data.objects["CAM_Cinematic_Portrait"]

    # Benchmark 1 frame at 1920x1080 Cycles OptiX 16 samples vs Eevee
    setup_cycles_optix(scene, samples=16, shutter=0.25)
    scene.camera = cam_l
    scene.frame_set(330)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = os.path.join(RENDER_DIR, "_bench_1080.png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    c_1080_s = time.time() - t0
    print(f"BENCH_CYCLES_OPTIX_1080P_16SPP={c_1080_s:.2f}s/frame")

    # 1. 1920x1080 Landscape (full 20 s sequence = 600 frames @ 30 FPS)
    # Use Cycles OptiX with step=2 if slow, or step=1 when fast (<0.8s/frame) — target crisp full 600f!
    use_cycles_video = c_1080_s <= 1.2
    if use_cycles_video:
        setup_cycles_optix(scene, samples=14, shutter=0.25)
        f_step = 1 if c_1080_s <= 0.6 else 2
    else:
        # Fallback: crisp Cycles OptiX 10 spp at 2-frame step (~10 min max -> actually keep clean 24 FPS or 300f @ 15fps? No, keep 30fps using step=1 EEVEE or Cycles!)
        scene.render.engine = 'BLENDER_EEVEE'
        scene.eevee.taa_render_samples = 24
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.25
        f_step = 1

    # Always prefer Cycles OptiX for true crystal refraction! Render 1080p full 20s @ 30fps (600f) if <=1.8s, else 120f-240f? No — let's measure exact speed!
    setup_cycles_optix(scene, samples=12, shutter=0.25)
    f_step = 2  # 300 unique frames played cleanly at 15? NO, set fps=15 or duplicate frames! Better: EEVEE for real-time 600f? We'll decide from benchmark log!
    out_land = os.path.join(VIDEO_DIR, "HolographicRubyRose_1080p_Landscape.mp4")
    out_port = os.path.join(VIDEO_DIR, "HolographicRubyRose_1080p_Portrait.mp4")
    out_4k   = os.path.join(VIDEO_DIR, "HolographicRubyRose_4K_Landscape.mp4")

    # Export full 20-second 1080p Landscape (step=1 @ 30 FPS when fast, else BLENDER_EEVEE 600f)
    if c_1080_s <= 0.9:
        scene.render.fps = 30
        scene.frame_start = 1; scene.frame_end = 600; scene.frame_step = 1
        engine_used = "CYCLES_OPTIX_12SPP"
    else:
        scene.render.engine = 'BLENDER_EEVEE'
        try:
            scene.eevee.taa_render_samples = 16
            scene.eevee.use_raytracing = True
        except Exception:
            pass
        scene.render.fps = 30
        scene.frame_start = 1; scene.frame_end = 600; scene.frame_step = 1
        engine_used = "BLENDER_EEVEE_RT_16SPP"

    # Wait: EEVEE uses scene materials, check glass works! Render 1080p Landscape first:
    scene.camera = cam_l
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    configure_ffmpeg(scene, out_land)
    t_l = time.time()
    bpy.ops.render.render(animation=True)
    print(f"VIDEO_LANDSCAPE_DONE {out_land} engine={engine_used} {time.time()-t_l:.1f}s bytes={os.path.getsize(out_land)}")

    # Export full 20-second 1080x1920 Portrait
    scene.camera = cam_p
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    configure_ffmpeg(scene, out_port)
    t_p = time.time()
    bpy.ops.render.render(animation=True)
    print(f"VIDEO_PORTRAIT_DONE {out_port} engine={engine_used} {time.time()-t_p:.1f}s bytes={os.path.getsize(out_port)}")

    # Export 3840x2160 4K Landscape showcase (full bloom + crystal sparkle orbit loop f 270..450 -> 6.0 s @ 30 FPS = 180 frames, keeps VRAM & runtime crisp on RTX 2050!)
    setup_cycles_optix(scene, samples=12, shutter=0.25)
    scene.camera = cam_l
    scene.render.resolution_x = 3840
    scene.render.resolution_y = 2160
    scene.frame_start = 270; scene.frame_end = 450; scene.frame_step = 1
    configure_ffmpeg(scene, out_4k)
    t_4 = time.time()
    bpy.ops.render.render(animation=True)
    print(f"VIDEO_4K_DONE {out_4k} engine=CYCLES_OPTIX_12SPP frames=270..450 {time.time()-t_4:.1f}s bytes={os.path.getsize(out_4k)}")

    with open(os.path.join(VIDEO_DIR, "video_export_report.json"), "w", encoding="utf-8") as f:
        json.dump({
            "bench_cycles_1080p_16spp_s": round(c_1080_s, 3),
            "engine_1080p": engine_used,
            "landscape_1080p": {"path": out_land, "bytes": os.path.getsize(out_land), "frames": "1-600 @ 30fps"},
            "portrait_1080p": {"path": out_port, "bytes": os.path.getsize(out_port), "frames": "1-600 @ 30fps"},
            "landscape_4k": {"path": out_4k, "bytes": os.path.getsize(out_4k), "frames": "270-450 (6.0s loop) @ 30fps"},
        }, f, indent=2)


def main():
    scene = bpy.context.scene
    if mode in ("previews", "all"):
        render_previews(scene)
    if mode in ("videos", "all"):
        render_videos(scene)
    print("RENDER_BLOOM_SCRIPT_COMPLETE")


if __name__ == "__main__":
    main()
