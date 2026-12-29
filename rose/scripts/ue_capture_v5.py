import os
import unreal

OUT_DIR = r"D:\art work\rose\renders\ue5_v5"
os.makedirs(OUT_DIR, exist_ok=True)

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
aes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

les.load_level("/Game/Maps/L_MasterCrystalRose")

shots = [
    ("ue_v5_hero",                1280, 720,  (-24.0, -86.0, 32.0), (-2.0, 0.0, 12.0), 40.0),
    ("ue_v5_closeup",             1280, 720,  (-12.0, -24.0, 30.0), (-4.0, 0.0, 22.0), 38.0),
    ("ue_v5_caustics_reflection", 1280, 720,  (-20.0, -68.0, 18.0), (-1.0, 0.0, 3.0),  42.0),
    ("ue_v5_portrait",            720,  1280, (-20.0, -76.0, 28.0), (-2.0, 0.0, 12.0), 44.0),
]

cam_actor = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*shots[0][3]))
cam_actor.set_actor_label("TMP_CaptureCamV5")
world = aes.get_editor_world()
state = {"idx": -1, "wait": 0}
handle = None


def set_shot(idx):
    name, w, h, loc, tgt, fov = shots[idx]
    p = unreal.Vector(*loc)
    rot = unreal.MathLibrary.find_look_at_rotation(p, unreal.Vector(*tgt))
    cam_actor.set_actor_location(p, False, False)
    cam_actor.set_actor_rotation(rot, False)
    cam_actor.camera_component.set_editor_property("field_of_view", fov)
    cam_actor.camera_component.set_editor_property("constrain_aspect_ratio", False)
    aes.set_level_viewport_camera_info(p, rot)
    print(f"PREPARED_V5 {name} {w}x{h}")


def tick_cb(delta_time):
    global handle
    idx = state["idx"]
    if idx == -1:
        state["wait"] += 1
        # Generous 120-frame shader warmup so ALL 22 Thin Translucent crystal petals finish compiling!
        if state["wait"] >= 120:
            state["idx"] = 0
            state["wait"] = 0
        return
    if idx >= len(shots):
        state["wait"] += 1
        if state["wait"] < 15:
            return
        if cam_actor:
            eas.destroy_actor(cam_actor)
        unreal.unregister_slate_post_tick_callback(handle)
        print("CAPTURE_V5_ALL_DONE")
        unreal.SystemLibrary.execute_console_command(world, "QUIT_EDITOR")
        return

    name, w, h = shots[idx][0], shots[idx][1], shots[idx][2]
    out_file = os.path.join(OUT_DIR, f"{name}.png").replace("\\", "/")
    if state["wait"] == 0:
        set_shot(idx)
    state["wait"] += 1
    if state["wait"] == 18:
        unreal.AutomationLibrary.take_high_res_screenshot(w, h, out_file, cam_actor, False, False, unreal.ComparisonTolerance.LOW, "")
        print(f"TRIGGERED_V5 {out_file}")
    elif state["wait"] > 18:
        if (os.path.exists(out_file) and os.path.getsize(out_file) > 1024) or state["wait"] >= 140:
            print(f"FLUSHED_V5 {name} exists={os.path.exists(out_file)} wait={state['wait']}")
            state["idx"] += 1
            state["wait"] = 0


handle = unreal.register_slate_post_tick_callback(tick_cb)
