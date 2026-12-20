"""Stylized CC0 + procedurally painted material swatches shared by the art generators."""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from dw_art import (Canvas, add_grain, blend, brush_strokes, clamp01, gaussian, grade, load_cc0,
                    noise2d, periodic_noise, quantize_painterly, resize, to_pil)


def _add_stains(arr: np.ndarray, seed: int, color=(0.10, 0.12, 0.07), amount: float = 0.35,
                scale: float = 120, threshold: float = 0.52) -> np.ndarray:
    h, w = arr.shape[:2]
    n = noise2d(w, h, scale, 4, seed)
    m = clamp01((n - threshold) * 2.8) * amount
    return blend(arr, np.tile(np.asarray(color, dtype=np.float32), (h, w, 1)), m)


def _add_speckle(arr: np.ndarray, seed: int, amount: float = 0.06) -> np.ndarray:
    return add_grain(arr, amount, seed)


def make_planks(seed: int = 1, size: int = 512) -> np.ndarray:
    base = load_cc0("Planks023A", size)
    a = grade(base, sat=0.62, brightness=0.86, contrast=1.10, tint=(0.96, 0.86, 0.74))
    a = quantize_painterly(a, 30, 0.6)
    a = _add_stains(a, seed, (0.07, 0.055, 0.04), 0.35, 90, 0.55)
    # hand-painted grain strokes along the boards
    rng = random.Random(seed)
    img = to_pil(a).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(260):
        y = rng.randint(0, size - 1)
        x = rng.randint(0, size - 1)
        ln = rng.randint(18, 110) * size / 512
        x2 = min(size - 1, x + ln)
        lig = rng.uniform(-0.09, 0.11)
        c = tuple(int(clamp01(v + lig) * 255) for v in a[y, x, :3]) + (rng.randint(22, 70),)
        d.line([(x, y), (x2, y + rng.uniform(-1.5, 1.5))], fill=c, width=rng.choice([1, 1, 2]))
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    return _add_speckle(a, seed + 3, 0.02)


def make_wood(seed: int = 2, size: int = 512, dark: bool = True) -> np.ndarray:
    base = load_cc0("Wood098", size)
    # rotate so grain runs vertically; beams mostly map vertically
    base = np.rot90(base, 1).copy()
    if dark:
        a = grade(base, sat=0.48, brightness=0.50, contrast=1.15, tint=(0.93, 0.81, 0.68))
    else:
        a = grade(base, sat=0.52, brightness=0.68, contrast=1.12, tint=(0.95, 0.84, 0.71))
    a = quantize_painterly(a, 28, 0.6)
    a = _add_stains(a, seed, (0.06, 0.045, 0.032), 0.34, 80, 0.58)
    a = _add_speckle(a, seed + 2, 0.02)
    return a


def make_bark(seed: int = 3, size: int = 512) -> np.ndarray:
    base = load_cc0("Wood098", size)
    base = np.rot90(base, 1).copy()
    a = grade(base, sat=0.32, brightness=0.36, contrast=1.28, tint=(0.80, 0.78, 0.73), gamma=1.1)
    a = quantize_painterly(a, 22, 0.6)
    a = _add_stains(a, seed, (0.035, 0.032, 0.027), 0.45, 50, 0.5)
    # vertical cracked bark strokes
    rng = random.Random(seed)
    img = to_pil(a).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(210):
        x = rng.randint(0, size - 1)
        y = rng.randint(0, size - 1)
        ln = rng.randint(12, 80) * size / 512
        lig = rng.uniform(-0.08, 0.12)
        c = tuple(int(clamp01(v + lig) * 255) for v in a[y, x, :3]) + (rng.randint(35, 95),)
        d.line([(x, y), (x + rng.uniform(-5, 5), min(size - 1, y + ln))], fill=c, width=rng.choice([1, 2, 2]))
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    return _add_speckle(a, seed + 9, 0.025)


def make_plaster(seed: int = 4, size: int = 512) -> np.ndarray:
    """Dirty lime plaster, warm grey-cream, mixed with water stains and cracks."""
    rng = np.random.default_rng(seed)
    n1 = noise2d(size, size, 140, 4, seed)
    n2 = noise2d(size, size, 36, 4, seed + 5)
    n3 = noise2d(size, size, 7, 2, seed + 9)
    base_col = np.array([0.50, 0.45, 0.36], dtype=np.float32)
    dark_col = np.array([0.24, 0.22, 0.18], dtype=np.float32)
    light_col = np.array([0.62, 0.57, 0.46], dtype=np.float32)
    a = np.zeros((size, size, 3), dtype=np.float32)
    a[:] = base_col
    a = blend(a, dark_col, clamp01((n1 - 0.45) * 1.5) * 0.55)
    a = blend(a, light_col, clamp01((n2 - 0.55) * 1.6) * 0.45)
    a *= (0.90 + 0.18 * (n3[..., None] - 0.5))
    a = clamp01(a)
    # cracks and flaked patches
    img = to_pil(a).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(14):
        x, y = rng.integers(0, size), rng.integers(0, size)
        pts = [(x, y)]
        ang = rng.uniform(0, 2 * math.pi)
        for _ in range(rng.integers(3, 8)):
            ang += rng.uniform(-0.8, 0.8)
            step = rng.uniform(6, 24) * size / 512
            x = float(np.clip(x + math.cos(ang) * step, 0, size - 1))
            y = float(np.clip(y + math.sin(ang) * step, 0, size - 1))
            pts.append((x, y))
        d.line(pts, fill=(40, 35, 27, rng.integers(70, 140)), width=rng.choice([1, 1, 2]))
    for _ in range(18):
        cx, cy = rng.integers(0, size), rng.integers(0, size)
        rx, ry = rng.uniform(6, 26) * size / 512, rng.uniform(4, 16) * size / 512
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                  fill=(int(66 + rng.integers(-10, 12)), int(56 + rng.integers(-8, 10)), 42, rng.integers(50, 110)))
    img = img.filter(ImageFilter.GaussianBlur(0.35))
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    a = quantize_painterly(a, 30, 0.5)
    a = _add_stains(a, seed + 11, (0.16, 0.17, 0.11), 0.28, 65, 0.56)
    return _add_speckle(a, seed + 21, 0.02)


def make_stone(seed: int = 5, size: int = 512) -> np.ndarray:
    """Rough rubble stone wall, irregular courses, cool gray-brown with moss/dirt."""
    rng = random.Random(seed)
    c = Canvas(size, size, scale=2, bg=(0.05, 0.045, 0.035, 1.0))
    # mortar base
    n = noise2d(c.pw, c.ph, 48 * c.s, 4, seed)
    c.arr[..., :3] = np.asarray([0.12, 0.11, 0.095], dtype=np.float32) + (n[..., None] - 0.5) * 0.08
    c.arr[..., 3] = 1.0
    row_h = 46
    y = -10
    row = 0
    tones = [(0.30, 0.29, 0.26), (0.26, 0.25, 0.22), (0.34, 0.31, 0.26), (0.22, 0.22, 0.20),
             (0.29, 0.26, 0.21), (0.36, 0.32, 0.26)]
    while y < size + 20:
        h = row_h + rng.uniform(-8, 10)
        x = -rng.uniform(0, 60)
        while x < size + 20:
            w = rng.uniform(46, 104)
            pts = [(x + 3, y + rng.uniform(2, 6)), (x + w - 3, y + rng.uniform(2, 7)),
                   (x + w - rng.uniform(2, 6), y + h - rng.uniform(2, 6)),
                   (x + rng.uniform(2, 6), y + h - rng.uniform(2, 7))]
            tone = rng.choice(tones)
            k = rng.uniform(0.82, 1.14)
            warm = rng.uniform(-0.03, 0.04)
            col = (tone[0] * k * (1.02 + warm), tone[1] * k, tone[2] * k * (0.94 - warm * 0.5), 1.0)
            c.draw_polygon(pts, fill=col)
            # top-left light face + bottom shadow
            inset = [(p[0] + 3, p[1] + 3) for p in pts]
            c.fill_poly_into(inset, (1.0, 0.96, 0.86), 0.06, "add")
            # dark bottom lip
            c.draw_line([pts[3], pts[2]], (0.05, 0.045, 0.035, 0.55), 3.0)
            x += w
        y += h
        row += 1
    # stone surface noise overlay
    n2 = noise2d(c.pw, c.ph, 16, 3, seed + 3)
    c.arr[..., :3] *= (0.80 + 0.42 * n2[..., None])
    c.arr[..., :3] = clamp01(c.arr[..., :3])
    m_all = np.ones((c.ph, c.pw), dtype=np.float32)
    rng2 = random.Random(seed + 10)
    brush_strokes(c, m_all, rng2, count=420, length=(6, 18), width=(1.5, 4.0),
                  angle=0.0, angle_jitter=0.5, light=0.10, alpha=(0.10, 0.26))
    a = c.final(apply_grain=False)
    a[..., 3] = 1.0
    a = _add_stains(a[..., :3], seed + 15, (0.10, 0.14, 0.075), 0.30, 100, 0.53)
    a = _add_speckle(a, seed + 17, 0.02)
    return a[..., :3]


def make_brick(seed: int = 6, size: int = 512) -> np.ndarray:
    base = load_cc0("Bricks094", size)
    a = grade(base, sat=0.48, brightness=0.64, contrast=1.12, tint=(0.93, 0.86, 0.80))
    a = quantize_painterly(a, 26, 0.6)
    a = _add_stains(a, seed, (0.07, 0.07, 0.05), 0.38, 100, 0.53)
    return _add_speckle(a, seed + 3, 0.022)


def make_slate(seed: int = 7, size: int = 512) -> np.ndarray:
    base = load_cc0("RoofingTiles013A", size)
    a = grade(base, sat=0.52, brightness=1.10, contrast=1.14, tint=(0.92, 0.95, 1.0))
    a = quantize_painterly(a, 24, 0.5)
    a = _add_stains(a, seed, (0.10, 0.14, 0.08), 0.32, 95, 0.55)
    a = _add_stains(a, seed + 5, (0.20, 0.17, 0.12), 0.20, 60, 0.58)
    return _add_speckle(a, seed + 3, 0.025)


def make_clay(seed: int = 8, size: int = 512) -> np.ndarray:
    base = load_cc0("RoofingTiles014B", size)
    a = grade(base, sat=0.42, brightness=0.60, contrast=1.10, tint=(0.88, 0.82, 0.74))
    a = quantize_painterly(a, 26, 0.55)
    a = _add_stains(a, seed, (0.09, 0.12, 0.07), 0.38, 100, 0.53)
    return _add_speckle(a, seed + 3, 0.025)


def make_thatch(seed: int = 9, size: int = 512) -> np.ndarray:
    base = load_cc0("ThatchedRoof001A", size)
    a = grade(base, sat=0.56, brightness=0.74, contrast=1.12, tint=(0.92, 0.84, 0.68))
    a = quantize_painterly(a, 26, 0.45)
    a = _add_stains(a, seed, (0.10, 0.13, 0.075), 0.40, 110, 0.52)
    a = _add_stains(a, seed + 4, (0.09, 0.075, 0.055), 0.28, 70, 0.56)
    # vertical bundle strokes
    rng = random.Random(seed)
    h, w = a.shape[:2]
    img = to_pil(a).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(380):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        ln = rng.randint(18, 80) * size / 512
        lig = rng.uniform(-0.12, 0.14)
        c = tuple(int(clamp01(v + lig) * 255) for v in a[y, x, :3]) + (rng.randint(28, 80),)
        d.line([(x, y), (x + rng.uniform(-4, 4), min(h - 1, y + ln))], fill=c, width=rng.choice([1, 2, 2]))
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    return _add_speckle(a, seed + 3, 0.02)


def make_canvas(seed: int = 10, size: int = 512) -> np.ndarray:
    base = load_cc0("Fabric061", size)
    a = grade(base, sat=0.42, brightness=0.78, contrast=1.06, tint=(0.91, 0.84, 0.69))
    a = quantize_painterly(a, 26, 0.5)
    a = _add_stains(a, seed, (0.10, 0.09, 0.065), 0.38, 80, 0.52)
    a = _add_stains(a, seed + 2, (0.20, 0.22, 0.17), 0.18, 45, 0.58)
    return _add_speckle(a, seed + 3, 0.025)


def make_rust(seed: int = 11, size: int = 512) -> np.ndarray:
    base = load_cc0("Rust009", size)
    a = grade(base, sat=0.45, brightness=0.58, contrast=1.10, tint=(0.92, 0.84, 0.78))
    a = quantize_painterly(a, 24, 0.5)
    return _add_speckle(a, seed, 0.025)


def make_iron(seed: int = 12, size: int = 512) -> np.ndarray:
    base = load_cc0("Rust009", size)
    a = grade(base, sat=0.18, brightness=0.33, contrast=1.24, tint=(0.84, 0.86, 0.90))
    a = quantize_painterly(a, 22, 0.5)
    return _add_speckle(a, seed, 0.025)


def make_burnt(seed: int = 13, size: int = 512) -> np.ndarray:
    base = make_planks(seed, size)
    a = grade(base, sat=0.22, brightness=0.32, contrast=1.28, tint=(0.82, 0.79, 0.76))
    h, w = a.shape[:2]
    n = noise2d(w, h, 36, 4, seed)
    ash = np.asarray([0.30, 0.28, 0.25], dtype=np.float32)
    a = blend(a, np.tile(ash, (h, w, 1)), clamp01((n - 0.58) * 2.0) * 0.42)
    return a


def make_rock_tex(seed: int = 14, size: int = 512) -> np.ndarray:
    base = load_cc0("Rock030", size)
    a = grade(base, sat=0.46, brightness=0.68, contrast=1.18, tint=(0.93, 0.89, 0.82))
    a = quantize_painterly(a, 28, 0.55)
    a = _add_stains(a, seed, (0.09, 0.11, 0.065), 0.32, 75, 0.54)
    return _add_speckle(a, seed + 3, 0.025)


def make_ground_forest(seed: int = 20, size: int = 1024) -> np.ndarray:
    base = load_cc0("Ground106", size)
    a = grade(base, sat=0.48, brightness=0.56, contrast=1.12, tint=(0.88, 0.86, 0.77))
    wet = load_cc0("Ground100", size)
    wet = grade(wet, sat=0.40, brightness=0.40, contrast=1.15, tint=(0.85, 0.88, 0.82))
    n = periodic_noise(size, size, 256, 4, seed)
    a = blend(a, wet, clamp01((n - 0.46) * 1.8) * 0.42)
    a = quantize_painterly(a, 34, 0.5)
    # painted moss and dead-leaf mottles
    m = periodic_noise(size, size, 128, 3, seed + 7)
    moss = np.asarray([0.18, 0.22, 0.11], dtype=np.float32)
    a = blend(a, np.tile(moss, (size, size, 1)), clamp01((m - 0.58) * 2.4) * 0.36)
    m2 = periodic_noise(size, size, 64, 3, seed + 11)
    straw = np.asarray([0.36, 0.29, 0.16], dtype=np.float32)
    a = blend(a, np.tile(straw, (size, size, 1)), clamp01((m2 - 0.60) * 2.2) * 0.25)
    # scattered twigs, stones, leaf specks
    rng = random.Random(seed)
    img = to_pil(a).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    def wrap_pos():
        return rng.randint(0, size - 1), rng.randint(0, size - 1)

    def draw_wrapped(fn):
        # helper unused; strokes crossing edges are duplicated on opposite sides below
        pass

    def wrapped_line(x0, y0, x1, y1, fill, width):
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                if min(x0, x1) + ox > size or max(x0, x1) + ox < 0 or min(y0, y1) + oy > size or max(y0, y1) + oy < 0:
                    continue
                d.line([(x0 + ox, y0 + oy), (x1 + ox, y1 + oy)], fill=fill, width=width)

    def wrapped_ellipse(cx, cy, rx, ry, fill):
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                if cx + rx + ox < 0 or cx - rx + ox > size or cy + ry + oy < 0 or cy - ry + oy > size:
                    continue
                d.ellipse([cx - rx + ox, cy - ry + oy, cx + rx + ox, cy + ry + oy], fill=fill)

    for _ in range(260):
        x, y = rng.randint(0, size - 1), rng.randint(0, size - 1)
        ang = rng.uniform(0, 2 * math.pi)
        ln = rng.randint(4, 22) * size / 1024
        col = rng.choice([(26, 20, 14, 130), (33, 27, 18, 100), (70, 58, 38, 90), (80, 70, 46, 80)])
        wrapped_line(x, y, x + math.cos(ang) * ln, y + math.sin(ang) * ln, col, rng.choice([1, 1, 2]))
    for _ in range(130):
        x, y = rng.randint(0, size - 1), rng.randint(0, size - 1)
        rx, ry = rng.uniform(1.5, 5.0) * size / 1024, rng.uniform(1.0, 3.0) * size / 1024
        col = rng.choice([(20, 18, 15, 170), (35, 33, 29, 150), (55, 52, 45, 130), (25, 32, 16, 130)])
        wrapped_ellipse(x, y, rx, ry, col)
    for _ in range(70):
        x, y = rng.randint(0, size - 1), rng.randint(0, size - 1)
        col = rng.choice([(88, 96, 58, 150), (70, 80, 45, 130)])
        for _ in range(rng.randint(2, 5)):
            wrapped_line(x, y, x + rng.uniform(-7, 7), y - rng.uniform(5, 13) * size / 1024, col, 1)
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    return _add_speckle(a, seed + 33, 0.014)


MATERIAL_BUILDERS = {
    "planks": make_planks,
    "wood": make_wood,
    "wood_light": lambda seed=2, size=512: make_wood(seed, size, dark=False),
    "bark": make_bark,
    "plaster": make_plaster,
    "stone": make_stone,
    "brick": make_brick,
    "slate": make_slate,
    "clay": make_clay,
    "thatch": make_thatch,
    "canvas": make_canvas,
    "rust": make_rust,
    "iron": make_iron,
    "burnt": make_burnt,
    "rock": make_rock_tex,
}

_CACHE: dict[tuple[str, int], np.ndarray] = {}


def material(name: str, size: int = 512, seed: int | None = None) -> np.ndarray:
    key = (name, size)
    if seed is None and key in _CACHE:
        return _CACHE[key]
    func = MATERIAL_BUILDERS[name]
    tex = func(seed if seed is not None else _default_seed(name), size)
    tex = np.ascontiguousarray(np.clip(tex[..., :3], 0.0, 1.0).astype(np.float32))
    if seed is None:
        _CACHE[key] = tex
    return tex


def _default_seed(name: str) -> int:
    return {
        "planks": 1, "wood": 2, "wood_light": 2, "bark": 3, "plaster": 4, "stone": 5,
        "brick": 6, "slate": 7, "clay": 8, "thatch": 9, "canvas": 10, "rust": 11,
        "iron": 12, "burnt": 13,
        "rock": 14,
    }.get(name, 0)


def rot90_tex(tex: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(np.rot90(tex, 1).copy())


def tint_tex(tex: np.ndarray, mul) -> np.ndarray:
    return np.clip(tex * np.asarray(mul, dtype=np.float32), 0.0, 1.0)
