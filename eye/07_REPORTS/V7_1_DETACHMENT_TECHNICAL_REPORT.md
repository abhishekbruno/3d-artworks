# V7.1 Detachment, Wind Physics & Dissolution Technical Report

**Date:** 2026-12-30  
**Baseline Checkpoint (Preserved):** `D:\3d-artworks\eye\08_CHECKPOINTS\V7_1_DETACHMENT_BASELINE\` (`18` files)  
**Authoritative V7 Master (Untouched):** [`Living_Infinity_Floral_Eye_V7.blend`](file:///D:/3d-artworks/eye/03_MASTER_SCULPTURE/Living_Infinity_Floral_Eye_V7.blend)  
**V7.1 Working Master:** [`Infinity_Floral_Eye_V7_1.blend`](file:///D:/3d-artworks/eye/03_MASTER_SCULPTURE/Infinity_Floral_Eye_V7_1.blend)

## 1. Modular Detachment Architecture (`03_ANIMATION/DETACHMENT_SYSTEM/`)

- [`wind_field.py`](file:///D:/3d-artworks/eye/03_ANIMATION/DETACHMENT_SYSTEM/wind_field.py) — Deterministic shared spatial wind field $\mathbf{W}(\mathbf{x}, t) = \mathbf{W}_{\text{primary}} + \mathbf{W}_{\text{gust}} + \mathbf{W}_{\text{secondary}}$ (`primary_dir=(0.86, 0.36, -0.14)`, `base_speed=0.085 m/s`, `gust_amplitude=0.068 m/s`, `12.0 s` / `19.4 s` incommensurate swells, `wave_number=3.10 rad/m`, `8%` turbulence).
- [`flower_states.py`](file:///D:/3d-artworks/eye/03_ANIMATION/DETACHMENT_SYSTEM/flower_states.py) — Strict enum state machine (`ATTACHED → RELEASING → DETACHED → DRIFTING → DISSOLVING → INACTIVE`), anatomical zone permissions (disables sclera roses, iris, pupil, cornea), `>= 0.14 m` site spacing, 3 quiet-spaced events (`5` items: 4 outer spider lilies + 1 real 3D curved petal `SM_Ruby_DetachedPetal`).
- [`detachment_physics.py`](file:///D:/3d-artworks/eye/03_ANIMATION/DETACHMENT_SYSTEM/detachment_physics.py) — Substepped (`1/120 s`) integrator: spring-damped `0.65 s` release (`k0=18 N/m`, `zeta=0.85`, max displacement `<= 0.015 m`), quadratic aerodynamic drag, `0.16–0.26` gravity scale, damped angular velocity (`3–11 °/s`), cubic Bézier guidance (upward, lateral, depth), eye exclusion ellipsoid (`0.365×0.185×0.175 m`), floor cushion (`y >= -0.302 m` above `-0.34 m` floor).
- [`particle_config.py`](file:///D:/3d-artworks/eye/03_ANIMATION/DETACHMENT_SYSTEM/particle_config.py) — Emits `8–10` tiny (`1.4–2.6 mm`) warm-white (`#F6EFE2`, 55%), muted-gold (`#D4A24E`, 30%), and subtle ruby (`#A81E26`, 15%) motes drifting in the identical wind field.
- [`detachment_controller.py`](file:///D:/3d-artworks/eye/03_ANIMATION/DETACHMENT_SYSTEM/detachment_controller.py) → [`v71_detachment_sim.json`](file:///D:/3d-artworks/eye/03_ANIMATION/DETACHMENT_SYSTEM/v71_detachment_sim.json).

## 2. Physics Simulation Verification (`v71_detachment_sim.json`)

| Slot | Prototype | Layer | Style | Max Frame Step (m) | Min Y (m) | Min Eye Ellipsoid Ratio | Reset Error (m) |
|---:|---|---|---|---:|---:|---:|---:|
| 0 | `SM_Ruby_Sup_BudA` | `EYELIDS_SupportClusters` | upward | `0.00594` | `0.2087` | `1.226` | **`0.0`** |
| 1 | `SM_Ruby_Med_E` | `EYELIDS_MediumLilies` | lateral | `0.00557` | `0.0477` | `1.153` | **`0.0`** |
| 2 | `SM_Ruby_DetachedPetal` | `PETAL_SINGLE` | lateral | `0.00384` | `0.1896` | `1.240` | **`0.0`** |
| 3 | `SM_Ruby_Hero_Graceful` | `EYELIDS_HeroLilies` | depth | `0.00667` | `0.1648` | `1.206` | **`0.0`** |
| 4 | `SM_Ruby_Sup_MicroE` | `EYELIDS_SupportClusters` | depth | `0.00503` | `-0.1855` | `1.009` | **`0.0`** |

## 3. Cross-Engine Runtime Verification

### Blender 5.3.1 / Cycles OptiX (`Infinity_Floral_Eye_V7_1.blend`)
- Extracted real manifold curved 3D single petal `SM_Ruby_DetachedPetal.fbx` (`48,988` B) & `living_floral_eye_v71.glb` (`6,429,332` B, `COLOR_0 = 116/125`).
- Exact GN point-swap handoff error: `0.00000 – 0.00001 m`.
- Rendered **12 test stills**, **6 camera angles**, and **144-frame Cycles OptiX sequence** ([`v71_blender_detachment_sequence.mp4`](file:///D:/3d-artworks/eye/09_VALIDATION/v71_cycles/v71_blender_detachment_sequence.mp4), `2,553,566` B, `MOTION_DIFF_PX = 160,296`, `MOTION_MAX = 231`).
- Visually inspected `closeup_detachment.png`, `06_curved_drift.png`, `09_sparse_particles.png`, `10_gradual_dissolve.png`, `11_multiple_drifting.png`, `12_reversible_reset.png`, and MP4 playback.

### Unreal Engine 5.8.4 DX12 (`InfinityFloralEye.uproject`)
- Added `"Niagara"` dependency in `InfinityFloralEye.Build.cs`, created `/Game/FX/NS_FloralDissolutionMotes`, `/Game/Materials/M_DissolutionMote`, and dedicated `BLEND_Masked` `/Game/Materials/M_FloralBotanical_Detached` (keeping `M_FloralBotanical_Master` **`BLEND_Opaque`** for full early-Z on all `911` attached HISM flowers!).
- First visual inspection caught PSO stalls / `19.83 FPS` drop when `M_FloralBotanical_Master` was masked and `StageTimer < 0.05f` missed triggers; fixed via opaque/masked material split + frame-rate-independent `bV71StepEntered` guard.
- Recompile / Rebuild / Reopen / Live `-game`:
  - `UE71_CPP_EXIT=0`, `UE71_BUILD_EXIT=0`, `UE71_REOPEN_EXIT=0` (`LOAD_OK=True`, `ACTOR_COUNT=11`, `flowers=911`, `particles=137`, `proto_count=27`, `missing=[]`), `UE71_GAME_EXIT=0`.
  - Telemetry ([`ue5_v71_telemetry.json`](file:///D:/3d-artworks/eye/09_VALIDATION/v71_ue5/ue5_v71_telemetry.json)): **`avgFps = 23.21` (`43.09 ms`, `921` samples)**, `totalDetachmentEvents = 2`, `peakSimultaneousDetached = 1`, `minEyeEllipsoidRatio = 1.302`, `minFloorClearanceCm = 65.10 cm`, `maxFrameJumpCm = 0.600 cm`, **`resetRestoredAll = true`**, `180`-frame [`v71_ue5_detachment_sequence.mp4`](file:///D:/3d-artworks/eye/09_VALIDATION/v71_ue5/v71_ue5_detachment_sequence.mp4) (`3,873,673` B).

### Real-Time WebGL Viewer (`http://127.0.0.1:8080/`)
- Added pooled [`DetachedFlowersPool.tsx`](file:///D:/3d-artworks/eye/viewer/src/components/DetachedFlowersPool.tsx) (`8` slots + `72`-mote `InstancedMesh` sharing `windUniforms`), `T` / `R` hotkeys, and zero dev UI (`imgTagCount = 0`).
- Verification ([`v71_webgl_report.json`](file:///D:/3d-artworks/eye/09_VALIDATION/v71_viewer/v71_webgl_report.json)): `consoleErrors = []`, `pageErrors = []`, `flightChangedFromRest = true`, `flightStats.active = 3` (`DRIFTING`), `dissStats.aliveMotes = 12` (`DISSOLVING:0.10`), `resetStats.active = 0, aliveMotes = 0`.
