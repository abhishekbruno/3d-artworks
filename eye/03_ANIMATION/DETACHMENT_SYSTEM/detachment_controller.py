"""V7.1 Detachment Controller: selects candidates, integrates physics, verifies invariants & writes JSON."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"D:\3d-artworks\eye")
DET_DIR = ROOT / "03_ANIMATION" / "DETACHMENT_SYSTEM"
if str(DET_DIR) not in sys.path:
    sys.path.insert(0, str(DET_DIR))

from detachment_physics import integrate_item_trajectory
from flower_states import select_scheduled_candidates
from particle_config import generate_sparse_particles
from wind_field import SharedWindField

WEB_MANIFEST = ROOT / "viewer" / "public" / "models" / "infinity_floral_eye_instances.json"
OUT_JSON = DET_DIR / "v71_detachment_sim.json"


def main() -> None:
    fps = 24
    total_frames = 360
    reset_frame = 324

    manifest = json.loads(WEB_MANIFEST.read_text(encoding="utf-8"))
    instances = manifest["instances"]
    wind = SharedWindField()
    items = select_scheduled_candidates(instances, min_site_spacing=0.14)

    sim_items = []
    all_particles = []
    all_stats = []

    for item in items:
        samples, stats = integrate_item_trajectory(item, wind, fps=fps, total_frames=total_frames, reset_frame=reset_frame)
        p_cnt = 8 if item.is_petal else 10
        particles = generate_sparse_particles(
            item.slot_id, samples, stats["t_part_start"], item.particle_dur, wind,
            fps=fps, total_frames=total_frames, reset_frame=reset_frame, count=p_cnt,
        )
        all_particles.extend(particles)
        all_stats.append(stats)
        sim_items.append({
            "slot_id": item.slot_id,
            "source_index": item.source_index,
            "proto": item.proto,
            "layer": item.layer,
            "family": item.family,
            "size_class": item.size_class,
            "is_petal": item.is_petal,
            "trajectory_style": item.trajectory_style,
            "rest_pos": item.rest_pos,
            "rest_euler": item.rest_euler,
            "rest_scale": item.rest_scale,
            "stats": stats,
            "samples": samples,
        })

        assert stats["max_frame_step_m"] < 0.015, f"Teleport detected on slot {item.slot_id}: {stats['max_frame_step_m']}"
        assert stats["min_y_m"] >= -0.31, f"Floor penetration on slot {item.slot_id}: {stats['min_y_m']}"
        assert stats["reset_error_m"] < 1e-4, f"Reset error on slot {item.slot_id}: {stats['reset_error_m']}"

    out = {
        "version": "7.1",
        "fps": fps,
        "total_frames": total_frames,
        "reset_frame": reset_frame,
        "item_count": len(sim_items),
        "particle_count": len(all_particles),
        "hidden_source_indices": [it["source_index"] for it in sim_items if it["source_index"] >= 0],
        "wind_config": {
            "primary_dir": list(wind.cfg.primary_dir),
            "base_speed": wind.cfg.base_speed,
            "gust_amplitude": wind.cfg.gust_amplitude,
            "gust_period_a": wind.cfg.gust_period_a,
            "gust_period_b": wind.cfg.gust_period_b,
            "wave_number": wind.cfg.wave_number,
            "turbulence_ratio": wind.cfg.turbulence_ratio,
        },
        "summary_stats": all_stats,
        "items": sim_items,
        "particles": all_particles,
    }
    OUT_JSON.write_text(json.dumps(out), encoding="utf-8")
    print(f"V71_SIM_SAVED {OUT_JSON} ITEMS={len(sim_items)} PARTICLES={len(all_particles)}")
    for st in all_stats:
        print(" ", json.dumps(st))


if __name__ == "__main__":
    main()
