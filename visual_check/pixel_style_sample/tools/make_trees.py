"""Pixel-art leafy trees for the style sample (3/4 view)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pixel_style_common import (
    COL, blank, composite_rgba, nearest_preview, outline_mask, save_png,
)

OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")


def ellipse_pixels(w, h, cx, cy, rx, ry, mask_img, fill=255):
    d = ImageDraw.Draw(mask_img)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill)


def render_tree(w: int, h: int, seed: int, style: str = "broad") -> Image.Image:
    rng = np.random.default_rng(seed)
    # --- crown layout -----------------------------------------------------
    if style == "tall":
        specs = [
            (0.50, 0.27, 0.33, 0.25), (0.30, 0.36, 0.25, 0.23), (0.70, 0.35, 0.26, 0.23),
            (0.38, 0.20, 0.19, 0.18), (0.63, 0.19, 0.20, 0.17), (0.33, 0.53, 0.21, 0.17),
            (0.66, 0.51, 0.22, 0.17), (0.50, 0.48, 0.28, 0.20),
        ]
    elif style == "small":
        specs = [
            (0.50, 0.36, 0.35, 0.29), (0.30, 0.47, 0.23, 0.20), (0.70, 0.45, 0.24, 0.20),
            (0.39, 0.27, 0.19, 0.18), (0.62, 0.26, 0.20, 0.17),
        ]
    else:
        specs = [
            (0.50, 0.33, 0.38, 0.27), (0.28, 0.42, 0.25, 0.22), (0.72, 0.40, 0.25, 0.22),
            (0.38, 0.23, 0.21, 0.19), (0.63, 0.22, 0.22, 0.18), (0.34, 0.54, 0.21, 0.16),
            (0.66, 0.52, 0.22, 0.16), (0.50, 0.47, 0.26, 0.19),
        ]
    # jitter each cluster a little for a less symmetrical canopy
    specs = [
        (
            float(np.clip(sx + rng.uniform(-0.025, 0.025), 0.1, 0.9)),
            float(np.clip(sy + rng.uniform(-0.02, 0.02), 0.1, 0.7)),
            rx * float(rng.uniform(0.92, 1.08)),
            ry * float(rng.uniform(0.92, 1.08)),
        )
        for sx, sy, rx, ry in specs
    ]
    mask_img = Image.new("L", (w, h), 0)
    for sx, sy, rx, ry in specs:
        ellipse_pixels(w, h, sx * w, sy * h, rx * w, ry * h, mask_img)
    # ragged little leaf tips sticking out of the silhouette
    m = np.asarray(mask_img) > 127
    for _ in range(34):
        sy, sx = np.nonzero(m)
        i = int(rng.integers(0, len(sx)))
        cx, cy = float(sx[i]), float(sy[i])
        ang = rng.uniform(0, 6.283185)
        px = cx + float(np.cos(ang)) * rng.uniform(1.5, 4.0)
        py = cy + float(np.sin(ang)) * rng.uniform(1.5, 4.0)
        r = float(rng.uniform(1.0, 2.3))
        ImageDraw.Draw(mask_img).ellipse([px - r, py - r, px + r, py + r], fill=255)
    m = np.asarray(mask_img) > 127
    m[int(h * 0.83) :, :] = False
    outline = outline_mask(m, 1)
    # crop any outline bleeding off the image, and clamp
    # --- trunk (behind the crown) ----------------------------------------
    out = blank(w, h)
    d = ImageDraw.Draw(out)
    trunk_top = int(h * (0.47 if style != "tall" else 0.40))
    trunk_bottom = int(h * 0.965)
    trunk_cx = w * (0.51 + rng.uniform(-0.03, 0.03))
    base_w = max(4.0, w * 0.085)
    top_w = base_w * 0.62
    # main bole, with a slight lean
    lean = rng.uniform(-0.03, 0.03) * w
    trunk_pts = [
        (trunk_cx - top_w, trunk_top), (trunk_cx + top_w, trunk_top),
        (trunk_cx + base_w + lean, trunk_bottom), (trunk_cx - base_w + lean, trunk_bottom),
    ]
    d.polygon(trunk_pts, fill=COL["wood_dark"] + (255,))
    shade_pts = [
        (trunk_cx + top_w * 0.15, trunk_top), (trunk_cx + top_w * 0.9, trunk_top),
        (trunk_cx + base_w * 0.88 + lean, trunk_bottom), (trunk_cx + base_w * 0.1 + lean, trunk_bottom),
    ]
    d.polygon(shade_pts, fill=COL["wood_deep"] + (255,))
    light_pts = [
        (trunk_cx - top_w * 0.85, trunk_top + 2), (trunk_cx - top_w * 0.25, trunk_top + 2),
        (trunk_cx - base_w * 0.15 + lean, trunk_bottom), (trunk_cx - base_w * 0.8 + lean, trunk_bottom),
    ]
    d.polygon(light_pts, fill=COL["wood_mid"] + (255,))
    # bark marks
    for _ in range(9):
        yy = int(rng.integers(trunk_top + 4, trunk_bottom - 3))
        xx = int(trunk_cx + rng.integers(int(-base_w * 0.6), int(base_w * 0.5)))
        d.line([xx, yy, xx + int(rng.integers(1, 3)), yy + int(rng.integers(1, 3))],
               fill=COL["wood_dark"] + (255,))
    # flared roots
    for sign in (-1, 1):
        rx = base_w * float(rng.uniform(1.5, 2.0))
        root_x = trunk_cx + sign * base_w * 0.55 + lean
        d.pieslice([root_x - rx, trunk_bottom - 8, root_x + rx, trunk_bottom + 8],
                   0 if sign > 0 else 180, 180 if sign > 0 else 360, fill=COL["wood_dark"] + (255,))
    # --- crown colour layers ---------------------------------------------
    color = blank(w, h, COL["leaf_dark"] + (255,))
    cd = ImageDraw.Draw(color)
    # base shadowed mass
    for sx, sy, rx, ry in specs:
        cd.ellipse([(sx - rx * 0.96) * w, (sy - ry * 0.96) * h,
                    (sx + rx * 0.96) * w, (sy + ry * 0.96) * h], fill=COL["leaf_deep"] + (255,))
    # lighter sub-crowns, biased to upper-left
    for idx, (sx, sy, rx, ry) in enumerate(specs):
        light_bias = (0.62 - sy) + (0.55 - sx) * 0.5
        if light_bias > 0.15:
            base, mid, hi = COL["leaf_mid"], COL["leaf_light"], COL["leaf_hi"]
        elif light_bias > 0.0:
            base, mid, hi = COL["leaf_dark"], COL["leaf_mid"], COL["leaf_light"]
        else:
            base, mid, hi = COL["leaf_dark"], COL["leaf_dark"], COL["leaf_mid"]
        cd.ellipse([(sx - rx * 0.90 - 0.02) * w, (sy - ry * 0.90 - 0.04) * h,
                    (sx + rx * 0.72) * w, (sy + ry * 0.78) * h], fill=base + (255,))
        cd.ellipse([(sx - rx * 0.62 - 0.04) * w, (sy - ry * 0.70 - 0.05) * h,
                    (sx + rx * 0.38) * w, (sy + ry * 0.38) * h], fill=mid + (255,))
        # highlight clumps toward the light (upper-left)
        for _ in range(3):
            ox = rng.uniform(-0.45, 0.08)
            oy = rng.uniform(-0.55, 0.05)
            hx = (sx + ox * rx) * w
            hy = (sy + oy * ry) * h
            hrx = rx * w * rng.uniform(0.12, 0.24)
            hry = ry * h * rng.uniform(0.10, 0.20)
            cd.ellipse([hx - hrx, hy - hry, hx + hrx, hy + hry], fill=hi + (255,))
    # small leaf clusters for the pixel-art mottle
    ys, xs = np.nonzero(m)
    for _ in range(int(w * h * 0.018)):
        i = int(rng.integers(0, len(xs)))
        x, y = int(xs[i]), int(ys[i])
        rel_y = y / h
        rel_x = x / w
        shade_bias = rel_x * 0.35 + rel_y * 0.65
        roll = rng.random()
        if shade_bias > 0.58:
            c = COL["leaf_deep"] if roll < 0.45 else (COL["leaf_dark"] if roll < 0.8 else COL["leaf_mid"])
        else:
            c = (COL["leaf_light"] if roll < 0.34 else
                 (COL["leaf_mid"] if roll < 0.65 else
                  (COL["leaf_hi"] if roll < 0.86 else COL["leaf_dark"])))
        rx = int(rng.integers(1, 3))
        ry = int(rng.integers(1, 3))
        cd.ellipse([x - rx, y - ry, x + rx, y + ry], fill=c + (255,))
    # deep holes/gaps at the lower underside
    for _ in range(int(w * 0.65)):
        i = int(rng.integers(0, len(xs)))
        x, y = int(xs[i]), int(ys[i])
        if y / h > 0.52 and rng.random() < 0.55:
            rr = int(rng.integers(1, 3))
            cd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=COL["leaf_deep"] + (255,))

    color_arr = np.array(color, dtype=np.uint8)
    final = np.zeros((h, w, 4), dtype=np.uint8)
    final[..., :3] = color_arr[..., :3]
    final[m, :3] = color_arr[m, :3]
    final[outline, :3] = COL["leaf_deep"]
    alpha = m | outline
    final[alpha, 3] = 255
    out_arr = np.array(out, dtype=np.uint8)
    # trunk should sit behind the crown: composite trunk below, crown on top
    final_alpha = final[..., 3:4].astype(np.float32) / 255.0
    trunk_alpha = out_arr[..., 3:4].astype(np.float32) / 255.0
    # start with trunk, then composite crown
    result = out_arr.copy()
    sa = final_alpha
    da = trunk_alpha
    oa = sa + da * (1 - sa)
    rgb = final[..., :3].astype(np.float32) * sa + out_arr[..., :3].astype(np.float32) * da * (1 - sa)
    rgb = np.divide(rgb, np.maximum(oa, 1e-6))
    result[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    result[..., 3] = np.clip(oa[..., 0] * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(result, "RGBA")


def main():
    sizes = [
        ("tree_broad_a", 138, 178, 11, "broad"),
        ("tree_broad_b", 156, 196, 23, "broad"),
        ("tree_tall_a", 122, 204, 37, "tall"),
        ("tree_tall_b", 142, 220, 41, "tall"),
        ("tree_small_a", 96, 126, 51, "small"),
        ("tree_small_b", 84, 112, 58, "small"),
    ]
    previews = []
    for name, w, h, seed, style in sizes:
        img = render_tree(w, h, seed, style)
        save_png(img, OUT / f"{name}.png")
        previews.append(nearest_preview(img, 2))
    sheet_w = sum(p.width for p in previews) + 10 * (len(previews) + 1)
    sheet_h = max(p.height for p in previews) + 24
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (212, 207, 187, 255))
    x = 10
    for p in previews:
        sheet.alpha_composite(p, (x, 16))
        x += p.width + 10
    save_png(sheet, OUT / "trees_preview.png")
    print("trees done")


if __name__ == "__main__":
    main()
