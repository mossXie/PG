"""Shared palette and pixel helpers for the first pixel-art style sample."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ART = 2  # one art pixel = two world pixels

COL = {
    # grass / field
    "grass_deep": (62, 98, 53),
    "grass_dark": (80, 120, 63),
    "grass_mid": (106, 149, 80),
    "grass_light": (132, 174, 98),
    "grass_hi": (160, 196, 117),
    "grass_dry": (178, 185, 118),
    # earth
    "dirt_deep": (86, 63, 43),
    "dirt_dark": (116, 88, 59),
    "dirt_mid": (148, 117, 78),
    "dirt_light": (175, 144, 101),
    "dirt_hi": (201, 173, 124),
    # forest floor
    "floor_deep": (43, 73, 45),
    "floor_dark": (56, 90, 52),
    "floor_mid": (71, 107, 63),
    # leaves
    "leaf_deep": (29, 61, 37),
    "leaf_dark": (38, 81, 43),
    "leaf_mid": (55, 108, 53),
    "leaf_light": (83, 137, 62),
    "leaf_hi": (114, 165, 74),
    "leaf_pale": (146, 188, 90),
    # stone
    "stone_deep": (41, 45, 42),
    "stone_dark": (62, 68, 64),
    "stone_mid": (95, 102, 96),
    "stone_light": (133, 140, 131),
    "stone_hi": (168, 174, 161),
    "stone_pale": (198, 202, 188),
    # sand / courtyard
    "sand_deep": (124, 106, 74),
    "sand_dark": (150, 129, 91),
    "sand_mid": (177, 154, 111),
    "sand_light": (198, 176, 131),
    "sand_hi": (216, 196, 152),
    # wood / leather
    "wood_deep": (47, 32, 22),
    "wood_dark": (67, 46, 29),
    "wood_mid": (94, 67, 41),
    "wood_light": (126, 93, 56),
    "wood_hi": (158, 122, 77),
    # building
    "roof_deep": (42, 49, 49),
    "roof_dark": (60, 69, 68),
    "roof_mid": (86, 95, 91),
    "roof_light": (112, 121, 113),
    "plaster_dark": (150, 137, 105),
    "plaster_mid": (190, 177, 143),
    "plaster_light": (216, 204, 170),
    "plaster_hi": (234, 225, 196),
    # uniforms / accents
    "blue_deep": (29, 43, 59),
    "blue_dark": (40, 59, 80),
    "blue_mid": (57, 82, 108),
    "blue_light": (80, 108, 137),
    "red_deep": (80, 31, 27),
    "red_dark": (112, 42, 34),
    "red_mid": (149, 58, 45),
    "red_light": (180, 79, 61),
    "white_dark": (158, 148, 124),
    "white_mid": (197, 188, 162),
    "white_light": (224, 216, 193),
    "white_hi": (241, 235, 215),
    "skin_dark": (137, 99, 73),
    "skin_mid": (178, 132, 96),
    "skin_light": (205, 161, 122),
    "brass_dark": (120, 90, 41),
    "brass_mid": (162, 125, 58),
    "brass_light": (198, 159, 82),
    "black": (24, 23, 21),
    "black_soft": (39, 36, 31),
}


def blank(w: int, h: int, color=(0, 0, 0, 0)) -> Image.Image:
    return Image.new("RGBA", (w, h), color)


def palette_pick(ramp: list[tuple[int, int, int]], ramp_i: np.ndarray) -> np.ndarray:
    """Return an HxWx3 uint8 image from a palette ramp and index image."""
    arr = np.array(ramp, dtype=np.uint8)
    return arr[np.clip(ramp_i, 0, len(ramp) - 1)]


def value_noise(w: int, h: int, cell: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    gw = max(2, int(math.ceil(w / cell)) + 2)
    gh = max(2, int(math.ceil(h / cell)) + 2)
    grid = (rng.random((gh, gw)) * 255.0).astype(np.uint8)
    im = Image.fromarray(grid, "L").resize((w, h), Image.Resampling.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


def quantize_ramp(values: np.ndarray, ramp: list[tuple[int, int, int]], thresholds: list[float]) -> np.ndarray:
    idx = np.zeros(values.shape, dtype=np.int32)
    for t in thresholds:
        idx += (values >= t).astype(np.int32)
    return palette_pick(ramp, idx)


def polygon_mask(w: int, h: int, pts) -> np.ndarray:
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon([(float(x), float(y)) for x, y in pts], fill=255)
    return np.asarray(m) > 127


def ellipse_mask(w: int, h: int, center, rx: float, ry: float) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    return ((xx - center[0]) / rx) ** 2 + ((yy - center[1]) / ry) ** 2 <= 1.0


def outline_mask(mask: np.ndarray, thickness: int = 1) -> np.ndarray:
    """Dilate a boolean mask by 4-neighbour / 8-neighbour steps, return ring only."""
    m = mask.copy()
    for _ in range(thickness):
        p = np.pad(m, 1, mode="constant", constant_values=False)
        grown = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
        grown = grown | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:]
        m = grown
    return m & ~mask


def composite_rgba(dst: np.ndarray, src_rgba: np.ndarray) -> np.ndarray:
    """Alpha-composite src RGBA uint8 onto dst RGBA uint8 (both HxWx4)."""
    sa = src_rgba[..., 3:4].astype(np.float32) / 255.0
    da = dst[..., 3:4].astype(np.float32) / 255.0
    out_a = sa + da * (1.0 - sa)
    out_rgb = src_rgba[..., :3].astype(np.float32) * sa + dst[..., :3].astype(np.float32) * da * (1.0 - sa)
    out_rgb = np.divide(out_rgb, np.maximum(out_a, 1e-6))
    out = np.empty_like(dst)
    out[..., :3] = np.clip(out_rgb, 0, 255)
    out[..., 3] = np.clip(out_a[..., 0] * 255.0, 0, 255)
    return out


def save_png(img: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG")


def nearest_preview(img: Image.Image, scale: int, bg=(228, 223, 207, 255)) -> Image.Image:
    if img.mode == "RGBA":
        base = Image.new("RGBA", img.size, bg)
        base.alpha_composite(img)
        img = base
    return img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
