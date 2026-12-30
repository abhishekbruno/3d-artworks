# Living Infinity Floral Eye — V3.2 Workspace Audit & Technical Design

**Date:** 2026-12-30  
**Workspace:** `D:\3d-artworks\eye`  
**Budget:** ₹0 (local tools only; loopback `127.0.0.1`)

## 1. Environment & Asset Audit

- **GPU:** `NVIDIA GeForce RTX 2050` (`4096 MiB` VRAM, driver `621.47`)
- **Modelling & Offline Render:** `Blender 5.3.1` (Cycles OptiX)
- **Real-Time Engine:** `Unreal Engine 5.8.4` (`D:\UE_5.8`)
- **Project Status:** `ue5_project\InfinityFloralEye.uproject` exists and compiles cleanly (`CPP_EXIT_CODE=0`, `REOPEN_EXIT_CODE=0`, `11` actors, `870` flower instances).
- **Interactive WebGL Viewer:** `viewer\` (React + TypeScript + Vite + Three.js + R3F + Drei) builds cleanly and runs on loopback `http://127.0.0.1:8080`.
- **Preserved Authoritative Assets (Untouched):**
  - `00_REFERENCE\original_eye_reference.png`, `reference_analysis.md`, `reference_measurements.json`
  - `02_BOTANICAL_PROTOTYPES\ruby_spider_lily.blend`, `pearl_garden_rose.blend`, `amber_ornamental_flower.blend`
  - `Infinity_Floral_Eye.blend` (`2.58 MB`)
  - `exports\Infinity_Floral_Eye.glb` (`3.44 MB`)
  - `renders\*.png`

## 2. Root Causes Identified from Prior Iterations

1. **Flat curvature (`Problem A`):** Prior `sclera_z` only bulged `~2.2 cm` across `70 cm`, making 45° and pure side profiles look shallow rather than spherical.
2. **Glossy glass/plastic petals (`Problems D & E`):** Prior `MSM_CLEAR_COAT` / `ClearCoat=0.92` and `Roughness=0.12–0.28` created coral-plastic speculars on spider lilies and clipped white highlights on roses.
3. **Flat metallic iris ring (`Problem F`):** Prior `SM_Pupil_GoldRing` and `SM_Iris_LimbalRing` read as rigid rings rather than organic botanical root transition + recessed pupil chamber + cornea dome.
4. **Incomplete 4-layer optical eye:** Lacked a recessed concave pupil chamber, organic limbal roots/buds, transparent `IOR 1.376` cornea dome with single crisp catchlight, and wet lower tear meniscus.
5. **Unconnected / independent animation (`Problem C`):** WebGL viewer used loose per-instance math without unified critically-damped spatial wave propagation, separate botanical frequencies, or irregular `2–4%` pupil micro-dilation.
6. **UE 5.8.4 `SpotLight` disc artifact:** Large `source_radius` (`8–14 cm`) reflected as soft glowing circular discs on the flat `roughness=0.018` obsidian mirror floor.

## 3. V3.2 Technical Architecture

### Anatomical Eye Coordinate System (Blender meters / UE5 cm, eye faces `+Z_b` / `+X_ue`)
- **Spherical Sclera:** Radius `R_eye = 0.44 m` (`44 cm`), center `(0, 0, -0.345 m)` → central bulge `Z = +0.095 m`, inner/outer corners recede to `Z ≈ -0.025 m` (`~12 cm` true convex curvature).
- **Four-Layer Optical Centre:**
  1. `CORE_Pupil_RecessedBowl`: Concave matte velvet chamber (`#0E0A09`, `Roughness 0.94`), rim `Z = +0.088 m`, recessed floor `Z = +0.036 m`.
  2. `CORE_Limbal_OrganicRoots`: Dark charcoal-brown organic root ring + 72 irregular dark buds between iris (`r = 0.146 m`) and sclera roses.
  3. `CORE_Cornea_OpticalDome`: Transparent shell (`r = 0.168 m`, apex `Z = +0.122 m`), `IOR = 1.376`, `Roughness = 0.025`, Fresnel specular + single crisp off-centre catchlight.
  4. `CORE_Lower_TearMeniscus`: Narrow wet moisture strip along lower lid/sclera junction (`IOR = 1.34`, `Roughness = 0.028`).
- **Eyelids & 360° Rear Completeness:** Overlapping ruby spider lily eyelids project `+2.5–3.8 cm` ahead of the sclera rim (naturally shadowing upper 20–25% of sclera/iris); sculpted dark botanical rear calyx (`Z` to `-0.16 m`) densely wrapped by `~220` rear spider lilies and transitional buds.

### Vertex Color Encoding (`Color`, `BYTE_COLOR`, `CORNER` domain)
- **R (Movement weight):** `0.0` root-locked → smooth flex across petals → `1.0` stamen/anther tips.
- **G (Component tier / phase):** `0.10–0.32` rose petals, `0.36–0.65` lily/iris petals, `0.78–1.00` curved stamens/anthers.
- **B (Baked geometric crevice AO):** `0.22` deep petal creases/centers → `1.0` exposed outer rims (preserves fold separation in Greyscale Gate A).
- **A (Family amplitude):** `1.00` ruby lily, `0.22` pearl rose, `0.34` amber iris.

### Physically Calibrated Botanical Materials (NO ClearCoat on petals!)
| Family | Albedo | Roughness | Specular | Metallic | Sheen / SSS |
|---|---|---|---|---|---|
| Ruby Spider Lily | `#5A0A0E–#9E1418` | `0.68–0.86` | `0.15–0.28` | `0.0` | Sheen `0.35`, crimson SSS |
| Pearl-White Rose | Warm ivory `#C8C0B4` (max lum `0.76`) | `0.72–0.88` | `0.12–0.25` | `0.0` | Sheen `0.25`, 50–55% crease AO |
| Golden-Brown Iris | Amber/ochre `#A6681C–#C88E2E` / espresso centers | `0.55–0.78` | `0.22–0.38` | `0.0–0.12` | Warm SSS |
| Pupil Chamber | `#0E0A09` matte velvet | `0.94` | `0.05` | `0.0` | None |
| Cornea / Tear Line | Clear | `0.025–0.028` | Fresnel | `0.0` | IOR `1.376` / `1.34` |

### Shared Spatial Wind System (3 Frequency Profiles)
- **Pearl Roses:** `~0.21 Hz`, low amplitude breathing sway.
- **Ruby Spider Lilies:** `~0.42 Hz`, gentle sweeping spatial wave.
- **Stamens & Anthers:** `~0.95 Hz`, delayed trailing secondary motion.
- **Anatomical Micro-Motion:** Smooth irregular `2–4%` pupil dilation + subtle `±0.35°` eye micro-drift.
- **Quality Profiles:** Profile A (Real-time RTX 2050 4 GB VRAM: 1K textures, HISM/InstancedMesh, TSR, bounded particles) vs Profile B (Cycles OptiX cinematic renders).
