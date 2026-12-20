"""Convert current 3/4 painterly buildings/props into simplified pixel-art sprites."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

from pixel_style_common import COL, nearest_preview, outline_mask, save_png

PROJECT = Path(r"F:\神罚瘟疫")
MAP = PROJECT / "modules/world/frontline_outpost"
OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")


def pixelate_source(src_path: Path, target_w: int, colors: int = 24,
                    sat: float = 1.22, bright: float = 1.06, contrast: float = 1.08,
                    dark_outline=(44, 36, 27)) -> Image.Image:
    src = Image.open(src_path).convert("RGBA")
    bbox = src.getbbox()
    if bbox:
        src = src.crop(bbox)
    # remove fully transparent pixels from the colour quantisation statistics
    scale = target_w / src.width
    target_h = max(1, int(round(src.height * scale)))
    small = src.resize((target_w, target_h), Image.Resampling.LANCZOS)
    arr = np.array(small)
    alpha = arr[..., 3] > 96
    rgb = Image.fromarray(arr[..., :3], "RGB")
    rgb = ImageEnhance.Color(rgb).enhance(sat)
    rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    rgb = ImageEnhance.Brightness(rgb).enhance(bright)
    # median-cut palette quantisation; no dither, to keep flat pixel patches
    q = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    qarr = np.array(q)
    out = np.zeros((target_h + 4, target_w + 4, 4), dtype=np.uint8)
    out[2:2 + target_h, 2:2 + target_w, :3] = qarr
    out[2:2 + target_h, 2:2 + target_w, 3] = np.where(alpha, 255, 0)
    mask = out[..., 3] > 0
    # 1 art-pixel dark outline for readability against bright grass
    outline = outline_mask(mask, 1)
    out[outline, :3] = dark_outline
    out[outline, 3] = 255
    return Image.fromarray(out, "RGBA")


def main():
    specs = [
        ("farmhouse_pixel", "buildings/command_farmhouse.png", 312, 32, 1.18, 1.05, 1.08),
        ("watchtower_pixel", "buildings/watchtower.png", 172, 28, 1.18, 1.06, 1.08),
        ("tent_pixel", "camp/tent_a.png", 143, 20, 1.16, 1.04, 1.10),
        ("cannon_pixel", "camp/cannon.png", 142, 20, 1.22, 1.05, 1.10),
        ("crate_stack_pixel", "camp/crate_stack.png", 88, 16, 1.3, 1.08, 1.10),
        ("barrel_pixel", "camp/barrel_a.png", 48, 14, 1.2, 1.08, 1.10),
        ("flag_pixel", "camp/flag_french.png", 70, 16, 1.35, 1.08, 1.14),
        ("sandbag_pixel", "fortifications/sandbag_wall_a.png", 132, 16, 1.06, 1.04, 1.1),
        ("campfire_pixel", "camp/campfire.png", 72, 16, 1.2, 1.08, 1.12),
    ]
    previews = []
    for name, rel, width, colors, sat, bright, contrast in specs:
        img = pixelate_source(MAP / rel, width, colors, sat, bright, contrast)
        save_png(img, OUT / f"{name}.png")
        previews.append(nearest_preview(img, 2))
    sheet_w = 1180
    sheet_h = sum(max(p.height for p in previews) + 16 for _ in [0]) + 20
    # two columns, each column's rows sized individually: simpler compact gallery
    rows_imgs = []
    row = []
    row_w = 0
    for p in previews:
        if row and row_w + p.width + 12 > sheet_w:
            rows_imgs.append(row)
            row = []
            row_w = 0
        row.append(p)
        row_w += p.width + 12
    if row:
        rows_imgs.append(row)
    heights = [max(p.height for p in row) + 12 for row in rows_imgs]
    sheet = Image.new("RGBA", (sheet_w, sum(heights) + 12), (212, 207, 187, 255))
    y = 10
    for row, hh in zip(rows_imgs, heights):
        x = 10
        for p in row:
            sheet.alpha_composite(p, (x, y))
            x += p.width + 12
        y += hh
    save_png(sheet, OUT / "props_preview.png")
    print("pixel props done")


if __name__ == "__main__":
    main()
