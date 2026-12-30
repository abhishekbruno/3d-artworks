import unreal

map_path = "/Game/Maps/L_InfinityFloralEye"
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ok = les.load_level(map_path)
actors = [a for a in eas.get_all_level_actors() if a.get_class().get_name() not in ("WorldSettings", "Brush")]
unreal.log(f"[REOPEN_CHECK] LOAD_OK={ok} ACTOR_COUNT={len(actors)}")
for a in actors:
    lbl = a.get_actor_label()
    cls = a.get_class().get_name()
    if lbl == "HERO_InfinityFloralEye":
        f_cnt = a.get_editor_property("total_flower_instances")
        p_cnt = a.get_editor_property("total_particle_instances")
        protos = a.get_editor_property("prototype_meshes")
        missing = [k for k, v in protos.items() if v is None]
        unreal.log(f"[REOPEN_CHECK] HERO flowers={f_cnt} particles={p_cnt} proto_count={len(protos)} missing={missing}")
    else:
        unreal.log(f"[REOPEN_CHECK] ACTOR {lbl} ({cls})")
