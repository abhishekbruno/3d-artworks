"""Fresh forensic pixel-level analysis of 00_REFERENCE/original_eye_reference.png.

Calculates actual bounding boxes, normalized proportions (overall artwork width = 1.000 m),
aperture geometry, iris/pupil ratios, sclera spans, floral band heights, and sampled RGB/hex
color palettes directly from the reference image without inventing any values.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(r"D:\3d-artworks\eye")
REF_PNG = ROOT / "00_REFERENCE" / "original_eye_reference.png"
OUT_JSON = ROOT / "00_REFERENCE" / "reference_measurements.json"
OUT_MD = ROOT / "00_REFERENCE" / "reference_analysis.md"


def bgr_to_hex(bgr) -> str:
    b, g, r = [int(np.clip(round(x), 0, 255)) for x in bgr]
    return f"#{r:02X}{g:02X}{b:02X}"


def main():
    img = cv2.imread(str(REF_PNG))
    assert img is not None, f"Failed to load {REF_PNG}"
    H, W = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    # Mask out bottom-right corner watermark & tiny isolated background star specks
    fg_raw = (gray > 16).astype(np.uint8) * 255
    fg_raw[int(H * 0.85):, int(W * 0.80):] = 0
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
    closed = cv2.morphologyEx(fg_raw, cv2.MORPH_CLOSE, k_close)
    n_lbl, lbls, stats, _ = cv2.connectedComponentsWithStats(closed)
    big_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    art_mask = (lbls == big_lbl).astype(np.uint8) * 255
    ys_a, xs_a = np.where(art_mask > 0)
    ax0, ax1 = int(xs_a.min()), int(xs_a.max())
    ay0, ay1 = int(ys_a.min()), int(ys_a.max())
    art_w, art_h = ax1 - ax0, ay1 - ay0
    art_cx, art_cy = (ax0 + ax1) * 0.5, (ay0 + ay1) * 0.5

    # 1. Detect central black pupil FIRST (largest dark component inside central artwork region)
    py_grid, px_grid = np.ogrid[:H, :W]
    center_roi = ((px_grid >= int(ax0 + art_w * 0.30)) & (px_grid <= int(ax0 + art_w * 0.70)) &
                  (py_grid >= int(ay0 + art_h * 0.25)) & (py_grid <= int(ay0 + art_h * 0.75)))
    pup_cand = ((gray <= 16) & center_roi).astype(np.uint8) * 255
    pup_cand = cv2.morphologyEx(pup_cand, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    pn, pl, ps, pc = cv2.connectedComponentsWithStats(pup_cand)
    p_lbl = 1 + int(np.argmax(ps[1:, cv2.CC_STAT_AREA]))
    pup_area = int(ps[p_lbl, cv2.CC_STAT_AREA])
    pup_cx, pup_cy = float(pc[p_lbl][0]), float(pc[p_lbl][1])
    pup_diam = float(2.0 * np.sqrt(pup_area / np.pi))

    # 2. Red floral mask (HSV wraparound red)
    red_m = (((hsv[:, :, 0] <= 12) | (hsv[:, :, 0] >= 165)) & (hsv[:, :, 1] >= 90) & (hsv[:, :, 2] >= 28)).astype(np.uint8) * 255
    red_m = cv2.bitwise_and(red_m, art_mask)

    # 3. Iris amber/bronze/gold mask around pupil center (excluding red lids)
    dist_p = np.sqrt((px_grid - pup_cx) ** 2 + (py_grid - pup_cy) ** 2)
    amber_m = ((hsv[:, :, 0] >= 8) & (hsv[:, :, 0] <= 30) & (hsv[:, :, 1] >= 75) & (hsv[:, :, 2] >= 24)).astype(np.uint8) * 255
    iris_band = ((dist_p >= pup_diam * 0.55) & (dist_p <= art_w * 0.21)).astype(np.uint8) * 255
    iris_m = cv2.bitwise_and(amber_m, iris_band)
    # Find radial extent from pupil center along horizontal midline (y in [pup_cy-35, pup_cy+35])
    iy_h, ix_h = np.where((iris_m > 0) & (np.abs(py_grid - pup_cy) <= 45))
    iris_r_est = float(np.percentile(np.abs(ix_h - pup_cx), 98))
    iris_diam_h = int(round(iris_r_est * 2.0))
    iris_cx, iris_cy = pup_cx, pup_cy
    iy, ix = np.where((iris_m > 0) & (dist_p <= iris_r_est * 1.06))
    iris_y_min, iris_y_max = int(iy.min()), int(iy.max())

    # 4. White rose sclera mask — exclude iris circle + bright pupil glint!
    white_m = ((hsv[:, :, 1] <= 48) & (hsv[:, :, 2] >= 75)).astype(np.uint8) * 255
    white_m = cv2.bitwise_and(white_m, art_mask)
    white_m = cv2.bitwise_and(white_m, (dist_p >= iris_r_est * 0.96).astype(np.uint8) * 255)
    white_l = white_m.copy(); white_l[:, int(pup_cx):] = 0
    white_r = white_m.copy(); white_r[:, :int(pup_cx)] = 0
    scl_boxes = []
    scl_mask = np.zeros_like(white_m)
    for half_m in (white_l, white_r):
        hc = cv2.morphologyEx(half_m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        hn, hl, hs, _ = cv2.connectedComponentsWithStats(hc)
        bid = 1 + int(np.argmax(hs[1:, cv2.CC_STAT_AREA]))
        comp = (hl == bid).astype(np.uint8) * 255
        scl_mask = cv2.bitwise_or(scl_mask, comp)
        scl_boxes.append({
            "x_min": int(hs[bid, cv2.CC_STAT_LEFT]),
            "x_max": int(hs[bid, cv2.CC_STAT_LEFT] + hs[bid, cv2.CC_STAT_WIDTH]),
            "y_min": int(hs[bid, cv2.CC_STAT_TOP]),
            "y_max": int(hs[bid, cv2.CC_STAT_TOP] + hs[bid, cv2.CC_STAT_HEIGHT]),
            "width_px": int(hs[bid, cv2.CC_STAT_WIDTH]),
            "height_px": int(hs[bid, cv2.CC_STAT_HEIGHT]),
            "area_px": int(hs[bid, cv2.CC_STAT_AREA]),
        })

    # 5. Aperture bounds from left/right sclera + iris combined (with inner caruncle corner anchor)
    ap_m = cv2.bitwise_or(scl_mask, (dist_p <= iris_r_est * 1.00).astype(np.uint8) * 255)
    ap_m = cv2.bitwise_and(ap_m, art_mask)
    apy, apx = np.where(ap_m > 0)
    ap_x0, ap_x1 = int(apx.min()), int(apx.max())
    ap_y0, ap_y1 = int(apy.min()), int(apy.max())
    ap_w = ap_x1 - ap_x0
    ap_h = ap_y1 - ap_y0
    l_pts = np.where(scl_mask[:, ap_x0:ap_x0 + 18] > 0)
    r_pts = np.where(scl_mask[:, max(0, ap_x1 - 18):ap_x1 + 1] > 0)
    inner_y = float(np.median(l_pts[0])) if len(l_pts[0]) else (ap_y0 + ap_y1) * 0.5
    outer_y = float(np.median(r_pts[0])) if len(r_pts[0]) else (ap_y0 + ap_y1) * 0.5

    # Upper & lower red botanical band heights measured at iris center X
    col_red = np.where(red_m[:, int(pup_cx) - 35:int(pup_cx) + 35] > 0)[0]
    up_red_top = int(col_red[col_red < pup_cy].min())
    up_red_bot = int(col_red[col_red < pup_cy].max())
    lo_red_top = int(col_red[col_red > pup_cy].min())
    lo_red_bot = int(col_red[col_red > pup_cy].max())

    # Sample actual color palettes (p20 dark / p50 mid / p88 highlight)
    def sample_pal(mask_bin):
        pts = img[mask_bin > 0]
        if len(pts) == 0:
            return {"dark": "#000000", "mid": "#000000", "highlight": "#000000"}
        lum = pts[:, 2] * 0.299 + pts[:, 1] * 0.587 + pts[:, 0] * 0.114
        order = np.argsort(lum)
        n = len(order)
        return {
            "dark_p20": bgr_to_hex(pts[order[int(n * 0.20)]]),
            "mid_p50": bgr_to_hex(pts[order[int(n * 0.50)]]),
            "highlight_p88": bgr_to_hex(pts[order[int(n * 0.88)]]),
            "sample_count": int(n),
        }

    # Normalized scale: overall artwork width = 1.000 m
    norm = float(art_w)
    m = {
        "image_path": str(REF_PNG),
        "image_dimensions_px": {"width": W, "height": H},
        "normalization": "overall_artwork_width = 1.000 m",
        "px_per_meter": norm,
        "artwork_bbox_px": {"x0": ax0, "y0": ay0, "x1": ax1, "y1": ay1, "width": art_w, "height": art_h, "aspect_w_over_h": round(art_w / art_h, 4)},
        "artwork_bbox_norm_m": {"width_X": 1.0, "height_Y": round(art_h / norm, 4)},
        "aperture_px": {
            "x0": ap_x0, "x1": ap_x1, "y0": ap_y0, "y1": ap_y1,
            "width": ap_w, "height": ap_h, "aspect_w_over_h": round(ap_w / ap_h, 4),
            "pct_of_artwork_width": round(ap_w / art_w * 100.0, 2),
            "height_pct_of_aperture_width": round(ap_h / ap_w * 100.0, 2),
        },
        "aperture_norm_m": {
            "width_X": round(ap_w / norm, 4),
            "height_Y": round(ap_h / norm, 4),
            "inner_canthus_xy": [round((ap_x0 - art_cx) / norm, 4), round((art_cy - inner_y) / norm, 4)],
            "outer_canthus_xy": [round((ap_x1 - art_cx) / norm, 4), round((art_cy - outer_y) / norm, 4)],
        },
        "iris_px": {
            "center_xy": [round(iris_cx, 2), round(iris_cy, 2)],
            "horizontal_diam": iris_diam_h,
            "vertical_span": iris_y_max - iris_y_min,
            "diam_pct_of_aperture_width": round(iris_diam_h / ap_w * 100.0, 2),
        },
        "iris_norm_m": {
            "center_xy": [round((iris_cx - art_cx) / norm, 4), round((art_cy - iris_cy) / norm, 4)],
            "diameter": round(iris_diam_h / norm, 4),
            "radius": round(iris_diam_h / norm * 0.5, 4),
        },
        "pupil_px": {
            "center_xy": [round(pup_cx, 2), round(pup_cy, 2)],
            "area_px": pup_area,
            "diameter": round(pup_diam, 2),
            "diam_pct_of_iris": round(pup_diam / iris_diam_h * 100.0, 2),
        },
        "pupil_norm_m": {
            "center_xy": [round((pup_cx - art_cx) / norm, 4), round((art_cy - pup_cy) / norm, 4)],
            "diameter": round(pup_diam / norm, 4),
            "radius": round(pup_diam / norm * 0.5, 4),
        },
        "sclera_halves_px": {"left": scl_boxes[0], "right": scl_boxes[1]},
        "red_floral_bands_px": {
            "upper_total_height": up_red_bot - up_red_top,
            "upper_pct_of_aperture_width": round((up_red_bot - up_red_top) / ap_w * 100.0, 2),
            "lower_total_height": lo_red_bot - lo_red_top,
            "lower_pct_of_aperture_width": round((lo_red_bot - lo_red_top) / ap_w * 100.0, 2),
        },
        "sampled_palettes_hex": {
            "ruby_red": sample_pal(red_m),
            "white_roses": sample_pal(scl_mask),
            "amber_bronze_iris": sample_pal(iris_m),
            "pupil": sample_pal((pl == p_lbl).astype(np.uint8) * 255),
        },
    }
    OUT_JSON.write_text(json.dumps(m, indent=2), encoding="utf-8")

    md = f"""# Reference Image Forensic Analysis — Infinity Floral Eye

**Authoritative Reference:** [`original_eye_reference.png`](file:///D:/3d-artworks/eye/00_REFERENCE/original_eye_reference.png) (`{W}×{H} px`, SHA-256 `4DFE73C6...31611`)  
**Machine-Readable Output:** [`reference_measurements.json`](file:///D:/3d-artworks/eye/00_REFERENCE/reference_measurements.json)  
**Coordinate Convention (Normalized):** Overall artwork width = `1.000 m` (`{norm:.1f} px/m`). `X` horizontal, `Y` vertical (`+Y` up), `Z` sculpture depth (`+Z` forward).

> **Note:** The reference PNG is used strictly for measurement and visual comparison — never as a texture, background plane, or geometry substitute.

## 1. Measured Proportions (Actual Pixel Data)

| Feature | Pixel Measurement | Normalized (`art_w = 1.000 m`) | Proportion |
|---|---:|---:|---:|
| Overall artwork bbox | `{art_w} × {art_h} px` | `1.0000 × {art_h/norm:.4f} m` | Aspect `{art_w/art_h:.3f}:1` |
| Eye aperture (`W × H`) | `{ap_w} × {ap_h} px` | `{ap_w/norm:.4f} × {ap_h/norm:.4f} m` | `{ap_w/art_w*100:.1f}%` of art width · `{ap_h/ap_w*100:.1f}%` H/W |
| Inner canthus (left) | `({ap_x0}, {inner_y:.1f}) px` | `({m['aperture_norm_m']['inner_canthus_xy'][0]:+.4f}, {m['aperture_norm_m']['inner_canthus_xy'][1]:+.4f}) m` | Nasal dip |
| Outer canthus (right) | `({ap_x1}, {outer_y:.1f}) px` | `({m['aperture_norm_m']['outer_canthus_xy'][0]:+.4f}, {m['aperture_norm_m']['outer_canthus_xy'][1]:+.4f}) m` | Temporal lift |
| Iris diameter (horiz.) | `{iris_diam_h} px` | `{iris_diam_h/norm:.4f} m` (`r = {iris_diam_h/norm*0.5:.4f} m`) | `{iris_diam_h/ap_w*100:.1f}%` of aperture width |
| Pupil diameter (area eq.) | `{pup_diam:.2f} px` | `{pup_diam/norm:.4f} m` (`r = {pup_diam/norm*0.5:.4f} m`) | **`{pup_diam/iris_diam_h*100:.1f}%`** of iris diameter |
| Left sclera (`W × H`) | `{scl_boxes[0]['width_px']} × {scl_boxes[0]['height_px']} px` | `{scl_boxes[0]['width_px']/norm:.4f} × {scl_boxes[0]['height_px']/norm:.4f} m` | Area `{scl_boxes[0]['area_px']:,} px²` |
| Right sclera (`W × H`) | `{scl_boxes[1]['width_px']} × {scl_boxes[1]['height_px']} px` | `{scl_boxes[1]['width_px']/norm:.4f} × {scl_boxes[1]['height_px']/norm:.4f} m` | Area `{scl_boxes[1]['area_px']:,} px²` |
| Upper red botanical band | `{up_red_bot - up_red_top} px` | `{(up_red_bot - up_red_top)/norm:.4f} m` | `{m['red_floral_bands_px']['upper_pct_of_aperture_width']:.1f}%` of aperture width |
| Lower red botanical band | `{lo_red_bot - lo_red_top} px` | `{(lo_red_bot - lo_red_top)/norm:.4f} m` | `{m['red_floral_bands_px']['lower_pct_of_aperture_width']:.1f}%` of aperture width |

## 2. Sampled Reference Color Palettes (Dark p20 / Mid p50 / Highlight p88)

| Family | Dark (p20) | Midtone (p50) | Highlight (p88) | Samples |
|---|---|---|---|---:|
| Ruby / Crimson Floral Eyelids | `{m['sampled_palettes_hex']['ruby_red']['dark_p20']}` | `{m['sampled_palettes_hex']['ruby_red']['mid_p50']}` | `{m['sampled_palettes_hex']['ruby_red']['highlight_p88']}` | `{m['sampled_palettes_hex']['ruby_red']['sample_count']:,}` |
| White Miniature Roses (Sclera) | `{m['sampled_palettes_hex']['white_roses']['dark_p20']}` | `{m['sampled_palettes_hex']['white_roses']['mid_p50']}` | `{m['sampled_palettes_hex']['white_roses']['highlight_p88']}` | `{m['sampled_palettes_hex']['white_roses']['sample_count']:,}` |
| Amber / Bronze / Gold Iris | `{m['sampled_palettes_hex']['amber_bronze_iris']['dark_p20']}` | `{m['sampled_palettes_hex']['amber_bronze_iris']['mid_p50']}` | `{m['sampled_palettes_hex']['amber_bronze_iris']['highlight_p88']}` | `{m['sampled_palettes_hex']['amber_bronze_iris']['sample_count']:,}` |
| Central Black Pupil | `{m['sampled_palettes_hex']['pupil']['dark_p20']}` | `{m['sampled_palettes_hex']['pupil']['mid_p50']}` | `{m['sampled_palettes_hex']['pupil']['highlight_p88']}` | `{m['sampled_palettes_hex']['pupil']['sample_count']:,}` |

## 3. Structural & Botanical Observations for Design (Gate A)
- **Almond Silhouette:** Strongly elongated almond aperture (`{ap_w/ap_h:.2f}:1` W/H) with a dipping nasal inner corner carrying the caruncle pocket and a subtly lifted temporal outer corner.
- **Continuous Layered Eyelids:** The upper and lower red regions read as dense, curved botanical ribbons hugging the almond curve — NOT sparse disconnected arcs and NOT a circular wreath.
- **Sclera Miniature Roses:** Left and right almond pockets filled with individually distinguishable overlapping miniature white garden roses.
- **Iris Focal Point:** Radial multi-layer ornamental structure transitioning from a dark bronze inner border through sharp pointed golden rays, honey-amber radial blooms, bronze rosettes, and a dark limbal ring.
- **Black Pupil:** Clean circular dark focal recess centered inside the iris.
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(json.dumps(m["aperture_px"], indent=2))
    print(json.dumps(m["iris_px"], indent=2))
    print(json.dumps(m["pupil_px"], indent=2))
    print(f"WROTE {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
