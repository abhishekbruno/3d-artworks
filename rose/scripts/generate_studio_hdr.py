import math
import os
import struct

# ==============================================================================
# Generate Zero-Cost Studio Softbox Reflection HDR (Radiance RGBE .hdr)
# Equirectangular 512x256: dark studio void (#08080C) + 6 crisp white-pink
# softbox reflection strips so UE 5.8 Thin Translucent ruby glass & dark
# titanium catch razor-sharp specular highlights instead of reflecting pure black.
# ==============================================================================

OUT_HDR = r"D:\art work\rose\exports\T_StudioGlassRefl.hdr"
os.makedirs(os.path.dirname(OUT_HDR), exist_ok=True)


def write_rgbe_hdr(filepath, width, height, rgb_rows):
    with open(filepath, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n")
        f.write(f"-Y {height} +X {width}\n".encode("ascii"))
        buf = bytearray(width * height * 4)
        idx = 0
        for row in rgb_rows:
            for r, g, b in row:
                v = max(r, g, b)
                if v < 1e-32:
                    buf[idx] = buf[idx + 1] = buf[idx + 2] = buf[idx + 3] = 0
                else:
                    mant, exp = math.frexp(v)
                    scale = mant * 256.0 / v
                    buf[idx] = min(255, max(0, int(r * scale)))
                    buf[idx + 1] = min(255, max(0, int(g * scale)))
                    buf[idx + 2] = min(255, max(0, int(b * scale)))
                    buf[idx + 3] = min(255, max(0, exp + 128))
                idx += 4
        f.write(buf)


def smooth_rect(u, v, u0, u1, v0, v1, feather=0.015):
    def s(x, a, b):
        if x <= a or x >= b:
            return 0.0
        t = min(1.0, min((x - a) / feather, (b - x) / feather))
        return t * t * (3.0 - 2.0 * t)
    # Wrap u in [0,1)
    du = min(abs(u - 0.5 * (u0 + u1)), 1.0 - abs(u - 0.5 * (u0 + u1)))
    hw = 0.5 * (u1 - u0)
    if du >= hw:
        wu = 0.0
    else:
        t = min(1.0, (hw - du) / feather)
        wu = t * t * (3.0 - 2.0 * t)
    return wu * s(v, v0, v1)


def main():
    W, H = 512, 256
    # Background: subtle dark studio ambient (#0B0B14 linear)
    base_r, base_g, base_b = 0.008, 0.008, 0.015

    # Studio softbox strips (u=azimuth [0..1], v=elevation [0=zenith, 1=nadir], rgb radiance)
    strips = [
        # Overhead wide softbox key (white-pink)
        (0.05, 0.95, 0.08, 0.22, (11.5, 9.6, 10.2), 0.03),
        # Left tall crisp rim softbox (rose-pink)
        (0.18, 0.26, 0.24, 0.68, (15.0, 7.2, 9.8), 0.016),
        # Right tall crisp rim softbox (pure cool-white)
        (0.74, 0.82, 0.24, 0.68, (16.0, 14.8, 15.8), 0.016),
        # Rear transmission backlight bar (warm white-rose)
        (0.42, 0.58, 0.28, 0.56, (18.5, 11.0, 13.5), 0.024),
        # Front-left thin accent strip (gives curved crystal glass sparkling lines)
        (0.02, 0.06, 0.28, 0.58, (12.0, 10.5, 11.5), 0.010),
        # Front-right thin accent strip
        (0.92, 0.96, 0.30, 0.58, (10.5, 8.8, 9.8), 0.010),
        # Subtle lower platform pink bounce ring
        (0.00, 1.00, 0.72, 0.82, (1.15, 0.42, 0.66), 0.035),
    ]

    rows = []
    for y in range(H):
        v = (y + 0.5) / H
        row = []
        for x in range(W):
            u = (x + 0.5) / W
            r, g, b = base_r, base_g, base_b
            for u0, u1, v0, v1, (sr, sg, sb), fe in strips:
                w = smooth_rect(u, v, u0, u1, v0, v1, fe)
                if w > 0.0:
                    r += sr * w
                    g += sg * w
                    b += sb * w
            row.append((r, g, b))
        rows.append(row)

    write_rgbe_hdr(OUT_HDR, W, H, rows)
    print(f"HDR_CREATED={OUT_HDR} ({os.path.getsize(OUT_HDR)} bytes)")


if __name__ == "__main__":
    main()
