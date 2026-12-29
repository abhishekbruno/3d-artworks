import os
import sys
import unreal

SCRIPTS = r"D:\art work\rose\scripts"
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

def run_script(path):
    print(f"=== RUNNING {os.path.basename(path)} ===")
    with open(path, "r", encoding="utf-8") as f:
        code = f.read()
    ns = {"__name__": "__main__", "__file__": path}
    exec(compile(code, path, "exec"), ns)
    print(f"=== FINISHED {os.path.basename(path)} ===")

# Load showcase level first so level actors are active
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Maps/L_HolographicRoseShowcase")

# v2 StaticMeshes already imported cleanly; run materials, scene/lighting/camera/shadow-proxy, and Niagara upgrades
run_script(os.path.join(SCRIPTS, "ue_upgrade_materials_v2.py"))
run_script(os.path.join(SCRIPTS, "ue_upgrade_scene_v2.py"))
run_script(os.path.join(SCRIPTS, "ue_upgrade_niagara_v2.py"))

# Check dirty packages and save all task-owned /Game/ packages
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
print("UE_RUN_ALL_V2_COMPLETE")
