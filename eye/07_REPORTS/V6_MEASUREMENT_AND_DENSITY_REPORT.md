# Infinity Floral Eye — V6 Measurement & Density Report
**Date:** 2026-12-30  
**Source JSON:** [V6_MEASUREMENT_AND_DENSITY_REPORT.json](file:///D:/3d-artworks/eye/07_REPORTS/V6_MEASUREMENT_AND_DENSITY_REPORT.json)  
**Baseline Checkpoint:** `08_CHECKPOINTS/V6_BASELINE/` (29 preserved V5 files)  

## 1. Anatomical Measurements (Blender World Space, meters)
| Measurement | Value | Ratio |
|---|---:|---:|
| Visible eye aperture width (`W`) | `0.6900 m` | `1.000 W` |
| Visible eye aperture height | `0.2425 m` | `0.351 W` |
| Maximum anatomical eye depth | `0.3640 m` | `0.528 W` |
| Iris outer diameter (`2R`) | `0.2920 m` | `0.423 W` |
| Pupil diameter | `0.1110 m` | `0.3801 R` (exact Phase 1.4 target) |
| Corneal forward projection | `0.0596 m` | `0.086 W` |
| Corneal IOR | `1.376` | Optical dome |
| Floating instances | `0` | Root-anchored via surface normals |

## 2. Red Spider Lily Size Hierarchy (Front Eyelids, Canthi & Extensions)
| Class | Count | Share | Phase 1.1 Target |
|---|---:|---:|---:|
| **Hero** (`SM_Ruby_Hero_A/B`, `24×10` smooth petals, bilobed UV anthers) | `30` | **`12.4%`** | `10–15%` |
| **Medium** (`SM_Ruby_Medium_A/B`) | `74` | **`30.6%`** | `30–35%` |
| **Supporting** (`SM_Ruby_Support_Cluster`, 2-blossom) | `138` | **`57.0%`** | `50–60%` |
| **Total front ruby flowers** | `242` | `100.0%` | — |

## 3. 8-Region Botanical Density Map
| Region | Area (m²) | Count | Avg Ø (m) | Hero / Med / Sup | Avg Sep (m) | Est. Overlap | Est. Neg Space |
|---|---:|---:|---:|---|---:|---:|---:|
| `upper_eyelid` | `0.0720` | `122` | `0.0376` | `8 / 34 / 80` | `0.0155` | `85.6%` | `5.0%` |
| `lower_eyelid` | `0.0520` | `91` | `0.0382` | `8 / 25 / 58` | `0.0169` | `95.0%` | `5.0%` |
| `inner_canthus` | `0.0100` | `9` | `0.0470` | `2 / 7 / 0` | `0.0125` | `61.2%` | `5.0%` |
| `outer_canthus` | `0.0120` | `11` | `0.0486` | `3 / 8 / 0` | `0.0146` | `70.6%` | `5.0%` |
| `left_sclera` | `0.0360` | `83` | `0.0296` | `19 / 15 / 49` | `0.0177` | `77.1%` | `5.0%` |
| `right_sclera` | `0.0360` | `56` | `0.0318` | `15 / 10 / 31` | `0.0187` | `50.6%` | `5.0%` |
| `iris` | `0.0573` | `190` | `0.0270` | `57 / 52 / 81` | `0.0083` | `83.4%` | `5.0%` |
| `outer_extensions` | `0.0480` | `9` | `0.0628` | `9 / 0 / 0` | `0.1034` | `0.0%` | `57.9%` |

## 4. Instance Counts, Exports & Real-Time Telemetry
- **Total V6 instances:** **`771`** (`IRIS_InnerWisps=44`, `IRIS_HeroGold=57`, `IRIS_AmberSprays=52`, `IRIS_LimbalBronze=37`, `SCLERA_PearlGardenRoses=139`, `EYELIDS_HeroLilies=30`, `EYELIDS_MediumLilies=74`, `EYELIDS_SupportClusters=138`, `REAR_360_EyeballCrown=200`)
- **Materials:** `23` | **FBX exports:** `24` (`06_EXPORTS/ue5_fbx_v6/`) | **GLB:** `6,469,588 B` (`COLOR_0`: `63/72` primitives)
- **UE 5.8.4 Instanced Polygons:** `4,519,825` | **UE 5.8.4 Live Telemetry** (`1280×720`, DX12 SM6, RTX 2050 4 GB VRAM, `PlanarReflection` 65%): **`23.77 FPS` / `42.08 ms`** across `786` samples, `18` shots + `120` frames (`ue5_living_floral_eye_v6.mp4`, `6,703,366 B`), `WIND_GENTLE_PX=71,159`, `WIND_GUST_PX=109,608`
- **WebGL Live Telemetry** (`http://127.0.0.1:8080/`): **`771`** instances, **`72`** draw calls, **`6,253,012`** triangles, `0` console/page errors, `0` `<img>`/`<table>` tags, `WEBGL_V6_WIND_DIFF_PX=117,297` (`MAX_DELTA=219`), `V6_FLOOR_BOTTOM_THIRD_MEAN=1.57` (`MAX=160`)
- **Cycles Exposure / Greyscale:** `EV 0.0`, `GATE_A_greyscale.png` mean = `39.42` | **UE5 `GATE_A_UE5_Greyscale.png`** (from `14_CalmRest.png`) mean = `15.36`
