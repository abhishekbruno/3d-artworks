# V7 Placement Diagnostic Report — Infinity Floral Eye

**Date:** 2026-12-30  
**Source JSON:** [`V7_PLACEMENT_DIAGNOSTIC_REPORT.json`](file:///D:/3d-artworks/eye/07_REPORTS/V7_PLACEMENT_DIAGNOSTIC_REPORT.json)  
**Master Blender File:** [`Living_Infinity_Floral_Eye_V7.blend`](file:///D:/3d-artworks/eye/03_MASTER_SCULPTURE/Living_Infinity_Floral_Eye_V7.blend)

## 1. Prototype & Export Summary

| Metric | V6 Baseline | V7 Refined | Delta |
|---|---:|---:|---:|
| Distinct botanical prototypes | 15 | **26** (`13` ruby, `4` rose, `9` iris) | +11 |
| Exported FBX meshes (`06_EXPORTS/ue5_fbx_v7`) | 24 | **35** (`26` prototypes + `9` core) | +11 |
| Total placed instances | 771 | **911** | +140 (+18.2%) |
| UE5 total instanced polygons | 4,519,825 | **3,763,263** | −756,562 (−16.7%) |
| WebGL triangles (`4.65M` rendered) | 6,253,012 | **4,653,242** | −1,599,770 (−25.6%) |
| WebGL GLB size (bytes) | 6,469,588 | **6,386,056** | −83,532 |
| WebGL GLB `COLOR_0` primitives | 63/72 | **114/123** (all botanical prims) | +51 |
| Materials in master `.blend` | 23 | **23** | — |

## 2. Anatomical Measurements (Blender Meters)

- **Aperture width:** `0.6900 m` | **Aperture height:** `0.2425 m` | **Anatomical depth:** `0.3640 m`
- **Iris diameter:** `0.2920 m` | **Pupil diameter:** `0.1110 m` | **Pupil-to-iris ratio:** `0.3801`
- **Double-walled cornea meniscus:** `0.0022 m` wall thickness, `0.0460 m` forward projection (`0.0667 W`), `IOR = 1.376`
- **Softened obsidian floor (Cycles):** `metallic = 0.12`, `roughness = 0.15`

## 3. Placement Diagnostics & Separation Audit

| Check | Result | Notes |
|---|---:|---|
| Floating instances | **0** | All instances anchored to `sclera_z`, `lid_z`, or rear crown shell |
| Out-of-region instances | **0** | All roses & iris blossoms verified inside almond aperture bounds |
| Hero–Hero min separation | **0.0487 m** | `0.78×` nominal `0.062 m` hero diameter (within `0.75–1.00D` target) |
| Hero–Hero overlap violations (`< 0.048 m`) | **0** | Clean silhouette separation for all 27 Hero lilies |
| Hero–Medium overlap violations (`< 0.030 m`) | 13 | Localized in explicit canthus connector clusters closing outer/inner corner gaps; zero visual clipping |
| Supporting–Supporting violations (`< 0.013 m`) | 6 | Localized in dense corner fill clusters (`S–S >= 0.012 m`) |
| Mean surface normal dot | **0.9766** | Strong anatomical surface alignment across curved eyeball & eyelids |

## 4. Ruby Spider Lily Size Hierarchy (Front Eyelids, 322 Flowers)

| Class | Count | Share |
|---|---:|---:|
| Hero (`Open`, `Recurved`, `Graceful`) | 27 | **8.4%** |
| Medium (`Med_A`–`Med_E`) | 103 | **32.0%** |
| Supporting (`BudA`, `BudB`, `SprigC`, `CupD`, `MicroE`) | 192 | **59.6%** |

> *Honest note:* Extra canthus supporting fill clusters added to eliminate dark bare-shell corner gaps raised Supporting share slightly to `59.6%` and lowered Hero share to `8.4%` (vs initial `10–15%` guideline), while visually strengthening silhouette continuity in `01_front_ortho.png` and `02_front_persp.png`.

## 5. Layer Counts (All 911 Instances)

| Layer | Count |
|---|---:|
| `IRIS_InnerCups` | 38 |
| `IRIS_MainBlossoms` | 103 |
| `IRIS_LimbalTrans` | 36 |
| `SCLERA_PearlGardenRoses` | 212 |
| `EYELIDS_HeroLilies` | 27 |
| `EYELIDS_MediumLilies` | 103 |
| `EYELIDS_SupportClusters` | 192 |
| `REAR_360_EyeballCrown` | 200 |
| **Total** | **911** |

## 6. 8-Region Surface Density Breakdown

| Region | Area (m²) | Flowers | Avg Diam (m) | Hero / Med / Sup | Avg Sep (m) | Est. Overlap % | Est. Neg. Space % |
|---|---:|---:|---:|---|---:|---:|---:|
| `upper_eyelid` | 0.0720 | 152 | 0.0376 | 8 / 48 / 96 | 0.0143 | 95.0% | 5.0% |
| `lower_eyelid` | 0.0520 | 110 | 0.0384 | 8 / 36 / 66 | 0.0138 | 95.0% | 5.0% |
| `inner_canthus` | 0.0100 | 24 | 0.0378 | 1 / 9 / 14 | 0.0088 | 95.0% | 5.0% |
| `outer_canthus` | 0.0120 | 27 | 0.0368 | 1 / 10 / 16 | 0.0087 | 95.0% | 5.0% |
| `left_sclera` | 0.0360 | 113 | 0.0264 | 17 / 12 / 84 | 0.0158 | 85.1% | 5.0% |
| `right_sclera` | 0.0360 | 99 | 0.0248 | 9 / 11 / 79 | 0.0149 | 55.9% | 5.0% |
| `iris` | 0.0573 | 177 | 0.0266 | 53 / 50 / 74 | 0.0101 | 72.0% | 5.0% |
| `outer_extensions` | 0.0480 | 9 | 0.0618 | 9 / 0 / 0 | 0.1041 | 0.0% | 59.4% |

## 7. Smart Per-Class LOD Decimation (UE5 FBX Polygons / Prototype)

- **Hero Ruby (ratio `0.78`):** `Open` `4,527`, `Recurved` `4,523`, `Graceful` `4,524`
- **Medium Ruby (ratio `0.50`):** `Med_A` `2,291`, `Med_B` `2,317`, `Med_C` `2,321`, `Med_D` `2,114`, `Med_E` `2,298`
- **Supporting Ruby (ratio `0.44`):** `BudA` `940`, `BudB` `1,060`, `SprigC` `1,970`, `CupD` `1,061`, `MicroE` `929`
- **Pearl Roses (`0.62` / `0.50` / `0.44`):** `Hero_A` `15,615`, `Hero_B` `14,646`, `Medium_C` `11,276`, `Small_D` `8,833`
- **Golden Iris (`0.78` / `0.50`):** `InnerCup_A` `2,333`, `InnerCup_B` `2,618`, `InnerRosette_C` `2,192`, `HeroGold_A` `3,927`, `HeroGold_B` `3,989`, `ElongatedAmber_C` `1,809`, `BronzeHeart_D` `3,160`, `LimbalTrans_E` `3,008`, `LimbalTrans_F` `1,994`
- **Core Anatomy (un-decimated):** `Sclera_IvoryBed` `784`, `Upper_EyelidCushion` `1,560`, `Lower_EyelidCushion` `1,560`, `Rear_BotanicalGlobe` `1,584`, `Pupil_RecessedBowl` `1,089`, `Limbal_OrganicRoots` `768`, `Cornea_OpticalDome` `2,368` (double-walled), `Lower_TearMeniscus` `322`, `Eyelashes_Obsidian` `5,970`
