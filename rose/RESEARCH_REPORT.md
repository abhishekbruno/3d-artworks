# Milestone 1 — Research Report, Botanical Anatomy Study & Rendering Diagnosis

**Project:** Holographic Ruby Rose (Crystal Ruby Glass Rose — Blender 5.3.1 + Unreal Engine 5.8.4 + Local React Three Fiber Viewer)  
**Date:** 2026-12-29  
**Status:** Milestone 1 Complete — **Awaiting Visual/Plan Approval Before Milestone 2 (Blender Geometry Rebuild)**  
**Scope Note:** Zero edits have been made yet to existing `.blend` files, Unreal assets, or `.ini` configurations. All existing assets are preserved in place inside `D:\art work\rose\`.

---

## 1. Verified Professional Resource Research Report

Every candidate resource was checked directly for live availability, actual contents, licensing, and ₹0 workflow compliance. No paid or unauthorized assets were downloaded.

| Resource Name | Source URL | HTTP / Verification Status | What It Provides | Useful Modelling / Rendering Techniques | Limitations | Licensing Information |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Rose Society (`rosesociety.org`)** | `https://www.rosesociety.org/` | **ERR** — TLS/SSL trust failure (could not establish secure channel) | Did not resolve as the official American Rose Society site. | None verified directly. | Unreachable/invalid TLS certificate; superseded by official `rose.org` below. | N/A |
| **American Rose Society (ARS)** | `https://rose.org/` | **OK — HTTP 200** (`Home - American Rose Society`) | Official horticultural reference defining rose classification (`single` 4–8, `semi-double` 13–25, `double` 25+, `very double` 45–50+ petals), corolla, 5-sepal calyx, receptacle/hypanthium, peduncle, prickles, and Hybrid Tea high-center spiral terminology. | Botanical proportion benchmarks: 5 calyx sepals, thickened urn-shaped receptacle (`hypanthium`), odd-pinnate serrated leaflets (`5–7` leaflets per compound spray), prickles (epidermal outgrowths, not true branches). | Text/terminology guides; official visual judging plates live in copyrighted ARS publications (*Handbook for Judging Roses*). | Copyright American Rose Society; used strictly as educational botanical terminology reference. |
| **Wikimedia Commons — *Rosa* Floral Diagram** | `https://commons.wikimedia.org/wiki/File:Rosa_floral_diagram.svg` | **OK — HTTP 200** (Downloaded: `rosa_floral_diagram.png`, `179,662` B & `.svg`, `20,346` B) | Vector floral whorl diagram (`* Ca5 Co5 A∞ G∞`) showing 5-merous calyx, corolla whorl alternation, stamen rings, and central carpels. | Exact angular phasing between the 5 sepals (`72°` spacing) and outermost petal ring so sepals cradle gaps beneath outer petals rather than blocking them. | Wild 5-petal archetype diagram; Hybrid Tea cultivars expand `Co` to 30–50+ spiral-imbricated petals. | **CC0 / CC BY-SA 4.0** (free for local reference with attribution). |
| **Wikimedia Commons — *Rosa* Longitudinal Hypanthium Section** | `https://commons.wikimedia.org/wiki/File:Flower_morphology_-_longitudinal_section_showing_achene_formation_and_hypanthium_in_Rosa-01.svg` | **OK — HTTP 200** (Downloaded: `rosa_longitudinal_hypanthium.png`, `150,524` B & `.svg`, `14,992` B) | Clean cross-section illustrating the perigynous cup/urn-shaped hypanthium, upward-attaching petals, outward-reflexing sepals, stamens, and internal ovaries. | Validates how the receptacle flares from peduncle to rim, where sepals and petals originate along the rim (not flat on top of a stick), and why petals arch outward above the green calyx. | Simplified schematic drawing (2D cross-section). | **CC0 / Public Domain**. |
| **Wikimedia Commons — Real Rose Bud Longitudinal Photo-Section** | `https://commons.wikimedia.org/wiki/File:Rose_flower_bud_longitudinal_cut_section_spanish_labels_ovario_estilo_estigma_estambre_p%C3%A9talo_s%C3%A9palo_recept%C3%A1culo_pedicelo.svg` | **OK — HTTP 200** (Downloaded PNG: `rosa_bud_section.png`, `693,640` B; `.svg` hit HTTP 429 rate limit) | Real macro photograph cross-section of a rose bud (Spanish labels: `pétalos`, `sépalos`, `estambres`, `estigmas`, `estilos`, `ovarios`, `receptáculo`, `pedicelo`). | Shows tight layered petal imbrication inside the bud, thin nested curvature, bulbous urn-shaped receptacle directly beneath the calyx flange, and exact thickness ratios. | Bud stage (closed); outer petals open and recurve further in mature bloom. | **GFDL / CC0 / CC BY-SA 3.0**. |
| **Superhive — *Animated Real Roses: Bloom FX Edition* (Mamba CG)** | `https://superhivemarket.com/products/animated-real-roses` | **ERR 403 Forbidden** (anti-bot protection on direct fetch; metadata verified via web search) | Commercial Blender 3.0–5.3+ Geometry Nodes pack with animated bloom rig, procedural petal size/shape/thickness controls, and photo-scanned PBR maps. | Confirms industry-standard workflow: root-pivoted base petal geometry, golden-angle spiral distribution, index-driven bloom/recurve curve, procedural thickness and subtle asymmetry. | Paid asset (`~$9.80–$62` depending on pack). Not purchased or downloaded (₹0 operating budget). | **GPL** (per Superhive listing metadata); used strictly as technique reference. |
| **CGTrader — Individual Rose Petal & Blooming Rose Assets** | `https://www.cgtrader.com/3d-models?keywords=rose+petal` | **HTTP 202** (JS/anti-bot challenge on direct fetch; metadata verified via web search) | Catalog of individual curved rose petal meshes, sub-d topologies, game-ready PBR rose collections, and rigged bloom flowers (`.blend`/`.fbx`/`.obj`). | Confirms clean individual petal topology best practices: quad grid subdivision, non-overlapping UVs, individual object identity per petal for bloom/interaction rigs, and edge-to-center thickness tapering. | Raw asset files may not be redistributed or scraped for AI datasets; paid/free catalog items not downloaded. | **Royalty-Free / No-AI** (typical CGTrader terms; verify per listing before any future download). |
| **Blender Geometry Nodes Rose Tutorials (e.g. Julian Pössnicker)** | `https://www.youtube.com/watch?v=...` *(via search metadata: "Blender tutorial: Bringing a digital rose to life" / "Make Blooming Roses in Blender Geo Nodes")* | Verified via web search summaries | Step-by-step procedural rose math: golden-angle phyllotaxis (`137.508°` / `2.39996 rad`), root-pivoted petals, index-mapped bud→heart→skirt curvature transition, outward recurve & lip droop. | Directly informs our Blender Python procedural-spiral generator so inner petals stay scrolled while middle/outer petals open wide and reflex into pointed Hybrid Tea lips. | Video tutorials vary by Blender version; we implement cleanly in native Blender `5.3.1` Python (`bmesh` + smooth `SubSurf`). | Educational reference only. |
| **Ruby Crystal Glass Photography & UE 5.8 Glass Shader Docs** | Epic UE5 Docs (Translucent Shading Models & Thin Translucent) + glass sculpture photography references | Verified via web search summaries | Explains "fire from within" ruby glass lighting (backlighting/sidelighting over dark velvet/obsidian, avoiding flat front light) and UE5 `Thin Translucent` (`TransmissionColor` + crisp white speculars) vs `Surface TranslucencyVolume` (blurry voxel lighting) vs `Surface ForwardShading` (heavy per-pixel). | Guides both Blender Cycles optical setup (`IOR 1.52`, thin rims catching backlight, Beer-Lambert absorption) and UE 5.8 upgrade (`MSM_ThinTranslucent` + `PCD3D_SM6` + studio reflection environment + shadow proxy). | Real-time rasterized translucency still cannot compute multi-bounce spectral caustics like Cycles; paired with radial caustic shader on platform glass. | Public documentation / optical theory. |

### Downloaded Local Botanical Reference Files (`D:\art work\rose\references\botanical\`)
- [rosa_floral_diagram.png](file:///D:/art%20work/rose/references/botanical/rosa_floral_diagram.png) (`179,662` B) & [rosa_floral_diagram.svg](file:///D:/art%20work/rose/references/botanical/rosa_floral_diagram.svg) (`20,346` B)
- [rosa_longitudinal_hypanthium.png](file:///D:/art%20work/rose/references/botanical/rosa_longitudinal_hypanthium.png) (`150,524` B) & [rosa_longitudinal_hypanthium.svg](file:///D:/art%20work/rose/references/botanical/rosa_longitudinal_hypanthium.svg) (`14,992` B)
- [rosa_bud_section.png](file:///D:/art%20work/rose/references/botanical/rosa_bud_section.png) (`693,640` B)

*(Note: All three PNGs were visually inspected via `read_file` and confirmed to be crisp, legible botanical diagrams/cross-sections. The third `.svg` hit Wikimedia HTTP 429 rate limiting, so the high-resolution PNG serves as the local copy.)*

---

## 2. Botanical Anatomy Study — Hybrid Tea Open Rose vs. Tulip Silhouette

A realistic **Hybrid Tea crystal rose** differs fundamentally from a tulip in four geometric ways:

1. **Central Spiral (6 tightly scrolled petals, `3.0–3.8 cm` L × `1.5–2.0 cm` W)**
   - In a real rose (matching the reference photo and `rosa_bud_section.png`), central petals do **not** surround a blunt red cylinder or sit at uniform radial heights. They tightly scroll and imbricate clockwise/counter-clockwise around a recessed high-center vortex with deep dark-crimson cavities (`#560016`) visible between thin overlapping walls.
2. **Inner Ring (8 cupped, inward-curling petals, `4.0–5.0 cm` L × `2.0–2.8 cm` W)**
   - Base narrows cleanly onto the hypanthium rim, belly curves strongly outward like a bowl, while the upper 25% curls slightly inward and sideways to overlap neighboring petals asymmetrically.
3. **Middle Ring (10 broad opening petals, `5.0–6.5 cm` L × `3.0–3.8 cm` W)**
   - Transitions from vertical cup to `35°–55°` flared opening angle. Edges exhibit soft organic waviness and the beginning of the signature **pointed/folded lip curl** (not a semicircular spoon).
4. **Outer Ring (8 wide flared & recurved petals, `6.0–7.5 cm` L × `3.5–4.5 cm` W)**
   - Opens wide (`55°–78°` flare) so the top silhouette forms the unmistakable multi-lobed star/rose rim seen in the reference image. The center-top margin arches upward to a **soft gothic/heart-shaped peak** while the left/right shoulders **roll outward and downward (quilled reflex)** so light catches bright thick crystal edges (`#FFE3E8`).
5. **Calyx (5 Sepals), Receptacle (Hypanthium), Stem & Leaves**
   - **Hypanthium / Receptacle:** Smooth swollen urn beneath the bloom (as shown in `rosa_longitudinal_hypanthium.png`).
   - **5 Sepals:** Leaf-like tapered lancets emerging between outer petal bases, sweeping cleanly downward and flaring outward with subtle wispy curvature.
   - **Stem:** Graceful botanical S-curve (not a tilted stick) tapering from `~1.04 cm` at the angled florist cut base to `~0.66 cm` at the peduncle, carrying curved downward-hooked **prickles** (epidermal thorns).
   - **7 Compound Leaflets:** Arranged in two lush opposing sprays (`3` upper-left + `4` lower-right, matching the reference photo's balanced fan), **tilted face-forward toward the hero 3/4 camera** so the raised midrib, 6+ pairs of arcuate secondary veins, and crisp sawtooth serrations visibly catch bright rim specular highlights.

---

## 3. Existing Asset & UE 5.8 Rendering Pipeline Diagnosis

All findings below are verified directly against the current files and rendered PNGs in `D:\art work\rose\`.

### A. Existing Blender Geometry Audit (Why It Currently Reads Like a Tulip)

Inspected: [build_phase1_rose.py](file:///D:/art%20work/rose/scripts/build_phase1_rose.py), [build_phase2_3_4.py](file:///D:/art%20work/rose/scripts/build_phase2_3_4.py), [phase1_front.png](file:///D:/art%20work/rose/renders/phase1/phase1_front.png), [phase1_three_quarter.png](file:///D:/art%20work/rose/renders/phase1/phase1_three_quarter.png), [phase1_central_closeup.png](file:///D:/art%20work/rose/renders/phase1/phase1_central_closeup.png), [phase1_outer_closeup.png](file:///D:/art%20work/rose/renders/phase1/phase1_outer_closeup.png), [phase1_leaf_closeup.png](file:///D:/art%20work/rose/renders/phase1/phase1_leaf_closeup.png), [phase3_4_hero.png](file:///D:/art%20work/rose/renders/phase3_4/phase3_4_hero.png), and [phase4_platform_detail.png](file:///D:/art%20work/rose/renders/phase3_4/phase4_platform_detail.png).

| Area | Current State (Evidence) | Gap vs. Supplied Reference Image |
| :--- | :--- | :--- |
| **Outer & Middle Petal Silhouette** | `build_phase1_rose.py` uses monotonic `r0 → r_belly → r_top` spines with blunt rounded rims (`cos(t_top * pi * 0.40)`) and mild lip droop (`reflex_v * 0.30`). Seen in `phase1_outer_closeup.png` and `phase1_front.png`. | Petals cup upward like a symmetrical bowl/tulip. Reference photo shows wide flared outer petals with **distinct scrolled/pointed central peak lips** rolling outward and downward so thick ruby crystal rims glitter around the perimeter. |
| **Central Spiral & Inner Core** | `GEO-Rose_InnerCore` is a blunt tapered cylinder inside `6` evenly stepped Central petals (`phase1_central_closeup.png`). | Lacks the tight asymmetric high-center scrolled rosebud swirl with deep multi-layered crimson cavities. Removing/replacing the solid cylinder with tighter curved spiral inner petals improves optical depth dramatically. |
| **Stem Curvature & Proportions** | Gentle single curve leaning only `5.6 cm` over `52.8 cm` height (`phase1_front.png`). | Reads nearly straight/rigid from the hero 3/4 view. Needs a more expressive organic S-curve with slightly bolder prickles catching rim highlights. |
| **Leaf Fanning & Readability** | Leaves are well-veined up close (`phase1_leaf_closeup.png`), **but** viewed from the hero angle (`phase1_front.png`, `pie_live_glass.png`) several leaflets sit nearly edge-on and look small/clustered close to the stem. | Reference photo features two lush, widely splayed leaf sprays facing the viewer so serrated margins, midribs, and secondary veins sparkle with crisp pale-pink/white glass reflections. |
| **Platform Architecture** | `phase4_platform_detail.png` shows a dark upper disk with 2 faint concentric rings and a glowing bottom rim, sitting in a pure black void. | Reference photo clearly displays a **multi-tier futuristic display pedestal**: thick beveled polished black-glass disk (`1.2 cm` top glass, `3 cm` dark titanium rim), concentric illuminated energy channels, and visible curved **lower dual-ring structural supports**. |

### B. Full 14-Point UE 5.8 Rendering Pipeline Diagnosis

Inspected: [DefaultEngine.ini](file:///D:/art%20work/rose/UnrealProject/HolographicRubyRose/Config/DefaultEngine.ini), [ue_phase6_materials.py](file:///D:/art%20work/rose/scripts/ue_phase6_materials.py), [UnrealPak.log](file:///D:/art%20work/rose/UnrealProject/HolographicRubyRose/Saved/Logs/UnrealPak.log), [pie_live_glass.png](file:///D:/art%20work/rose/renders/ue5/pie_live_glass.png), [editor_hero.png](file:///D:/art%20work/rose/renders/ue5/editor_hero.png), [editor_closeup_flower.png](file:///D:/art%20work/rose/renders/ue5/editor_closeup_flower.png), and [editor_reflection_low.png](file:///D:/art%20work/rose/renders/ue5/editor_reflection_low.png).

| # | Rendering Subsystem | Current Verified Setting / Evidence | Root-Cause Impact |
| :--- | :--- | :--- | :--- |
| 1 | **Active Rendering API / Shader Model** | **`PC D3D SM5`** (`PCD3D_SM5` confirmed in `pie_live_glass.png` title bar & `UnrealPak.log`) | **Critical:** Virtual Shadow Maps (VSM) and modern UE 5.8 shader features require **SM6 (`PCD3D_SM6`)**. |
| 2 | **Viewport / Output Resolution** | `1280×720` PIE window (`pie_live_glass.png`) | Soft edge aliasing at lower resolution; target crisp native `1920×1080` inspection renders (and scalable 720p/1080p runtime). |
| 3 | **Screen Percentage** | Default / unpinned (not explicitly locked to `100%` in `DefaultEngine.ini` or PostProcess) | Risk of dynamic/scalability downscaling producing blurry output. |
| 4 | **Anti-Aliasing Method** | `r.AntiAliasingMethod=2` (**TAA**) | Legacy TAA introduces noticeable temporal softening compared to **TSR (`r.AntiAliasingMethod=4`)**. |
| 5 | **Temporal Upscaling** | Inactive (TAA only) | Missing TSR crisp edge reconstruction. |
| 6 | **Motion Blur** | `r.DefaultFeature.MotionBlur=True`, `r.MotionBlurQuality=3`, `MotionBlurAmount=0.25` | **Major blur cause:** continuously smears the rotating rose edges during inspection and normal viewing. Must be disabled during validation and kept minimal afterwards. |
| 7 | **Depth of Field (DoF)** | `ShowcasePostProcess`: `f/4.0` focused at **`110 cm`** while camera `TargetArmLength` is **`195 cm`** | **PRIMARY BLUR CAUSE:** The entire rose and platform sit **`85 cm` behind the focal plane**, throwing the entire frame out of focus in `pie_live_glass.png`. Disable DoF during sharpness validation. |
| 8 | **Exposure** | `AEM_Manual` calibrated too dark (`r.DefaultFeature.AutoExposure=False`) | Leaves titanium platform, stem, sepals, and lower leaves crushed near black (`pie_live_glass.png`). |
| 9 | **Bloom** | `BloomIntensity=0.36` + unmasked `RectLight_0` | Causes a distracting, flat pale-pink rectangle reflection from `KeyLight_Studio` on the lower-right obsidian disk (`pie_live_glass.png`). |
| 10 | **Lumen Configuration** | `r.DynamicGlobalIlluminationMethod=1` (Lumen GI) on SM5, `r.RayTracing=False` | Lumen GI works, but without SM6 or reflection environment lighting, dark scenes stay starved of specular bounce. |
| 11 | **Reflection Settings** | **`r.ReflectionMethod=0`** (Lumen Reflections disabled in favor of planar reflection) + pure `#08080C` unlit void | **Major glass failure:** Transparent petals reflect pure black empty void instead of crisp bright studio softbox strips, making ruby glass look flat, matte, and muddy. Platform reflection barely shows the stem and almost no rose/leaf silhouette at `-40°` pitch. |
| 12 | **Shadow Configuration** | No SM6 VSM; translucent rose/leaf/stem meshes do not cast solid shadows | Zero believable rose/leaf shadows cast onto the platform glass or internally across overlapping petals. Needs **synchronized shadow proxy geometry** + SM6 VSM / contact shadows. |
| 13 | **Material Blend & Shading Model** | `BLEND_Translucent` + `TLM_SurfacePerPixelLighting` (DefaultLit) + high `BaseOpacity` (`0.48–0.72`) + Fresnel emissive (`ue_phase6_materials.py`) | **Major glass failure:** High opacity + colored emissive produces **opaque milky pink plastic** (`pie_live_glass.png`). Should use **`Thin Translucent`** shading model (or calibrated transparent glass with physical `TransmissionColor`, `Roughness 0.02–0.06`, `IOR 1.52`, crisp uncolored specular highlights, and zero milky diffuse/emissive haze). |
| 14 | **Niagara Particle Systems** | 4 systems compiled `UpToDate` (`NS_Rose_Dust`, `NS_Energy_Ring`, `NS_Platform_Emission`, `NS_Rose_Interaction`) | **Zero particles visibly stand out** in `pie_live_glass.png` due to small/dim additive sprites against dark exposure. Need visually verified `NS_Rose_Dust`, `NS_Glass_Sparkles`, `NS_Energy_Ring`, and `NS_Platform_Particles`. |

---

## 4. Recommended Rebuild & Upgrade Approach (Milestones 2 → 6)

No existing files are discarded. Before editing in Milestone 2, we will copy `rose_phase1.blend` and `rose_master.blend` to timestamped backups under `D:\art work\rose\backups\`.

### Milestone 2 — Blender Open Hybrid Tea Rose & Complete Platform Rebuild *(Next, pending approval)*
- **Upgrade petal generator (`scripts/build_rose_v2.py`)**:
  - Replace blunt spoon profiles with true **Hybrid Tea pointed-recurve geometry**: narrow claw base, deep cupped belly, wavy upper edge, **quilled rolled lip** curving outward/downward on Middle (`10`) and Outer (`8`) rings so the silhouette blooms wide (`~18–19 cm` dia) with crisp overlapping layers and **zero tulip look**.
  - Replace the blunt `GEO-Rose_InnerCore` cylinder with a tighter **true scrolled central spiral** (`6` petals tightly wound in Fibonacci phyllotaxis `137.508°`, with nested Inner `8` petals curling gracefully inward).
  - Verify `0.08–0.16 cm` variable thickness, rounded edges, smooth normals, individual mesh identity (`32` petals), clean UV + `UV_Lightmap` channels, `0` non-manifold edges, `0` unintended overlaps.
- **Upgrade stem, sepals, and 7 compound leaves**:
  - Expressive graceful S-curve stem (`~1.04 cm → 0.66 cm` taper, slightly bolder downward-hooked prickles, swollen urn-shaped hypanthium).
  - 5 sculpted reflexed sepals cradling the outer petals.
  - 7 deeply veined, serrated, curved glass leaflets arranged in two lush sprays **angled cleanly toward the hero 3/4 camera**.
- **Upgrade futuristic circular platform (`100 cm` dia × `12 cm` H, `1.2 cm` top glass, `3 cm` metallic outer ring)**:
  - Add proper **beveled dark titanium rim**, **concentric machined mechanical tiers**, **recessed glowing pink-white energy channels**, and **curved dual-ring lower architectural frame** matching the reference photo.
- **Approval Gate**: Render Front, Side, Three-Quarter, Central Close-up, Outer Close-up, Leaf Close-up, and Platform views + geometry/dimensions report -> **STOP for Milestone 2 visual approval**.

### Milestone 3 — Blender Cycles Ruby Crystal Glass Materials & Validation
- Build optical Cycles materials (`IOR 1.52`, Beer-Lambert absorption for `#560016` deep crimson heart → `#8F001F` ruby → `#C51D46` internal red → `#FFB5C4` / `#FFE3E8` bright edge highlights; `#304E39` / `#172D23` / `#66866B` / `#C7D8C7` botanical glass; obsidian `#111218` + dark titanium `#77747D`).
- Add invisible-to-camera **bright studio softbox reflection cards** so curved glass rims catch razor-sharp crisp pink-white highlights (just like the reference photo).
- Render transparent glass inspection, internal reflection inspection, multiple lighting angles, and close-up Cycles renders -> **STOP for Milestone 3 material approval**.

### Milestone 4 — Unreal Engine 5.8 AAA Rendering Upgrade (Phases 1–6)
1. **Image Sharpness First**: Switch to **`PCD3D_SM6`** (if compatible with RTX 2050 D3D12 — verify live), enable **TSR (`r.AntiAliasingMethod=4`)**, pin **`ScreenPercentage=100`**, **disable Motion Blur and DoF** during validation, verify crisp `1920×1080` / native captures.
2. **True Ruby Glass Material (`M_Ruby_Glass_Petal`)**: Rebuild using **`Thin Translucent`** shading model (or Substrate slab if beneficial & RTX 2050 safe; test live) with physical `TransmissionColor`, `Roughness 0.03–0.06`, `IOR 1.52`, Fresnel reflections, thickness/UV absorption gradient, and **studio softbox reflection sphere/skybox card** (kept dark to camera, bright in reflections!) so glass sparkles instead of reflecting void.
3. **5-Point + Platform Cinematic Lighting & Shadows**: Large overhead soft key (positioned to avoid an ugly rectangle reflection on the glass rim), pink-white left rim, white right rim, rear transmission backlight, soft neutral front fill, platform edge lights, **SM6 Virtual Shadow Maps**, and **synchronized invisible shadow-proxy mesh** following the rose float/rotation so real shadows fall onto the platform.
4. **Crisp Real-Time Platform Reflection**: Tune `APlanarReflection` + camera pitch (`~-22°` to `-28°` hero 3/4 view matching reference photo framing) so the **entire rose bloom, leaves, and stem invert clearly** across the obsidian mirror surface alongside subtle pink-white radial caustics.
5. **Restrained Bloom & Manual Exposure**: Calibrate exposure so the titanium rim and lower frame read clearly against `#08080C`, with subtle crisp bloom only on glass edges, sparkles, and energy rings.

### Milestone 5 — Verified Niagara Particles, Floating Physics & Interaction
- Rebuild/tune **`NS_Rose_Dust`**, **`NS_Glass_Sparkles`**, **`NS_Energy_Ring`**, and **`NS_Platform_Particles`** so sparse pink-white particles and radial platform energy are **clearly visible** in live screenshots without clutter. (Use mesh particles only where physical shadow casting is required and verified; document sprite limits honestly.)
- Preserve sinusoidal float (`2 cm` amp, `0.25 Hz`, `<= 0.5 cm` drift), structural integrity, 360° orbit/touch/pinch zoom, auto-rotate, individual petal pick/highlight, Glass ↔ Hologram toggle, lighting/particle sliders, and **package updated Windows build** after live 8-view validation and RTX 2050 FPS measurement.

### Milestone 6 — Local Interactive Website (`http://localhost:5173`)
- Create `D:\art work\rose\web\` with **React + TypeScript + Vite + Three.js + React Three Fiber + Drei** (zero GitHub repos, zero public deployment, local only).
- Export validated rebuilt `HolographicRubyRose_v2.glb`, load with `MeshPhysicalMaterial` (`transmission`, `ior: 1.52`, `thickness`, `attenuationColor`, `Environment` lightformers), real-time planar mirror/Reflector platform, instanced floating dust/sparkles, Glass ↔ Hologram toggle, orbit/zoom, lighting & particle controls, camera reset, and fullscreen button.
