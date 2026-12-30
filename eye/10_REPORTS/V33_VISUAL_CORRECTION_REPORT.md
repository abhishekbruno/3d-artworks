# V3.3 Critical Visual Correction Report — Living Infinity Floral Eye

**Date:** 2026-12-30  
**Workspace:** `D:\3d-artworks\eye`  
**Rollback Checkpoints Preserved:** `03_MASTER_SCULPTURE\Living_Infinity_Floral_Eye_V32.blend`, `Infinity_Floral_Eye.blend`, original `02_BOTANICAL_PROTOTYPES\*.blend`, `00_REFERENCE\*`

## 1. Root Causes Corrected (V3.2 → V3.3)

| V3.2 Defect | V3.3 Correction Applied |
|---|---|
| Chaotic circular red wreath obscuring eye silhouette | Added sculpted dark velvet `CORE_Eyelid_MarginRim`, sweeping eyelashes above eyelid flowers, and disciplined 3-band red spider lily distribution (`Band 1` 3 upper/2 lower parallel fold rows, `Band 2` curved mid crest, `Band 3` restrained outer hero contour) |
| Dark brown-grey holes inside pearl-white rose centers | Re-calibrated `MAT_Rose_CoreShadow` (`#B5ACA0`) and `MAT_Rose_InnerBlush` (`#C6BEB2`) to warm champagne-ivory with smooth `42%` crease AO (`0.38–1.0` range) and velvety `Roughness 0.74–0.82` |
| Spiky metallic gear-like golden iris | Replaced spear spikes with `SM_Iris_Collarette_Petal` (soft rounded overlapping honey-gold petals hugging `r=0.056–0.074 m`) plus `90` dense rounded amber/bronze botanical rosettes (`126` total continuous iris florets) |
| Floating petals/confetti & brown WebGL floor haze | Removed drifting petals & pollen motes across UE5 and WebGL; kept only sparse distant twinkling stars; stripped direct/ambient light shading on WebGL `ReflectiveFloor.tsx` (`outgoingLight = vec3(0.0)`) so the floor dissolves seamlessly into `#000000` |
| Heavy triangle count (`889` instances / `22.46 FPS`) | Curated `621` cleaner instances → **UE 5.8.4 jumped to `33.79 FPS` (`29.60 ms`!)** and WebGL dropped from `3.69M` to `2.27M` tris (`61` draw calls) |

## 2. Verified Multi-Pipeline Results

| Pipeline | Instances | Perf / Frame Time | Wind Verification | Errors |
|---|---|---|---|---|
| **Blender 5.3.1 Cycles OptiX** | `621` (`131` roses, `126` iris, `212` eyelid lilies, `152` rear) | 11 acceptance renders + `GATE_A_greyscale.png` (`mean 58.48`) | Reference | 0 Python errors |
| **Unreal Engine 5.8.4** | `621` flowers + `185` stars, `11` actors | **`33.79 FPS`** (`29.60 ms` @ 1280×720, `812` samples) | Gentle: `129,353 px` · Gust: `165,828 px` | `REOPEN_EXIT_CODE=0`, `GAME_EXIT_CODE=0`, `0` shader errors |
| **WebGL Viewer (`http://127.0.0.1:8080/`)** | `621` flowers (`2.27M` tris, `61` draw calls) | Real-time Chrome WebGL | `181,191 px` (`mean 7.2170`) | `0` console, `0` page, `0` `<img>`, `0` tables |

## 3. Honest Remaining Minor Notes

1. **WebGL `IRIS_Golden_Collarette` wind displacement:** At peak wind (`uWindStrength=1.2`), the outer shader sway nudged a couple of inner collarette petals slightly inward over the dark pupil in `09_VALIDATION\v33_viewer\webgl_wind_front.png` (cleanly circular at calm/floor views). UE 5.8.4 keeps a crisp circular pupil across all wind states.
2. **Cycles offline pupil chamber:** Cycles' dielectric Fresnel cornea over diffuse `#030203` showed a muted warm-grey interior disc in `10_pupil_cornea.png`; both UE 5.8.4 and WebGL render a deep obsidian-black recessed pupil bowl.
3. **UE 5.8.4 headless build exit:** `build_ue5_project.py` logged `BUILD_EXIT_CODE=3` from a post-save `UnrealEditor-SemanticSearch.dll` teardown AV *after* logging `Saved level /Game/Maps/L_InfinityFloralEye`. Clean reopen (`REOPEN_EXIT_CODE=0`) and live `-game` (`GAME_EXIT_CODE=0`) both exited `0`.
4. **UE Shot 13 mirror reflection contrast:** Clean and free of any light-disc artifact or horizon line; reflection intensity at the lower edge is intentionally subtle on `#000000`.
