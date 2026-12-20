"""Original bright pixel-art farmhouse (3/4 view) for the style sample."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pixel_style_common import COL, blank, nearest_preview, outline_mask, save_png

OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")
W, H = 322, 272

ROOF = [
    (46, 50, 52),
    (62, 72, 74),
    (83, 99, 100),
    (112, 130, 128),
    (141, 158, 152),
]
PLASTER = [
    (138, 124, 96),
    (169, 155, 123),
    (197, 183, 151),
    (219, 207, 176),
    (235, 225, 199),
]
SHUTTER = [
    (33, 51, 63),
    (46, 70, 85),
    (64, 92, 107),
    (88, 119, 133),
    (113, 143, 152),
]


def composite_masked(base: Image.Image, layer: Image.Image, mask: np.ndarray) -> None:
    ca = np.array(base)
    la = np.array(layer)
    ca[mask] = la[mask]
    base.paste(Image.fromarray(ca, "RGBA"))


def main():
    img = blank(W, H)
    d = ImageDraw.Draw(img)

    # geometry
    wall_x0, wall_x1 = 52, 270
    wall_top, wall_bottom = 126, 242
    roof_pts = [(34, 130), (288, 130), (246, 28), (78, 28)]
    roof_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(roof_mask).polygon(roof_pts, fill=255)
    roof_np = np.asarray(roof_mask) > 127

    # --- wall / plaster ---------------------------------------------------
    d.rectangle([wall_x0, wall_top, wall_x1, wall_bottom], fill=PLASTER[2] + (255,))
    # shaded right side and lower wall
    d.rectangle([wall_x1 - 20, wall_top, wall_x1, wall_bottom], fill=PLASTER[1] + (255,))
    d.rectangle([wall_x0, wall_top, wall_x1, wall_top + 9], fill=PLASTER[1] + (255,))
    d.rectangle([wall_x0, wall_top + 10, wall_x1 - 20, wall_top + 20], fill=PLASTER[2] + (255,))
    # sunlit plaster panels on the left
    d.rectangle([wall_x0 + 8, wall_top + 24, 118, wall_top + 64], fill=PLASTER[3] + (255,))
    d.rectangle([wall_x0 + 12, wall_top + 28, 100, wall_top + 44], fill=PLASTER[4] + (255,))
    # worn plaster patches / a few bricks under the surface
    for bx, by, bw, bh in ((118, 168, 10, 4), (188, 206, 14, 4), (78, 144, 8, 3),
                           (214, 186, 12, 3), (154, 134, 9, 3)):
        d.rectangle([bx, by, bx + bw, by + bh], fill=PLASTER[1] + (255,))
        d.line([bx, by, bx + bw, by], fill=PLASTER[0] + (255,))
    # small cracks
    for _ in range(7):
        x = 70 + (_ * 29) % 170
        y = 150 + (_ * 13) % 60
        d.line([x, y, x + 3, y + 2], fill=PLASTER[0] + (255,))
        d.line([x + 3, y + 2, x + 3, y + 5], fill=PLASTER[0] + (255,))

    # --- stone foundation ------------------------------------------------
    yy = 214
    d.rectangle([wall_x0, yy, wall_x1, wall_bottom], fill=COL["stone_mid"] + (255,))
    for row_i, y in enumerate(range(yy, wall_bottom, 11)):
        d.line([wall_x0, y, wall_x1, y], fill=COL["stone_deep"] + (255,))
        for x in range(wall_x0 + (row_i % 2) * 13, wall_x1, 27):
            d.line([x, y + 1, x, min(y + 10, wall_bottom)], fill=COL["stone_dark"] + (255,))
            wcol = COL["stone_light"] if (x // 27 + row_i) % 2 == 0 else COL["stone_mid"]
            block_x1 = min(x + 24, wall_x1 - 2)
            if block_x1 > x + 2:
                d.rectangle([x + 2, y + 2, block_x1, y + 6], fill=wcol + (255,))
    d.rectangle([wall_x0, wall_bottom - 4, wall_x1, wall_bottom], fill=COL["stone_deep"] + (255,))

    # --- timber frame ----------------------------------------------------
    beam = COL["wood_dark"]
    beam_hi = COL["wood_light"]
    beam_sh = COL["wood_deep"]
    # horizontal sill and head plates
    for y0, hh in ((145, 6), (207, 5)):
        d.rectangle([wall_x0, y0, wall_x1, y0 + hh], fill=beam + (255,))
        d.line([wall_x0, y0, wall_x1 - 1, y0], fill=beam_hi + (255,))
        d.line([wall_x0, y0 + hh, wall_x1 - 1, y0 + hh], fill=beam_sh + (255,))
    # corner posts and intermediate studs
    for x0, ww in ((wall_x0, 8), (wall_x1 - 10, 10), (129, 6), (208, 6)):
        d.rectangle([x0, wall_top, x0 + ww, wall_bottom], fill=beam + (255,))
        d.line([x0, wall_top, x0, wall_bottom], fill=beam_hi + (255,))
    # diagonal braces around the door bay
    d.line([135, 162, 154, 146], fill=beam + (255,), width=4)
    d.line([182, 162, 164, 146], fill=beam + (255,), width=4)
    # upper gable timbering under the roof (small triangles)
    d.line([wall_x0 + 8, wall_top, 82, wall_top + 8], fill=beam + (255,), width=3)
    d.line([wall_x1 - 10, wall_top, 242, wall_top + 10], fill=beam + (255,), width=3)
    d.line([96, wall_top, 128, wall_top + 20], fill=beam + (255,), width=3)
    d.line([224, wall_top, 196, wall_top + 22], fill=beam + (255,), width=3)

    # --- roof ------------------------------------------------------------
    roof_layer = blank(W, H, ROOF[2] + (255,))
    rd = ImageDraw.Draw(roof_layer)
    # top ridge darker strip, lower slope a little shaded
    rd.rectangle([78, 28, 246, 36], fill=ROOF[2] + (255,))
    rd.rectangle([48, 116, 282, 130], fill=ROOF[1] + (255,))
    # shingles: horizontal courses with staggered joints, no anti-aliasing
    row_i = 0
    for y0 in range(38, 130, 11):
        rd.line([0, y0, W, y0], fill=ROOF[0] + (255,), width=2)
        joint_off = 0 if row_i % 2 == 0 else 10
        for x in range(20 + joint_off, W - 10, 21):
            rd.line([x, y0 + 2, x + 2, y0 + 9], fill=ROOF[1] + (255,))
            if (x // 21 + row_i) % 4 == 0:
                rd.rectangle([x + 4, y0 + 3, x + 15, y0 + 7], fill=ROOF[3] + (255,))
            elif (x // 21 + row_i) % 5 == 0:
                rd.rectangle([x + 3, y0 + 4, x + 11, y0 + 8], fill=ROOF[1] + (255,))
            # occasional warm moss / lichen patch on the slate
            if (x * 7 + row_i * 13) % 29 == 0:
                rd.rectangle([x + 6, y0 + 2, x + 12, y0 + 6], fill=COL["leaf_dark"] + (255,))
    # a light streak on the sunlit upper-left slope
    rd.polygon([(92, 40), (160, 40), (142, 106), (72, 124), (48, 130), (78, 28), (94, 28)],
               fill=ROOF[3] + (255,))
    # redraw some joints over the light streak to keep the shingle pattern
    for y0 in range(38, 130, 11):
        rd.line([30, y0, W - 20, y0], fill=ROOF[0] + (255,), width=1)
        for x in range(20 + (0 if (y0 // 11) % 2 == 0 else 10), W - 10, 21):
            rd.line([x, y0 + 2, x + 2, y0 + 9], fill=ROOF[1] + (255,))
    # ragged/missing shingles near the lower right
    for x, y, with_dark in ((212, 105, True), (232, 94, True), (176, 109, False)):
        rd.rectangle([x, y, x + 14, y + 6], fill=(COL["black_soft"] if with_dark else ROOF[1]) + (255,))
        rd.line([x, y + 6, x + 14, y + 6], fill=ROOF[3] + (255,))
    composite_masked(img, roof_layer, roof_np)
    # eaves shadow line + edge
    d.line([34, 130, 288, 130], fill=COL["wood_deep"] + (255,), width=3)
    d.line([36, 131, 286, 131], fill=COL["wood_dark"] + (255,), width=2)
    d.line([78, 28, 246, 28], fill=ROOF[3] + (255,), width=2)

    # --- dormer window ---------------------------------------------------
    dx0, dx1, dy0, dy1 = 112, 164, 58, 112
    # dormer roof
    d.polygon([(106, 71), (138, 53), (170, 71)], fill=ROOF[1] + (255,))
    d.line([106, 71, 138, 53], fill=ROOF[4] + (255,), width=2)
    d.line([106, 71, 170, 71], fill=ROOF[0] + (255,), width=2)
    d.polygon([(115, 68), (138, 57), (161, 68)], fill=ROOF[2] + (255,))
    # dormer face
    d.rectangle([dx0, 71, dx1, dy1], fill=PLASTER[3] + (255,))
    d.rectangle([dx0, 71, dx1, 74], fill=PLASTER[1] + (255,))
    d.rectangle([dx0, dy1 - 3, dx1, dy1], fill=COL["wood_dark"] + (255,))
    d.line([dx0, 71, dx0, dy1], fill=COL["wood_dark"] + (255,), width=2)
    d.line([dx1, 71, dx1, dy1], fill=COL["wood_dark"] + (255,), width=2)
    # dormer window
    d.rectangle([124, 79, 152, 104], fill=COL["blue_deep"] + (255,))
    d.rectangle([127, 82, 149, 101], fill=(45, 66, 75) + (255,))
    d.rectangle([127, 82, 134, 91], fill=(94, 124, 130) + (255,))
    d.line([138, 82, 138, 101], fill=COL["wood_deep"] + (255,), width=2)
    d.line([127, 91, 149, 91], fill=COL["wood_deep"] + (255,), width=2)
    d.rectangle([121, 104, 155, 108], fill=COL["stone_light"] + (255,))
    d.rectangle([122, 108, 154, 111], fill=COL["stone_mid"] + (255,))

    # --- chimney ----------------------------------------------------------
    cx0, cx1, cy0, cy1 = 238, 264, 16, 92
    d.rectangle([cx0, cy0, cx1, cy1], fill=COL["stone_mid"] + (255,))
    d.rectangle([cx0, cy0, cx0 + 5, cy1], fill=COL["stone_light"] + (255,))
    d.rectangle([cx1 - 5, cy0, cx1, cy1], fill=COL["stone_dark"] + (255,))
    for y in range(cy0 + 6, cy1, 8):
        d.line([cx0, y, cx1, y], fill=COL["stone_deep"] + (255,))
        off = 7 if (y // 8) % 2 else 0
        d.line([cx0 + 10 + off, y, cx0 + 10 + off, min(y + 8, cy1)], fill=COL["stone_dark"] + (255,))
    d.rectangle([cx0 - 4, cy0 - 4, cx1 + 4, cy0 + 2], fill=COL["stone_light"] + (255,))
    d.rectangle([cx0 - 4, cy0 - 4, cx1 + 4, cy0 - 1], fill=COL["stone_hi"] + (255,))
    d.rectangle([cx0 + 4, cy0 - 10, cx1 - 4, cy0 - 4], fill=COL["stone_dark"] + (255,))
    d.rectangle([cx0 + 4, cy0 - 10, cx1 - 4, cy0 - 8], fill=COL["stone_mid"] + (255,))
    # chimney shadow on roof
    d.rectangle([cx0 + 4, cy1, cx1 + 15, cy1 + 5], fill=ROOF[1] + (255,))

    # --- windows ----------------------------------------------------------
    def window(x0, y0, ww, hh, curtains=False):
        # shutters
        for side in (-1, 1):
            sx = x0 - 17 if side < 0 else x0 + ww + 3
            d.rectangle([sx, y0 - 2, sx + 14, y0 + hh + 2], fill=SHUTTER[2] + (255,))
            d.rectangle([sx, y0 - 2, sx + 2, y0 + hh + 2], fill=SHUTTER[3] + (255,))
            d.rectangle([sx + 12, y0 - 2, sx + 14, y0 + hh + 2], fill=SHUTTER[1] + (255,))
            for yy in range(y0 + 4, y0 + hh, 12):
                d.line([sx + 3, yy, sx + 11, yy], fill=SHUTTER[1] + (255,))
            d.line([sx + 7, y0 - 1, sx + 7, y0 + hh + 1], fill=SHUTTER[1] + (255,))
        # frame and glass
        d.rectangle([x0 - 2, y0 - 2, x0 + ww + 2, y0 + hh + 2], fill=COL["wood_deep"] + (255,))
        d.rectangle([x0, y0, x0 + ww, y0 + hh], fill=(36, 57, 66) + (255,))
        d.rectangle([x0 + 2, y0 + 2, x0 + ww // 2 - 2, y0 + hh // 2 - 2], fill=(96, 127, 135) + (255,))
        d.rectangle([x0 + ww // 2 + 2, y0 + 2, x0 + ww - 2, y0 + hh // 2 - 2], fill=(68, 98, 108) + (255,))
        d.rectangle([x0 + 2, y0 + hh // 2 + 2, x0 + ww // 2 - 2, y0 + hh - 2], fill=(55, 83, 94) + (255,))
        d.line([x0 + ww // 2, y0, x0 + ww // 2, y0 + hh], fill=COL["wood_deep"] + (255,), width=2)
        d.line([x0, y0 + hh // 2, x0 + ww, y0 + hh // 2], fill=COL["wood_deep"] + (255,), width=2)
        # sill and lintel
        d.rectangle([x0 - 5, y0 + hh + 2, x0 + ww + 5, y0 + hh + 6], fill=COL["stone_light"] + (255,))
        d.rectangle([x0 - 5, y0 + hh + 7, x0 + ww + 5, y0 + hh + 9], fill=COL["stone_dark"] + (255,))
        # a tiny flower box under the sill
        d.rectangle([x0 - 2, y0 + hh + 10, x0 + ww + 2, y0 + hh + 16], fill=COL["wood_dark"] + (255,))
        for i in range(0, ww + 2, 7):
            fx = x0 + i
            d.point((fx, y0 + hh + 9), fill=(COL["white_hi"] if (i // 7) % 2 == 0 else COL["red_light"]) + (255,))
            d.point((fx + 2, y0 + hh + 8), fill=COL["leaf_light"] + (255,))
        return

    window(74, 164, 36, 38)
    window(194, 163, 38, 39)

    # --- door -------------------------------------------------------------
    door_x0, door_x1 = 137, 177
    door_y0, door_y1 = 174, 242
    # stone surround
    d.rectangle([door_x0 - 4, door_y0 - 3, door_x1 + 4, door_y1], fill=COL["stone_light"] + (255,))
    d.rectangle([door_x0 - 4, door_y0 - 3, door_x1 + 4, door_y0], fill=COL["stone_hi"] + (255,))
    d.rectangle([door_x0 - 2, door_y0 + 2, door_x1 + 2, door_y1], fill=COL["wood_deep"] + (255,))
    d.rectangle([door_x0 + 2, door_y0 + 8, door_x1 - 2, door_y1 - 2], fill=COL["wood_dark"] + (255,))
    # arched top
    d.pieslice([door_x0 + 2, door_y0 - 8, door_x1 - 2, door_y0 + 24], 180, 360,
               fill=COL["wood_dark"] + (255,))
    # planks
    for x in range(door_x0 + 8, door_x1 - 2, 8):
        d.line([x, door_y0 + 4, x, door_y1 - 3], fill=COL["wood_deep"] + (255,))
        d.line([x + 1, door_y0 + 8, x + 1, door_y1 - 4], fill=COL["wood_mid"] + (255,))
    # iron strap hinges and handle
    d.rectangle([door_x0 + 4, door_y0 + 23, door_x0 + 14, door_y0 + 27], fill=COL["black_soft"] + (255,))
    d.rectangle([door_x1 - 16, door_y0 + 23, door_x1 - 6, door_y0 + 27], fill=COL["black_soft"] + (255,))
    d.rectangle([door_x1 - 17, door_y0 + 42, door_x1 - 13, door_y0 + 46], fill=COL["brass_mid"] + (255,))
    # little window in the door
    d.rectangle([door_x0 + 15, door_y0 + 12, door_x1 - 15, door_y0 + 26], fill=(40, 60, 69) + (255,))
    d.rectangle([door_x0 + 17, door_y0 + 14, door_x1 - 20, door_y0 + 20], fill=(92, 122, 131) + (255,))
    # stone step
    d.rectangle([door_x0 - 8, door_y1 - 4, door_x1 + 8, door_y1 + 7], fill=COL["stone_mid"] + (255,))
    d.rectangle([door_x0 - 8, door_y1 - 4, door_x1 + 8, door_y1 - 2], fill=COL["stone_hi"] + (255,))
    d.rectangle([door_x0 - 8, door_y1 + 6, door_x1 + 8, door_y1 + 8], fill=COL["stone_deep"] + (255,))

    # --- ivy and small growth on the right side ---------------------------
    rng = np.random.default_rng(3)
    for _ in range(80):
        ix = int(rng.integers(238, 271))
        iy = int(rng.integers(172, 235))
        if ix > 259 and rng.random() < 0.4:
            continue
        c = COL["leaf_mid"] if rng.random() < 0.5 else (COL["leaf_light"] if rng.random() < 0.7 else COL["leaf_dark"])
        d.ellipse([ix - 2, iy - 2, ix + 2, iy + 2], fill=c + (255,))
    d.line([253, 222, 258, 183], fill=COL["wood_dark"] + (255,), width=2)
    d.line([258, 206, 265, 196], fill=COL["wood_dark"] + (255,), width=2)

    # --- outline silhouette ------------------------------------------------
    arr = np.array(img)
    mask = arr[..., 3] > 0
    ring = outline_mask(mask, 1)
    arr[ring, :3] = (44, 36, 27)
    arr[ring, 3] = 255
    img = Image.fromarray(arr, "RGBA")
    # small highlights on the left wall edge and roof ridge
    d2 = ImageDraw.Draw(img)
    d2.line([wall_x0 + 1, wall_top + 12, wall_x0 + 1, wall_bottom - 4], fill=PLASTER[4] + (255,))

    save_png(img, OUT / "farmhouse_pixel_drawn.png")
    save_png(nearest_preview(img, 2), OUT / "farmhouse_pixel_drawn_preview.png")
    print("farmhouse drawn", img.size)


if __name__ == "__main__":
    main()
