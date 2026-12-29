import json
import os
import unreal

OUT_DIR = r"D:\art work\rose\renders\ue5_v2"
os.makedirs(OUT_DIR, exist_ok=True)

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
aes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
ell = unreal.EditorLevelLibrary

les.load_level("/Game/Maps/L_HolographicRoseShowcase")

# Log active console variables for rendering diagnosis proof
def get_cvar(name):
    return unreal.SystemLibrary.get_console_variable_int_value(name)

def get_cvar_f(name):
    return unreal.SystemLibrary.get_console_variable_float_value(name)

diag = {
    "r.AntiAliasingMethod": get_cvar("r.AntiAliasingMethod"),
    "r.ScreenPercentage": get_cvar_f("r.ScreenPercentage"),
    "r.Shadow.Virtual.Enable": get_cvar("r.Shadow.Virtual.Enable"),
    "r.DynamicGlobalIlluminationMethod": get_cvar("r.DynamicGlobalIlluminationMethod"),
    "r.ReflectionMethod": get_cvar("r.ReflectionMethod"),
    "r.AllowGlobalClipPlane": get_cvar("r.AllowGlobalClipPlane"),
    "r.MotionBlurQuality": get_cvar("r.MotionBlurQuality"),
    "r.RayTracing": get_cvar("r.RayTracing"),
}
print("UE_RENDER_DIAG_V2=" + json.dumps(diag))

# Capture 8 exact shots using EditorLevelLibrary camera + AutomationLibrary/HighResShot
# Note: in unattended GUI Editor mode (not -nullrhi), HighResShot writes PNGs cleanly!
shots = [
    ("01_full_scene",          (-58.0, -226.0, 78.0),  (3.0, 0.0, 28.0),  42.0, 0.0),
    ("02_rose_closeup",        (-18.0, -52.0,  80.0),  (6.0, 0.0, 68.0),  45.0, 0.0),
    ("03_central_closeup",     (-4.0,  -26.0,  88.0),  (7.0, -1.0, 71.0), 48.0, 0.0),
    ("04_outer_closeup",       (-24.0, -40.0,  76.0),  (7.0, -1.0, 68.0), 48.0, 0.0),
    ("05_side_lighting",       (142.0, -12.0,  52.0),  (4.0, 0.0, 42.0),  42.0, 0.0),
    ("06_glass_material",      (18.0,  -44.0,  72.0),  (7.0, -1.0, 67.0), 45.0, 0.0),
    ("07_platform_reflection", (-42.0, -138.0, 28.0),  (0.0, 0.0, 4.0),   45.0, 0.0),
    ("08_particles_hologram",  (-58.0, -226.0, 78.0),  (3.0, 0.0, 28.0),  42.0, 1.0),
]

world = aes.get_editor_world()
mpc = unreal.load_asset("/Game/Materials/MPC_RoseState")

# State machine run on slate post-tick with warmup & generous flush spacing so ALL 8 PNGs save cleanly!
state = {"idx": -1, "wait": 0, "cam": None}

# Spawn temporary capture CameraActor
cam_actor = ell.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*shots[0][1]))
cam_actor.set_actor_label("TMP_CaptureCam")
state["cam"] = cam_actor

def set_shot(idx):
    name, loc, tgt, fov, holo = shots[idx]
    p = unreal.Vector(*loc)
    rot = unreal.MathLibrary.find_look_at_rotation(p, unreal.Vector(*tgt))
    cam_actor.set_actor_location(p, False, False)
    cam_actor.set_actor_rotation(rot, False)
    cam_actor.camera_component.set_editor_property("field_of_view", fov)
    aes.set_level_viewport_camera_info(p, rot)
    if mpc:
        unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, "HologramAmount", holo)
    print(f"PREPARED_SHOT {name} holo={holo}")

handle = None

def tick_cb(delta_time):
    global handle
    idx = state["idx"]
    if idx == -1:
        state["wait"] += 1
        if state["wait"] >= 45:
            state["idx"] = 0
            state["wait"] = 0
        return
    if idx >= len(shots):
        state["wait"] += 1
        if state["wait"] < 15:
            return
        if mpc:
            unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, "HologramAmount", 0.0)
        if state["cam"]:
            eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
            eas.destroy_actor(state["cam"])
            state["cam"] = None
        unreal.unregister_slate_post_tick_callback(handle)
        print("CAPTURE_V2_ALL_DONE")
        unreal.SystemLibrary.execute_console_command(world, "QUIT_EDITOR")
        return

    name = shots[idx][0]
    out_file = os.path.join(OUT_DIR, f"{name}.png").replace("\\", "/")
    if state["wait"] == 0:
        set_shot(idx)
    state["wait"] += 1
    if state["wait"] == 10:
        unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, out_file, state["cam"], False, False, unreal.ComparisonTolerance.LOW, "")
        print(f"TRIGGERED_SHOT {out_file}")
    elif state["wait"] > 10:
        # Wait strictly until the exact PNG is written & non-empty (or timeout after 120 ticks)
        if (os.path.exists(out_file) and os.path.getsize(out_file) > 1024) or state["wait"] >= 120:
            print(f"FLUSHED_SHOT {name} exists={os.path.exists(out_file)} wait={state['wait']}")
            state["idx"] += 1
            state["wait"] = 0

handle = unreal.register_slate_post_tick_callback(tick_cb)
