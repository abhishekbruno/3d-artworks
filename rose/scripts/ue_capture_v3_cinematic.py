import json
import os
import unreal

OUT_DIR = r"D:\art work\rose\renders\ue5_v3_cinematic"
META_PATH = r"D:\art work\rose\exports\rose_bloom_metadata.json"
os.makedirs(OUT_DIR, exist_ok=True)

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
aes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

les.load_level("/Game/Maps/L_RoseCinematicFloor")

with open(META_PATH, "r", encoding="utf-8") as f:
    meta = json.load(f)
petal_meta = {f"Petal{p['index']:02d}": p for p in meta["petals"]}

# Find rose actor & petal components in loaded world
rose_actor = None
for a in eas.get_all_level_actors():
    if "HolographicRose" in a.get_class().get_name() or a.get_actor_label() == "BP_HolographicRose":
        rose_actor = a
        break

petal_comps = {}
if rose_actor:
    for comp in rose_actor.get_components_by_class(unreal.StaticMeshComponent):
        nm = comp.get_name()
        if nm in petal_meta:
            petal_comps[nm] = comp
print(f"CAPTURE_V3_FOUND_ROSE={rose_actor is not None} PETALS={len(petal_comps)}")

# Store original rest rotations for clean restoration
rest_rots = {nm: c.get_editor_property("relative_rotation") for nm, c in petal_comps.items()}


def apply_bloom_open_factor(open_k):
    """Apply smooth procedural petal pitch (0.0 = closed bud, 0.5 = mid unfold, 1.0 = full bloom)."""
    for nm, comp in petal_comps.items():
        pm = petal_meta[nm]
        rest = rest_rots[nm]
        closed_p = abs(pm["closed_pitch_deg"])
        # Ring-staggered open factor for realistic bud -> mid -> full stages
        ring = pm["ring"]
        if open_k <= 0.01:
            local_k = 0.0
        elif open_k >= 0.99:
            local_k = 1.0
        else:
            bias = {"Central": 0.35, "Inner": 0.15, "Middle": -0.05, "Outer": -0.25}[ring]
            local_k = max(0.0, min(1.0, (open_k + bias) * 1.15))
        # UE Rotator(roll, pitch, yaw): lift petals tightly inward for closed bud
        # (1.18x boost gives unmistakable tight rosebud silhouette)
        pitch_deg = -closed_p * 1.18 * (1.0 - local_k)
        comp.set_editor_property(
            "relative_rotation",
            unreal.Rotator(roll=rest.roll, pitch=pitch_deg, yaw=rest.yaw),
        )


def find_cam(label):
    for a in eas.get_all_level_actors():
        if a.get_actor_label() == label:
            return a
    return None


shots = [
    ("ue_cinematic_landscape", 1280, 720,  (-64.0, -258.0, 82.0), (3.0, 0.0, 32.0), 42.0, 1.0),
    ("ue_cinematic_portrait",  720,  1280, (-44.0, -172.0, 72.0), (3.0, 0.0, 26.0), 46.0, 1.0),
    ("ue_wallpaper_clean",     1280, 720,  (-64.0, -258.0, 82.0), (3.0, 0.0, 32.0), 42.0, 1.0),
    ("ue_bloom_bud",           1280, 720,  (-64.0, -258.0, 82.0), (3.0, 0.0, 32.0), 42.0, 0.0),
    ("ue_bloom_mid",           1280, 720,  (-64.0, -258.0, 82.0), (3.0, 0.0, 32.0), 42.0, 0.5),
    ("ue_bloom_full",          1280, 720,  (-64.0, -258.0, 82.0), (3.0, 0.0, 32.0), 42.0, 1.0),
]

cam_actor = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*shots[0][3]))
cam_actor.set_actor_label("TMP_CaptureCamV3")

state = {"idx": -1, "wait": 0}
handle = None
world = aes.get_editor_world()


def set_shot(idx):
    name, w, h, loc, tgt, fov, open_k = shots[idx]
    apply_bloom_open_factor(open_k)
    p = unreal.Vector(*loc)
    rot = unreal.MathLibrary.find_look_at_rotation(p, unreal.Vector(*tgt))
    cam_actor.set_actor_location(p, False, False)
    cam_actor.set_actor_rotation(rot, False)
    cam_actor.camera_component.set_editor_property("field_of_view", fov)
    cam_actor.camera_component.set_editor_property("constrain_aspect_ratio", False)
    aes.set_level_viewport_camera_info(p, rot)
    print(f"PREPARED_V3 {name} {w}x{h} open_k={open_k}")


def tick_cb(delta_time):
    global handle
    idx = state["idx"]
    if idx == -1:
        state["wait"] += 1
        if state["wait"] >= 50:
            state["idx"] = 0
            state["wait"] = 0
        return
    if idx >= len(shots):
        state["wait"] += 1
        if state["wait"] < 15:
            return
        # Restore exact rest rotations so level stays clean
        apply_bloom_open_factor(1.0)
        if cam_actor:
            eas.destroy_actor(cam_actor)
        unreal.unregister_slate_post_tick_callback(handle)
        print("CAPTURE_V3_ALL_DONE")
        unreal.SystemLibrary.execute_console_command(world, "QUIT_EDITOR")
        return

    name, w, h = shots[idx][0], shots[idx][1], shots[idx][2]
    out_file = os.path.join(OUT_DIR, f"{name}.png").replace("\\", "/")
    if state["wait"] == 0:
        set_shot(idx)
    state["wait"] += 1
    if state["wait"] == 12:
        unreal.AutomationLibrary.take_high_res_screenshot(w, h, out_file, cam_actor, False, False, unreal.ComparisonTolerance.LOW, "")
        print(f"TRIGGERED_V3 {out_file}")
    elif state["wait"] > 12:
        if (os.path.exists(out_file) and os.path.getsize(out_file) > 1024) or state["wait"] >= 140:
            print(f"FLUSHED_V3 {name} exists={os.path.exists(out_file)} wait={state['wait']}")
            state["idx"] += 1
            state["wait"] = 0


handle = unreal.register_slate_post_tick_callback(tick_cb)
