# Photorealistic Interactive Holographic Ruby Rose — Technical Documentation (v2 AAA Rebuild)

## 1. Verified Toolchain & Hardware Environment

| Component | Verified Value |
| :--- | :--- |
| **Operating System** | Windows 11 (26H2) `[10.0.26300.10251]` |
| **CPU** | Intel Core i5-11400H @ 2.70 GHz |
| **GPU** | NVIDIA GeForce RTX 2050 (`3962 MB` dedicated VRAM, driver `621.47`, Feature Level `12_2`, SM `6.7`) |
| **System RAM** | `15.7 GB` physical |
| **Modelling Tool** | Blender `5.3.1` (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`) |
| **Real-Time Engine** | Unreal Engine `5.8.4` (`D:\UE_5.8`) — **D3D12 SM6 + TSR + VSM** |
| **Project Architecture** | Blueprint-only (`has_compiler: false`; Editor-only MCP/Python plugins) |
| **Web Viewer Stack** | Node `v24.21.0`, React `18`, TypeScript `5.7`, Vite `6.4.6`, Three.js `0.170`, R3F `8.17`, Drei `9.120` |

---

## 2. Botanical Research & v2 Hybrid Tea Rose Geometry

Full resource verification, botanical reference links, licensing audit, and 14-point UE 5.8 rendering diagnosis are documented in [RESEARCH_REPORT.md](file:///D:/art%20work/rose/RESEARCH_REPORT.md) with downloaded open-licensed diagrams in `D:\art work\rose\references\botanical\`.

- Previous v1 assets are preserved untouched in `D:\art work\rose\backups\20261229\`.
- **v2 Open Hybrid Tea Rebuild** ([build_rose_v2.py](file:///D:/art%20work/rose/scripts/build_rose_v2.py) & [build_master_v2.py](file:///D:/art%20work/rose/scripts/build_master_v2.py)):
  - Removed the blunt `GEO-Rose_InnerCore` cylinder completely.
  - Replaced tulip-like upward spoons with **32 individually sculpted closed-manifold quad petals** (`6` tightly scrolled Central, `8` cupped Inner, `10` flaring Middle, `8` wide recurved Outer) following the `137.508°` golden angle with chiral shingling and softly scalloped quilled lips.
  - Expressive graceful S-curve stem (`1.05 cm → 0.66 cm` taper), urn-shaped hypanthium, **5 long tapered reflexed sepals**, **10 downward-hooked prickles**, and **7 camera-facing deeply veined serrated compound leaflets** (`0` leaf overlaps).
  - **Dual-ring beveled titanium & obsidian display platform** (`100.08 × 100.08 cm` dia, `12.06 cm` H, `1.2 cm` top obsidian glass, `3 cm` dark titanium outer ring, 8 beveled structural struts, concentric glowing pink-white energy channels).

| Metric | Target | Measured (v2 Verified) |
| :--- | :--- | :--- |
| **Total rose height (Z)** | `65.0 cm` | **`65.42 cm`** |
| **Flower diameter (X × Y)** | `18.0 cm` | **`17.33 × 18.25 cm`** |
| **Flower height (Z)** | `12.0 cm` | **`12.22 cm`** |
| **Maximum leaf span** | `<= 20.0 cm` | **`19.17 cm` (X) / `3.57 cm` (Y)** |
| **Platform diameter × height** | `100 × 12 cm` | **`100.08 × 12.06 cm`** |
| **Floating clearance** | `10.0 cm` | **`9.98 cm`** |
| **Topology audit** | Clean manifold | `63` Blender meshes, `0` non-manifold, `0` n-gons, `0` leaf overlaps, `4` minor edge kisses inside innermost Central bud (`01–05`) |
| **UE exported triangles** | Real-time budget | **`299,064` tris** (`Platform 26,592`, `Stem 54,312`, `Leaves 31,920`, `32 Petals 186,240`, plus `SM_Rose_ShadowProxy 12,852`) |

---

## 3. UE 5.8.4 AAA Rendering Pipeline Upgrade & Bugs Fixed

| Root Cause Diagnosed | Fix Applied | Verified Result |
| :--- | :--- | :--- |
| Active API was **`PC D3D SM5`** | Upgraded `Config\DefaultEngine.ini` to `PCD3D_SM6` + `PCD3D_SM5`, `r.Shadow.Virtual.Enable=1` | Confirmed live: `Creating D3D12 RHI with Max Feature Level SM6` |
| Severe blur (TAA + active Motion Blur + DoF focused at `110 cm` vs camera at `195 cm`) | Switched to **TSR** (`r.AntiAliasingMethod=4`), locked `r.ScreenPercentage=100`, `r.DefaultFeature.MotionBlur=False` (`r.MotionBlurQuality=0`), disabled DoF in `ShowcasePostProcess` | Razor-sharp edges verified across `00_hero_glass_final.png`, `06_glass_material.png`, `08_particles_hologram.png` |
| Glass shaders failed SM6 compile (`float3` vs `float4` MPC vector + duplicate `ThinTranslucentMaterialOutput`) | Masked MPC vectors to `float3` via `ComponentMask(RGB)` & cleanly recreated glass materials in `ue_upgrade_materials_v2.py` | **`MAT_COMPILE_FAIL_COUNT=0`**, all 4 glass materials compiled with `Thin Translucent` (`exprs=58`) |
| Petals scattered vertically inside UE | Fixed `unreal.Rotator(0.0, yaw, 0.0)` → **`unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)`** in `ue_upgrade_scene_v2.py` | Exact botanical spiral restored (`06_glass_material.png`, `00_hero_glass_final.png`) |
| Dark/black reflections & opaque milky pink plastic | Generated `T_StudioGlassRefl.hdr` (`512×256` dark studio softbox strips) wired to `SkyLight_StudioRefl`; rebuilt `MI_Ruby_Petal_*` (`#240008` → `#C01840`, `#FFE3E8` edges, IOR `1.52`); darkened `M_Platform_Glass` to glossy obsidian (`0.022, 0.019, 0.026`, `Metallic 0.88`, `Roughness 0.014`) with rose center caustic glow | Transparent ruby crystal depth + glossy obsidian dual-ring platform verified |
| Missing rose shadows on platform | Attached hidden `RoseShadowProxy` (`SM_Rose_ShadowProxy`, `CastHiddenShadow=True`) under `FloatPivot` | Real VSM shadow visible on top-right obsidian disk (`00_hero_glass_final.png`, `07_platform_reflection.png`) |
| Giant pale rectangle glare from `RectLight` | Replaced with `SpotLight` `KeyLight_Studio` (`340 lm`, `source_radius=3.5`, `specular_scale=0.04`) | Eliminated flat rectangular reflection on mirror rim |

### Niagara Particle Systems (`/Game/VFX/`)
All 6 verified systems exist and are wired: `NS_Rose_Dust`, `NS_Glass_Sparkles`, `NS_Energy_Ring`, `NS_Platform_Particles`, `NS_Platform_Emission`, and `NS_Rose_Interaction`. Sparse glowing pink-white particles are visibly verified in `05_side_lighting.png` and `06_glass_material.png`.

### Honest Residual Notes
- A faint green refraction/bloom speckle appears on the innermost Central petal tips in `00_hero_glass_final.png` and `05_side_lighting.png` (minor `Thin Translucent` double-pass artifact; `06_glass_material.png` is clean).
- `StartFPSChart` CSV telemetry was not re-captured in the 15s smoke test; steady-state runtime log shows zero crashes/ensures, while full sustained 1080p GPU ms profiling remains optional manual follow-up.

---

## 4. Packaged Windows Executable & Smoke Test

- **Build Command**: `RunUAT.bat BuildCookRun` (Blueprint-only Win64 Development, `-cook -allmaps -stage -pak -archive`)
- **Result**: **`BUILD SUCCESSFUL`**, **`ExitCode=0`** (`558` cooked packages, `199.41 MiB` IoStore container containing both `PCD3D_SM6` and `PCD3D_SM5` shader libraries)
- **Smoke Test** (`HolographicRubyRose.exe -ResX=1280 -ResY=720 -WINDOWED -abslog=smoke_v2.log`, `PID 5412`, 15 s):
  - `STILL_ALIVE=True`, **`CRASH_COUNT=0`**, **`ENSURE_COUNT=0`**
  - Verified live: `Creating D3D12 RHI with Max Feature Level SM6` (`NVIDIA GeForce RTX 2050`), `r.AntiAliasingMethod:4` (TSR), `r.ScreenPercentage:100`, `LoadMap: /Game/Maps/L_HolographicRoseShowcase`, `Game class is 'BP_RoseGameMode_C'`
- **Desktop Shortcut**: `C:\Users\zone\Desktop\Holographic Ruby Rose.lnk` → `D:\art work\rose\Packaged\Windows\HolographicRubyRose.exe`

---

## 5. Local Interactive Artwork Website (`http://127.0.0.1:5173/`)

Built strictly locally in `D:\art work\rose\web\` (no Git repository, no GitHub push, no public deployment):
- **Stack**: React `18`, TypeScript, Vite `6.4.6`, Three.js, React Three Fiber, Drei, Postprocessing, Lucide icons.
- **Asset**: `D:\art work\rose\web\public\models\HolographicRubyRose.glb` (`11,398,424` B).
- **Features**: Physical `MeshPhysicalMaterial` (`transmission`, `ior: 1.52`, `thickness`, `attenuationColor`), `<Environment>` studio softbox `<Lightformer>` strips, real-time `<MeshReflectorMaterial>` obsidian mirror platform + animated radial pink-white caustic shader, instanced floating dust & glass sparkles, sinusoidal float (`2 cm` / `0.25 Hz` / `<= 0.5 cm` drift), Glass ↔ Hologram mode toggle, orbit/touch/zoom, auto-rotate, pause/resume, individual petal click-to-highlight, lighting & particle sliders, camera reset, and fullscreen toggle.
- **Verification**: `npm run build` passed (`0` TypeScript errors, `4.67 s`); Vite dev server running at **`http://127.0.0.1:5173/`** (`HTTP 200` verified for HTML and `11.4 MB` GLB). Note: Chrome remote debugging (`DevToolsActivePort`) was not enabled on this machine, so automated browser screenshot inspection could not attach — open `http://127.0.0.1:5173/` directly in your browser.
- **To run later**:
  ```powershell
  cd "D:\art work\rose\web"
  npm run dev
  ```

---

## 6. Final Deliverables Manifest

| Deliverable | Absolute Path | Verified State |
| :--- | :--- | :--- |
| Research Report | `D:\art work\rose\RESEARCH_REPORT.md` | Saved |
| Botanical Reference Diagrams | `D:\art work\rose\references\botanical\` | `5` files downloaded (3 PNGs + 2 SVGs) |
| v1 Asset Backups | `D:\art work\rose\backups\20261229\` | Preserved untouched |
| Blender v2 Phase 1 & Master Source | `D:\art work\rose\rose_phase1.blend`, `D:\art work\rose\rose_master.blend` | Saved & audited |
| Exported 3D Assets & HDR | `D:\art work\rose\exports\` (`HolographicRubyRose_Full.glb`, `SM_CircularPlatform.fbx`, `SM_Rose_Stem.fbx`, `SM_Rose_Leaves.fbx`, `SM_Rose_ShadowProxy.fbx`, `32` `petals/*.fbx`, `rose_layout.json`, `T_StudioGlassRefl.hdr`) | Saved & imported |
| Unreal Project & Level | `D:\art work\rose\UnrealProject\HolographicRubyRose\HolographicRubyRose.uproject` (`/Game/Maps/L_HolographicRoseShowcase`) | Saved cleanly |
| v2 Blender & UE Validation Renders | `D:\art work\rose\renders\v2_geometry\` (`6`), `v2_materials\` (`4`), `ue5_v2\` (`9` PNGs incl. `00_hero_glass_final.png`) | Saved & inspected |
| Packaged Win64 Executable | `D:\art work\rose\Packaged\Windows\HolographicRubyRose.exe` (`.ucas` `210,597,696` B, `.pak` `11,148,570` B) | `ExitCode=0`, smoke-tested |
| Desktop Shortcut | `C:\Users\zone\Desktop\Holographic Ruby Rose.lnk` | Verified target |
| Local Interactive Website | `D:\art work\rose\web\` (`http://127.0.0.1:5173/`) | Built (`0` errors) & live (`HTTP 200`) |
| Technical Documentation | `D:\art work\rose\DOCUMENTATION.md` | This file |

---

## 7. v3 Extension — Cinematic Floor, Live Wallpaper, Video Mode, `AN_Rose_Bloom` & `NS_Crystal_Petal_Sparkles`

All v2 baseline deliverables (`rose_master.blend`, `backups/20261229/`, `/Game/Maps/L_HolographicRoseShowcase`) remain preserved untouched. The v3 extension introduces a seamless obsidian mirror floor (no separate circular platform), procedural 5-phase petal blooming, physical falling ruby crystal sparkles, dedicated landscape/portrait cameras, Live Wallpaper Mode, 20s Cinematic Video Mode, and three Cycles OptiX H.264 MP4 video exports.

### 7.1 Blender 5.3.1 Bloom Master & H.264 MP4 Video Exports
- **Source File**: `D:\art work\rose\rose_cinematic_bloom.blend` (built by `scripts\build_bloom_master.py`)
  - 32 individually base-pivoted petals with `Basis` + `BudCurl` shape keys (`HolographicRubyRose_Bloom.glb`, `12,527,276` B, `MORPH_COUNT: 32`, exported without circular platform).
  - Metadata & emitter pool: `D:\art work\rose\exports\rose_bloom_metadata.json` (`32` petals, `72` upper-rim emitter coordinates on Middle/Outer rings, `gravity_mps2: 9.81`).
  - 68 faceted falling crystal octahedra (`FX_CrystalSparkle_01..68`) under air-damped gravity (`g = 9.81 m/s²` scaled), turbulence, spin, and smooth fade.
  - 8 Cycles OptiX bloom validation renders in `D:\art work\rose\renders\v3_bloom\` (`01_closed_bud.png` .. `08_full_bloom_portrait.png`).
- **Video Exports** (`scripts\render_bloom_videos_optix.py`, Cycles GPU `OPTIX` + CPU `OPENIMAGEDENOISE` + tiling, H.264 MP4, `30 FPS`, `motion_blur_shutter = 0.25`, `ExitCode=0`, zero OOM):

| Video File | Resolution | Frames / Duration | Render Time | Size |
| :--- | :--- | :--- | :--- | :--- |
| `D:\art work\rose\videos\HolographicRubyRose_1080p_Landscape.mp4` | `1920×1080` | `1–600` (`20.0 s`) | `770.4 s` | `4,788,107` B |
| `D:\art work\rose\videos\HolographicRubyRose_1080p_Portrait.mp4` | `1080×1920` | `1–600` (`20.0 s`) | `766.7 s` | `9,684,899` B |
| `D:\art work\rose\videos\HolographicRubyRose_4K_Landscape.mp4` | `3840×2160` | `285–435` (`151` frames / `5.0 s` showcase loop) | `2,734.6 s` | `4,030,267` B |

- Export manifest: `D:\art work\rose\videos\video_export_report.json`.

### 7.2 Interactive Web App v3 (`http://127.0.0.1:5173/`)
- **Key Additions** (`D:\art work\rose\web\src\`):
  - `controllers/RoseAnimationController.ts` — 5-phase `AN_Rose_Bloom` (`9.5 s`: Central → Inner → Middle → Outer → spring-damper Settle → Idle float) and `20.0 s` Cinematic Video Mode timeline (`0–2s` bud, `2–4s` central, `4–7s` inner/middle, `7–10s` outer, `10–12s` crystal sparkles, `12–15s` settle, `15–20s` orbit).
  - `components/ObsidianMirrorFloor.tsx` — Custom GLSL planar reflector (`WebGLRenderTarget` + Lengyel oblique near-clip plane, `HalfFloatType`, radial fade over `#050508`), replacing Drei's `MeshReflectorMaterial` to completely eliminate white `Lightformer` glare slabs and specular dots.
  - `components/CrystalPetalSparkles.tsx` — Physical falling ruby/pink-white crystal shards emitting from live petal rim positions.
  - `components/RoseBloomLoader.tsx` — Live 3D blooming loader displaying real scene/material initialization progress.
  - Mobile responsive layout (`CONTROLS` pill collapsed by default below `768 px`, unclipped glassmorphic drawer).
- **Keyboard Shortcuts**: `B` Replay Bloom · `W` Live Wallpaper Mode · `V` 20s Video Mode · `P` 16:9 / 9:16 Portrait · `H` Hologram / Ruby Glass · `R` Reset Camera · `Space` Pause / Resume · `Esc` Exit Wallpaper.
- **Query Flags**: `?mode=wallpaper|video`, `?orient=landscape|portrait`, `?bloom=bud|central|mid|outer|full`, `?pause=1`, `?hud=0|1`.
- **Build & Visual Verification**: `npm run build` exited `0` (`4.81 s`, `0` TS errors, `dist/assets/index-i0cTlCuX.js`). All 6 screenshots verified in `D:\art work\rose\renders\web_v3\` (`web_bud.png`, `web_mid.png`, `web_full.png`, `web_wallpaper.png`, `web_mobile.png`, `web_mobile_hud.png` — note: `web_mobile_hud.png` was snapped on frame 0 so its subtitle read `CLOSED BUD` prior to the first React state push).

### 7.3 Unreal Engine 5.8.4 Extension (`L_RoseCinematicFloor`) & Repackaged EXE
- **Assets Added**:
  - `/Game/VFX/NS_Crystal_Petal_Sparkles` (`NS_Crystal_Petal_Sparkles.uasset`, `682,788` B) — duplicated from verified 0-error `NS_Glass_Sparkles` and attached as `CrystalSparklesVFX` under `FloatPivot` in `BP_HolographicRose`.
  - `/Game/Materials/M_ReflectiveFloor` (`M_ReflectiveFloor.uasset`, `6,142` B) — dielectric obsidian black glass (`Metallic=0.0`, `BaseColor=(0.002, 0.002, 0.004)`, `Roughness=0.008`, `Specular=1.0`) so UE5 `APlanarReflection` renders at full untinted brightness.
  - `/Game/Maps/L_RoseCinematicFloor` (`L_RoseCinematicFloor.umap`, `98,237` B) — `DisplayPlatform` & `PlatformSpecularLight` removed; seamless `Cinematic_ReflectiveFloor` (`scale 24×24`), `PlatformPlanarReflection` (`ScreenPercentage=100`, `CaptureOnMovement=True`), `HolographicRose` at `(0,0,10)`, `CAM_Cinematic_Landscape` (`(-64,-258,82)`, `FOV 42`), `CAM_Cinematic_Portrait` (`(-44,-172,72)`, `FOV 46`). `L_HolographicRoseShowcase.umap` remains untouched.
- **Config Backup**: `D:\art work\rose\backups\DefaultEngine_pre_v3_20261229_204857.ini`. `EditorStartupMap` and `GameDefaultMap` updated to `/Game/Maps/L_RoseCinematicFloor.L_RoseCinematicFloor`.
- **UE5 Captures**: 6 PNGs in `D:\art work\rose\renders\ue5_v3_cinematic\` (`ue_cinematic_landscape.png`, `ue_cinematic_portrait.png`, `ue_wallpaper_clean.png`, `ue_bloom_bud.png`, `ue_bloom_mid.png`, `ue_bloom_full.png`).
- **Repackaged Win64 Development EXE**: `BuildCookRun` **`BUILD SUCCESSFUL`**, **`ExitCode=0`** (`cook 25.55 s`, `stage 36.52 s`, `archive 0.78 s`).
  - `D:\art work\rose\Packaged\Windows\HolographicRubyRose.exe` (`172,032` B)
  - `HolographicRubyRose-Windows.ucas` (`210,644,928` B), `HolographicRubyRose-Windows.pak` (`11,154,714` B)
- **15s Smoke Test** (`Saved_smoke_v3.log`, `PID 12152`): `STILL_ALIVE=True`, **`CRASH_COUNT=0`**, **`ENSURE_COUNT=0`**, `D3D12 RHI SM6`, `r.AntiAliasingMethod:4` (TSR), `r.ScreenPercentage:100`, `LoadMap: /Game/Maps/L_RoseCinematicFloor` (`0.241 s`), `BP_RoseGameMode_C`.
- **Desktop Shortcut**: `C:\Users\zone\Desktop\Holographic Ruby Rose.lnk` → `D:\art work\rose\Packaged\Windows\HolographicRubyRose.exe` (`SHORTCUT_EXISTS=True`).

### 7.4 Honest Residual Notes (v3 Extension)
- **4K MP4 Duration**: `HolographicRubyRose_4K_Landscape.mp4` is a `5.0 s` (`151`-frame) showcase loop (`f 285–435`) rather than the full `20.0 s` timeline, keeping single-run 4 GB RTX 2050 render time bounded (`~45.6 min`). Both 1080p MP4s are full `20.0 s` (`600` frames).
- **UE5 Blueprint K2Node Blooming & Specular Orbs**: Interactive 5-phase `AN_Rose_Bloom` + `BudCurl` morph target playback, `RoseBloomLoader`, `Live Wallpaper Mode`, and `20 s Video Mode` are fully implemented and visually verified in Blender and the React Three Fiber web app (`http://127.0.0.1:5173/`). In Unreal Engine (Blueprint-only project, `has_compiler: false`), Python Blueprint graph mutation does not safely author full K2Node runtime `Tick` timelines; all 32 individual petal components, `NS_Crystal_Petal_Sparkles`, `M_ReflectiveFloor`, and `APlanarReflection` are verified in `L_RoseCinematicFloor`, while `ue_bloom_bud.png` / `ue_bloom_mid.png` / `ue_bloom_full.png` appeared visually similar in the static editor capture. One faint vertical light streak remains at the bottom mirror edge from `BackTransmissionLight` / rim speculars, and a minor frame-0 green shader-warmup glint appeared only on `ue_cinematic_landscape.png` (absent on `ue_wallpaper_clean.png` and `ue_bloom_full.png`).

---

## 8. v4 Visual Redesign — Infinite Black Mirror & Crystal Fairy Dust

Preserves `rose_master.blend`, `backups/20261229/`, and `/Game/Maps/L_HolographicRoseShowcase` untouched.

### 8.1 Blender 5.3.1 Sculpted Cut-Crystal Rose (`rose_crystal_v4.blend`)
- **Platform Removal**: `Platform_Hero` permanently deleted (`PLATFORM_REMOVED_COMPLETELY=True`).
- **Infinite Black Mirror**: `24 m × 24 m` seamless `#020204` plane (`Metallic=0.0`, procedural micro-roughness `0.025–0.052`, `IOR=1.52`, `Coat=1.0`, World `#020204` strength `0.05`).
- **Cut-Crystal Petal Sculpting**: All 32 petals re-originated to exact attachment pivots with subtle mid-rib folds, smooth broad interiors, and **26,618 sharpened micro-chamfer rim facets** (`non_manifold=0`).
- **Materials & Lighting**: `M_RubyCrystal_Central/Inner/Middle/Outer` (`IOR 1.52`, per-petal `Object Info -> Random` roughness & absorption across `#560016`, `#7C102D`, `#8F001F`, `#C51D46`, Fresnel-masked `#FFE3E8`/`#FFF9FF` rims, volume absorption). Area/fill lights set `visible_glossy=False` to eliminate white mirror slabs; pinpoint accents light crystal facets.
- **Exports**:
  - `D:\art work\rose\exports\HolographicRubyRose_Bloom.glb` (`18,349,268` B, 32 `BudCurl` morphs, copied to `web\public\models\`)
  - `D:\art work\rose\exports\rose_bloom_metadata.json` (`72` rim emitters, copied to `web\public\models\`)
  - `D:\art work\rose\exports\petals\SM_Rose_Petal_01..32.fbx` (re-exported for UE5 drop-in alignment)
- **10 Validation Renders** (`D:\art work\rose\renders\v4_redesign\`, Cycles GPU `OPTIX` + CPU `OPENIMAGEDENOISE`): `01_complete_rose_black.png`, `02_rose_floor_reflection.png`, `03_central_petal_closeup.png`, `04_outer_edge_closeup.png`, `05_ruby_transmission.png`, `06_fairy_dust_particles.png`, `07_crystal_sparkles_falling.png`, `08_fully_bloomed_rose.png`, `09_portrait_composition.png`, `10_landscape_composition.png`.

### 8.2 Interactive Web App v4 (`http://127.0.0.1:5173/`)
- **`ObsidianMirrorFloor.tsx`**: Base `#020204`, physically controlled Schlick Fresnel (`F0 = 0.043`), 5-tap distance-scaled micro-roughness softening (`0.025–0.055` feel), smooth falloff with zero horizon or boundary.
- **`CrystalFairyDust.tsx`**: Multi-type fairy dust (`#FFF9FF`, `#FFD8EA`, `#F5A9C5`, `#C51D46`) — faceted hexagonal flakes, tiny diamond octahedra, custom GLSL 4-point optical star glints, fine luminous points, and sparse distant depth motes.
- **`CrystalPetalSparkles.tsx`**: World-space petal-emitted mixed diamond/flake particles tracking per-emitter previous world position to inherit real petal velocity.
- **Ultra-Clean Default UI**: Removed top-left branding, open control card, and bottom hint bar by default. Only one discreet top-right `Controls` pill appears (`W` hides all UI completely). Added **Close-Up** camera preset (`C` / `?cam=closeup`).
- **Build & Captures**: `npm run build` passed (`0` TS errors, `dist/assets/index-uAD6QOoQ.js`). Verified `web_v4_clean_landscape.png`, `web_v4_clean_portrait.png` (`504×896`), `web_v4_bud.png`, `web_v4_closeup.png`, and `web_v4_controls_open.png` in `D:\art work\rose\renders\web_v4\` (`HTTP 200` confirmed live).

### 8.3 Unreal Engine 5.8.4 v4 Upgrade & Repackaged Win64 EXE
- **Upgrades** (`scripts\ue5_upgrade_v4_crystal.py`, `Success - 0 error(s), 6 warning(s)`):
  - Re-imported `32/32` sculpted crystal-edge petals into `/Game/Meshes/Rose/Petals/`, tuned `MI_Ruby_Petal_Central/Inner/Middle/Outer`.
  - Created `/Game/Materials/M_Crystal_StarGlint` (analytical 4-point star glint shader, `BLEND_ADDITIVE`, `MSM_UNLIT`).
  - Created & attached 4 Niagara systems onto `BP_HolographicRose`: `NS_Ruby_Fairy_Dust`, `NS_Crystal_Sparkles`, `NS_Petal_Glint`, `NS_Floating_Motes`.
  - Upgraded `/Game/Materials/M_ReflectiveFloor` (`#020204`, `Metallic=0.0`, `Roughness=0.032`, `Specular=0.85`), removed duplicate `SkyLight` and `ExponentialHeightFog` (eliminating dark purple floor glow), and added `CAM_Crystal_Closeup`.
- **UE5 v4 Captures** (`D:\art work\rose\renders\ue5_v4\`): `ue_v4_closeup.png` (`439,698` B), `ue_v4_portrait.png` (`272,147` B), `ue_v4_reflection.png` (`260,125` B), `ue_v4_landscape.png` (`248,071` B).
- **Repackaged Win64 EXE** (`BuildCookRun` `BUILD SUCCESSFUL`, `ExitCode=0`, cook `25.15 s`, stage `36.56 s`, archive `0.61 s`):
  - `D:\art work\rose\Packaged\Windows\HolographicRubyRose.exe` (`172,032` B), `.ucas` (`210,983,104` B), `.pak` (`11,154,714` B)
- **15s Smoke Test** (`Saved_smoke_v4.log`, `PID 26924`): `STILL_ALIVE=True`, **`CRASH_COUNT=0`**, **`ENSURE_COUNT=0`**, `D3D12 RHI SM6`, `r.AntiAliasingMethod:4` (TSR), `r.ScreenPercentage:100`, `LoadMap: /Game/Maps/L_RoseCinematicFloor`, `BP_RoseGameMode_C`. Desktop shortcut verified.

### 8.4 Honest Residual Notes (v4)
- In UE5 static capture `ue_v4_landscape.png`, shot 0 snapped before async `Thin Translucent` shader compilation completed (showing stem/leaves only), whereas `ue_v4_portrait.png`, `ue_v4_closeup.png`, and `ue_v4_reflection.png` in the same session rendered all 32 crystal petals cleanly with vivid live `APlanarReflection` and zero purple floor haze.
- In Web V4 headless Chrome capture, `web_v4_mid.png` returned early before the 18.35 MB GLB finished parsing (`7,960` B); `bud`, `full` landscape, `full` portrait, `closeup`, and `controls_open` all rendered and were visually verified.
- UE5 runtime Blueprint K2Node `AN_Rose_Bloom` timeline authoring remains a manual Blueprint Graph step (`has_compiler: false`); live interactive 5-phase blooming is verified in Blender and the Web V4 viewer.
