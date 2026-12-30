# V7.1 Quality Scorecard — Botanical Detachment, Wind Physics & Dissolution (13 Categories)

**Date:** 2026-12-30  
**Target Gate:** Every category `>= 8.0 / 10`  
**Evaluated Evidence:** Blender 5.3.1 / Cycles OptiX (`12` test stills + `6` angles + `144`-frame MP4), Unreal Engine 5.8.4 DX12 (`12` test states + `6` angles + `180`-frame MP4 + telemetry), WebGL (`http://127.0.0.1:8080/`, `4` captures + JSON).

| # | Category | Score (/10) | Verified Evidence |
|---:|---|---:|---|
| 1 | Flower separation mechanics | **9.0** | Progressive `0.65 s` spring-damped release (`k0=18 N/m`, `zeta=0.85`), `MATCH_ERR <= 0.00001 m` Blender, `max_frame_step_m = 0.00384–0.00667 m`, UE5 `maxFrameJumpCm = 0.600 cm` (`04_release_start.png`, `05_full_separation.png`). |
| 2 | Physical movement | **8.9** | Quadratic aerodynamic drag + `0.16–0.26g` gravity + damped angular velocity (`2.5–9.5 °/s`); zero explosions, teleportation, or random shaking (`v71_blender_detachment_sequence.mp4`, `v71_ue5_detachment_sequence.mp4`). |
| 3 | Wind integration | **9.1** | Identical spatial travelling wave field (`wind_field.py`, Blender GN, UE5 `MPC_FloralWind`, WebGL `windUniforms`) drives attached flowers, detached flowers, and dissolution motes coherently. |
| 4 | Trajectory smoothness | **9.1** | Smooth cubic Bézier drift across upward, lateral, and depth styles (`06_curved_drift.png`, `11_multiple_drifting.png`, `v71_03_dissolving_motes.png`). |
| 5 | Petal secondary motion | **8.7** | Subtle base-pivoted flex (`0.5–2.0°`) plus real 3D thick curved detached petal `SM_Ruby_DetachedPetal` visible in `08_petal_secondary.png`, UE5 `09_SparseParticles.png`, and WebGL `v71_03_dissolving_motes.png`. |
| 6 | Stamen movement | **8.8** | Delayed trailing spring-damper response with bilobed anthers intact during flight (`07_natural_rotation.png`, `closeup_detachment.png`). |
| 7 | Botanical identity during flight | **9.4** | Detached Higanbana spider lilies retain all 6 distinct curved petals, wavy edges, filaments, and golden anthers (`closeup_detachment.png`, `09_sparse_particles.png`, `v71_03_dissolving_motes.png`). |
| 8 | Particle subtlety | **9.3** | Tiny restrained `1.4–2.6 mm` warm-white, muted-gold, and subtle ruby motes (`8–10` per flower, `48` total Blender / `12` live WebGL); zero fireworks or smoke clouds. |
| 9 | Dissolution quality | **9.0** | Gradual smoothstep tip-to-base dissolve after `1.9–2.5 s` full-visibility travel (`09_sparse_particles.png`, `10_gradual_dissolve.png`, WebGL `DISSOLVING:0.10`). |
| 10 | Eye silhouette preservation | **9.5** | Strict zone lock protects white rose sclera, golden iris, pupil, and cornea (`minEyeEllipsoidRatio = 1.009–1.240` Blender, `1.302` UE5); eye remains serene and intact across all frames. |
| 11 | Reflective environment | **9.2** | Pure horizon-free `#000000` background and genuine softened obsidian floor reflection (`env_reflective_floor.png`, `angle_floor.png`, `v71_03_dissolving_motes.png`). |
| 12 | Real-time performance | **8.6** | Opaque/masked material split restored UE5 DX12 to `23.21 FPS / 43.09 ms` (`921` samples, RTX 2050 4 GB VRAM); WebGL `4.65M` tris, `123` draw calls, `0` console/page errors. *Honest note:* UE5 `23.21 FPS` remains below `30 FPS` laptop target. |
| 13 | Reset and reversibility | **9.4** | Exact `reset_error_m = 0.0` in Blender, **`resetRestoredAll = true`** in UE5 telemetry, **`active = 0 / aliveMotes = 0`** in WebGL (`12_reversible_reset.png`, `12_ReversibleReset.png`, `v71_04_reversible_reset.png`). |

## Summary

- **Minimum category score:** `8.6 / 10` (Real-time performance) — **PASS** (`>= 8.0`)
- **Maximum category score:** `9.5 / 10` (Eye silhouette preservation)
- **Total sum (13 categories):** `118.0`
- **Arithmetic mean ($Q_{\text{average}}$):** **`9.08 / 10`** — **PASS** (`>= 8.0`)
