"""Build the 8-view idle sample sheet for the pixel-art look.

The sample stage converts the existing HQ eight-view sheet into a chunky pixel
sheet (32×48 art pixels per 192×288 frame, then nearest ×6).  This keeps the row
mapping, feet anchor and current world height while making the direction clear.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

from pixel_style_common import nearest_preview, save_png

OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")
SRC = Path(r"F:\神罚瘟疫\modules\actor_body\assets\line_infantry2d_idle_hq.png")
FRAME_W, FRAME_H = 192, 288
COLS = 6
ART_W, ART_H = 32, 48  # block size 6 at 192×288
DIR_NAMES = ["R", "DR", "D", "DL", "L", "UL", "U", "UR"]


def enhance(rgb: Image.Image) -> Image.Image:
    rgb = ImageEnhance.Color(rgb).enhance(1.9)
    rgb = ImageEnhance.Brightness(rgb).enhance(1.2)
    return ImageEnhance.Contrast(rgb).enhance(1.1)


def pixel_frame(frame: Image.Image) -> Image.Image:
    small = frame.resize((ART_W, ART_H), Image.Resampling.LANCZOS)
    arr = np.array(small)
    alpha = arr[..., 3] > 110
    rgb = enhance(Image.fromarray(arr[..., :3], "RGB"))
    q = rgb.quantize(colors=24, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    qarr = np.array(q)
    plate = np.zeros((ART_H, ART_W, 4), dtype=np.uint8)
    plate[..., :3] = qarr
    plate[..., 3] = np.where(alpha, 255, 0)
    return Image.fromarray(plate, "RGBA").resize((FRAME_W, FRAME_H), Image.Resampling.NEAREST)


def main():
    src = Image.open(SRC).convert("RGBA")
    sheet = Image.new("RGBA", src.size)
    for row in range(8):
        for col in range(COLS):
            frame = src.crop((col * FRAME_W, row * FRAME_H, (col + 1) * FRAME_W, (row + 1) * FRAME_H))
            sheet.alpha_composite(pixel_frame(frame), (col * FRAME_W, row * FRAME_H))
    save_png(sheet, OUT / "player_idle_pixel_8view.png")

    # Art-pixel preview sheet: row 0..7, frame 1, shown at ×6 so the blocks read.
    cell_w, cell_h = ART_W * 6, ART_H * 6
    preview = Image.new("RGBA", (8 * (cell_w + 10) + 10, cell_h + 42), (230, 225, 208, 255))
    d = ImageDraw.Draw(preview)
    for row in range(8):
        frame = sheet.crop((0, row * FRAME_H, FRAME_W, (row + 1) * FRAME_H))
        # crop transparent margin right/bottom-ish by pasting whole frame; fine for compare
        preview.alpha_composite(frame, (10 + row * (cell_w + 10), 34))
        d.text((10 + row * (cell_w + 10) + 4, 12), DIR_NAMES[row], fill=(25, 22, 18, 255))
    save_png(preview, OUT / "player_pixel_8view_preview.png")
    # Strict single-row sprite preview with alpha crop at 7x.
    strip = Image.new("RGBA", (8 * (ART_W * 7 + 6) + 6, ART_H * 7 + 8), (230, 225, 208, 255))
    for row in range(8):
        art = sheet.crop((0, row * FRAME_H, FRAME_W, (row + 1) * FRAME_H)).resize((ART_W, ART_H), Image.Resampling.NEAREST)
        art = art.resize((ART_W * 7, ART_H * 7), Image.Resampling.NEAREST)
        strip.alpha_composite(art, (6 + row * (ART_W * 7 + 6), 4))
    save_png(strip, OUT / "player_pixel_8view_strip.png")
    print("pixel player sheet done", sheet.size)


if __name__ == "__main__":
    main()
