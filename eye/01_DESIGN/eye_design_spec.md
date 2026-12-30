# Eye Design Specification — Gate A (Anatomical Framework)

**Project:** Infinity Floral Eye — Clean-Room 3D Botanical Sculpture  
**Blender Version:** `5.3.1` (`Cycles OPTIX`)  
**Status:** **Gate A — Grey-Clay Framework (Awaiting Approval Before Gate B Flower Prototypes)**  
**Reference Analysis:** [`00_REFERENCE/reference_analysis.md`](file:///D:/3d-artworks/eye/00_REFERENCE/reference_analysis.md)

---

## 1. Local Coordinate System (Section 3.1 — Exact)

- **Origin `(0, 0, 0)`:** Eye / iris optical center.
- **`X` Axis:** Horizontal eye direction (`-X` = inner nasal canthus / caruncle, `+X` = outer temporal canthus).
- **`Y` Axis:** Vertical eye direction (`+Y` = upper eyelid / brow, `-Y` = lower eyelid / cheek).
- **`Z` Axis:** Sculpture depth (`+Z` = forward toward frontal camera, `-Z` = rear structural support).
- **Frontal Camera:** Orthographic on `(0, 0, +2.5)` looking toward `(0, 0, 0)` with **`+Y` world up**.
- **Pure Side Camera:** Orthographic on `(-2.0, 0, 0)` looking along `+X` with **`+Y` world up** (so **`+Z` front projects right**, **`-Z` rear support sits left**).

---

## 2. Normalized Anatomical Proportions (Overall Sculpture Width = `1.000 m`)

| Component | Dimensions / Radii | Notes |
|---|---|---|
| Full botanical guide envelope (`X × Y`) | `~1.000 × 0.720 m` | Organic almond-following contour (NO circular wreath) |
| Almond eye aperture (`W × H`) | `0.690 × 0.305 m` | **`2.26:1`** classic anatomical almond ratio |
| Inner nasal canthus (`-X`) | `(-0.365, -0.024) m` | Subtle downward dip accommodating caruncle cradle |
| Outer temporal canthus (`+X`) | `(+0.325, +0.020) m` | Gentle upward sweep |
| Iris outer diameter / radius | `0.292 m` / `0.146 m` | Centered at `(0, 0, 0)`, `42.3%` of aperture width |
| Pupil diameter / radius | `0.112 m` / `0.056 m` | Centered at `(0, 0, 0)`, **`38.4%`** of iris diameter |
| Upper eyelid fold width (center → corners) | `0.074 → 0.012 m` | Sculpted overhanging arch |
| Lower eyelid fold width (center → corners) | `0.056 → 0.010 m` | Softer asymmetric lower arch |

---

## 3. Parametric Cubic-Bezier Guide Curves

1. **`CURVE_UpperEyelid_Rim`:** `(-0.365, -0.024)` → `(-0.205, +0.155)` → `(+0.130, +0.194)` → `(+0.325, +0.020)`
2. **`CURVE_LowerEyelid_Rim`:** `(-0.365, -0.024)` → `(-0.190, -0.140)` → `(+0.135, -0.152)` → `(+0.325, +0.020)`
3. **`CURVE_UpperEyelid_Crease`:** Offset outward along upper rim normal by `lid_width_upper(u)`
4. **`CURVE_LowerEyelid_Crease`:** Offset outward along lower rim normal by `lid_width_lower(u)`
5. **`CURVE_InnerCanthus` & `CURVE_OuterCanthus`:** Closed corner cradle arcs anchoring nasal caruncle and temporal pinch.
6. **`CURVE_UpperSclera_Bound` & `CURVE_LowerSclera_Bound`:** Inset slightly inside the eyelid waterline framing the almond sclera rose beds.
7. **`CURVE_Iris_Circumference` (`r = 0.146 m`) & `CURVE_Pupil_Circumference` (`r = 0.056 m`):** Exact centered circles in `XY`.
8. **`CURVE_OuterFloralSilhouette_Guide`:** Asymmetric almond-hugging outer botanical envelope (zero circular wreath!).

---

## 4. Nine Named Anatomical Design Layers (Blender Collections)

1. `01_Primary_Silhouette` — Almond rim, canthi, and outer botanical guide curves.
2. `02_Upper_Eyelid_Architecture` — Overhanging 3D upper eyelid clay arch + crease curve + sculptural fold ribs.
3. `03_Lower_Eyelid_Architecture` — Complementary asymmetric lower eyelid clay arch + crease curve.
4. `04_Sclera_Region` — Smooth convex almond sclera dome + sclera boundary curves + caruncle cradle.
5. `05_Iris_Region` — 5 concentric stepped 3D iris clay tiers (`T1` inner bronze collar → `T2` inner gold rays → `T3` amber ring → `T4` bronze ring → `T5` outer limbal transition) + radial starburst guide spokes.
6. `06_Pupil_Region` — Independent recessed pupil well + separate convex obsidian-lens guide dome + circumference curve.
7. `07_Upper_Botanical_Ornamentation` — Almond-following clay massing tier + curved botanical flow guide splines.
8. `08_Lower_Botanical_Ornamentation` — Asymmetric lower clay massing tier + curved flow guide splines.
9. `09_Outer_Floral_Extensions` — Rear structural support armature (`Z = -0.020..-0.004 m`) + forward-projecting eyelash & filament depth guide curves (`Z = +0.048..+0.072 m`).

---

## 5. Eight-Level Z-Depth Architecture (`-0.020 m` to `+0.072 m`)

| Depth Level | Z Range (m) | Role |
|---|---|---|
| 1. Rear structural support | `-0.020` to `-0.004` | Recessed structural armature (never visible flat plate in front view) |
| 2. Rear flower structures | `-0.004` to `+0.008` | Outer botanical massing bed & recessed shadow base |
| 3. Pupil recessed well | `+0.004` to `+0.012` | Deep dark optical cavity |
| 4. Sclera dome | `+0.004` to `+0.020` | Convex almond curve peaking at center, receding to corners |
| 5. Iris concentric layers (`T1–T5`) | `+0.014` to `+0.025` | 5 stepped sculptural jewel rings |
| 6. Main eyelid arches | `+0.018` to `+0.038` | Overhanging upper (`+0.038`) & lower (`+0.028`) botanical arches |
| 7. Pupil lens crown | `+0.018` to `+0.024` | Smooth curved convex crystal lens guide |
| 8. Forward-projecting filaments & lashes | `+0.036` to `+0.072` | Delicate lash arcs & spider-lily stamen/filament depth guides |

---

## 6. Gate A Verification Target
- Pure grey clay, zero flowers, zero textures, zero reference image planes.
- Pure `#000000` infinite black world background (no floor, no horizon).
- Visually readable almond eye from **front**, **pure side**, **three-quarter**, and **elevated** views.
