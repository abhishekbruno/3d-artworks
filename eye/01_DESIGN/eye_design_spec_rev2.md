# Eye Design Specification — GATE A Revision 2 (Organic Botanical Architecture)

**Status:** **GATE A REVISION 2 — Awaiting Approval (No Gate B Flower Modelling Started)**  
**Preserved v1 Files:** `eye_guide_curves.blend`, `eye_design_spec.md`, `gate_a_metrics.json`, and `design_renders/gate_a_*.png` remain untouched.  
**Revision 2 Scene:** [`eye_guide_curves_rev2.blend`](file:///D:/3d-artworks/eye/01_DESIGN/eye_guide_curves_rev2.blend)

---

## 1. Preserved Foundation (Identical to v1)
- **Coordinate System:** Origin `(0, 0, 0)` at eye/iris center; `X` horizontal (`-X` inner nasal canthus, `+X` outer temporal canthus); `Y` vertical (`+Y` upper brow/lid, `-Y` lower cheek/lid); `Z` sculpture depth (`+Z` forward toward frontal camera, `-Z` rear structural support).
- **Almond Eye Aperture:** `0.690 × 0.305 m` (`2.26:1`), `INNER_C = (-0.365, -0.024) m`, `OUTER_C = (+0.325, +0.020) m`.
- **Iris & Pupil:** `IRIS_R = 0.146 m` (`Ø 0.292 m`), `PUPIL_R = 0.056 m` (`Ø 0.112 m`, `38.4%` of iris diameter).
- **Camera Directions:** Frontal ortho `(0, 0, +2.5)`, Pure side ortho `(-2.0, 0, 0)` looking `+X` (`+Y` up, `+Z` right), Three-quarter `35°`, Elevated oblique.

---

## 2. Structural Changes Eliminating Mechanical Appearance
1. **Removed outer oval casing & thick border ring:** Deleted `CLAY_CornerBridge_Collar` and the continuous `CURVE_OuterFloralSilhouette_Guide` pipe ring. Replaced with a **discreet, recessed scalloped armature (`CLAY_Discreet_RearArmature`)** tucked strictly behind the core (`Z = -0.018..-0.006 m`), leaving open dark negative-space pockets around irregular outer botanical extensions.
2. **Organic undulating eyelids (no parallel wire rails):** Upper and lower eyelids are distinct, asymmetric sculpted clay cushions (`MainBand` + `SecondaryZone`) with subtle organic ridge modulation and natural feathered tapers at the canthi.
3. **5 scalloped botanical iris terraces (no visible spokes):** Construction radial spokes moved to hidden reference collection `00_Construction_Refs_HIDDEN` (`hide_render = True`). Visible iris regions are organically scalloped stepped jewellery beds for Inner Gold Petals, Amber Flowers, Bronze Structures, Fine Radial Filaments, and Outer Iris Transition.
4. **Non-overlapping flower placement cushion guides (no final flowers):**
   - `GUIDE_HeroSpiderLilies` — large upper crest & outer-canthus plume bloom spaces (`r = 3.4..4.8 cm`).
   - `GUIDE_MediumSpiderLilies` — mid-scale arching blooms weaving upper & lower contours (`r = 2.1..3.1 cm`).
   - `GUIDE_SupportingRedFlowers` — smaller transitional cushions bridging lids to outer clusters (`r = 1.0..1.8 cm`).
   - `GUIDE_ScleraRoseSockets` — non-overlapping multi-scale cushion sockets strictly inside the left/right almond sclerae with clean iris & lid clearance (`r = 0.6..1.8 cm`).
   - `GUIDE_IrisFloralSockets` — radial staggered placement beds across the amber & bronze iris terraces.
   - `GUIDE_Eyelashes_And_Filaments` — delicate clustered organic Bezier lash guides & sweeping forward-projecting stamen/filament depth arcs (`+Z`).

---

## 3. Color-Coded Placement Guide Legend (`gate_a_rev2_front_placement_guides.png`)
| Region | Hex Color | Role |
|---|---|---|
| Hero Spider Lilies | `#C8283E` | Primary large outer crest & temporal wing blooms |
| Medium Spider Lilies | `#8E1B30` | Secondary rhythmic botanical arch blooms |
| Supporting Red Flowers / Lid Bands | `#5E1222` | Eyelid floral cushions & transition clusters |
| Sclera Rose Sockets | `#E8EEF5` | Non-overlapping miniature garden-rose spaces |
| Iris Inner Gold Petals | `#E5B44A` | Inner scalloped golden crown terrace |
| Iris Amber Flowers | `#C87C26` | Mid amber ornamental flower ring |
| Iris Bronze & Filaments | `#7A4620` | Outer bronze wreath & radial filigree trough |
| Pupil Well / Lens | `#0A0A0D` | Deep black recessed crystal center |
| Eyelashes & Filaments | `#C8C2B8` | Clustered lashes & forward depth arcs |

---

## 4. Visual Hierarchy
1. Almond-shaped eye silhouette
2. Rich asymmetric upper & lower red botanical eyelids
3. White pearl rose sclera field
4. Elaborate multi-region amber/bronze/gold floral iris
5. Deep black recessed pupil
6. Fine botanical ornamentation & eyelashes
