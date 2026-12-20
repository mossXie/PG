"""Darkwood-leaning 2D painterly art toolkit for the frontline outpost map.

All canvases are RGBA float32 arrays in [0, 1]. Geometric helpers take design
coordinates (final pixels); Canvas multiplies them by its supersampling factor.
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# Paths are resolved relative to this file so the offline art pipeline can live
# inside the module: tools -> frontline_outpost -> world -> modules -> project root.
OUT = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[4]
PREVIEW = ROOT / "visual_check" / "frontline_outpost"
SRC = OUT / "tools" / "source_textures"

for _sub in ("terrain", "buildings", "nature", "camp", "fortifications", "fx", "tools"):
    (OUT / _sub).mkdir(parents=True, exist_ok=True)
PREVIEW.mkdir(parents=True, exist_ok=True)


def clamp01(a):
    return np.clip(a, 0.0, 1.0)


def load_img(path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0


def load_cc0(asset_id: str, size: int | None = 512) -> np.ndarray:
    """Load a bundled ambientCG CC0 Color map as float RGB (sRGB stored values)."""
    candidates = sorted(SRC.glob(f"{asset_id}*_Color.jpg")) + sorted(SRC.glob(f"{asset_id}*_Color.png"))
    folder = SRC / asset_id
    if not candidates and folder.exists():
        candidates = sorted(folder.glob("*_Color.jpg")) + sorted(folder.glob("*_Color.png"))
    if not candidates:
        raise FileNotFoundError(f"No color map for {asset_id} in {folder}")
    img = Image.open(candidates[0]).convert("RGB")
    if size:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32) / 255.0


def to_pil(arr: np.ndarray, mode: str | None = None) -> Image.Image:
    a = clamp01(arr)
    if mode is None:
        mode = "RGBA" if a.shape[-1] == 4 else "RGB"
    return Image.fromarray((a * 255.0 + 0.5).astype(np.uint8), mode)


def save_png(arr: np.ndarray, path, optimize: bool = True) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    to_pil(arr).save(path, optimize=optimize)


def resize(arr: np.ndarray, size: tuple[int, int], resample=Image.Resampling.LANCZOS) -> np.ndarray:
    w, h = size
    mode = "RGBA" if arr.shape[-1] == 4 else "RGB"
    return np.asarray(to_pil(arr, mode).resize((w, h), resample), dtype=np.float32) / 255.0


def luma(rgb: np.ndarray) -> np.ndarray:
    return (rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114)[..., None]


def grade(rgb: np.ndarray, *, sat: float = 1.0, brightness: float = 1.0, contrast: float = 1.0,
          tint: Sequence[float] = (1.0, 1.0, 1.0), gamma: float = 1.0,
          lift: Sequence[float] = (0.0, 0.0, 0.0)) -> np.ndarray:
    """Photographic-ish color grading in sRGB float space."""
    out = rgb[..., :3].astype(np.float32)
    gray = luma(out)
    out = gray + (out - gray) * sat
    out = (out - 0.5) * contrast + 0.5
    out = np.clip(out, 0.0, 1.0) ** gamma
    out = out * np.asarray(tint, dtype=np.float32) + np.asarray(lift, dtype=np.float32)
    out = out * brightness
    return clamp01(out)


def blend(a: np.ndarray, b: np.ndarray, t) -> np.ndarray:
    t = np.asarray(t, dtype=np.float32)
    if t.ndim == 2:
        t = t[..., None]
    return a * (1.0 - t) + b * t


def noise2d(w: int, h: int, scale: float, octaves: int = 4, seed: int = 0,
            persistence: float = 0.5) -> np.ndarray:
    """Smooth fractal value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    total = np.zeros((h, w), dtype=np.float32)
    norm = 0.0
    amp = 1.0
    freq = 1.0 / max(scale, 1.0)
    for _ in range(octaves):
        gw = max(2, int(math.ceil(w * freq)) + 2)
        gh = max(2, int(math.ceil(h * freq)) + 2)
        grid = rng.random((gh, gw), dtype=np.float32)
        layer = Image.fromarray((grid * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.BICUBIC)
        total += (np.asarray(layer, dtype=np.float32) / 255.0) * amp
        norm += amp
        amp *= persistence
        freq *= 2.0
    total /= max(norm, 1e-6)
    return clamp01(total)


def noise_tex(w: int, h: int, seed: int, scale: float = 64.0, octaves: int = 4,
              contrast: float = 1.0) -> np.ndarray:
    n = noise2d(w, h, scale, octaves, seed)
    if contrast != 1.0:
        n = clamp01((n - 0.5) * contrast + 0.5)
    return n


def periodic_noise(w: int, h: int, scale: int, octaves: int = 4, seed: int = 0,
                   persistence: float = 0.5) -> np.ndarray:
    """Tileable fractal value noise using wrapped grids and bicubic upsampling."""
    rng = np.random.default_rng(seed)
    total = np.zeros((h, w), dtype=np.float32)
    norm = 0.0
    amp = 1.0
    cell = max(2, int(scale))
    for _ in range(octaves):
        gw = max(1, int(round(w / cell)))
        gh = max(1, int(round(h / cell)))
        grid = rng.random((gh + 1, gw + 1), dtype=np.float32)
        grid[-1, :] = grid[0, :]
        grid[:, -1] = grid[:, 0]
        layer = Image.fromarray((grid * 255).astype(np.uint8), "L").resize(
            (int(round((gw + 1) * w / gw)), int(round((gh + 1) * h / gh))), Image.Resampling.BICUBIC)
        layer = np.asarray(layer, dtype=np.float32)[:h, :w] / 255.0
        total += layer * amp
        norm += amp
        amp *= persistence
        cell = max(2, cell // 2)
    return clamp01(total / max(norm, 1e-6))


def gaussian(arr: np.ndarray, radius: float) -> np.ndarray:
    if radius <= 0:
        return arr
    if arr.ndim == 2:
        img = Image.fromarray((clamp01(arr) * 255).astype(np.uint8), "L")
        return np.asarray(img.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0
    img = Image.fromarray((clamp01(arr[..., 0]) * 255).astype(np.uint8), "L")
    return np.asarray(img.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0


def add_grain(rgb: np.ndarray, amount: float = 0.03, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = rgb.shape[:2]
    n = rng.normal(0.0, 1.0, (h, w, 1)).astype(np.float32)
    n = gaussian(n[..., 0], 0.45)[..., None]
    return clamp01(rgb[..., :3] + n * amount)


def vignette(rgb: np.ndarray, strength: float = 0.25, power: float = 2.0) -> np.ndarray:
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x = (xx / max(w - 1, 1) - 0.5) * 2.0
    y = (yy / max(h - 1, 1) - 0.5) * 2.0
    r = np.sqrt(x * x + y * y) / math.sqrt(2.0)
    v = 1.0 - strength * np.clip(r, 0, 1) ** power
    return clamp01(rgb[..., :3] * v[..., None])


def edge_alpha(arr: np.ndarray, radius: float = 1.0) -> np.ndarray:
    """Return falloff of alpha at the silhouette (1 inside, 0 at edge)."""
    a = arr[..., 3]
    er = np.asarray(Image.fromarray((a * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.MinFilter(max(3, int(radius) * 2 + 1))),
                    dtype=np.float32) / 255.0
    return clamp01(er)


def quantize_painterly(rgb: np.ndarray, levels: int = 28, blur: float = 0.7) -> np.ndarray:
    """Reduce micro-photographic contrast and band colors slightly for a painted feel."""
    img = Image.fromarray((clamp01(rgb[..., :3]) * 255).astype(np.uint8), "RGB")
    src = img
    if blur > 0:
        src = img.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(src, dtype=np.float32) / 255.0
    a = np.round(a * (levels - 1)) / (levels - 1)
    return clamp01(a)


def compute_homography(dst_pts: Sequence[Sequence[float]], src_pts: Sequence[Sequence[float]]) -> np.ndarray:
    """Return 3x3 H mapping dst (x, y) -> src (u, v)."""
    A = []
    b = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b.append(v)
    H = np.linalg.solve(np.asarray(A, dtype=np.float64), np.asarray(b, dtype=np.float64))
    return np.array([[H[0], H[1], H[2]], [H[3], H[4], H[5]], [H[6], H[7], 1.0]], dtype=np.float64)


def sample_bilinear(tex: np.ndarray, u: np.ndarray, v: np.ndarray, wrap: bool = True) -> np.ndarray:
    """Sample HxWxC texture at normalized u,v arrays (same shape)."""
    th, tw = tex.shape[:2]
    if wrap:
        u = u % 1.0
        v = v % 1.0
    else:
        u = np.clip(u, 0.0, 1.0)
        v = np.clip(v, 0.0, 1.0)
    x = u * (tw - 1)
    y = v * (th - 1)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    x1 = np.minimum(x0 + 1, tw - 1)
    y1 = np.minimum(y0 + 1, th - 1)
    if wrap:
        x1 = (x0 + 1) % tw
        y1 = (y0 + 1) % th
    fx = (x - x0)[..., None].astype(np.float32)
    fy = (y - y0)[..., None].astype(np.float32)
    c00 = tex[y0, x0]
    c10 = tex[y0, x1]
    c01 = tex[y1, x0]
    c11 = tex[y1, x1]
    top = c00 * (1 - fx) + c10 * fx
    bot = c01 * (1 - fx) + c11 * fx
    return top * (1 - fy) + bot * fy


def warp_quad_rgb(tex: np.ndarray, quad_dst: Sequence[Sequence[float]], bbox_origin: tuple[int, int],
                  bbox_size: tuple[int, int], uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0),
                  wrap: bool = True) -> np.ndarray:
    """Warp texture into a destination quad inside a cropped bbox. Returns RGB image of bbox_size."""
    bw, bh = bbox_size
    x0, y0 = bbox_origin
    src_pts = [(0, 0), (1, 0), (1, 1), (0, 1)]
    local_dst = [(p[0] - x0, p[1] - y0) for p in quad_dst]
    H = compute_homography(local_dst, src_pts)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float64)
    den = H[2, 0] * xx + H[2, 1] * yy + H[2, 2]
    den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    u = (H[0, 0] * xx + H[0, 1] * yy + H[0, 2]) / den
    v = (H[1, 0] * xx + H[1, 1] * yy + H[1, 2]) / den
    u = u * uv_scale[0] + uv_offset[0]
    v = v * uv_scale[1] + uv_offset[1]
    return sample_bilinear(tex[..., :3].astype(np.float32), u.astype(np.float32), v.astype(np.float32), wrap)


class Canvas:
    """Supersampled RGBA canvas with design-space helpers."""

    def __init__(self, w: int, h: int, scale: int = 2, bg=(0.0, 0.0, 0.0, 0.0)):
        self.w = w
        self.h = h
        self.s = scale
        self.pw = w * scale
        self.ph = h * scale
        self.arr = np.zeros((self.ph, self.pw, 4), dtype=np.float32)
        self.arr[..., :] = np.asarray(bg, dtype=np.float32)

    # -- coordinate helpers -------------------------------------------------
    def P(self, x: float, y: float) -> tuple[float, float]:
        return (x * self.s, y * self.s)

    def PS(self, pts: Iterable[Sequence[float]]) -> list[tuple[float, float]]:
        return [(p[0] * self.s, p[1] * self.s) for p in pts]

    # -- masks --------------------------------------------------------------
    def mask_poly(self, pts, blur: float = 0.0) -> np.ndarray:
        img = Image.new("L", (self.pw, self.ph), 0)
        ImageDraw.Draw(img).polygon(self.PS(pts), fill=255)
        if blur > 0:
            img = img.filter(ImageFilter.GaussianBlur(blur * self.s))
        return np.asarray(img, dtype=np.float32) / 255.0

    def mask_ellipse(self, cx: float, cy: float, rx: float, ry: float, blur: float = 0.0) -> np.ndarray:
        img = Image.new("L", (self.pw, self.ph), 0)
        s = self.s
        ImageDraw.Draw(img).ellipse([(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s], fill=255)
        if blur > 0:
            img = img.filter(ImageFilter.GaussianBlur(blur * s))
        return np.asarray(img, dtype=np.float32) / 255.0

    def mask_rect(self, x0, y0, x1, y1, radius: float = 0.0, blur: float = 0.0) -> np.ndarray:
        img = Image.new("L", (self.pw, self.ph), 0)
        s = self.s
        d = ImageDraw.Draw(img)
        if radius > 0:
            d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], radius=radius * s, fill=255)
        else:
            d.rectangle([x0 * s, y0 * s, x1 * s, y1 * s], fill=255)
        if blur > 0:
            img = img.filter(ImageFilter.GaussianBlur(blur * s))
        return np.asarray(img, dtype=np.float32) / 255.0

    # -- painting -----------------------------------------------------------
    def paint_mask(self, mask: np.ndarray, color, alpha: float = 1.0, mode: str = "normal") -> None:
        c = np.asarray(color, dtype=np.float32)
        if c.ndim == 1:
            c = c[None, None, :]
        m = mask[..., None] * alpha
        base = self.arr[..., :3]
        if mode == "normal":
            mixed = base * (1 - m) + c[..., :3] * m
        elif mode == "multiply":
            mixed = base * (1 - m + m * c[..., :3])
        elif mode == "add":
            mixed = clamp01(base + c[..., :3] * m)
        elif mode == "screen":
            mixed = 1 - (1 - base) * (1 - c[..., :3] * m)
        else:
            raise ValueError(mode)
        self.arr[..., :3] = clamp01(mixed)
        if mode == "normal":
            self.arr[..., 3] = np.maximum(self.arr[..., 3], np.clip(mask * alpha, 0, 1))

    def multiply(self, mask: np.ndarray, factor, strength: float = 1.0) -> None:
        f = np.asarray(factor, dtype=np.float32)
        m = (mask * strength)[..., None]
        self.arr[..., :3] = clamp01(self.arr[..., :3] * (1.0 - m + m * f))

    def add(self, mask: np.ndarray, color, strength: float = 1.0) -> None:
        c = np.asarray(color, dtype=np.float32)[None, None, :]
        self.arr[..., :3] = clamp01(self.arr[..., :3] + c * (mask * strength)[..., None])

    def gradient_mask(self, x0: float, y0: float, x1: float, y1: float, *, axis: str = "v",
                      start: float = 1.0, end: float = 0.0, power: float = 1.0) -> np.ndarray:
        """Linear ramp inside a design-space rectangle; outside the rect along the axis is clamped."""
        yy, xx = np.mgrid[0:self.ph, 0:self.pw].astype(np.float32)
        if axis == "v":
            t = (yy / self.s - y0) / max(y1 - y0, 1e-6)
        else:
            t = (xx / self.s - x0) / max(x1 - x0, 1e-6)
        t = np.clip(t, 0.0, 1.0) ** power
        g = start + (end - start) * t
        if axis == "v":
            in_x = (xx >= x0 * self.s) & (xx <= x1 * self.s)
            return g * in_x.astype(np.float32)
        in_y = (yy >= y0 * self.s) & (yy <= y1 * self.s)
        return g * in_y.astype(np.float32)

    def fill_poly(self, pts, color, alpha: float = 1.0, blur: float = 0.0) -> None:
        self.paint_mask(self.mask_poly(pts, blur), color, alpha)

    def fill_poly_into(self, pts, color, alpha: float = 1.0, mode: str = "multiply", blur: float = 0.0) -> None:
        self.paint_mask(self.mask_poly(pts, blur), color, alpha, mode)

    def tex_poly(self, tex: np.ndarray, pts, *, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0),
                 alpha: float = 1.0, tint=(1.0, 1.0, 1.0), brightness: float = 1.0,
                 wrap: bool = True, mask: np.ndarray | None = None, mode: str = "normal",
                 clip_points=None) -> None:
        """Warp a texture quad ([TL, TR, BR, BL]) into the canvas via homography."""
        pts_s = self.PS(pts)
        minx = int(max(0, math.floor(min(p[0] for p in pts_s))))
        maxx = int(min(self.pw, math.ceil(max(p[0] for p in pts_s))))
        miny = int(max(0, math.floor(min(p[1] for p in pts_s))))
        maxy = int(min(self.ph, math.ceil(max(p[1] for p in pts_s))))
        if maxx <= minx or maxy <= miny:
            return
        warp = warp_quad_rgb(tex, pts_s, (minx, miny), (maxx - minx, maxy - miny), uv_scale, uv_offset, wrap)
        warp = clamp01(warp * np.asarray(tint, dtype=np.float32) * brightness)
        full = np.zeros((self.ph, self.pw, 3), dtype=np.float32)
        full[miny:maxy, minx:maxx] = warp
        if clip_points is not None:
            geom = self.mask_poly(clip_points)
        else:
            geom = self.mask_poly(pts)
        m = geom
        if mask is not None:
            m = m * mask
        m = m[..., None] * alpha
        base = self.arr[..., :3]
        if mode == "normal":
            self.arr[..., :3] = clamp01(base * (1 - m) + full * m)
        elif mode == "multiply":
            self.arr[..., :3] = clamp01(base * (1 - m + m * full))
        elif mode == "add":
            self.arr[..., :3] = clamp01(base + full * m)
        else:
            raise ValueError(mode)
        if mode == "normal":
            self.arr[..., 3] = np.maximum(self.arr[..., 3], np.clip(geom * alpha, 0, 1))

    def draw_polygon(self, pts, fill=None, outline=None, width: float = 1.0) -> None:
        """PIL-drawn polygon with native RGBA blending."""
        overlay = Image.new("RGBA", (self.pw, self.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        fill_c = None if fill is None else tuple(int(clamp01(v) * 255) for v in fill)
        out_c = None if outline is None else tuple(int(clamp01(v) * 255) for v in outline)
        d.polygon(self.PS(pts), fill=fill_c, outline=out_c, width=max(1, int(round(width * self.s))))
        self.composite(overlay)

    def draw_line(self, pts, color, width: float = 1.0) -> None:
        overlay = Image.new("RGBA", (self.pw, self.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        col = tuple(int(clamp01(v) * 255) for v in color)
        d.line(self.PS(pts), fill=col, width=max(1, int(round(width * self.s))), joint="curve")
        self.composite(overlay)

    def draw_ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width: float = 1.0) -> None:
        overlay = Image.new("RGBA", (self.pw, self.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        s = self.s
        fill_c = None if fill is None else tuple(int(clamp01(v) * 255) for v in fill)
        out_c = None if outline is None else tuple(int(clamp01(v) * 255) for v in outline)
        d.ellipse([(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s],
                  fill=fill_c, outline=out_c, width=max(1, int(round(width * s))))
        self.composite(overlay)

    def composite(self, img_or_arr) -> None:
        """Alpha-composite straight-alpha RGBA over the canvas (normal blend).

        Only the non-transparent bounding box is blended, which keeps the many
        small brush strokes and line details fast even on supersampled canvases.
        """
        if isinstance(img_or_arr, Image.Image):
            rgba = img_or_arr.convert("RGBA")
            if rgba.size != (self.pw, self.ph):
                rgba = rgba.resize((self.pw, self.ph), Image.Resampling.LANCZOS)
            bbox = rgba.getchannel("A").getbbox()
            if bbox is None:
                return
            x0, y0, x1, y1 = bbox
            ov = np.asarray(rgba.crop(bbox), dtype=np.float32) / 255.0
        else:
            src = img_or_arr
            if src.shape[:2] != (self.ph, self.pw):
                src = resize(src, (self.pw, self.ph))
            alpha = src[..., 3]
            rows = np.any(alpha > 0.0, axis=1)
            cols = np.any(alpha > 0.0, axis=0)
            if not rows.any() or not cols.any():
                return
            y_idx = np.flatnonzero(rows)
            x_idx = np.flatnonzero(cols)
            y0, y1 = int(y_idx[0]), int(y_idx[-1]) + 1
            x0, x1 = int(x_idx[0]), int(x_idx[-1]) + 1
            ov = src[y0:y1, x0:x1]
        sa = ov[..., 3:4]
        dst = self.arr[y0:y1, x0:x1]
        da = dst[..., 3:4]
        out_a = sa + da * (1 - sa)
        safe = np.where(out_a > 1e-6, out_a, 1.0)
        out_rgb = (ov[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / safe
        dst[..., :3] = np.where(out_a > 1e-6, out_rgb, dst[..., :3])
        dst[..., 3:4] = out_a

    def overlay_rgba(self, layer: np.ndarray, mask: np.ndarray | None = None) -> None:
        """Blend an RGBA layer only where mask > 0 keeping layer alpha semantics."""
        if layer.shape[:2] != (self.ph, self.pw):
            layer = resize(layer, (self.pw, self.ph))
        lay = layer.copy()
        if mask is not None:
            lay[..., 3] *= mask
        self.composite(lay)

    def overlay_masked(self, layer, mask: np.ndarray) -> None:
        self.overlay_rgba(layer, mask)

    def tex_rect(self, tex: np.ndarray, x0: float, y0: float, x1: float, y1: float, *,
                 uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0), tint=(1.0, 1.0, 1.0),
                 brightness: float = 1.0, alpha: float = 1.0, mask: np.ndarray | None = None,
                 mode: str = "normal", wrap: bool = True) -> None:
        self.tex_poly(tex, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], uv_scale=uv_scale,
                      uv_offset=uv_offset, tint=tint, brightness=brightness, alpha=alpha,
                      mask=mask, mode=mode, wrap=wrap)

    def blur(self, radius: float) -> None:
        img = to_pil(self.arr).filter(ImageFilter.GaussianBlur(radius * self.s))
        self.arr = np.asarray(img, dtype=np.float32) / 255.0

    def final(self, apply_grain: bool = True, grain: float = 0.018, seed: int = 1) -> np.ndarray:
        a = self.arr
        if apply_grain:
            a = a.copy()
            g = add_grain(a[..., :3], grain, seed)
            a[..., :3] = g
        if self.s != 1:
            a = resize(a, (self.w, self.h))
        a = clamp01(a)
        a[a[..., 3] < 0.004, 3] = 0.0
        return a


def mask_poly_alpha(pts, canvas: Canvas) -> np.ndarray:
    return canvas.mask_poly(pts)


def soft_shadow_layer(w: int, h: int, polys: Sequence[Sequence[Sequence[float]]] = (),
                      ellipses: Sequence[Sequence[float]] = (), color=(0, 0, 0), alpha: float = 0.4,
                      blur: float = 8.0, scale: int = 2) -> np.ndarray:
    """Build a blurred RGBA shadow layer at supersampled resolution."""
    c = Canvas(w, h, scale, bg=(color[0], color[1], color[2], 0.0))
    mask = np.zeros((c.ph, c.pw), dtype=np.float32)
    for pts in polys:
        mask = np.maximum(mask, c.mask_poly(pts))
    for e in ellipses:
        mask = np.maximum(mask, c.mask_ellipse(*e))
    if blur > 0:
        mask = gaussian(mask, blur * scale)
    c.arr[..., 3] = clamp01(mask * alpha)
    return c.arr


def brush_strokes(canvas: Canvas, mask: np.ndarray, rng: random.Random, *, count: int = 300,
                  length: tuple[float, float] = (8, 26), width: tuple[float, float] = (1.0, 3.0),
                  angle: float = 0.0, angle_jitter: float = 0.25, light: float = 0.16,
                  alpha: tuple[float, float] = (0.12, 0.32), region: tuple[float, float, float, float] | None = None,
                  curve: float = 0.0) -> None:
    """Scatter semi-transparent painterly strokes clipped by mask."""
    ys, xs = np.nonzero(mask > 0.2)
    if len(xs) == 0:
        return
    overlay = Image.new("RGBA", (canvas.pw, canvas.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    s = canvas.s
    for _ in range(count):
        idx = rng.randrange(len(xs))
        px = xs[idx] / s
        py = ys[idx] / s
        if region is not None and not (region[0] <= px <= region[2] and region[1] <= py <= region[3]):
            continue
        cx = int(min(max(px * s, 0), canvas.pw - 1))
        cy = int(min(max(py * s, 0), canvas.ph - 1))
        base = canvas.arr[cy, cx, :3]
        if float(np.max(base)) < 0.015:
            continue
        delta = rng.uniform(-light, light * 1.25)
        col = clamp01(base + delta)
        a = rng.uniform(*alpha)
        ang = angle + rng.uniform(-angle_jitter, angle_jitter)
        ln = rng.uniform(*length)
        wd = rng.uniform(*width)
        x0 = px * s
        y0 = py * s
        dx = math.cos(ang) * ln * s
        dy = math.sin(ang) * ln * s
        if abs(curve) > 1e-4:
            mx = x0 + dx * 0.5 - dy * curve
            my = y0 + dy * 0.5 + dx * curve
            pts = [(x0, y0), (mx, my), (x0 + dx, y0 + dy)]
            d.line(pts, fill=tuple(int(v * 255) for v in col) + (int(a * 255),),
                   width=max(1, int(round(wd * s))), joint="curve")
        else:
            d.line([(x0, y0), (x0 + dx, y0 + dy)], fill=tuple(int(v * 255) for v in col) + (int(a * 255),),
                   width=max(1, int(round(wd * s))))
    ov = np.asarray(overlay, dtype=np.float32) / 255.0
    ov[..., 3] *= mask
    canvas.composite(ov)


def organic_blob_points(cx: float, cy: float, rx: float, ry: float, n: int, rng: random.Random,
                        irregularity: float = 0.18, rot: float = 0.0) -> list[tuple[float, float]]:
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        t = 2 * math.pi * i / n
        k = 1.0 + rng.uniform(-irregularity, irregularity)
        x = math.cos(t) * rx * k
        y = math.sin(t) * ry * k
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts


def scatter_rect(rng: random.Random, x0: float, y0: float, x1: float, y1: float):
    return rng.uniform(x0, x1), rng.uniform(y0, y1)


def contact_sheet(images: Sequence[tuple[str, np.ndarray]], path, cols: int = 4, cell=(360, 320),
                  bg=(34, 31, 27)) -> None:
    """Save a contact sheet preview."""
    from PIL import ImageFont
    rows = (len(images) + cols - 1) // cols
    cw, ch = cell
    sheet = Image.new("RGB", (cols * cw, rows * ch), bg)
    d = ImageDraw.Draw(sheet)
    font = None
    for candidate in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\consola.ttf"):
        try:
            font = ImageFont.truetype(candidate, 14)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    for i, (label, arr) in enumerate(images):
        cx = (i % cols) * cw
        cy = (i // cols) * ch
        img = to_pil(arr, "RGBA" if arr.shape[-1] == 4 else "RGB")
        img.thumbnail((cw - 16, ch - 36), Image.Resampling.LANCZOS)
        if img.mode == "RGBA":
            bgc = Image.new("RGBA", img.size, bg + (255,))
            bgc.alpha_composite(img)
            img = bgc.convert("RGB")
        sheet.paste(img, (cx + (cw - img.width) // 2, cy + (ch - 28 - img.height) // 2))
        d.text((cx + 8, cy + ch - 22), label, fill=(210, 200, 180), font=font)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)


def add_alpha(rgb: np.ndarray, alpha: np.ndarray | float = 1.0) -> np.ndarray:
    h, w = rgb.shape[:2]
    out = np.zeros((h, w, 4), dtype=np.float32)
    out[..., :3] = rgb[..., :3]
    out[..., 3] = alpha
    return out


def solidify_alpha(canvas: Canvas) -> None:
    """Ensure painted (opaque) regions have alpha=1 except transparent pixels."""
    pass


def design_to_px(pts, s):
    return [(x * s, y * s) for x, y in pts]


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_pt(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def polygon_edges(pts):
    return list(zip(pts, pts[1:] + pts[:1]))
