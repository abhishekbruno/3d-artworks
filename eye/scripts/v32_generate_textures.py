"""Generate seamless 1K botanical micro-textures for V3.2 (T_PetalVein_N.png & T_Botanical_ORM.png).

Outputs:
  D:\\3d-artworks\\eye\\05_MATERIALS\\T_PetalVein_N.png
  D:\\3d-artworks\\eye\\05_MATERIALS\\T_Botanical_ORM.png
  Copies in D:\\3d-artworks\\eye\\viewer\\public\\textures\\
"""
from __future__ import annotations

import shutil
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(r"D:\3d-artworks\eye")
MAT_DIR = ROOT / "05_MATERIALS"
VIEWER_TEX = ROOT / "viewer" / "public" / "textures"
MAT_DIR.mkdir(parents=True, exist_ok=True)
VIEWER_TEX.mkdir(parents=True, exist_ok=True)

SIZE = 1024


def seamless_fbm(res: int, octaves: list[tuple[int, float]], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    for freq, amp in octaves:
        grid = rng.standard_normal((freq, freq)).astype(np.float32)
        # Tile 3x3 before cubic resize for seamless wrap
        tiled = np.tile(grid, (3, 3))
        up = cv2.resize(tiled, (res * 3, res * 3), interpolation=cv2.INTER_CUBIC)
        crop = up[res:res * 2, res:res * 2]
        acc += crop * amp
    acc -= acc.min()
    acc /= max(1e-6, acc.max())
    return acc


def main() -> None:
    u = np.linspace(0.0, 2.0 * np.pi, SIZE, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 2.0 * np.pi, SIZE, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Organic longitudinal petal veins curving gently along V with fine cross-cellular ridges
    warp = (seamless_fbm(SIZE, [(4, 0.5), (8, 0.3), (16, 0.2)], seed=107) - 0.5) * 0.65
    veins_primary = 0.5 + 0.5 * np.cos(uu * 24.0 + np.sin(vv * 2.0) * 0.4 + warp * 5.0)
    veins_primary = np.power(veins_primary, 1.8)

    veins_fine = 0.5 + 0.5 * np.cos(uu * 72.0 + warp * 8.5 + np.sin(vv * 4.0) * 0.25)
    veins_fine = np.power(veins_fine, 1.4)

    cell_noise = seamless_fbm(SIZE, [(16, 0.35), (32, 0.35), (64, 0.30)], seed=211)
    micro_grain = seamless_fbm(SIZE, [(96, 0.55), (192, 0.45)], seed=313)

    # Combined height field for delicate velvety petal ridges
    height = (
        0.52 * veins_primary
        + 0.24 * veins_fine
        + 0.14 * cell_noise
        + 0.10 * micro_grain
    )

    # Seamless periodic central-difference gradients
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 4.2
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 4.2

    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    norm_len = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= norm_len
    ny /= norm_len
    nz /= norm_len

    # OpenGL tangent-space normal map (BGR for cv2.imwrite)
    n_rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    n_u8 = np.clip(n_rgb * 255.0, 0, 255).astype(np.uint8)
    n_path = MAT_DIR / "T_PetalVein_N.png"
    cv2.imwrite(str(n_path), cv2.cvtColor(n_u8, cv2.COLOR_RGB2BGR))

    # Packed ORM (R=micro-vein AO, G=velvet roughness variation, B=SSS thickness mask)
    ao = np.clip(0.58 + 0.42 * height, 0.0, 1.0)
    # Slightly rougher in micro-grooves, softer satin-velvet on vein crests
    rough = np.clip(0.84 - 0.16 * veins_primary + (cell_noise - 0.5) * 0.10, 0.62, 0.94)
    # Thinner edges/valleys transmit more subtle backlight SSS
    sss_mask = np.clip(1.0 - 0.48 * veins_primary + 0.15 * (1.0 - cell_noise), 0.25, 1.0)

    orm_rgb = np.stack([ao, rough, sss_mask], axis=-1)
    orm_u8 = np.clip(orm_rgb * 255.0, 0, 255).astype(np.uint8)
    orm_path = MAT_DIR / "T_Botanical_ORM.png"
    cv2.imwrite(str(orm_path), cv2.cvtColor(orm_u8, cv2.COLOR_RGB2BGR))

    for src in (n_path, orm_path):
        shutil.copy2(src, VIEWER_TEX / src.name)
        print(f"SAVED {src} ({src.stat().st_size} B)")


if __name__ == "__main__":
    main()
