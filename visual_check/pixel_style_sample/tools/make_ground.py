"""Pixel-art terrain patch for the first 3/4-view style sample.

The goal is a bright, readable pixel field (reference screenshot palette), while
keeping the project's 3/4 viewing angle.  All shapes are flat palette colours and
hard pixel edges; no antialiasing.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pixel_style_common import (
    COL, blank, ellipse_mask, nearest_preview, save_png, value_noise,
)

W, H = 1700, 1150
OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")

GRASS_RAMP = [COL["grass_deep"], COL["grass_dark"], COL["grass_mid"], COL["grass_light"], COL["grass_hi"]]
DIRT_RAMP = [COL["dirt_deep"], COL["dirt_dark"], COL["dirt_mid"], COL["dirt_light"], COL["dirt_hi"]]


def polyline_edge(xx: np.ndarray, yy: np.ndarray, pts) -> np.ndarray:
    """Signed edge distance to a variable-width polyline (negative = inside)."""
    best = np.full(xx.shape, 1e9, dtype=np.float32)
    for (x0, y0, r0), (x1, y1, r1) in zip(pts[:-1], pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        seg2 = max(dx * dx + dy * dy, 1e-5)
        t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / seg2, 0.0, 1.0)
        qx, qy = x0 + t * dx, y0 + t * dy
        d = np.sqrt((xx - qx) ** 2 + (yy - qy) ** 2)
        edge = d - (r0 + (r1 - r0) * t)
        best = np.minimum(best, edge)
    return best


def ragged_ellipse_mask(cx, cy, rx, ry, seed, wobble=0.35) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    field = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    n = value_noise(W, H, 32, seed) - 0.5
    return field < (1.0 + n * wobble)


def clump(draw: ImageDraw.ImageDraw, x: float, y: float, color, rng, size=(1, 4)):
    rx = int(rng.integers(size[0], size[1] + 1))
    ry = int(rng.integers(max(1, size[0] - 1), max(2, size[1])))
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=color + (255,))


def tuft(draw: ImageDraw.ImageDraw, x: int, y: int, dark, light, rng):
    h = int(rng.integers(2, 5))
    draw.line([x, y, x, y - h], fill=dark + (255,))
    if rng.random() < 0.75:
        draw.line([x + 2, y, x + 2, y - h + 1], fill=light + (255,))
    if rng.random() < 0.55:
        draw.point((x + 1, y - h + 1), fill=light + (255,))


def grass_layer(rng) -> Image.Image:
    img = blank(W, H, COL["grass_mid"] + (255,))
    draw = ImageDraw.Draw(img)
    # Broad, ragged highlights and shade patches.  Each patch is built from many
    # small clumps, so the outline is dithered instead of a smooth colour blob.
    for color, count, radius, density in (
        (COL["grass_light"], 26, (150, 320), 190),
        (COL["grass_dark"], 22, (130, 280), 160),
        (COL["grass_hi"], 10, (70, 180), 55),
    ):
        for _ in range(count):
            cx = int(rng.integers(0, W))
            cy = int(rng.integers(0, H))
            rx = int(rng.integers(radius[0], radius[1]))
            ry = int(rng.integers(radius[0] // 2, radius[1] // 2))
            for _j in range(density):
                a = rng.random() * 6.283185
                r = rng.random() ** 0.65
                px = cx + int(np.cos(a) * rx * r)
                py = cy + int(np.sin(a) * ry * r)
                clump(draw, px, py, color, rng, (1, 5))
    # Fine all-over mottling.
    for _ in range(8000):
        x = int(rng.integers(0, W))
        y = int(rng.integers(0, H))
        if rng.random() < 0.5:
            clump(draw, x, y, COL["grass_light"], rng, (1, 3))
        else:
            clump(draw, x, y, COL["grass_dark"], rng, (1, 3))
    # Distinct blade tufts.
    for _ in range(2600):
        x = int(rng.integers(2, W - 3))
        y = int(rng.integers(3, H - 2))
        tuft(draw, x, y, COL["grass_dark"], COL["grass_hi"], rng)
    # Small meadow flowers.
    for _ in range(520):
        x = int(rng.integers(2, W - 3))
        y = int(rng.integers(3, H - 2))
        c = COL["white_hi"] if rng.random() < 0.58 else (228, 205, 104)
        draw.point((x, y), fill=c + (255,))
        if rng.random() < 0.45:
            draw.point((x + 1, y), fill=c + (255,))
    # Sparse dry-yellow grass clumps.
    for _ in range(260):
        x = int(rng.integers(2, W - 3))
        y = int(rng.integers(3, H - 2))
        draw.line([x, y, x, y - int(rng.integers(2, 4))], fill=COL["grass_dry"] + (255,))
    return img


def forest_floor_layer(rng) -> Image.Image:
    img = blank(W, H, COL["floor_mid"] + (255,))
    draw = ImageDraw.Draw(img)
    for color, count, size in (
        (COL["floor_dark"], 3000, (1, 4)),
        (COL["floor_deep"], 2200, (1, 3)),
        (COL["grass_dark"], 1600, (1, 3)),
        (COL["leaf_dark"], 900, (1, 3)),
    ):
        for _ in range(count):
            x = int(rng.integers(0, W))
            y = int(rng.integers(0, H))
            clump(draw, x, y, color, rng, size)
    for _ in range(1800):
        x = int(rng.integers(2, W - 3))
        y = int(rng.integers(3, H - 2))
        tuft(draw, x, y, COL["floor_deep"], COL["leaf_light"], rng)
    # brown leaf litter / twigs
    for _ in range(280):
        x = int(rng.integers(2, W - 5))
        y = int(rng.integers(3, H - 2))
        c = COL["dirt_dark"] if rng.random() < 0.6 else COL["wood_dark"]
        draw.line([x, y, x + int(rng.integers(1, 4)), y + int(rng.integers(-1, 2))], fill=c + (255,))
    return img


def dirt_layer(rng) -> Image.Image:
    img = blank(W, H, COL["dirt_mid"] + (255,))
    draw = ImageDraw.Draw(img)
    for color, count, size in (
        (COL["dirt_light"], 4200, (1, 4)),
        (COL["dirt_dark"], 3600, (1, 4)),
        (COL["dirt_hi"], 1300, (1, 3)),
        (COL["dirt_deep"], 950, (1, 3)),
    ):
        for _ in range(count):
            x = int(rng.integers(0, W))
            y = int(rng.integers(0, H))
            clump(draw, x, y, color, rng, size)
    # pebbles
    for _ in range(880):
        x = int(rng.integers(2, W - 4))
        y = int(rng.integers(3, H - 2))
        c = COL["stone_light"] if rng.random() < 0.45 else COL["stone_mid"]
        draw.rectangle([x, y, x + int(rng.integers(1, 3)), y + 1], fill=c + (255,))
        draw.point((x, y + 2), fill=COL["stone_dark"] + (255,))
    # dried mud / footprints
    for _ in range(420):
        x = int(rng.integers(2, W - 4))
        y = int(rng.integers(3, H - 2))
        draw.line([x, y, x + 2, y + 1], fill=COL["dirt_dark"] + (255,))
    return img


def sample_mask_points(mask: np.ndarray, count: int, rng):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return []
    idx = rng.integers(0, len(xs), size=min(count, len(xs) * 3))
    return [(int(xs[i]), int(ys[i])) for i in idx]


def make_ground(seed: int = 20261220) -> Image.Image:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    arr = np.array(grass_layer(rng), dtype=np.uint8)

    # --- forest floor at the top and sides ---------------------------------
    en = value_noise(W, H, 60, seed + 10)
    forest = (
        (yy < 300.0 - 65.0 * en)
        | (xx < 250.0 + 60.0 * en)
        | (xx > 1460.0 - 65.0 * en)
    )
    forest_layer = np.array(forest_floor_layer(rng), dtype=np.uint8)
    arr[forest] = forest_layer[forest]

    # --- winding dirt road + fort/farm clearings --------------------------
    main_path = [
        (835, 1180, 46), (840, 1040, 43), (810, 900, 38), (792, 800, 36),
        (820, 710, 33), (790, 620, 32), (752, 550, 34), (728, 600, 36),
        (723, 640, 38),
    ]
    branch = [
        (812, 780, 24), (940, 738, 24), (1050, 696, 25), (1150, 640, 29), (1210, 580, 37),
    ]
    edge_wobble = (value_noise(W, H, 18, seed + 20) - 0.5) * 13.0
    d_main = polyline_edge(xx, yy, main_path)
    d_branch = polyline_edge(xx, yy, branch)
    path_main = (d_main + edge_wobble) < 0.0
    path_branch = (d_branch + edge_wobble * 0.8) < 0.0
    clearing_fort = ragged_ellipse_mask(722, 470, 235, 172, seed + 30, 0.38)
    clearing_farm = ragged_ellipse_mask(1185, 520, 160, 128, seed + 31, 0.42)
    dirt_mask = path_main | path_branch | clearing_fort | clearing_farm
    dirt_mask &= (~forest) | (yy > 240.0) | clearing_fort

    # edge band (2 art pixels) around dirt
    grown = dirt_mask.copy()
    for _ in range(2):
        p = np.pad(grown, 1, mode="constant", constant_values=False)
        grown = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    edge_band = grown & ~dirt_mask
    # darken the edge band and put a few blades over the rim
    arr[edge_band, :3] = (arr[edge_band, :3].astype(np.float32) * 0.66).astype(np.uint8)
    dirt_arr = np.array(dirt_layer(rng), dtype=np.uint8)
    arr[dirt_mask] = dirt_arr[dirt_mask]

    # subtle tracks through the central road (interrupted, no railway look)
    for offset in (-17.0, 18.0):
        track = np.abs(d_main - offset) < 1.3
        track &= path_main | clearing_fort
        track &= value_noise(W, H, 34, seed + 40 + int(offset)) > 0.42
        arr[track, :3] = COL["dirt_dark"]
        track_hi = np.abs(d_main - offset - 2.0) < 0.9
        track_hi &= path_main | clearing_fort
        track_hi &= value_noise(W, H, 24, seed + 44 + int(offset)) > 0.55
        arr[track_hi, :3] = COL["dirt_light"]

    # grass tufts, flowers and pebbles along the field edges
    img = Image.fromarray(arr, "RGBA")
    draw = ImageDraw.Draw(img)
    for _ in range(250):
        x, y = int(rng.integers(2, W - 3)), int(rng.integers(3, H - 2))
        if dirt_mask[y, x]:
            continue
        if edge_band[y, x] or rng.random() < 0.4:
            tuft(draw, x, y, COL["grass_dark"], COL["grass_hi"], rng)
    for _ in range(1600):
        x, y = int(rng.integers(2, W - 3)), int(rng.integers(3, H - 2))
        if dirt_mask[y, x]:
            continue
        c = COL["grass_light"] if rng.random() < 0.55 else COL["grass_dark"]
        draw.point((x, y), fill=c + (255,))
    # scatter small field stones near paths
    for _ in range(360):
        x, y = int(rng.integers(2, W - 4)), int(rng.integers(3, H - 2))
        if dirt_mask[y, x] or forest[y, x]:
            continue
        if rng.random() < 0.15:
            draw.line([x, y, x + 2, y], fill=COL["stone_light"] + (255,))
            draw.point((x + 1, y + 1), fill=COL["stone_dark"] + (255,))
    return img


if __name__ == "__main__":
    ground = make_ground()
    save_png(ground, OUT / "ground_art.png")
    crop = ground.crop((150, 200, 1550, 1030))
    save_png(crop, OUT / "ground_crop_1x.png")
    save_png(nearest_preview(crop, 2), OUT / "ground_crop_2x.png")
    print("ground done", ground.size)
