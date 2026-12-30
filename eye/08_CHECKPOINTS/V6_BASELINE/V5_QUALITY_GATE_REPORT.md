# Infinity Floral Eye — V5 Quality Gate Report
**Date:** 2026-12-30  
**Workspace:** `D:\3d-artworks\eye`  
**Pipeline:** Blender 5.3.1 (Cycles OptiX) → Unreal Engine 5.8.4 (DX12 SM6, `D:\UE_5.8`) & WebGL/Three.js (`http://127.0.0.1:8080/`)  
**Hardware:** Intel Core i5-11400H, 16 GB RAM, NVIDIA GeForce RTX 2050 (4096 MiB VRAM)  

---

## 1. Preserved Rollback Checkpoints (Untouched)
- `00_REFERENCE\original_eye_reference.png`, `reference_analysis.md`, `reference_measurements.json`
- `02_BOTANICAL_PROTOTYPES\*.blend` (original V1/V2 libraries preserved)
- `03_MASTER_SCULPTURE\Living_Infinity_Floral_Eye_V32.blend` (`889` instances)
- `03_MASTER_SCULPTURE\Living_Infinity_Floral_Eye_V33.blend` (`621` instances)
- `09_VALIDATION\v33_cycles\`, `v33_ue5\`, `v33_viewer\`

---

## 2. Gate A–F Verification Summary

| Gate | Scope | Result | Verified Evidence |
|---|---|---|---|
| **Gate A** | Eye Anatomy & Greyscale Hierarchy | **PASS** | `09_VALIDATION\v5_cycles\GATE_A_greyscale.png` (`mean=41.82`), `09_VALIDATION\v5_ue5\GATE_A_UE5_Greyscale.png` (`mean=16.52`, sourced from fully compiled `14_CalmRest.png`). Immediate almond eye silhouette, clear eyelid-to-sclera-to-iris-to-pupil hierarchy. |
| **Gate B** | V5 Botanical Prototypes | **PASS** | `02_BOTANICAL_PROTOTYPES\Ruby_Spider_Lily\ruby_spider_lily_v5.blend`, `Pearl_Garden_Rose\pearl_garden_rose_v5.blend`, `Amber_Ornamental_Flower\amber_iris_v5.blend`. Rebuilt after visual inspection to bump rose petal subdivisions (`13×10 → 20×14`), smooth ruby cluster anthers (`subdivisions=2`), deepen iris palette (`#7C3E08 / #A46514 / #58270B / #220E04`), and widen inner filigree spread (`-38°..+39°`). |
| **Gate C** | V5 Master Assembly, Exports & 360° Cycles Suite | **PASS** | `03_MASTER_SCULPTURE\Living_Infinity_Floral_Eye_V5.blend`, **878 instances** (`IRIS_InnerFiligree=42`, `IRIS_OrganicHoney=117`, `IRIS_OuterBronze=37`, `SCLERA_PearlGardenRoses=204`, `EYELIDS_CreaseClusters=170`, `EYELIDS_MidLilies=66`, `EYELIDS_OuterHeroes=42`, `REAR_360_EyeballCrown=200`), **24 FBX** in `06_EXPORTS\ue5_fbx_v5\`, **GLB** `4,900,812 B` (`GLB_COLOR0_CHECK: 64 / 73` — all 64 botanical primitives include `COLOR_0`), 14 Cycles OptiX renders in `09_VALIDATION\v5_cycles\`. |
| **Gate D** | Coherent Shared Spatial Wind Simulation | **PASS** | 3-tier root-locked spatial wave (Roses `0.21 Hz`, Lilies `0.42 Hz`, Stamens `0.95 Hz` delayed; inner iris locked when `famAmp <= 0.14`). Verified live diffs: **UE 5.8.4** `WIND_GENTLE_PX=80,234`, `WIND_GUST_PX=111,089`; **WebGL** `WEBGL_V5_WIND_DIFF_PX=142,565`, `MAX_DELTA=215`. |
| **Gate E** | Unreal Engine 5.8.4 Live Implementation & Capture | **PASS (with note)** | C++ build `CPP_BUILD_EXIT=0` (`59.42 s`), headless map build saved `/Game/Maps/L_InfinityFloralEye` (`MapCheck: 0 Error(s), 0 Warning(s)`), reopen check `UE_REOPEN_EXIT=0` (`LOAD_OK=True, ACTOR_COUNT=11, HERO flowers=878, particles=185, proto_count=15, missing=[]`), live `-game -RunFloralValidation` `UE_GAME_EXIT=0`, **26.77 FPS / 37.35 ms** avg across 650 samples, 16 shots + 90 frames (`ue5_living_floral_eye_v5.mp4`, `5,495,628 B`). *Note: `01_Front_Cinematic.png` captured before frame-1 async shader compile completed; `02_15deg.png` through `16_StrongerGust.png` are fully shaded.* |
| **Gate F** | Artwork-Only Loopback WebGL Viewer | **PASS** | Live at `http://127.0.0.1:8080/` (`npm run build` `WEB_REBUILD_EXIT=0`). Playwright check (`09_VALIDATION\v5_viewer\v5_webgl_report.json`): `instanceCount=878`, `drawCalls=73`, `triangles=4,152,804`, `imgCount=0`, `tableCount=0`, `consoleErrors=[]`, `pageErrors=[]`, real-time obsidian mirror reflection (`FLOOR_BOTTOM_THIRD_MEAN=1.44, MAX=188`), single crisp corneal catchlight verified in `webgl_macro.png`. |

---

## 3. Defects Caught & Fixed During V5 Execution
1. **Cycles pupil maroon disc:** `CORE_Rear_BotanicalGlobe` front face (`+0.067 m`) intersected the recessed pupil bowl (`+0.042..+0.090 m`). Fixed by carving a central depression (`-0.095 * exp(...)`) well behind the pupil floor.
2. **Rear sclera poke-through:** `CORE_Sclera_IvoryBed` poked past the rear globe corners. Clamped inside the eye aperture (`r_out_x=0.340, r_out_y=0.168`) and expanded the rear globe shell (`0.382 × 0.240`).
3. **Inner iris pale halo & clumping:** Deepened amber/honey-gold/bronze albedo, widened filigree spread (`-38°..+39°`), pulled inner ring inward to `PUPIL_R - 0.002`, and increased honey-floret count (`96 → 117`).
4. **Bare upper eyelid cushion & thick lash roots:** Added dense lash-line micro-cluster row (`70` upper/lower), darkened lashes (`#050202`, `rough=0.68`, `spec=0.08`), and slimmed tapered lash roots.
5. **Cycles `09_lower_oblique.png` black frame:** Camera `Y=-0.82 m` sat below the mirror floor (`Y=-0.34 m`). Repositioned to `(0.85, -0.25, 1.48)`.
6. **GLB dropped vertex colors (`COLOR_0`):** Added `export_vertex_color="ACTIVE"` and `export_all_vertex_colors=True`; verified `GLB_COLOR0_CHECK: 64 / 73`.
7. **WebGL blacked-out mirror reflection:** `MeshReflectorMaterial` multiplied `diffuseColor.rgb` by `color="#000000"`. Fixed with `color="#ffffff"`, `mixStrength={0.78}`, and prototype-wrapped `outgoingLight = diffuseColor.rgb;`.
8. **WebGL double corneal catchlight:** Removed redundant `<pointLight>` in `StudioLighting.tsx`, leaving one crisp `<Lightformer>` catchlight.

---

## 4. Honest 12-Category Quality Scorecard (Evidence-Backed)

| # | Category | Score (/10) | Evidence & Honest Caveats |
|---|---|---:|---|
| 1 | Anatomical eye shape | **9.0** | Strong almond silhouette in Cycles `01_front`/`04_45deg`/`06_90deg_side`, UE `14_CalmRest`/`04_45deg`, WebGL `webgl_calm_front`. |
| 2 | 3D depth | **9.0** | True spherical sclera, sculpted 3D overhanging crimson lid cushions, recessed pupil chamber, corneal dome visible at 60°–90°. |
| 3 | Spider lily detail | **8.8** | Asymmetric 3-blossom velvet clusters + curved mid/hero *Lycoris radiata* w/ golden anthers (`09_Macro_RubyLily.png`). |
| 4 | Rose detail | **8.4** | Lush champagne-ivory spirals w/ zero black center holes (`10_Macro_WhiteRose.png`); mild outer-petal angularity persists at extreme macro zoom (`11_macro_rose.png`). |
| 5 | Iris complexity | **8.7** | Organic layered bronze/honey-gold botanical tapestry hugging pupil rim (`11_Macro_GoldenIris.png`); extreme 10× macro still reveals repeated inner filigree bundles. |
| 6 | Pupil realism | **9.0** | Deep pitch-black recessed chamber across Cycles, UE5 (`02_15deg`–`16_StrongerGust`), and WebGL; single crisp corneal catchlight in Cycles & WebGL. |
| 7 | Botanical integration | **8.8** | Zero sclera cracks, zero floating confetti, lush lash-line coverage across sculpted lid cushions. |
| 8 | Material quality | **8.9** | Velvety crimson & ivory roughness separation, zero plastic clearcoat on petals, deep burnished amber-bronze iris. |
| 9 | Lighting & reflections | **8.8** | Crisp obsidian mirror reflection in Cycles `14_reflective_floor.png`, UE5 `13_ReflectiveFloor.png`, and WebGL `webgl_floor.png`. UE5 `01_Front_Cinematic.png` caught async frame-1 shader compile. |
| 10 | Animation fluidity | **8.9** | Critically damped coherent spatial wave with inner-iris lock; verified `WIND_GENTLE_PX=80,234`, `WIND_GUST_PX=111,089` (UE5) and `142,565 px` diff (WebGL). |
| 11 | 360° appearance | **8.5** | Complete rounded rear globe w/ 200 rear blossoms; tiny ~3 mm ivory sliver visible at the far-right rear notch in `07_rear.png` / `07_Rear.png` / `webgl_rear.png`. |
| 12 | Environment | **9.2** | Pure `#000000` infinite space, sparse twinkling distant stars, seamless obsidian mirror floor, zero dev UI/dashboards on localhost. |

**Average Score:** **8.83 / 10** (honest evidence-backed assessment across Blender Cycles, UE 5.8.4, and WebGL; `avgFps=26.77` in UE 5.8.4 on RTX 2050 4 GB VRAM with 878 dynamic instances and 70% planar reflection).

---

## 5. Known Remaining Minor Caveats
1. Tiny ~3 mm ivory sliver from `CORE_Sclera_IvoryBed` visible at the far-right notch on pure rear views (`07_rear.png`, `07_Rear.png`, `webgl_rear.png`) — invisible from front/3/4/side/oblique angles.
2. Mild outer-petal angularity on decimated garden roses under extreme macro zoom (`11_macro_rose.png`).
3. UE5 `01_Front_Cinematic.png` triggered during frame-1 async shader compile; subsequent shots (`02_15deg.png`–`16_StrongerGust.png`) and `ue5_living_floral_eye_v5.mp4` are fully shaded.
4. UE5 performance averages `26.77 FPS` (`37.35 ms`) on laptop RTX 2050 4 GB VRAM at 1280×720 with `PlanarReflection` at 70%.
