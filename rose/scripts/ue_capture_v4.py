import os
import unreal

OUT_DIR = r"D:\art work\rose\renders\ue5_v4"
os.makedirs(OUT_DIR, exist_ok=True)

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
aes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

les.load_level("/Game/Maps/L_RoseCinematicFloor")

shots = [
    ("ue_v4_landscape",  1280, 720,  (-52.0, -214.0, 72.0), (3.0, 0.0, 32.0),  40.0),
    ("ue_v4_reflection", 1280, 720,  (-56.0, -252.0, 46.0), (3.0, 0.0, 14.0),  44.0),
]

cam_actor = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*shots[0][3]))
cam_actor.set_actor_label("TMP_CaptureCamV4")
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
    print(f"PREPARED_V4 {name} {w}x{h}")


def tick_cb(delta_time):
    global handle
    idx = state["idx"]
    if idx == -1:
        state["wait"] += 1
        if state["wait"] >= 110:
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
        print("CAPTURE_V4_ALL_DONE")
        unreal.SystemLibrary.execute_console_command(world, "QUIT_EDITOR")
        return

    name, w, h = shots[idx][0], shots[idx][1], shots[idx][2]
    out_file = os.path.join(OUT_DIR, f"{name}.png").replace("\\", "/")
    if state["wait"] == 0:
        set_shot(idx)
    state["wait"] += 1
    if state["wait"] == 16:
        unreal.AutomationLibrary.take_high_res_screenshot(w, h, out_file, cam_actor, False, False, unreal.ComparisonTolerance.LOW, "")
        print(f"TRIGGERED_V4 {out_file}")
    elif state["wait"] > 16:
        if (os.path.exists(out_file) and os.path.getsize(out_file) > 1024) or state["wait"] >= 140:
            print(f"FLUSHED_V4 {name} exists={os.path.exists(out_file)} wait={state['wait']}")
            state["idx"] += 1
            state["wait"] = 0


handle = unreal.register_slate_post_tick_callback(tick_cb)
