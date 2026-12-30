# V7.1 Detachment Baseline Record
**Date:** 2026-12-30  
**Checkpoint:** `D:\3d-artworks\eye\08_CHECKPOINTS\V7_1_DETACHMENT_BASELINE\`  
**Authoritative Master (DO NOT OVERWRITE):** `03_MASTER_SCULPTURE\Living_Infinity_Floral_Eye_V7.blend`  
**V7.1 Working Scene:** `03_MASTER_SCULPTURE\Infinity_Floral_Eye_V7_1.blend`

## Preserved V7 Scene Metrics & Coordinate Systems
- **Aperture dimensions:** `0.6900 m × 0.2425 m` (outer botanical span `~0.91 m` wide, depth `0.3640 m`)
- **Iris / Pupil:** Iris `0.2920 m`, Pupil `0.1110 m` (`0.3801R`), Double-walled cornea meniscus `0.0022 m` (`IOR 1.376`, forward projection `0.0460 m`)
- **Reflective floor:** Blender `Y = -0.34 m`, UE5 `Z = -34.0 cm` (eye origin UE5 `Z = +12.0 cm`)
- **Blender coordinate system:** meters, `X` horizontal, `+Y` up, `+Z` forward toward camera
- **UE 5.8.4 coordinate system:** centimeters, `X` forward, `Y` horizontal, `Z` up (`B_ROT` transform)
- **Botanical prototypes:** `26` distinct variants (`13` ruby spider lilies, `4` pearl garden roses, `9` golden iris blossoms)
- **Total placed instances:** `911` (`IRIS_InnerCups=38`, `IRIS_MainBlossoms=103`, `IRIS_LimbalTrans=36`, `SCLERA_PearlGardenRoses=212`, `EYELIDS_HeroLilies=27`, `EYELIDS_MediumLilies=103`, `EYELIDS_SupportClusters=192`, `REAR_360_EyeballCrown=200`)
- **Reversibility invariant:** All V7 source prototypes and `Living_Infinity_Floral_Eye_V7.blend` remain untouched; every detachment operates via non-destructive pooled linked meshes / HISM hide-restore with exact reset to original rest transform.
