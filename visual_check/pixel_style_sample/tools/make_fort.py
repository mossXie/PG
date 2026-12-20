"""3/4-view pixel-art stone star redoubt for the style sample."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pixel_style_common import (
    COL, blank, nearest_preview, outline_mask, save_png, value_noise,
)

OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")
W, H = 470, 365
CX, CY = 235.0, 150.0
R_OUT, R_IN = 150.0, 84.0
WALL_H = 52.0
COURT_SCALE = 0.66


def star_pts(cx, cy, r_out, r_in, rot=-math.pi / 2, points=5):
    pts = []
    for i in range(points * 2):
        a = rot + i * math.pi / points
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def mask_of(pts, shift_y=0.0, scale=1.0):
    m = Image.new("L", (W, H), 0)
    ccx, ccy = CX, CY + shift_y
    scaled = [(ccx + (x - CX) * scale, ccy + (y - CY) * scale) for x, y in pts]
    ImageDraw.Draw(m).polygon(scaled, fill=255)
    return np.asarray(m) > 127


def build_stone_courses(mask: np.ndarray, block_h: int, block_w: int, seed: int,
                        base_ramp, joint, shade_fn=None) -> np.ndarray:
    """Fill mask with flat stone blocks (hard edges) + joints + random variation."""
    rng = np.random.default_rng(seed)
    n = len(base_ramp)
    out = np.zeros((H, W, 4), dtype=np.uint8)
    ys, xs = np.mgrid[0:H, 0:W]
    row = ys // block_h
    row_off = (row % 2) * (block_w // 2)
    colx = (xs + row_off) // block_w
    # pseudo-random colour index per block, lower rows slightly darker
    h = (row * 73856093) ^ (colx * 19349663) ^ (seed * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    idx = (h & 0xFFFF) % n
    y_in = ys % block_h
    x_in = (xs + row_off) % block_w
    joint_mask = (y_in == 0) | (x_in == 0)
    if shade_fn is not None:
        brightness = shade_fn(xs, ys)
        idx = np.clip(idx + brightness, 0, n - 1)
    colors = np.array(base_ramp, dtype=np.uint8)[idx]
    colors[joint_mask] = np.array(joint, dtype=np.uint8)
    # a few chips and cracks per block pattern
    chip = (value_noise(W, H, 29, seed + 1) > 0.82) & (~joint_mask)
    colors[chip] = np.array(base_ramp[max(0, n - 1)], dtype=np.uint8)
    out[..., :3] = colors
    out[..., 3] = 255
    return out


def make_sand(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = blank(W, H, COL["sand_mid"] + (255,))
    d = ImageDraw.Draw(img)
    for color, count, size in (
        (COL["sand_light"], 900, (1, 3)),
        (COL["sand_dark"], 700, (1, 3)),
        (COL["sand_hi"], 250, (1, 2)),
        (COL["sand_deep"], 120, (1, 2)),
    ):
        for _ in range(count):
            x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
            r = int(rng.integers(size[0], size[1] + 1))
            d.ellipse([x - r, y - r, x + r, y + r], fill=color + (255,))
    return np.array(img, dtype=np.uint8)


def main():
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    outer_pts = star_pts(CX, CY, R_OUT, R_IN)
    court_pts = star_pts(CX, CY, R_OUT * COURT_SCALE, R_IN * COURT_SCALE)
    outer_top = mask_of(outer_pts)
    outer_low = mask_of(outer_pts, WALL_H)
    courtyard = mask_of(court_pts)
    ring = outer_top & ~courtyard
    wall = outer_low & ~outer_top
    yygrid, xxgrid = np.mgrid[0:H, 0:W]

    # wall: darker stone courses, shaded to the right
    def wall_shade(xs, ys):
        rel_x = (xs - CX) / R_OUT
        dark = np.clip((rel_x + 0.6) * 1.0, 0.0, 1.0)
        dark = dark + (ys - (CY + 60)) / 900.0
        return -np.round(np.clip(dark, 0.0, 1.0) * 1.0).astype(np.int32)

    wall_palette = [COL["stone_dark"], COL["stone_mid"], COL["stone_light"], COL["stone_hi"]]
    wall_img = build_stone_courses(wall, 8, 18, 301, wall_palette, COL["stone_deep"], wall_shade)
    # base wall silhouette first, then courses
    arr[outer_low, :3] = COL["stone_deep"]
    arr[wall, :4] = wall_img[wall]
    # shadow immediately under the top rampart (not the whole upper wall)
    above = outer_top.copy()
    for _ in range(4):
        p = np.pad(above, 1, mode="constant", constant_values=False)
        above = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2]
                 | p[1:-1, 2:])
    under_rim = wall & above
    arr[under_rim, :3] = COL["stone_dark"]

    # top stone rampart ring
    ring_palette = [COL["stone_dark"], COL["stone_mid"], COL["stone_light"], COL["stone_hi"]]
    def ring_shade(xs, ys):
        return -np.round(np.clip(((xs - CX) / R_OUT + 0.55) * 1.2, 0, 1) * 1.0).astype(np.int32)
    ring_img = build_stone_courses(ring, 9, 21, 302, ring_palette, COL["stone_dark"], ring_shade)
    arr[ring, :4] = ring_img[ring]

    # courtyard sand
    sand = make_sand(303)
    arr[courtyard, :4] = sand[courtyard]
    # shaded inside rim (upper-left edge of the courtyard)
    rim_shadow = courtyard & ~np.roll(courtyard, 3, axis=0)
    arr[rim_shadow, :3] = COL["sand_deep"]
    rim_hi = courtyard & ~np.roll(courtyard, -2, axis=0)
    arr[rim_hi & ~rim_shadow, :3] = COL["sand_light"]

    # outline of the outer silhouette and courtyard edge
    whole = outer_low | outer_top
    arr[outline_mask(whole, 1), :3] = COL["stone_deep"]
    arr[outline_mask(whole, 1), 3] = 255
    ring_edge = ring & ~np.roll(ring, 2, axis=0)
    arr[ring_edge & ~courtyard, :3] = COL["stone_mid"]
    # bright edge on the upper-left of the rampart
    ring_hi = ring & ~np.roll(np.roll(ring, -2, axis=0), 2, axis=1)
    arr[ring_hi & ~courtyard & (xxgrid < CX + 40), :3] = COL["stone_pale"]

    img = Image.fromarray(arr, "RGBA")
    d = ImageDraw.Draw(img)

    # --- front gate in the wall (the recessed centre face) -----------------
    gate_y0 = int(CY + R_IN * 0.90 + WALL_H * 0.16)
    gate_y1 = int(CY + R_IN * 0.90 + WALL_H * 0.92)
    gx0, gx1 = int(CX - 22), int(CX + 22)
    # stone frame
    d.rectangle([gx0 - 4, gate_y0 - 2, gx1 + 4, gate_y1 + 2], fill=COL["stone_hi"] + (255,))
    d.rectangle([gx0 - 2, gate_y0, gx1 + 2, gate_y1], fill=COL["stone_deep"] + (255,))
    # wooden arched door
    d.rectangle([gx0 + 2, gate_y0 + 6, gx1 - 2, gate_y1], fill=COL["wood_deep"] + (255,))
    d.pieslice([gx0 + 2, gate_y0 - 2, gx1 - 2, gate_y0 + 22], 180, 360, fill=COL["wood_deep"] + (255,))
    for x in range(gx0 + 8, gx1 - 3, 7):
        d.line([x, gate_y0 + 4, x, gate_y1 - 3], fill=COL["wood_dark"] + (255,))
    d.line([gx0 + 3, gate_y0 + 21, gx1 - 4, gate_y0 + 21], fill=COL["wood_dark"] + (255,))
    d.rectangle([CX - 2, gate_y0 + 22, CX + 1, gate_y0 + 30], fill=COL["brass_dark"] + (255,))
    # small bridge step into the clearing
    d.rectangle([CX - 30, gate_y1 - 2, CX + 30, gate_y1 + 5], fill=COL["stone_mid"] + (255,))
    d.line([CX - 28, gate_y1 + 6, CX + 28, gate_y1 + 6], fill=COL["stone_deep"] + (255,))
    for x in range(int(CX) - 24, int(CX) + 27, 12):
        d.line([x, gate_y1 - 2, x, gate_y1 + 5], fill=COL["stone_deep"] + (255,))

    # --- flagpole and French colour in the courtyard ----------------------
    fx, fy = int(CX - 46), int(CY + 44)
    d.line([fx, fy, fx, fy - 84], fill=COL["wood_deep"] + (255,), width=2)
    d.line([fx + 1, fy, fx + 1, fy - 82], fill=COL["wood_light"] + (255,), width=1)
    # waving flag
    flag_cols = [COL["blue_deep"], COL["blue_dark"], COL["white_mid"], COL["white_light"], COL["red_dark"]]
    flag_y = fy - 83
    for col, xoff in ((COL["blue_mid"], 0), (COL["white_light"], 14), (COL["red_mid"], 28)):
        for yy in range(20):
            wave = int(round(math.sin(yy * 0.45 + xoff * 0.1) * 1.2))
            d.rectangle([fx + 2 + xoff + wave, flag_y + yy, fx + 2 + xoff + 13 + wave, flag_y + yy],
                        fill=col + (255,))
    # dark wave lines / folds
    for yy in range(2, 20, 5):
        d.line([fx + 2, flag_y + yy, fx + 44, flag_y + yy], fill=COL["blue_deep"] + (255,))
    # brass finial
    d.point((fx, fy - 86), fill=COL["brass_light"] + (255,))

    # --- crates / barrels inside the court --------------------------------
    def crate(x, y, w, h):
        d.rectangle([x, y - h, x + w, y], fill=COL["wood_dark"] + (255,))
        d.rectangle([x + 2, y - h + 2, x + w - 2, y - 3], fill=COL["wood_mid"] + (255,))
        d.line([x, y - h, x + w, y - h], fill=COL["wood_hi"] + (255,))
        d.line([x + w // 2, y - h + 2, x + w // 2, y - 3], fill=COL["wood_dark"] + (255,))
        d.line([x, y - 2, x + w, y - 2], fill=COL["wood_deep"] + (255,))
    crate(int(CX + 25), int(CY + 45), 18, 16)
    crate(int(CX + 47), int(CY + 48), 14, 12)
    crate(int(CX + 31), int(CY + 29), 13, 11)
    # barrels
    for bx, by in ((CX + 73, CY + 44), (CX + 60, CY + 30)):
        bx, by = int(bx), int(by)
        d.ellipse([bx - 6, by - 11, bx + 6, by + 1], fill=COL["wood_dark"] + (255,))
        d.rectangle([bx - 6, by - 8, bx + 6, by - 1], fill=COL["wood_mid"] + (255,))
        d.line([bx - 6, by - 7, bx + 6, by - 7], fill=COL["stone_mid"] + (255,))
        d.line([bx - 6, by - 2, bx + 6, by - 2], fill=COL["stone_mid"] + (255,))

    # --- small stone reinforcements on top edge ---------------------------
    # merlon-like blocks at the two front bastion tips
    for px, py in ((int(CX - R_OUT * 0.58), int(CY + R_OUT * 0.44)),
                   (int(CX + R_OUT * 0.58), int(CY + R_OUT * 0.44)),
                   (int(CX), int(CY - R_OUT * 0.96))):
        d.rectangle([px - 8, py - 8, px + 8, py + 1], fill=COL["stone_mid"] + (255,))
        d.rectangle([px - 8, py - 8, px + 8, py - 6], fill=COL["stone_hi"] + (255,))
        d.rectangle([px - 8, py - 1, px + 8, py + 1], fill=COL["stone_deep"] + (255,))

    save_png(img, OUT / "fort_star.png")
    save_png(nearest_preview(img, 2), OUT / "fort_star_preview.png")
    print("fort done", img.size)


if __name__ == "__main__":
    main()
