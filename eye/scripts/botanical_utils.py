"""Shared Blender 5.3.1 utilities for Infinity Floral Eye.

Provides:
- Cycles OPTIX GPU + AgX pure-black-world configuration.
- Orthonormal +Y-up camera creation (no gimbal flip).
- Watertight thick-walled parametric petal mesh builder with clean UVs.
- Parallel-transport closed tubular mesh builder (stamens, filaments, eyelashes).
- Physically based glass botanical material library (Ruby, Pearl Rose, Amber/Bronze/Gold, Obsidian).
- Invisible-to-camera studio lighting rig for prototype and hero renders.
"""
from __future__ import annotations

import math
from typing import Callable, Iterable, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector


def hex_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(r), to_lin(g), to_lin(b), alpha)


def hex_rgb(hex_str: str) -> tuple[float, float, float]:
    r, g, b, _ = hex_rgba(hex_str)
    return (r, g, b)


def clear_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def new_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    target = bpy.context.scene.collection if parent is None else parent
    target.children.link(col)
    return col


def setup_cycles_optix(scene: bpy.types.Scene, samples: int = 96, width: int = 960, height: int = 960) -> None:
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False

    # GPU / OPTIX selection
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device_selected = False
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type
            prefs.refresh_devices()
            devs = [d for d in prefs.devices if d.type == dev_type]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                device_selected = True
                break
        except Exception:
            continue

    scene.cycles.device = "GPU" if device_selected else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    try:
        denoiser_items = {it.identifier for it in scene.cycles.bl_rna.properties["denoiser"].enum_items}
        if device_selected and "OPTIX" in denoiser_items:
            scene.cycles.denoiser = "OPTIX"
        elif "OPENIMAGEDENOISE" in denoiser_items:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass

    # Glass-safe bounce budget
    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 8
    scene.cycles.transmission_bounces = 12
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.volume_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_direct = 18.0
    scene.cycles.sample_clamp_indirect = 8.0

    # Color management — AgX
    try:
        vt_items = {it.identifier for it in scene.view_settings.bl_rna.properties["view_transform"].enum_items}
        if "AgX" in vt_items:
            scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        look_items = {it.identifier for it in scene.view_settings.bl_rna.properties["look"].enum_items}
        for preferred in ("AgX - Medium High Contrast", "AgX - High Contrast", "AgX - Base Contrast", "None"):
            if preferred in look_items:
                scene.view_settings.look = preferred
                break
    except Exception:
        pass
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    # Pure #000000 infinite black world
    world = bpy.data.worlds.get("WORLD_InfiniteBlack")
    if world is None:
        world = bpy.data.worlds.new("WORLD_InfiniteBlack")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def make_camera_y_up(
    name: str,
    loc: Sequence[float],
    tgt: Sequence[float],
    ortho: float | None = None,
    lens: float = 55.0,
    col: bpy.types.Collection | None = None,
    fstop: float | None = None,
    focus_dist: float | None = None,
) -> bpy.types.Object:
    """Create a camera whose local +Y matches world +Y as closely as possible (no gimbal flip)."""
    cd = bpy.data.cameras.new(name)
    cd.clip_start = 0.002
    cd.clip_end = 50.0
    if ortho is not None:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
    else:
        cd.type = "PERSP"
        cd.lens = lens
        if fstop is not None:
            cd.dof.use_dof = True
            cd.dof.aperture_fstop = fstop
            cd.dof.focus_distance = (
                focus_dist if focus_dist is not None else (Vector(loc) - Vector(tgt)).length
            )

    co = bpy.data.objects.new(name, cd)
    lv, tv = Vector(loc), Vector(tgt)
    co.location = lv
    zc = (lv - tv).normalized()
    world_up = Vector((0.0, 1.0, 0.0))
    if abs(zc.dot(world_up)) > 0.99:
        world_up = Vector((0.0, 0.0, 1.0))
    xc = world_up.cross(zc).normalized()
    yc = zc.cross(xc).normalized()
    rot = Matrix((
        (xc.x, yc.x, zc.x, 0.0),
        (xc.y, yc.y, zc.y, 0.0),
        (xc.z, yc.z, zc.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    co.matrix_world = Matrix.Translation(lv) @ rot
    target_col = bpy.context.scene.collection if col is None else col
    target_col.objects.link(co)
    return co


def make_area_light(
    name: str,
    loc: Sequence[float],
    tgt: Sequence[float],
    energy: float,
    color: Sequence[float],
    size: float,
    size_y: float | None = None,
    spread_deg: float | None = None,
    col: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.color = tuple(color[:3])
    if size_y is not None:
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y
    else:
        ld.shape = "DISK"
        ld.size = size
    if spread_deg is not None and hasattr(ld, "spread"):
        ld.spread = math.radians(spread_deg)

    lo = bpy.data.objects.new(name, ld)
    lv, tv = Vector(loc), Vector(tgt)
    zc = (lv - tv).normalized()
    world_up = Vector((0.0, 1.0, 0.0))
    if abs(zc.dot(world_up)) > 0.99:
        world_up = Vector((0.0, 0.0, 1.0))
    xc = world_up.cross(zc).normalized()
    yc = zc.cross(xc).normalized()
    rot = Matrix((
        (xc.x, yc.x, zc.x, 0.0),
        (xc.y, yc.y, zc.y, 0.0),
        (xc.z, yc.z, zc.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    lo.matrix_world = Matrix.Translation(lv) @ rot
    lo.visible_camera = False
    target_col = bpy.context.scene.collection if col is None else col
    target_col.objects.link(lo)
    return lo


def add_prototype_studio_lights(col: bpy.types.Collection, radius: float = 0.06, power_scale: float = 1.0) -> None:
    """Studio lighting scaled for isolated botanical glass prototypes viewed against pure black."""
    d = radius * 5.2
    e_scale = (radius / 0.06) ** 2 * power_scale
    # Soft upper-left key
    make_area_light("LIGHT_Key", (-d * 0.72, d * 0.78, d * 1.05), (0.0, 0.0, radius * 0.15),
                    energy=1.35 * e_scale, color=(1.0, 0.97, 0.93), size=d * 0.95, spread_deg=85, col=col)
    # Cool side rim (right)
    make_area_light("LIGHT_Rim_R", (d * 1.15, d * 0.35, -d * 0.10), (0.0, 0.0, radius * 0.15),
                    energy=1.15 * e_scale, color=(0.88, 0.93, 1.0), size=d * 0.65, spread_deg=65, col=col)
    # Warm lower-left rim
    make_area_light("LIGHT_Rim_L", (-d * 0.95, -d * 0.65, d * 0.25), (0.0, 0.0, radius * 0.15),
                    energy=0.65 * e_scale, color=(1.0, 0.89, 0.78), size=d * 0.70, spread_deg=70, col=col)
    # Rear translucency backlight for glass petals
    make_area_light("LIGHT_BackTranslucency", (0.0, d * 0.20, -d * 1.05), (0.0, 0.0, radius * 0.10),
                    energy=1.55 * e_scale, color=(1.0, 0.95, 0.90), size=d * 0.85, spread_deg=55, col=col)
    # Subtle frontal catchlight to keep obsidian / petal edges crisp
    make_area_light("LIGHT_Fill_Front", (d * 0.45, -d * 0.25, d * 1.25), (0.0, 0.0, radius * 0.15),
                    energy=0.45 * e_scale, color=(0.94, 0.96, 1.0), size=d * 0.85, spread_deg=90, col=col)


# ---------------------------------------------------------------------------
# Watertight Parametric Mesh Builders
# ---------------------------------------------------------------------------

def build_thick_petal_bmesh(
    bm: bmesh.types.BMesh,
    nu: int,
    nv: int,
    eval_mid_pt: Callable[[float, float], Vector],
    eval_half_thick: Callable[[float, float], float],
    mat_index: int = 0,
    xform: Matrix | None = None,
) -> list[bmesh.types.BMFace]:
    """Build a watertight, closed, thick-walled sculpted petal with smooth normals and UVs.

    u in [0, 1] runs base -> tip; v in [-1, 1] runs left margin -> right margin.
    """
    uv_layer = bm.loops.layers.uv.verify()
    xf = Matrix.Identity(4) if xform is None else xform

    # Evaluate mid-surface grid
    mid: list[list[Vector]] = []
    for iu in range(nu + 1):
        u = iu / nu
        row = []
        for iv in range(nv + 1):
            v = -1.0 + 2.0 * (iv / nv)
            row.append(eval_mid_pt(u, v))
        mid.append(row)

    # Compute local surface normals via central differences
    norms: list[list[Vector]] = []
    for iu in range(nu + 1):
        nrow = []
        iu0 = max(0, iu - 1)
        iu1 = min(nu, iu + 1)
        for iv in range(nv + 1):
            iv0 = max(0, iv - 1)
            iv1 = min(nv, iv + 1)
            du = mid[iu1][iv] - mid[iu0][iv]
            dv = mid[iu][iv1] - mid[iu][iv0]
            n = du.cross(dv)
            if n.length < 1e-8:
                n = Vector((0.0, 0.0, 1.0))
            else:
                n.normalize()
            nrow.append(n)
        norms.append(nrow)

    # Create top & bottom vertex grids
    vtop: list[list[bmesh.types.BMVert]] = []
    vbot: list[list[bmesh.types.BMVert]] = []
    for iu in range(nu + 1):
        u = iu / nu
        tr, br = [], []
        for iv in range(nv + 1):
            v = -1.0 + 2.0 * (iv / nv)
            ht = max(1e-5, eval_half_thick(u, v))
            pt = mid[iu][iv]
            n = norms[iu][iv]
            tr.append(bm.verts.new(xf @ (pt + n * ht)))
            br.append(bm.verts.new(xf @ (pt - n * ht)))
        vtop.append(tr)
        vbot.append(br)

    created: list[bmesh.types.BMFace] = []

    def add_quad(vs, uvs):
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = mat_index
        f.smooth = True
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv
        created.append(f)
        return f

    # Top & bottom faces
    for iu in range(nu):
        u0, u1 = iu / nu, (iu + 1) / nu
        for iv in range(nv):
            vv0, vv1 = iv / nv, (iv + 1) / nv
            add_quad(
                (vtop[iu][iv], vtop[iu + 1][iv], vtop[iu + 1][iv + 1], vtop[iu][iv + 1]),
                ((u0, vv0), (u1, vv0), (u1, vv1), (u0, vv1)),
            )
            add_quad(
                (vbot[iu][iv], vbot[iu][iv + 1], vbot[iu + 1][iv + 1], vbot[iu + 1][iv]),
                ((u0, vv0), (u0, vv1), (u1, vv1), (u1, vv0)),
            )

    # Side walls (left iv=0, right iv=nv)
    for iu in range(nu):
        u0, u1 = iu / nu, (iu + 1) / nu
        add_quad(
            (vtop[iu][0], vbot[iu][0], vbot[iu + 1][0], vtop[iu + 1][0]),
            ((u0, 0.0), (u0, 0.0), (u1, 0.0), (u1, 0.0)),
        )
        add_quad(
            (vtop[iu][nv], vtop[iu + 1][nv], vbot[iu + 1][nv], vbot[iu][nv]),
            ((u0, 1.0), (u1, 1.0), (u1, 1.0), (u0, 1.0)),
        )

    # Base cap (iu=0) and tip cap (iu=nu)
    for iv in range(nv):
        vv0, vv1 = iv / nv, (iv + 1) / nv
        add_quad(
            (vtop[0][iv], vtop[0][iv + 1], vbot[0][iv + 1], vbot[0][iv]),
            ((0.0, vv0), (0.0, vv1), (0.0, vv1), (0.0, vv0)),
        )
        add_quad(
            (vtop[nu][iv], vbot[nu][iv], vbot[nu][iv + 1], vtop[nu][iv + 1]),
            ((1.0, vv0), (1.0, vv0), (1.0, vv1), (1.0, vv1)),
        )

    return created


def build_curved_tube_bmesh(
    bm: bmesh.types.BMesh,
    pts: Sequence[Vector],
    radii: Sequence[float],
    radial_segs: int = 8,
    mat_index: int = 0,
    cap_start: bool = True,
    cap_end: bool = True,
    xform: Matrix | None = None,
) -> None:
    """Parallel-transport framed closed 3D tubular mesh (smooth, twist-free)."""
    if len(pts) < 2:
        return
    xf = Matrix.Identity(4) if xform is None else xform
    uv_layer = bm.loops.layers.uv.verify()

    tangents: list[Vector] = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-8:
            t = Vector((0.0, 0.0, 1.0))
        tangents.append(t.normalized())

    # Initial frame
    t0 = tangents[0]
    ref = Vector((1.0, 0.0, 0.0)) if abs(t0.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    n_vec = t0.cross(ref).normalized()
    b_vec = t0.cross(n_vec).normalized()

    rings: list[list[bmesh.types.BMVert]] = []
    for i, (pt, rad, tg) in enumerate(zip(pts, radii, tangents)):
        if i > 0:
            rot_q = tangents[i - 1].rotation_difference(tg)
            n_vec = (rot_q @ n_vec).normalized()
            b_vec = tg.cross(n_vec).normalized()
        ring = []
        r_safe = max(1e-5, rad)
        for s in range(radial_segs):
            ang = 2.0 * math.pi * s / radial_segs
            pos = pt + (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * r_safe
            ring.append(bm.verts.new(xf @ pos))
        rings.append(ring)

    n_rings = len(rings)
    for i in range(n_rings - 1):
        u0 = i / (n_rings - 1)
        u1 = (i + 1) / (n_rings - 1)
        for s in range(radial_segs):
            sn = (s + 1) % radial_segs
            try:
                f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                f.material_index = mat_index
                f.smooth = True
                for lp, uv in zip(f.loops, ((u0, s / radial_segs), (u0, sn / radial_segs), (u1, sn / radial_segs), (u1, s / radial_segs))):
                    lp[uv_layer].uv = uv
            except ValueError:
                pass

    if cap_start:
        try:
            f = bm.faces.new(list(reversed(rings[0])))
            f.material_index = mat_index
            f.smooth = True
        except ValueError:
            pass
    if cap_end:
        try:
            f = bm.faces.new(rings[-1])
            f.material_index = mat_index
            f.smooth = True
        except ValueError:
            pass


def finalize_bmesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    materials: Iterable[bpy.types.Material],
    col: bpy.types.Collection,
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# Physically Based Glass Botanical Material Builders (Blender 5.3.1)
# ---------------------------------------------------------------------------

def _new_bsdf_mat(name: str):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing, None, None, None
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = None
    out = None
    for nd in nt.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            bsdf = nd
        elif nd.type == "OUTPUT_MATERIAL":
            out = nd
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf, out


def _add_vein_bump(nt, bsdf, scale_u: float = 18.0, scale_v: float = 3.0, strength: float = 0.05, dist: float = 0.0005):
    tex = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale_v, scale_u, 1.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.5
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.55
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = dist
    nt.links.new(tex.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def _add_rough_var(nt, bsdf, r_min: float, r_max: float, scale: float = 14.0):
    tex = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 3.0
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = r_min
    mr.inputs["To Max"].default_value = r_max
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])


def _add_vol_absorption(nt, out, hex_color: str, density: float):
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = hex_rgba(hex_color)
    vol.inputs["Density"].default_value = density
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])


def build_ruby_materials() -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}

    # Deep jewel ruby glass — calibrated for thin (~1-2mm) sculpted petals under AgX so they read rich crimson, never pale pink!
    specs = [
        ("MAT_RubyGlass_Deep", "#4D020B", "#260004", 0.58, 0.06, 1.54, 0.06, 0.12, 0.88, 65.0, 0.05),
        ("MAT_RubyGlass_Scarlet", "#8A0515", "#480208", 0.56, 0.08, 1.53, 0.06, 0.11, 0.90, 52.0, 0.045),
        ("MAT_RubyGlass_BurgundySatin", "#2E0108", "#180003", 0.34, 0.06, 1.52, 0.13, 0.21, 0.72, 72.0, 0.06),
        ("MAT_RubyStamen_Filament", "#A60C20", "#58030E", 0.48, 0.08, 1.53, 0.07, 0.13, 0.88, 38.0, 0.025),
        ("MAT_RubyAnther_Tip", "#C97E24", "#703408", 0.14, 0.06, 1.54, 0.16, 0.24, 0.78, 0.0, 0.035),
    ]
    for name, base_h, vol_h, trans, sss, ior, rmin, rmax, coat, vdens, bstr in specs:
        m, nt, bsdf, out = _new_bsdf_mat(name)
        if nt is not None:
            bsdf.inputs["Base Color"].default_value = hex_rgba(base_h)
            bsdf.inputs["Metallic"].default_value = 0.18 if "Anther" in name else 0.0
            bsdf.inputs["IOR"].default_value = ior
            bsdf.inputs["Transmission Weight"].default_value = trans
            bsdf.inputs["Subsurface Weight"].default_value = sss
            bsdf.inputs["Subsurface Scale"].default_value = 0.0025
            if "Subsurface Radius" in bsdf.inputs:
                bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.06, 0.05)
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.035
            _add_rough_var(nt, bsdf, rmin, rmax)
            _add_vein_bump(nt, bsdf, scale_u=22.0, scale_v=3.5, strength=bstr)
            if vdens > 0.0:
                _add_vol_absorption(nt, out, vol_h, vdens)
        mats[name] = m
    return mats


def build_pearl_rose_materials() -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}
    specs = [
        ("MAT_PearlCrystal_Ivory", "#EAE4DA", 0.18, 0.42, 1.50, 0.14, 0.22, 0.72, 0.04, (0.95, 0.90, 0.84)),
        ("MAT_CrystalWhite_Clear", "#F0F4FA", 0.46, 0.28, 1.52, 0.08, 0.14, 0.88, 0.035, (0.90, 0.94, 1.0)),
        ("MAT_FrostedCrystal_Silver", "#D0D4DC", 0.24, 0.36, 1.49, 0.22, 0.30, 0.50, 0.05, (0.88, 0.90, 0.95)),
        ("MAT_PearlCore_Shadow", "#9C968D", 0.14, 0.34, 1.49, 0.20, 0.28, 0.54, 0.045, (0.84, 0.80, 0.74)),
    ]
    for name, base_h, trans, sss, ior, rmin, rmax, coat, bstr, sss_rad in specs:
        m, nt, bsdf, out = _new_bsdf_mat(name)
        if nt is not None:
            bsdf.inputs["Base Color"].default_value = hex_rgba(base_h)
            bsdf.inputs["Metallic"].default_value = 0.0
            bsdf.inputs["IOR"].default_value = ior
            bsdf.inputs["Transmission Weight"].default_value = trans
            bsdf.inputs["Subsurface Weight"].default_value = sss
            bsdf.inputs["Subsurface Scale"].default_value = 0.004
            if "Subsurface Radius" in bsdf.inputs:
                bsdf.inputs["Subsurface Radius"].default_value = sss_rad
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.045
            _add_rough_var(nt, bsdf, rmin, rmax, scale=18.0)
            _add_vein_bump(nt, bsdf, scale_u=20.0, scale_v=4.0, strength=bstr)
        mats[name] = m
    return mats


def build_amber_iris_materials() -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}
    # Deep glowing honey amber crystal glass (rich golden-amber, never washed-out peach!)
    m, nt, bsdf, out = _new_bsdf_mat("MAT_HoneyAmber_Glass")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = hex_rgba("#A85408")
        bsdf.inputs["IOR"].default_value = 1.54
        bsdf.inputs["Transmission Weight"].default_value = 0.68
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
        bsdf.inputs["Subsurface Scale"].default_value = 0.0025
        if "Subsurface Radius" in bsdf.inputs:
            bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.44, 0.06)
        bsdf.inputs["Coat Weight"].default_value = 0.88
        bsdf.inputs["Coat Roughness"].default_value = 0.03
        _add_rough_var(nt, bsdf, 0.06, 0.12)
        _add_vein_bump(nt, bsdf, scale_u=24.0, scale_v=4.0, strength=0.05)
        _add_vol_absorption(nt, out, "#5C2202", 52.0)
    mats["MAT_HoneyAmber_Glass"] = m

    # Chased antique gold metal
    m, nt, bsdf, out = _new_bsdf_mat("MAT_AntiqueGold_Metal")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = hex_rgba("#DDA83F")
        bsdf.inputs["Metallic"].default_value = 0.94
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.06
        _add_rough_var(nt, bsdf, 0.14, 0.24, scale=26.0)
        _add_vein_bump(nt, bsdf, scale_u=30.0, scale_v=5.0, strength=0.045)
    mats["MAT_AntiqueGold_Metal"] = m

    # Polished copper crystal
    m, nt, bsdf, out = _new_bsdf_mat("MAT_PolishedCopper_Crystal")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = hex_rgba("#B25B28")
        bsdf.inputs["Metallic"].default_value = 0.78
        bsdf.inputs["Transmission Weight"].default_value = 0.08
        bsdf.inputs["Coat Weight"].default_value = 0.55
        bsdf.inputs["Coat Roughness"].default_value = 0.05
        _add_rough_var(nt, bsdf, 0.16, 0.26, scale=22.0)
        _add_vein_bump(nt, bsdf, scale_u=24.0, scale_v=4.0, strength=0.05)
    mats["MAT_PolishedCopper_Crystal"] = m

    # Deep bronze glass
    m, nt, bsdf, out = _new_bsdf_mat("MAT_DeepBronze_Glass")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = hex_rgba("#522A10")
        bsdf.inputs["Metallic"].default_value = 0.32
        bsdf.inputs["IOR"].default_value = 1.54
        bsdf.inputs["Transmission Weight"].default_value = 0.36
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
        bsdf.inputs["Coat Weight"].default_value = 0.78
        bsdf.inputs["Coat Roughness"].default_value = 0.05
        _add_rough_var(nt, bsdf, 0.13, 0.22)
        _add_vein_bump(nt, bsdf, scale_u=22.0, scale_v=4.0, strength=0.055)
        _add_vol_absorption(nt, out, "#2C1204", 24.0)
    mats["MAT_DeepBronze_Glass"] = m
    return mats


def build_eye_core_materials() -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}
    # Obsidian glossy pupil
    m, nt, bsdf, out = _new_bsdf_mat("MAT_Obsidian_Pupil")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = hex_rgba("#010102")
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["IOR"].default_value = 1.55
        bsdf.inputs["Roughness"].default_value = 0.035
        bsdf.inputs["Specular IOR Level"].default_value = 0.65
        bsdf.inputs["Coat Weight"].default_value = 0.92
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    mats["MAT_Obsidian_Pupil"] = m

    # Dark obsidian-burgundy eyelashes
    m, nt, bsdf, out = _new_bsdf_mat("MAT_Eyelash_Obsidian")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = hex_rgba("#140508")
        bsdf.inputs["Metallic"].default_value = 0.05
        bsdf.inputs["IOR"].default_value = 1.52
        bsdf.inputs["Roughness"].default_value = 0.14
        bsdf.inputs["Coat Weight"].default_value = 0.80
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    mats["MAT_Eyelash_Obsidian"] = m

    # Pure concealed matte black core (prevents background stars leaking through eye gaps)
    m, nt, bsdf, out = _new_bsdf_mat("MAT_Concealed_Core")
    if nt is not None:
        bsdf.inputs["Base Color"].default_value = (0.001, 0.001, 0.001, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.96
        bsdf.inputs["Specular IOR Level"].default_value = 0.02
    mats["MAT_Concealed_Core"] = m
    return mats
