"""Painterly camp, supply and fortification props for the frontline outpost."""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from dw_art import (OUT, PREVIEW, Canvas, blend, clamp01, contact_sheet, lerp, noise2d, organic_blob_points,
                    save_png, to_pil)
from dw_building_parts import add_grain, finish_sprite, contact_shadow, draw_beam, ivy
from dw_materials import material, rot90_tex


CAMP_DIR = OUT / "camp"
FORT_DIR = OUT / "fortifications"
PROPS_META = Path(__file__).with_name("props_meta.json")


def _quad_bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]


def tex_mask(c: Canvas, tex, mask, x0, y0, x1, y1, *, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0),
             brightness=1.0, tint=(1.0, 1.0, 1.0), wrap=True):
    """Paint a texture inside an arbitrary float mask (restores alpha outside the mask)."""
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(tex, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], uv_scale=uv_scale, uv_offset=uv_offset,
               brightness=brightness, tint=tint, wrap=wrap, mask=clamp01(mask))
    c.arr[..., 3] = np.maximum(alpha_before, clamp01(mask))
    return mask


def tex_poly(c: Canvas, tex, pts, *, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0), brightness=1.0,
             tint=(1.0, 1.0, 1.0), wrap=True, mask=None):
    """Paint a texture inside polygon; geometry clipped strictly to polygon and extra mask."""
    geom = c.mask_poly(pts)
    m = geom if mask is None else geom * mask
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(tex, _quad_bbox(pts), uv_scale=uv_scale, uv_offset=uv_offset, brightness=brightness,
               tint=tint, clip_points=pts, wrap=wrap, mask=m)
    c.arr[..., 3] = np.maximum(alpha_before, m)
    return m


def stencil(c: Canvas, text: str, x: float, y: float, size: float, *, angle: float = 0.0,
            color=(0.72, 0.66, 0.52), alpha: int = 130, seed: int = 0, bold=True):
    """Worn stencilled marking on crates / signs."""
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
                                  int(size * c.s))
    except Exception:
        font = ImageFont.load_default()
    tmp = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    d.text(c.P(x, y), text, font=font, fill=tuple(int(clamp01(v) * 255) for v in color) + (alpha,),
           anchor="mm")
    if abs(angle) > 0.01:
        tmp = tmp.rotate(math.degrees(angle), center=c.P(x, y), resample=Image.Resampling.BICUBIC)
    arr = np.asarray(tmp, dtype=np.float32) / 255.0
    # distress the paint with noise
    n = noise2d(c.pw, c.ph, 7 * c.s, 2, seed + 3)
    arr[..., 3] *= np.clip((n - 0.28) * 2.4, 0.0, 1.0)
    c.composite(arr)


def arc(c: Canvas, cx, cy, rx, ry, a0, a1, color, width=2.0):
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    s = c.s
    d.arc([(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s], a0, a1,
          fill=tuple(int(clamp01(v) * 255) for v in color), width=max(1, int(round(width * s))))
    c.composite(ov)


def ellipse_ring_mask(c: Canvas, cx, cy, rx, ry, thickness, width_scale=1.0):
    outer = c.mask_ellipse(cx, cy, rx, ry)
    inner = c.mask_ellipse(cx, cy, max(0.1, rx - thickness), max(0.1, ry - thickness * 0.75))
    return clamp01(outer - inner)


# =====================================================================
# Crates / barrels / sacks
# =====================================================================
def make_crate(name, W, H, seed, stack=False, marking="N"):
    c = Canvas(W, H, 2)
    base_y = H - 14
    contact_shadow(c, W * 0.5, base_y - 2, W * 0.39, 10.0, alpha=0.5, blur=7.0)
    if stack:
        # bottom large crate
        fw, fh = W * 0.56, H * 0.39
        fx0, fx1 = W * 0.18, W * 0.76
        fy1 = base_y - 2
        fy0 = fy1 - fh
        ty = fy0 - H * 0.14
        _crate_box(c, fx0, fy0, fx1, fy1, ty, seed, rot_tex=True, marking=marking)
        # top smaller crate, offset right
        fw2, fh2 = W * 0.40, H * 0.31
        gx0, gx1 = W * 0.30, W * 0.76
        gy1 = fy0 - H * 0.11
        gy0 = gy1 - fh2
        gy_top = gy0 - H * 0.11
        _crate_box(c, gx0, gy0, gx1, gy1, gy_top, seed + 5, rot_tex=True, marking="")
        # a sack leaning on the left
        _sack(c, W * 0.22, base_y - H * 0.16, W * 0.28, H * 0.28, seed + 9, tilt=-0.3)
    else:
        fx0, fx1 = W * 0.14, W * 0.82
        fy1 = base_y - 2
        fy0 = H * 0.37
        _crate_box(c, fx0, fy0, fx1, fy1, H * 0.20, seed, rot_tex=True, marking=marking)
    out = finish_sprite(c, seed + 21, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.58, 1), round(H * 0.28, 1)),
            "category": "camp" if not stack else "camp"}


def _crate_box(c: Canvas, fx0, fy0, fx1, fy1, top_h, seed, *, rot_tex=True, marking="N"):
    rng = random.Random(seed)
    # right side face (slight 3/4)
    side_w = (fx1 - fx0) * 0.15
    side_pts = [(fx1, fy0), (fx1 + side_w, fy0 - top_h * 0.35), (fx1 + side_w, fy1 - top_h * 0.35), (fx1, fy1)]
    tex_poly(c, rot90_tex(material("planks")), side_pts, uv_scale=((fx1 - fx0) / 210.0, (fy1 - fy0) / 520.0),
             uv_offset=(rng.random(), rng.random()), brightness=0.62, tint=(0.92, 0.84, 0.74))
    # top face
    top_pts = [(fx0 + 4, fy0), (fx1 + side_w, fy0 - top_h * 0.10), (fx1 + side_w, fy0 - top_h * 0.10 + top_h * 0.9),
               (fx0, fy0 + top_h * 0.9)]
    top_pts = [(fx0 + 5, fy0 - top_h * 0.78), (fx1 + side_w - 3, fy0 - top_h * 0.78),
               (fx1, fy0 + 2), (fx0, fy0 + 2)]
    tex_poly(c, material("planks"), top_pts, uv_scale=((fx1 - fx0) / 230.0, top_h / 90.0),
             uv_offset=(rng.random(), rng.random()), brightness=1.10, tint=(1.0, 0.93, 0.82))
    # front face
    front_pts = [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)]
    if rot_tex:
        tex_poly(c, rot90_tex(material("planks")), front_pts, uv_scale=((fx1 - fx0) / 190.0, (fy1 - fy0) / 500.0),
                 uv_offset=(rng.random(), rng.random()), brightness=0.86, tint=(0.98, 0.90, 0.80))
    else:
        tex_poly(c, material("planks"), front_pts, uv_scale=((fx1 - fx0) / 200.0, (fy1 - fy0) / 160.0),
                 uv_offset=(rng.random(), rng.random()), brightness=0.9, tint=(0.98, 0.90, 0.80))
    # frame beams
    fw = max(7.0, (fy1 - fy0) * 0.10)
    draw_beam(c, (fx0 + 2, fy0 + fw * 0.4), (fx1 - 2, fy0 + fw * 0.4), fw, seed + 1, mat="wood", brightness=0.96)
    draw_beam(c, (fx0 + 2, fy1 - fw * 0.4), (fx1 - 2, fy1 - fw * 0.4), fw, seed + 2, mat="wood", brightness=0.84)
    draw_beam(c, (fx0 + fw * 0.4, fy0), (fx0 + fw * 0.4, fy1), fw, seed + 3, mat="wood", brightness=0.94)
    draw_beam(c, (fx1 - fw * 0.4, fy0), (fx1 - fw * 0.4, fy1), fw, seed + 4, mat="wood", brightness=0.80)
    draw_beam(c, (fx1 + fw * 0.2, fy0 - top_h * 0.34), (fx1 + fw * 0.2, fy1 - top_h * 0.34), fw, seed + 5,
              mat="wood", brightness=0.76)
    # diagonal brace
    if (fy1 - fy0) > 36:
        draw_beam(c, (fx0 + fw, fy1 - fw), (fx1 - fw, fy0 + fw), fw * 0.72, seed + 6, mat="wood", brightness=0.82,
                  shadow=True, clip=None)
    # top/front seam shadow
    c.multiply(c.mask_rect(fx0, fy0, fx1, fy0 + fw * 1.8), (0.4, 0.36, 0.32), 0.75)
    c.draw_line([(fx0, fy0), (fx0, fy1)], (0.04, 0.03, 0.02, 0.8), 2.6)
    c.draw_line([(fx1, fy0), (fx1, fy1)], (0.02, 0.018, 0.015, 0.85), 3.0)
    # metal corner straps
    for (px, py) in ((fx0 + 3, fy0 + 4), (fx1 - 3, fy0 + 4), (fx0 + 3, fy1 - 4), (fx1 - 3, fy1 - 4)):
        c.draw_line([(px - 11, py), (px + 11, py)], (0.045, 0.045, 0.048, 0.9), 4.5)
        c.draw_ellipse(px - 7, py, 1.7, 1.7, fill=(0.32, 0.31, 0.28, 0.7))
        c.draw_ellipse(px + 7, py, 1.7, 1.7, fill=(0.32, 0.31, 0.28, 0.7))
    if marking:
        stencil(c, marking, (fx0 + fx1) * 0.5, (fy0 + fy1) * 0.55, max(20.0, (fy1 - fy0) * 0.42),
                color=(0.68, 0.62, 0.48), alpha=120, seed=seed)
        # painted number beneath
        stencil(c, "1813", (fx0 + fx1) * 0.5, (fy0 + fy1) * 0.78, max(8.0, (fy1 - fy0) * 0.14),
                color=(0.64, 0.58, 0.44), alpha=90, seed=seed + 1)


def _sack(c: Canvas, cx, cy, w, h, seed, *, tilt=0.0, brightness=1.0):
    rng = random.Random(seed)
    pts = []
    n = 14
    for i in range(n):
        a = 2 * math.pi * i / n
        x = math.cos(a) * w * 0.5 * (1.0 + rng.uniform(-0.09, 0.09))
        y = math.sin(a) * h * 0.5 * (1.0 + rng.uniform(-0.09, 0.09))
        # flatten the bottom
        if y > h * 0.32:
            y = h * 0.32 + (y - h * 0.32) * 0.45
        xr = x * math.cos(tilt) - y * math.sin(tilt)
        yr = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append((cx + xr, cy + yr))
    # contact shadow
    contact_shadow(c, cx + 4, cy + h * 0.30, w * 0.48, h * 0.16, alpha=0.42, blur=5.0)
    tex_poly(c, material("canvas"), pts, uv_scale=(w / 140.0, h / 220.0), uv_offset=(rng.random(), rng.random()),
             brightness=0.84 * brightness, tint=(0.95, 0.88, 0.73))
    m = c.mask_poly(pts)
    c.add(c.gradient_mask(cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5, axis="v", start=1.0, end=0.0) * m,
          (0.14, 0.12, 0.085), 0.85)
    c.multiply(c.gradient_mask(cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5, axis="v", start=0.0, end=1.0) * m,
               (0.56, 0.53, 0.48), 0.8)
    c.multiply(c.mask_poly(organic_blob_points(cx + w * 0.16, cy + h * 0.08, w * 0.36, h * 0.22, 9, rng, 0.15), blur=8.0) * m,
               (0.55, 0.52, 0.47), 0.65)
    # gathered neck / tie at the top-left
    nx, ny = cx - w * 0.28 * math.cos(tilt), cy - h * 0.40 + w * 0.28 * math.sin(tilt)
    c.draw_polygon([(nx - 8, ny - 9), (nx + 8, ny - 12), (nx + 10, ny + 5), (nx - 7, ny + 8)],
                   fill=(0.39, 0.34, 0.24, 1.0))
    c.draw_line([(nx - 6, ny + 1), (nx + 7, ny - 1)], (0.10, 0.08, 0.055, 0.95), 4.0)
    # folds
    for k in range(2):
        fx = cx + w * (-0.20 + 0.32 * k)
        c.draw_line([(fx, cy - h * 0.30), (fx + w * 0.05, cy - h * 0.02), (fx - w * 0.02, cy + h * 0.22)],
                    (0.06, 0.05, 0.035, 0.45), 2.2)
    # patched label
    lx = cx + w * 0.13
    ly = cy + h * 0.01
    c.draw_polygon([(lx - 11, ly - 9), (lx + 11, ly - 10), (lx + 10, ly + 9), (lx - 10, ly + 8)],
                   fill=(0.46, 0.41, 0.30, 0.86))
    c.draw_line([(lx - 7, ly - 3), (lx + 6, ly - 4)], (0.17, 0.13, 0.09, 0.65), 2.0)
    c.draw_line([(lx - 6, ly + 2), (lx + 4, ly + 1)], (0.17, 0.13, 0.09, 0.55), 1.8)
    c.draw_line(pts + [pts[0]], (0.035, 0.03, 0.025, 0.75), 2.6)


def make_sack(name, W, H, seed, pile=False):
    c = Canvas(W, H, 2)
    base_y = H - 12
    if pile:
        _sack(c, W * 0.34, base_y - H * 0.24, W * 0.48, H * 0.46, seed, tilt=0.10)
        _sack(c, W * 0.68, base_y - H * 0.23, W * 0.46, H * 0.44, seed + 2, tilt=-0.14)
        _sack(c, W * 0.50, base_y - H * 0.55, W * 0.46, H * 0.40, seed + 5, tilt=0.04)
    else:
        _sack(c, W * 0.5, base_y - H * 0.44, W * 0.76, H * 0.80, seed)
    out = finish_sprite(c, seed + 9, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y,
            "coll_rect": (round(W * 0.62 if pile else W * 0.55, 1), round(H * 0.24, 1)), "category": "camp"}


def make_barrel(name, W=124, H=172, seed=1):
    c = Canvas(W, H, 2)
    base_y = H - 14
    cx = W * 0.5
    contact_shadow(c, cx, base_y - 2, W * 0.36, 10.0, alpha=0.52, blur=7.0)
    ry_top = H * 0.105
    y_top = H * 0.24
    y_bot = base_y - 6
    rx_top, rx_mid, rx_bot = W * 0.30, W * 0.36, W * 0.30
    # staves body with bulging sides
    left_pts = [(cx - rx_top, y_top), (cx - rx_mid, lerp(y_top, y_bot, 0.46)), (cx - rx_bot, y_bot)]
    right_pts = [(cx + rx_top, y_top), (cx + rx_mid, lerp(y_top, y_bot, 0.46)), (cx + rx_bot, y_bot)]
    body = [left_pts[0], left_pts[1], left_pts[2], (cx, y_bot + 7), right_pts[2], right_pts[1], right_pts[0],
            (cx, y_top - ry_top * 0.25)]
    tex_poly(c, rot90_tex(material("planks")), body, uv_scale=(W / 190.0, (y_bot - y_top) / 420.0),
             uv_offset=(0.2, 0.35), brightness=0.86, tint=(0.98, 0.9, 0.79))
    bm = c.mask_poly(body)
    # shading: lit left third, dark right side, shadow under top rim
    c.multiply(c.gradient_mask(cx, y_top - 10, cx + rx_mid, y_bot + 8, axis="h", start=0.0, end=1.0) * bm,
               (0.44, 0.41, 0.37), 0.86)
    c.add(c.gradient_mask(cx - rx_mid, y_top, cx, y_bot + 5, axis="h", start=1.0, end=0.0) * bm,
          (0.15, 0.12, 0.085), 0.78)
    c.multiply(c.gradient_mask(cx, y_top + 4, cx + rx_mid, y_top + 22, axis="v", start=1.0, end=0.0) * bm,
               (0.35, 0.32, 0.28), 0.8)
    # stave seams
    for k in range(1, 7):
        t = k / 7.0
        xx_top = cx - rx_top + 2 * rx_top * t
        xx_mid = cx - rx_mid + 2 * rx_mid * t
        c.draw_line([(xx_top, y_top + 2), (xx_mid, lerp(y_top, y_bot, 0.46)), (cx - rx_bot + 2 * rx_bot * t, y_bot + 1)],
                    (0.03, 0.025, 0.02, 0.50), 1.8)
        c.draw_line([(xx_top + 2, y_top + 5), (xx_mid + 2.5, lerp(y_top, y_bot, 0.46)),
                     (cx - rx_bot + 2 * rx_bot * t + 2, y_bot - 2)], (0.6, 0.5, 0.36, 0.12), 1.2)
    # iron hoops (front arcs)
    for t, th in ((0.10, 5.5), (0.34, 5.0), (0.66, 5.5), (0.92, 6.0)):
        yy = lerp(y_top, y_bot, t)
        rx_here = lerp(rx_top, rx_mid, min(t / 0.46, 1.0)) if t < 0.46 else lerp(rx_mid, rx_bot, (t - 0.46) / 0.54)
        ry_here = ry_top * (0.5 + 0.45 * math.sin(math.pi * t))
        arc(c, cx, yy + 2, rx_here + 2, ry_here * 0.8, 0, 180, (0.035, 0.036, 0.038, 0.96), th)
        arc(c, cx, yy - 1, rx_here + 2, ry_here * 0.8, 0, 180, (0.30, 0.29, 0.26, 0.45), th * 0.30)
        for k in range(3):
            nx = cx + rx_here * (-0.65 + 0.65 * k)
            c.draw_ellipse(nx, yy + ry_here * 0.45, 2.0, 2.0, fill=(0.27, 0.26, 0.23, 0.55))
    # top rim ellipse and lid
    c.draw_ellipse(cx, y_top, rx_top + 5, ry_top + 3, fill=(0.075, 0.06, 0.045, 1.0))
    lid_m = c.mask_ellipse(cx, y_top - 1, rx_top, ry_top)
    tex_mask(c, material("planks"), lid_m, cx - rx_top, y_top - ry_top - 2, cx + rx_top, y_top + ry_top + 2,
             uv_scale=(W / 150.0, H / 70.0), uv_offset=(0.44, 0.15), brightness=0.96, tint=(0.98, 0.9, 0.78))
    c.draw_ellipse(cx, y_top - 1, rx_top, ry_top, outline=(0.36, 0.31, 0.24, 0.75), width=3.0)
    c.draw_ellipse(cx, y_top - 1, rx_top * 0.94, ry_top * 0.90, outline=(0.06, 0.05, 0.04, 0.55), width=2.0)
    # water stain / bands again slightly offset shadow
    c.draw_line([(cx - rx_bot, y_bot + 2), (cx, y_bot + 8), (cx + rx_bot, y_bot + 2)], (0.025, 0.02, 0.017, 0.85), 3.4)
    out = finish_sprite(c, seed + 17, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": round(rx_mid * 0.72, 1), "category": "camp"}


def make_tent(name, W, H, seed, variant="a"):
    c = Canvas(W, H, 2)
    base_y = H - 16
    rng = random.Random(seed)
    cx = W * 0.5
    contact_shadow(c, cx - W * 0.02, base_y - 18, W * 0.42, 19.0, alpha=0.50, blur=11.0)
    # geometry: front triangle A-B-C, back offset
    A = (W * 0.11, base_y - 10)
    B = (W * 0.55, base_y - 10)
    C = (W * 0.36, H * 0.36)
    dx, dy = (W * 0.30, -H * 0.16) if variant == "a" else (W * 0.28, -H * 0.14)
    A2, B2, C2 = (A[0] + dx, A[1] + dy), (B[0] + dx, B[1] + dy), (C[0] + dx, C[1] + dy)
    # left roof panel
    left_panel = [C, A, A2, C2]
    tex_poly(c, material("canvas"), left_panel, uv_scale=(W / 240.0, H / 240.0), uv_offset=(rng.random(), rng.random()),
             brightness=0.76, tint=(0.92, 0.86, 0.72))
    lm = c.mask_poly(left_panel)
    c.multiply(c.gradient_mask(C[0] - 10, C[1] - 10, A2[0] + 10, A2[1] + 10, axis="h", start=0.1, end=1.0) * lm,
               (0.55, 0.53, 0.49), 0.75)
    # right roof panel (lighter, catches light)
    right_panel = [C, B, B2, C2]
    tex_poly(c, material("canvas"), right_panel, uv_scale=(W / 220.0, H / 220.0), uv_offset=(rng.random(), rng.random()),
             brightness=0.95, tint=(0.98, 0.91, 0.77))
    rm = c.mask_poly(right_panel)
    c.add(c.gradient_mask(C[0], C[1] - 10, B2[0], B2[1], axis="h", start=1.0, end=0.0) * rm, (0.14, 0.12, 0.085), 0.8)
    c.multiply(c.gradient_mask(C[0], C2[1], B2[0], B2[1] + 10, axis="v", start=0.0, end=1.0) * rm, (0.52, 0.50, 0.45), 0.72)
    # canvas patches on right panel
    for _ in range(2 if variant == "a" else 1):
        px = rng.uniform(C[0] + 50, B[0] + 20)
        py = rng.uniform(C[1] + 45, B[1] - 40)
        pw, ph = rng.uniform(30, 46), rng.uniform(24, 34)
        pp = [(px, py), (px + pw, py - 5), (px + pw - 4, py + ph), (px - 3, py + ph + 3)]
        tex_poly(c, material("canvas"), pp, uv_scale=(0.25, 0.25), uv_offset=(rng.random(), rng.random()),
                 brightness=0.74, tint=(0.82, 0.84, 0.82))
        c.draw_line(pp + [pp[0]], (0.06, 0.05, 0.04, 0.55), 1.8)
        for s in range(5):
            c.draw_line([(lerp(pp[0][0], pp[3][0], (s + 0.5) / 5), lerp(pp[0][1], pp[3][1], (s + 0.5) / 5)),
                         (lerp(pp[1][0], pp[2][0], (s + 0.5) / 5), lerp(pp[1][1], pp[2][1], (s + 0.5) / 5))],
                        (0.48, 0.42, 0.32, 0.30), 1.2)
    # seam along the ridge C-C2 and folds
    c.draw_line([C, C2], (0.05, 0.045, 0.04, 0.88), 4.2)
    c.draw_line([(C[0] - 5, C[1] + 6), (C2[0] - 5, C2[1] + 6)], (0.55, 0.48, 0.36, 0.30), 2.2)
    for k in range(1, 5):
        t = k / 5.0
        p0 = (lerp(C[0], C2[0], t), lerp(C[1], C2[1], t))
        p1 = (lerp(B[0], B2[0], t), lerp(B[1], B2[1], t) - 2)
        c.draw_line([p0, ((p0[0] + p1[0]) * 0.5 + 7, (p0[1] + p1[1]) * 0.5), p1],
                    (0.06, 0.05, 0.038, 0.35), 2.0)
    for k in range(1, 4):
        t = k / 4.0
        p0 = (lerp(C[0], C2[0], t), lerp(C[1], C2[1], t))
        p1 = (lerp(A[0], A2[0], t), lerp(A[1], A2[1], t))
        c.draw_line([p0, ((p0[0] + p1[0]) * 0.5 - 6, (p0[1] + p1[1]) * 0.5), p1],
                    (0.04, 0.035, 0.03, 0.32), 1.8)
    # front triangle
    front_pts = [A, B, C]
    tex_poly(c, material("canvas"), front_pts, uv_scale=(W / 210.0, H / 210.0), uv_offset=(rng.random(), rng.random()),
             brightness=0.84, tint=(0.95, 0.88, 0.74))
    fm = c.mask_poly(front_pts)
    c.multiply(c.gradient_mask(A[0], C[1], B[0], base_y, axis="v", start=0.85, end=1.0) * fm, (0.60, 0.58, 0.54), 0.8)
    c.add(c.gradient_mask(A[0], C[1], B[0], base_y, axis="h", start=1.0, end=0.0) * fm, (0.10, 0.085, 0.06), 0.75)
    # dark triangular entrance
    door_top = (C[0] + 2, C[1] + H * 0.14)
    door_l = (lerp(A[0], C[0], 0.26) + W * 0.01, base_y - 8)
    door_r = (lerp(B[0], C[0], 0.26) - W * 0.01, base_y - 8)
    c.draw_polygon([door_top, door_l, (door_l[0] + 4, door_l[1] + 2), (door_top[0] - 2, door_top[1] + 8)], fill=(0.035, 0.03, 0.026, 1.0))
    c.draw_polygon([door_top, door_r, (door_r[0] - 2, door_r[1]), (door_top[0] + 2, door_top[1] + 6)], fill=(0.055, 0.047, 0.038, 1.0))
    c.draw_polygon([door_top, (door_l[0] + 6, base_y - 10), (door_top[0] - 1, base_y - 10)], fill=(0.020, 0.018, 0.016, 1.0))
    c.draw_line([door_top, door_r], (0.46, 0.40, 0.30, 0.5), 2.4)
    c.draw_line([door_top, door_l], (0.03, 0.025, 0.02, 0.85), 3.0)
    c.draw_line([(C[0] - 5, C[1] + H * 0.20), (C[0] - 8, base_y - 12)], (0.5, 0.43, 0.32, 0.35), 2.2)
    # tie-back ropes on the flaps
    c.draw_line([(C[0] - W * 0.10, C[1] + H * 0.40), (C[0] - W * 0.04, C[1] + H * 0.44)], (0.33, 0.27, 0.16, 0.9), 3.2)
    c.draw_line([(C[0] + W * 0.04, C[1] + H * 0.34), (C[0] + W * 0.08, C[1] + H * 0.37)], (0.33, 0.27, 0.16, 0.85), 3.0)
    # dirt along the hem
    hem = c.mask_poly([(A[0] - 2, base_y - 34), (B[0] + 3, base_y - 34), (B2[0] + 4, B2[1] + 14), (A2[0], A2[1] + 20)]) * c.mask_poly([left_panel[0], left_panel[1], left_panel[2], left_panel[3]])
    hem2 = c.mask_poly([(A[0], base_y - 28), (B[0] + 2, base_y - 28), (B[0] + 2, base_y), (A[0], base_y)])
    c.multiply(np.maximum(hem, hem2), (0.36, 0.33, 0.28), 0.65)
    # ridge pole tip and pennant at the back peak
    c.draw_line([(C2[0], C2[1] + 4), (C2[0] + 6, C2[1] - 36)], (0.08, 0.065, 0.045, 0.95), 4.0)
    pen = [(C2[0] + 6, C2[1] - 36), (C2[0] + 34, C2[1] - 29), (C2[0] + 17, C2[1] - 22), (C2[0] + 25, C2[1] - 12),
           (C2[0] + 4, C2[1] - 20)]
    c.draw_polygon(pen, fill=(0.22, 0.27, 0.34, 0.95))
    c.draw_polygon([(C2[0] + 14, C2[1] - 31), (C2[0] + 25, C2[1] - 28), (C2[0] + 16, C2[1] - 25)], fill=(0.52, 0.48, 0.38, 0.9))
    c.draw_polygon([(C2[0] + 21, C2[1] - 24), (C2[0] + 32, C2[1] - 22), (C2[0] + 22, C2[1] - 16)], fill=(0.34, 0.12, 0.095, 0.92))
    # guy ropes + pegs
    for (rp, peg) in (((C[0] - 4, C[1] + 12), (W * 0.035, base_y + 3)), ((B[0] + 6, base_y - 70), (W * 0.93, base_y + 2)),
                      ((C[0] + W * 0.22, C[1] + 10), (W * 0.86, H * 0.38))):
        c.draw_line([rp, peg], (0.37, 0.31, 0.21, 0.52), 2.0)
        c.draw_line([(peg[0], peg[1] - 8), (peg[0] + 2, peg[1] + 4)], (0.09, 0.07, 0.05, 0.9), 4.0)
        c.draw_ellipse(peg[0] + 1, peg[1] + 3, 5.0, 2.4, fill=(0.03, 0.027, 0.022, 0.45))
    c.draw_line([A, B], (0.03, 0.026, 0.022, 0.8), 3.2)
    c.draw_line([B, (lerp(B[0], B2[0], 0.94), lerp(B[1], B2[1], 0.94))], (0.03, 0.026, 0.022, 0.78), 3.0)
    c.draw_line([A, (lerp(A[0], A2[0], 0.94), lerp(A[1], A2[1], 0.94))], (0.03, 0.026, 0.022, 0.65), 2.6)
    # dirt & mud splashes at the base
    for _ in range(8):
        sx = rng.uniform(A[0] + 8, B[0] - 8)
        sy = rng.uniform(base_y - 28, base_y - 8)
        c.draw_ellipse(sx, sy, rng.uniform(3, 8), rng.uniform(1.8, 4.0), fill=(0.12, 0.10, 0.075, rng.uniform(0.2, 0.45)))
    out = finish_sprite(c, seed + 31, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y,
            "coll_rect": (round(W * 0.56, 1), round(H * 0.22, 1)), "category": "camp"}


def make_campfire(name="campfire", W=182, H=132, seed=700):
    c = Canvas(W, H, 2)
    base_y = H - 12
    rng = random.Random(seed)
    cx, cy = W * 0.5, base_y - 22
    contact_shadow(c, cx, cy + 4, W * 0.40, 20.0, alpha=0.50, blur=10.0, color=(0.02, 0.017, 0.013))
    # blackened hearth
    c.fill_poly(organic_blob_points(cx, cy + 2, W * 0.25, H * 0.15, 16, rng, 0.12), (0.035, 0.032, 0.028, 0.9), 1.0, blur=4.0)
    # stones around the back half
    stones = []
    n = 11
    for i in range(n):
        a = 2 * math.pi * (i + 0.25) / n
        sx = cx + math.cos(a) * W * 0.27
        sy = cy + math.sin(a) * H * 0.115
        if i in (4, 5, 6):
            continue  # gap at the front for firewood
        r = rng.uniform(10, 15)
        stones.append((sy, sx, r))
    for sy, sx, r in sorted(stones):
        blob = organic_blob_points(sx, sy, r * rng.uniform(1.1, 1.5), r * rng.uniform(0.75, 0.95), 9, rng, 0.18)
        c.draw_polygon([(x + 2, y + 3) for x, y in blob], fill=(0.015, 0.014, 0.012, 0.6))
        tex_poly(c, material("rock"), blob, uv_scale=(0.11, 0.11), uv_offset=(rng.random(), rng.random()),
                 brightness=rng.uniform(0.58, 0.80))
        sm = c.mask_poly(blob)
        c.add(c.gradient_mask(sx - r, sy - r, sx + r, sy + r, axis="v", start=1.0, end=0.0) * sm,
              (0.14, 0.12, 0.095), 0.8)
        c.draw_line(blob[:3], (0.44, 0.4, 0.33, 0.32), 2.0)
        c.draw_line(blob[-3:], (0.015, 0.013, 0.011, 0.85), 2.4)
    # embers
    for _ in range(24):
        ex = cx + rng.gauss(0, W * 0.085)
        ey = cy + 2 + rng.gauss(0, H * 0.035)
        c.draw_ellipse(ex, ey, rng.uniform(2, 5.2), rng.uniform(1.4, 3.2),
                       fill=(rng.uniform(0.82, 1.0), rng.uniform(0.25, 0.52), 0.05, rng.uniform(0.55, 0.95)))
    c.add(c.mask_ellipse(cx, cy + 1, W * 0.10, H * 0.05, blur=8.0), (0.95, 0.36, 0.06), 0.7)
    # charred logs
    for i, (x0, y0, x1, y1, wdt) in enumerate(((cx - 52, cy + 20, cx + 38, cy - 16, 12),
                                              (cx - 34, cy - 18, cx + 54, cy + 14, 12),
                                              (cx - 22, cy + 22, cx + 16, cy - 22, 10),
                                              (cx + 40, cy + 24, cx - 6, cy - 12, 9))):
        draw_beam(c, (x0, y0), (x1, y1), wdt, seed + 3 + i, mat="burnt", brightness=0.92, shadow=True)
        # glowing cracks
        for _ in range(3):
            t0 = rng.uniform(0.15, 0.8)
            px = lerp(x0, x1, t0)
            py = lerp(y0, y1, t0)
            c.draw_line([(px, py), (px + rng.uniform(-5, 6), py + rng.uniform(-4, 5))],
                        (1.0, rng.uniform(0.35, 0.6), 0.08, rng.uniform(0.5, 0.85)), 2.0)
    out = finish_sprite(c, seed + 11, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 42.0, "category": "camp",
            "light": {"x": 0.0, "y": -30.0, "energy": 1.0, "scale": 1.65, "color": (1.0, 0.62, 0.30)},
            "fx": "campfire", "fx_pos": (0.0, -28.0)}


def make_brazier(name="brazier", W=150, H=196, seed=720):
    c = Canvas(W, H, 2)
    base_y = H - 12
    cx = W * 0.5
    rng = random.Random(seed)
    contact_shadow(c, cx, base_y - 3, W * 0.33, 11.0, alpha=0.52, blur=8.0)
    # three iron legs
    for fx, fy, wdt, br in ((cx - 42, base_y - 2, 8.0, 0.9), (cx + 40, base_y - 4, 8.0, 0.78), (cx + 4, base_y + 1, 9.0, 0.95)):
        knee = (lerp(fx, cx, 0.55), lerp(fy, H * 0.47, 0.55))
        c.draw_line([(fx, fy), knee, (cx, H * 0.47)], (0.03, 0.03, 0.032, 0.96), wdt + 2.5)
        c.draw_line([(fx - 1.5, fy - 2), (knee[0] - 1.5, knee[1]), (cx - 1.5, H * 0.48)],
                    (0.24, 0.24, 0.23, 0.55), wdt * 0.28)
        c.draw_ellipse(fx, fy, 7.0, 3.2, fill=(0.025, 0.025, 0.026, 1.0))
    c.draw_line([(cx - 31, base_y - 38), (cx + 30, base_y - 40)], (0.035, 0.035, 0.038, 0.95), 5.0)
    c.draw_line([(cx - 20, base_y - 70), (cx + 24, base_y - 66)], (0.035, 0.035, 0.038, 0.9), 4.0)
    # bowl (back rim), coals, then front rim
    bowl_y = H * 0.36
    rx, ry = W * 0.34, H * 0.075
    c.draw_ellipse(cx, bowl_y + 6, rx, ry * 1.1, fill=(0.035, 0.034, 0.034, 1.0))
    # coal bed
    c.draw_ellipse(cx, bowl_y + 1, rx * 0.86, ry * 0.88, fill=(0.10, 0.055, 0.03, 1.0))
    for _ in range(34):
        ang = rng.uniform(0, math.tau)
        rr = rng.uniform(0, 1) ** 0.6
        ex = cx + math.cos(ang) * rx * 0.74 * rr
        ey = bowl_y + 1 + math.sin(ang) * ry * 0.68 * rr
        c.draw_ellipse(ex, ey, rng.uniform(2.2, 5.0), rng.uniform(1.6, 3.4),
                       fill=(rng.uniform(0.55, 1.0), rng.uniform(0.18, 0.46), 0.045, rng.uniform(0.6, 0.95)))
    c.add(c.mask_ellipse(cx, bowl_y, rx * 0.55, ry * 0.5, blur=8.0), (1.0, 0.42, 0.08), 0.75)
    # bowl body below the coals
    bowl = [(cx - rx, bowl_y + 2), (cx - rx * 0.76, bowl_y + H * 0.105), (cx, bowl_y + H * 0.14),
            (cx + rx * 0.76, bowl_y + H * 0.105), (cx + rx, bowl_y + 2)]
    c.draw_polygon(bowl, fill=(0.045, 0.044, 0.044, 1.0))
    arc(c, cx, bowl_y + 2, rx, ry * 1.05, 0, 180, (0.028, 0.028, 0.03, 1.0), 8.0)
    arc(c, cx, bowl_y - 1, rx, ry * 1.05, 0, 180, (0.30, 0.29, 0.26, 0.6), 2.6)
    c.draw_line([(cx - rx * 0.86, bowl_y + 4), (cx - rx * 0.55, bowl_y + H * 0.095)], (0.30, 0.29, 0.26, 0.42), 3.0)
    # rivets on rim
    for k in range(7):
        t = k / 6.0
        rx_ = lerp(cx - rx * 0.95, cx + rx * 0.95, t)
        c.draw_ellipse(rx_, bowl_y + ry * 0.95 * math.sin(math.pi * t) + 1.5, 2.0, 2.0, fill=(0.26, 0.25, 0.23, 0.8))
    out = finish_sprite(c, seed + 13, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 30.0, "category": "camp",
            "light": {"x": 0.0, "y": round(-(base_y - bowl_y) - 6, 1), "energy": 0.95, "scale": 1.45,
                      "color": (1.0, 0.56, 0.26)},
            "fx": "brazier", "fx_pos": (0.0, round(-(base_y - bowl_y) - 8, 1))}


def make_lantern_post(name="lantern_post", W=126, H=276, seed=740):
    c = Canvas(W, H, 2)
    base_y = H - 12
    rng = random.Random(seed)
    px = 42
    contact_shadow(c, px + 4, base_y - 4, 44, 12.0, alpha=0.5, blur=8.0)
    # base stone pile
    for k in range(3):
        bx = px + rng.uniform(-20, 22)
        by = base_y - 5 + rng.uniform(-3, 3)
        blob = organic_blob_points(bx, by, rng.uniform(12, 19), rng.uniform(7, 10), 9, rng, 0.18)
        tex_poly(c, material("rock"), blob, uv_scale=(0.12, 0.12), uv_offset=(rng.random(), rng.random()), brightness=0.72)
        c.draw_line(blob[-3:], (0.015, 0.014, 0.012, 0.8), 2.4)
    # post
    draw_beam(c, (px, base_y - 26), (px, 24), 15, seed + 1, mat="wood", brightness=0.86, shadow=True)
    draw_beam(c, (px, 42), (px + 42, 42), 9, seed + 2, mat="wood", brightness=0.8, shadow=True)
    draw_beam(c, (px, 72), (px + 26, 44), 8, seed + 3, mat="wood", brightness=0.78, shadow=True)
    # iron hook
    c.draw_line([(px + 40, 42), (px + 40, 56)], (0.04, 0.04, 0.042, 0.95), 4.0)
    c.draw_ellipse(px + 40, 60, 5.0, 5.0, outline=(0.04, 0.04, 0.042, 0.95), width=2.6)
    # lantern
    lx, ly = px + 40, 98
    c.draw_line([(lx, ly - 32), (lx, ly - 14)], (0.04, 0.04, 0.042, 0.95), 3.0)
    c.draw_polygon([(lx - 21, ly - 14), (lx, ly - 30), (lx + 21, ly - 14)], fill=(0.045, 0.043, 0.042, 1.0))
    c.draw_polygon([(lx - 20, ly - 14), (lx + 20, ly - 14), (lx + 17, ly + 34), (lx - 17, ly + 34)],
                   fill=(0.035, 0.034, 0.034, 1.0))
    glass = [(lx - 13, ly - 10), (lx + 13, ly - 10), (lx + 11, ly + 28), (lx - 11, ly + 28)]
    c.draw_polygon(glass, fill=(0.19, 0.13, 0.07, 1.0))
    c.paint_mask(c.mask_ellipse(lx, ly + 12, 9, 16, blur=7.0), (1.0, 0.70, 0.32), 0.88)
    c.paint_mask(c.mask_ellipse(lx, ly + 14, 4, 9, blur=3.0), (1.0, 0.90, 0.65), 0.82)
    for xx in (lx - 7, lx + 7):
        c.draw_line([(xx, ly - 12), (xx, ly + 31)], (0.04, 0.038, 0.036, 0.95), 3.2)
    c.draw_line([(lx - 16, ly + 9), (lx + 16, ly + 9)], (0.04, 0.038, 0.036, 0.92), 2.6)
    c.draw_polygon([(lx - 20, ly + 34), (lx + 20, ly + 34), (lx + 15, ly + 42), (lx - 15, ly + 42)],
                   fill=(0.045, 0.043, 0.04, 1.0))
    c.draw_line([(lx - 22, ly - 14), (lx + 22, ly - 14)], (0.28, 0.26, 0.23, 0.5), 2.2)
    c.draw_line([(lx - 18, ly - 15), (lx, ly - 29)], (0.28, 0.26, 0.23, 0.45), 2.0)
    # snow/wax drips and grime on post
    for _ in range(4):
        sx = px + rng.uniform(-6, 6)
        sy = rng.uniform(90, base_y - 40)
        c.draw_line([(sx, sy), (sx + rng.uniform(-1, 1), sy + rng.uniform(10, 24))], (0.05, 0.04, 0.03, 0.35), 2.0)
    out = finish_sprite(c, seed + 5, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 15.0, "category": "camp",
            "light": {"x": round(lx - W / 2, 1), "y": round(ly + 10 - base_y, 1), "energy": 0.78, "scale": 1.42,
                      "color": (1.0, 0.72, 0.40)},
            "fx": None, "lantern_pos": (round(lx - W / 2, 1), round(ly + 10 - base_y, 1))}


def _tricolor_texture() -> np.ndarray:
    base = material("canvas", 512).copy()
    h, w = base.shape[:2]
    tri = base.copy()
    # fade grime multiplied over the cloth
    grime = 0.72 + 0.36 * noise2d(w, h, 70, 4, 777)[..., None]
    tri *= grime
    # vertical bands: blue hoist, dirty white centre, faded red fly
    cols = [(0.16, 0.23, 0.33), (0.70, 0.66, 0.56), (0.45, 0.16, 0.125)]
    for i, c_ in enumerate(cols):
        x0 = int(w * i / 3)
        x1 = int(w * (i + 1) / 3)
        tri[:, x0:x1, :] = clamp01(base[:, x0:x1, :] * 1.45 * np.asarray(c_, dtype=np.float32) * (0.80 + 0.34 * grime[:, x0:x1, :]))
    # seams
    for i in (1, 2):
        x = int(w * i / 3)
        tri[:, max(0, x - 1):x + 2, :] *= 0.66
    # soot at the fly and hoist corners
    return clamp01(tri)


def make_flag(name="flag_french", W=190, H=470, seed=760):
    c = Canvas(W, H, 2)
    base_y = H - 14
    rng = random.Random(seed)
    px = 50
    contact_shadow(c, px + 18, base_y - 4, 44, 12.0, alpha=0.48, blur=8.0)
    # base stones / sandbags
    for k in range(4):
        bx = px + rng.uniform(-22, 24)
        by = base_y - 5 + rng.uniform(-3, 2)
        blob = organic_blob_points(bx, by, rng.uniform(12, 20), rng.uniform(7, 10), 9, rng, 0.18)
        tex_poly(c, material("rock"), blob, uv_scale=(0.12, 0.12), uv_offset=(rng.random(), rng.random()), brightness=0.70)
        c.draw_line(blob[-3:], (0.015, 0.014, 0.012, 0.8), 2.4)
    # pole
    draw_beam(c, (px, base_y - 30), (px + 2, 26), 13, seed + 1, mat="wood", brightness=0.84, shadow=True)
    # gold finial: eagle-ish diamond spearhead
    fy = 18
    c.draw_polygon([(px + 2, fy - 14), (px + 12, fy + 2), (px + 2, fy + 22), (px - 8, fy + 2)],
                   fill=(0.46, 0.36, 0.15, 1.0))
    c.draw_polygon([(px + 2, fy - 12), (px + 8, fy + 2), (px + 2, fy + 10)], fill=(0.72, 0.57, 0.25, 0.8))
    c.draw_line([(px - 7, fy - 4), (px - 16, fy - 12), (px - 22, fy - 10)], (0.42, 0.33, 0.15, 0.95), 4.0)
    c.draw_line([(px + 10, fy - 2), (px + 19, fy - 12)], (0.42, 0.33, 0.15, 0.95), 3.6)
    # flag cloth
    cloth = [(px + 7, 52), (px + 36, 45), (px + 64, 50), (px + 96, 36), (px + 111, 46), (px + 101, 62),
             (px + 117, 74), (px + 97, 88), (px + 110, 104), (px + 89, 115), (px + 100, 132), (px + 78, 138),
             (px + 91, 157), (px + 66, 151), (px + 72, 168), (px + 50, 156), (px + 28, 164), (px + 8, 168)]
    tri_tex = _tricolor_texture()
    m = tex_poly(c, tri_tex, cloth, uv_scale=(0.92, 0.78), uv_offset=(0.02, 0.06), brightness=1.0)
    # folds: subtle dark valleys and warm crests
    for i, pts in enumerate(([(px + 16, 56), (px + 30, 100), (px + 20, 160)],
                             [(px + 44, 54), (px + 62, 104), (px + 48, 158)],
                             [(px + 76, 48), (px + 90, 96), (px + 74, 148)])):
        c.draw_line(pts, (0.03, 0.03, 0.035, 0.34), 5.0)
        c.draw_line([(p[0] + 4, p[1]) for p in pts], (0.72, 0.65, 0.50, 0.16), 2.4)
    # hoist rings/ties
    for yy in (60, 92, 124, 156):
        c.draw_ellipse(px + 8, yy, 4.0, 3.0, outline=(0.30, 0.26, 0.18, 0.9), width=2.4)
        c.draw_line([(px + 4, yy), (px + 11, yy)], (0.28, 0.24, 0.16, 0.85), 2.4)
    c.draw_line(cloth[:3], (0.66, 0.6, 0.48, 0.28), 2.6)
    c.draw_line(cloth[14:], (0.03, 0.028, 0.025, 0.72), 2.8)
    # tattered fly fray
    for _ in range(16):
        idx = rng.randrange(len(cloth))
        p = cloth[idx]
        if p[0] < px + 70:
            continue
        c.draw_line([p, (p[0] + rng.uniform(-4, 9), p[1] + rng.uniform(4, 12))],
                    (0.30, 0.17, 0.12, 0.65), 2.0)
    out = finish_sprite(c, seed + 9, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 12.0, "category": "camp"}


def make_well(name="well", W=250, H=330, seed=780):
    c = Canvas(W, H, 2)
    base_y = H - 14
    cx = W * 0.5
    rng = random.Random(seed)
    contact_shadow(c, cx, base_y - 6, W * 0.36, 17.0, alpha=0.52, blur=10.0)
    # stone drum
    rx, ry = W * 0.30, H * 0.07
    y_top = H * 0.56
    y_bot = base_y - 12
    body = [(cx - rx, y_top), (cx - rx * 0.97, y_bot), (cx - rx * 0.45, y_bot + 10), (cx + rx * 0.45, y_bot + 10),
            (cx + rx * 0.97, y_bot), (cx + rx, y_top), (cx, y_top + ry)]
    tex_poly(c, material("stone"), body, uv_scale=(W / 220.0, (y_bot - y_top) / 150.0), uv_offset=(0.2, 0.25),
             brightness=0.95, tint=(0.95, 0.93, 0.88))
    bm = c.mask_poly(body)
    c.multiply(c.gradient_mask(cx, y_top, cx + rx, y_bot + 10, axis="h", start=0.0, end=1.0) * bm, (0.46, 0.44, 0.41), 0.86)
    c.add(c.gradient_mask(cx - rx, y_top, cx, y_bot, axis="h", start=1.0, end=0.0) * bm, (0.12, 0.10, 0.08), 0.75)
    c.multiply(c.gradient_mask(cx, y_top + 30, cx + rx, y_bot + 8, axis="v", start=0.0, end=1.0) * bm, (0.60, 0.57, 0.52), 0.8)
    # moss at the foot
    nm = noise2d(c.pw, c.ph, 22 * 2, 3, seed + 3)
    ym = np.clip((np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / 2 - (y_bot - 46)) / 50.0, 0, 1)
    mm = clamp01((nm - 0.52) * 2.2) * bm * ym * 0.75
    c.arr[..., :3] = blend(c.arr[..., :3], np.asarray([0.15, 0.20, 0.09], dtype=np.float32)[None, None, :], clamp01(mm))
    c.draw_line([(cx - rx, y_top), (cx - rx * 0.97, y_bot)], (0.03, 0.028, 0.024, 0.82), 3.2)
    c.draw_line([(cx + rx, y_top), (cx + rx * 0.97, y_bot)], (0.02, 0.018, 0.016, 0.86), 3.6)
    # rim and dark water
    c.draw_ellipse(cx, y_top, rx + 6, ry + 4, fill=(0.12, 0.11, 0.095, 1.0))
    rim_m = c.mask_ellipse(cx, y_top - 1, rx, ry)
    c.paint_mask(rim_m, (0.20, 0.19, 0.17), 1.0)
    c.draw_ellipse(cx, y_top - 1, rx, ry, outline=(0.030, 0.028, 0.024, 0.9), width=4.0)
    hole_m = c.mask_ellipse(cx, y_top + 1, rx * 0.80, ry * 0.70)
    c.paint_mask(hole_m, (0.018, 0.024, 0.028), 1.0)
    c.paint_mask(c.mask_ellipse(cx - rx * 0.16, y_top + 1, rx * 0.34, ry * 0.26, blur=5.0) * hole_m,
                 (0.12, 0.14, 0.145), 0.42)
    c.add(c.gradient_mask(cx - rx, y_top - ry, cx + rx, y_top + ry, axis="h", start=1.0, end=0.0) * rim_m,
          (0.12, 0.10, 0.08), 0.85)
    # wooden superstructure
    draw_beam(c, (cx - rx + 4, y_top - 4), (cx - rx + 8, H * 0.16), 14, seed + 1, mat="wood", brightness=0.82, shadow=True)
    draw_beam(c, (cx + rx - 4, y_top - 2), (cx + rx - 8, H * 0.16), 14, seed + 2, mat="wood", brightness=0.70, shadow=True)
    draw_beam(c, (cx - rx * 0.86, H * 0.28), (cx + rx * 0.86, H * 0.28), 11, seed + 3, mat="wood", brightness=0.80, shadow=True)
    # little shingle roof
    ridge_y = H * 0.045
    eave_y = H * 0.20
    roof_l = [(cx - rx - 44, eave_y), (cx, ridge_y), (cx, ridge_y + 16), (cx - rx - 20, eave_y + 18)]
    roof_r = [(cx, ridge_y), (cx + rx + 44, eave_y), (cx + rx + 20, eave_y + 18), (cx, ridge_y + 16)]
    tex_poly(c, material("clay"), roof_l, uv_scale=(0.64, 0.28), uv_offset=(0.1, 0.2), brightness=0.90, tint=(0.82, 0.78, 0.72))
    tex_poly(c, material("clay"), roof_r, uv_scale=(0.64, 0.28), uv_offset=(0.5, 0.3), brightness=0.74, tint=(0.82, 0.78, 0.72))
    c.draw_line([(cx - rx - 46, eave_y + 2), (cx, ridge_y), (cx + rx + 46, eave_y + 2)], (0.03, 0.028, 0.025, 0.85), 4.2)
    c.draw_line([(cx - rx - 30, eave_y + 14), (cx + rx + 30, eave_y + 14)], (0.03, 0.026, 0.022, 0.72), 4.0)
    c.draw_line([(cx - rx - 20, eave_y + 18), (cx, ridge_y + 16), (cx + rx + 20, eave_y + 18)], (0.07, 0.06, 0.05, 0.75), 5.0)
    # rope and bucket
    c.draw_line([(cx - 6, H * 0.29), (cx - 6, H * 0.43)], (0.40, 0.33, 0.21, 0.9), 3.0)
    c.draw_line([(cx - 20, H * 0.43), (cx - 6, H * 0.38), (cx + 12, H * 0.43)], (0.10, 0.075, 0.05, 0.9), 3.0)
    c.draw_polygon([(cx - 20, H * 0.43), (cx + 12, H * 0.43), (cx + 8, H * 0.52), (cx - 15, H * 0.52)],
                   fill=(0.16, 0.125, 0.085, 1.0))
    c.draw_ellipse(cx - 4, H * 0.43, 16, 4.5, fill=(0.055, 0.045, 0.035, 1.0))
    c.draw_line([(cx - 20, H * 0.455), (cx + 12, H * 0.455)], (0.035, 0.034, 0.034, 0.9), 3.6)
    c.draw_line([(cx - 17, H * 0.485), (cx + 9, H * 0.485)], (0.035, 0.034, 0.034, 0.9), 3.2)
    c.draw_line([(cx - 19, H * 0.435), (cx - 14, H * 0.518)], (0.44, 0.36, 0.24, 0.30), 2.0)
    out = finish_sprite(c, seed + 11, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": round(rx * 0.86, 1), "category": "camp"}


def make_signpost(name="signpost", W=170, H=280, seed=800):
    c = Canvas(W, H, 2)
    base_y = H - 12
    px = W * 0.46
    rng = random.Random(seed)
    contact_shadow(c, px, base_y - 3, 34, 10.0, alpha=0.48, blur=7.0)
    for k in range(2):
        bx = px + rng.uniform(-12, 18)
        blob = organic_blob_points(bx, base_y - 5, rng.uniform(13, 18), rng.uniform(7, 10), 9, rng, 0.16)
        tex_poly(c, material("rock"), blob, uv_scale=(0.12, 0.12), uv_offset=(rng.random(), rng.random()), brightness=0.68)
    draw_beam(c, (px, base_y - 18), (px - 4, 30), 15, seed + 1, mat="wood", brightness=0.82, shadow=True)
    # arrow boards
    boards = [
        (((px - 63, 74), (px + 58, 68), (px + 78, 84), (px + 58, 100), (px - 63, 102), (px - 62, 88)), "LEIPZIG", -0.03),
        (((px - 44, 128), (px + 70, 122), (px + 70, 154), (px + 44, 160), (px - 44, 158)), "NORD", 0.02),
    ]
    for bi, (pts, label, tilt) in enumerate(boards):
        pts = list(pts)
        pts2 = [(x + 4, y + 5) for x, y in pts]
        c.draw_polygon(pts2, fill=(0.02, 0.018, 0.015, 0.45))
        tex_poly(c, material("planks"), pts, uv_scale=(1.25, 0.24), uv_offset=(0.17 + bi * 0.3, 0.25), brightness=0.94,
                 tint=(0.96, 0.89, 0.77))
        c.draw_line(pts + [pts[0]], (0.035, 0.028, 0.022, 0.82), 3.0)
        c.draw_line([pts[0], pts[1]], (0.50, 0.43, 0.32, 0.32), 2.2)
        stencil(c, label, (pts[0][0] + pts[2][0]) * 0.5, (pts[0][1] + pts[2][1]) * 0.5 + 1, 22, color=(0.66, 0.61, 0.50),
                alpha=150, seed=seed + 20 + bi)
        # nails
        c.draw_ellipse(px - 2, (pts[0][1] + pts[4][1]) * 0.5 - 1, 2.4, 2.4, fill=(0.06, 0.055, 0.05, 0.9))
    out = finish_sprite(c, seed + 5, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 11.0, "category": "camp"}


def make_grave(name, kind="cross", W=110, H=160, seed=820):
    c = Canvas(W, H, 2)
    base_y = H - 10
    rng = random.Random(seed)
    contact_shadow(c, W * 0.5 + 4, base_y - 4, W * 0.28, 10.0, alpha=0.45, blur=7.0)
    if kind == "cross":
        # mound
        blob = organic_blob_points(W * 0.5, base_y - 8, W * 0.36, H * 0.055, 14, rng, 0.10)
        tex_poly(c, material("canvas"), blob, uv_scale=(0.25, 0.2),
                 uv_offset=(rng.random(), 0.1), brightness=0.44, tint=(0.86, 0.80, 0.66))
        c.draw_line(blob[-4:], (0.03, 0.026, 0.022, 0.6), 2.4)
        lean = rng.uniform(-4, 4)
        draw_beam(c, (W * 0.5 + lean, base_y - 8), (W * 0.5 + lean * 0.4, H * 0.14), 12, seed + 1, mat="wood", brightness=0.76, shadow=True)
        draw_beam(c, (W * 0.5 - 27 + lean * 0.7, H * 0.32), (W * 0.5 + 30 + lean * 0.7, H * 0.30), 11, seed + 2, mat="wood", brightness=0.74, shadow=True)
        # rope binding
        c.draw_line([(W * 0.5 - 8, H * 0.315), (W * 0.5 + 8, H * 0.335)], (0.40, 0.33, 0.21, 0.9), 4.0)
        c.draw_line([(W * 0.5 - 8, H * 0.34), (W * 0.5 + 8, H * 0.357)], (0.40, 0.33, 0.21, 0.85), 3.4)
        # moss
        c.add(c.mask_ellipse(W * 0.5, base_y - 10, W * 0.28, H * 0.04, blur=4.0), (0.12, 0.16, 0.08), 0.35)
    else:
        # stone marker, rounded top, moss and lichen
        w_, h_ = W * 0.56, H * 0.66
        x0, x1 = W * 0.5 - w_ * 0.5, W * 0.5 + w_ * 0.5
        y0, y1 = base_y - h_, base_y - 6
        top = [(W * 0.5 - w_ * 0.34, y0), (W * 0.5, y0 - H * 0.10), (W * 0.5 + w_ * 0.34, y0)]
        pts = [(x0, y1), (x0, y0)] + top + [(x1, y0), (x1 - 2, y1), (W * 0.5, y1 + 6)]
        tex_poly(c, material("stone"), pts, uv_scale=(0.4, 0.55), uv_offset=(rng.random(), rng.random()), brightness=0.84,
                 tint=(0.88, 0.87, 0.84))
        sm = c.mask_poly(pts)
        c.multiply(c.gradient_mask(x0, y0, x1, y1, axis="h", start=0.0, end=1.0) * sm, (0.48, 0.46, 0.43), 0.8)
        c.add(c.gradient_mask(x0, y0, x1, y1, axis="h", start=1.0, end=0.0) * sm, (0.12, 0.10, 0.08), 0.65)
        c.draw_line(pts + [pts[0]], (0.035, 0.03, 0.025, 0.78), 2.6)
        # carved cross
        c.draw_line([(W * 0.5, H * 0.34), (W * 0.5, H * 0.60)], (0.055, 0.05, 0.045, 0.72), 6.0)
        c.draw_line([(W * 0.5 - 16, H * 0.42), (W * 0.5 + 16, H * 0.41)], (0.055, 0.05, 0.045, 0.72), 5.0)
        c.draw_line([(W * 0.5 + 2.5, H * 0.34), (W * 0.5 + 2.5, H * 0.60)], (0.50, 0.46, 0.40, 0.30), 1.8)
        nm = noise2d(c.pw, c.ph, 12 * c.s, 3, seed + 4)
        mm = clamp01((nm - 0.5) * 2.4) * sm * 0.8
        c.arr[..., :3] = blend(c.arr[..., :3], np.asarray([0.15, 0.20, 0.09], dtype=np.float32)[None, None, :], clamp01(mm))
        # dead leaves at base
        for _ in range(5):
            lx, ly = W * 0.5 + rng.uniform(-34, 34), base_y - rng.uniform(2, 10)
            c.draw_ellipse(lx, ly, rng.uniform(3, 6), rng.uniform(1.5, 3), fill=rng.choice(
                [(0.30, 0.23, 0.11, 0.7), (0.36, 0.28, 0.13, 0.6), (0.22, 0.16, 0.09, 0.7)]))
    out = finish_sprite(c, seed + 9, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": round(W * 0.2, 1) if kind != "mound" else 0.0,
            "category": "camp"}


def make_grave_mound(name="grave_mound", W=150, H=78, seed=840):
    c = Canvas(W, H, 2)
    base_y = H - 8
    rng = random.Random(seed)
    blob = organic_blob_points(W * 0.5, base_y - 16, W * 0.40, H * 0.26, 18, rng, 0.10)
    contact_shadow(c, W * 0.5 + 5, base_y - 6, W * 0.42, 9.0, alpha=0.42, blur=7.0)
    tex_poly(c, material("canvas"), blob, uv_scale=(W / 140.0, H / 100.0), uv_offset=(rng.random(), 0.4),
             brightness=0.46, tint=(0.86, 0.80, 0.66))
    bm = c.mask_poly(blob)
    c.add(c.gradient_mask(W * 0.1, H * 0.2, W * 0.9, H * 0.5, axis="v", start=1.0, end=0.0) * bm, (0.11, 0.09, 0.06), 0.7)
    c.multiply(c.gradient_mask(W * 0.1, H * 0.3, W * 0.9, base_y, axis="v", start=0.0, end=1.0) * bm, (0.45, 0.42, 0.37), 0.75)
    # grass/weeds at the edges
    for _ in range(22):
        gx = W * 0.5 + rng.uniform(-W * 0.30, W * 0.30)
        gy = base_y - 16 + rng.uniform(-6, 6)
        c.draw_line([(gx, gy), (gx + rng.uniform(-4, 4), gy - rng.uniform(7, 16))],
                    rng.choice([(0.20, 0.23, 0.11, 0.7), (0.27, 0.24, 0.12, 0.6)]), 2.0)
    c.draw_line(blob[:4], (0.45, 0.38, 0.25, 0.25), 2.0)
    out = finish_sprite(c, seed + 3, grain=0.018, darken=0.98, silhouette_rim=0.35)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 0.0, "category": "camp"}


def make_cannonballs(name="cannonballs", W=130, H=110, seed=860):
    c = Canvas(W, H, 2)
    base_y = H - 10
    r = 17.0
    contact_shadow(c, W * 0.5, base_y - 5, W * 0.33, 9.0, alpha=0.5, blur=7.0)
    positions = [(W * 0.5 - 1.1 * r, base_y - r - 3), (W * 0.5, base_y - r - 3), (W * 0.5 + 1.1 * r, base_y - r - 3),
                 (W * 0.5 - 0.55 * r, base_y - r * 2.65), (W * 0.5 + 0.55 * r, base_y - r * 2.65),
                 (W * 0.5, base_y - r * 4.2)]
    for i, (sx, sy) in enumerate(positions):
        c.draw_ellipse(sx, sy + 4, r * 1.05, r * 0.95, fill=(0.015, 0.014, 0.013, 0.6))
        # base iron sphere
        c.draw_ellipse(sx, sy, r, r * 0.97, fill=(0.045, 0.047, 0.052, 1.0))
        c.draw_ellipse(sx - r * 0.26, sy - r * 0.28, r * 0.58, r * 0.52, fill=(0.12, 0.125, 0.135, 1.0))
        c.draw_ellipse(sx - r * 0.40, sy - r * 0.42, r * 0.22, r * 0.18, fill=(0.42, 0.41, 0.38, 0.7))
        c.draw_ellipse(sx - r * 0.48, sy - r * 0.50, r * 0.09, r * 0.07, fill=(0.72, 0.68, 0.58, 0.7))
        arc(c, sx, sy, r * 0.96, r * 0.93, 25, 155, (0.015, 0.015, 0.017, 0.8), 3.0)
        # rust streak
        c.draw_line([(sx + r * 0.25, sy - r * 0.25), (sx + r * 0.42, sy + r * 0.38)], (0.24, 0.11, 0.055, 0.4), 3.0)
    out = finish_sprite(c, seed + 1, grain=0.018, darken=0.98, silhouette_rim=0.4)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 28.0, "category": "camp"}


def make_woodpile(name="woodpile", W=190, H=140, seed=880):
    c = Canvas(W, H, 2)
    base_y = H - 10
    rng = random.Random(seed)
    contact_shadow(c, W * 0.5, base_y - 4, W * 0.42, 10.0, alpha=0.48, blur=7.0)
    for row in range(3):
        y = base_y - 22 - row * 25
        n = 4
        for col in range(n):
            x = W * 0.5 + (col - (n - 1) / 2) * 37 + (row % 2) * 14 + rng.uniform(-3, 3)
            # log end facing viewer: rough circle with bark ring
            rr = 19 + rng.uniform(-2, 2)
            c.draw_ellipse(x + 3, y + 4, rr, rr * 0.82, fill=(0.015, 0.013, 0.011, 0.5))
            c.draw_ellipse(x, y, rr, rr * 0.82, fill=(0.17, 0.135, 0.09, 1.0))
            c.draw_ellipse(x, y, rr * 0.82, rr * 0.66, fill=(0.32, 0.25, 0.155, 1.0))
            for k in range(1, 4):
                c.draw_ellipse(x, y, rr * 0.82 * k / 4, rr * 0.66 * k / 4, outline=(0.13, 0.095, 0.055, 0.6), width=1.8)
            c.draw_ellipse(x, y, rr, rr * 0.82, outline=(0.05, 0.038, 0.028, 0.92), width=3.4)
            c.draw_ellipse(x - rr * 0.3, y - rr * 0.35, rr * 0.45, rr * 0.30, fill=(0.45, 0.37, 0.24, 0.35))
            # snow/lichen
            if rng.random() < 0.4:
                c.draw_ellipse(x + 4, y - rr * 0.4, rng.uniform(5, 9), 3.0, fill=(0.48, 0.47, 0.42, 0.5))
    out = finish_sprite(c, seed + 2, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.68, 1), round(H * 0.3, 1)),
            "category": "camp"}


CAMP_BUILDERS = [
    ("crate_a", lambda: make_crate("crate_a", 132, 132, 601)),
    ("crate_b", lambda: make_crate("crate_b", 126, 128, 602, marking="")),
    ("crate_stack", lambda: make_crate("crate_stack", 226, 224, 603, stack=True)),
    ("barrel_a", lambda: make_barrel("barrel_a", 124, 172, 611)),
    ("barrel_b", lambda: make_barrel("barrel_b", 112, 158, 612)),
    ("sack_single", lambda: make_sack("sack_single", 126, 112, 621)),
    ("sack_pile", lambda: make_sack("sack_pile", 178, 140, 622, pile=True)),
    ("tent_a", lambda: make_tent("tent_a", 350, 286, 631, "a")),
    ("tent_b", lambda: make_tent("tent_b", 304, 254, 632, "b")),
    ("campfire", make_campfire),
    ("brazier", make_brazier),
    ("lantern_post", make_lantern_post),
    ("flag_french", make_flag),
    ("well", make_well),
    ("signpost", make_signpost),
    ("grave_cross_a", lambda: make_grave("grave_cross_a", "cross", 110, 160, 821)),
    ("grave_cross_b", lambda: make_grave("grave_cross_b", "cross", 100, 150, 822)),
    ("grave_stone_a", lambda: make_grave("grave_stone_a", "stone", 112, 160, 823)),
    ("grave_stone_b", lambda: make_grave("grave_stone_b", "stone", 100, 146, 824)),
    ("grave_mound", make_grave_mound),
    ("cannonballs", make_cannonballs),
    ("woodpile", make_woodpile),
]


def draw_wheel(c: Canvas, cx, cy, R, seed, *, dim=1.0, squash=0.98, spokes=10):
    """A painted spoked artillery/cart wheel (near-circular 3/4 view)."""
    rng = random.Random(seed)
    ry = R * squash
    # wooden felloe disk
    c.draw_ellipse(cx + R * 0.06, cy + R * 0.05, R * 1.02, ry * 1.02, fill=(0.015, 0.013, 0.011, 0.45))
    c.draw_ellipse(cx, cy, R, ry, fill=(0.065, 0.052, 0.038, 1.0))
    inner_m = c.mask_ellipse(cx, cy, R * 0.84, ry * 0.84)
    tex_mask(c, material("wood"), inner_m, cx - R, cy - ry, cx + R, cy + ry,
             uv_scale=(R / 110.0, ry / 150.0), uv_offset=(rng.random(), rng.random()), brightness=0.86 * dim,
             tint=(0.98, 0.89, 0.76))
    # green-brown painted felloe pigment
    c.arr[..., :3] = blend(c.arr[..., :3], c.arr[..., :3] * np.asarray([0.72, 0.78, 0.62], dtype=np.float32), inner_m[..., None] * 0.35)
    # iron tyre
    c.draw_ellipse(cx, cy, R, ry, outline=(0.032, 0.033, 0.036, 0.98), width=max(4.0, R * 0.13))
    arc(c, cx, cy, R * 0.97, ry * 0.97, 185, 275, (0.32, 0.31, 0.29, 0.42 * dim), max(1.6, R * 0.035))
    arc(c, cx, cy, R * 0.97, ry * 0.97, 15, 150, (0.01, 0.01, 0.012, 0.55), max(2.0, R * 0.045))
    # spokes
    for k in range(spokes):
        a = 2 * math.pi * k / spokes + rng.uniform(-0.03, 0.03)
        p0 = (cx + math.cos(a) * R * 0.22, cy + math.sin(a) * ry * 0.22)
        p1 = (cx + math.cos(a) * R * 0.81, cy + math.sin(a) * ry * 0.81)
        c.draw_line([(p0[0] + 2.0, p0[1] + 2.5), (p1[0] + 2.0, p1[1] + 2.5)], (0.02, 0.017, 0.014, 0.55), max(4.5, R * 0.085))
        c.draw_line([p0, p1], (0.245 * dim, 0.19 * dim, 0.125 * dim, 1.0), max(4.2, R * 0.075))
        c.draw_line([(p0[0] - 3.6, p0[1] - 2.4), (p1[0] - 3.6, p1[1] - 2.4)], (0.50 * dim, 0.40 * dim, 0.27 * dim, 0.42),
                    max(1.2, R * 0.022))
    # hub
    c.draw_ellipse(cx, cy, R * 0.25, ry * 0.25, fill=(0.08, 0.062, 0.043, 1.0))
    c.draw_ellipse(cx - R * 0.03, cy - ry * 0.04, R * 0.19, ry * 0.19, fill=(0.19, 0.145, 0.095, 1.0))
    c.draw_ellipse(cx, cy, R * 0.11, ry * 0.11, fill=(0.045, 0.045, 0.047, 1.0))
    c.draw_ellipse(cx - R * 0.04, cy - ry * 0.045, R * 0.055, ry * 0.055, fill=(0.36, 0.34, 0.30, 0.6))
    c.draw_ellipse(cx, cy, R * 0.25, ry * 0.25, outline=(0.025, 0.02, 0.015, 0.9), width=max(2.4, R * 0.045))


def make_cannon(name="cannon", W=370, H=246, seed=900, facing="right"):
    c = Canvas(W, H, 2)
    base_y = H - 14
    rng = random.Random(seed)
    contact_shadow(c, W * 0.44, base_y - 6, W * 0.39, 18.0, alpha=0.55, blur=11.0)
    # trail (carriage tail) extending to the left
    draw_beam(c, (122, 156), (28, base_y - 30), 26, seed + 1, mat="wood", brightness=0.74, shadow=True)
    draw_beam(c, (136, 184), (42, base_y - 10), 16, seed + 2, mat="wood", brightness=0.66, shadow=True)
    # iron shoe at trail end
    c.draw_polygon([(18, base_y - 34), (44, base_y - 44), (54, base_y - 24), (26, base_y - 14)],
                   fill=(0.045, 0.045, 0.048, 0.96))
    c.draw_line([(22, base_y - 32), (42, base_y - 40)], (0.32, 0.30, 0.27, 0.5), 2.2)
    # far wheel
    draw_wheel(c, 176, 172, 45, seed + 3, dim=0.66)
    # carriage cheeks
    cheek1 = [(118, 128), (196, 118), (206, 164), (148, 192), (100, 180)]
    tex_poly(c, material("wood"), cheek1, uv_scale=(0.55, 0.42), uv_offset=(0.2, 0.3), brightness=0.82, tint=(0.95, 0.87, 0.74))
    c.draw_line(cheek1 + [cheek1[0]], (0.025, 0.02, 0.015, 0.88), 3.2)
    c.draw_line([(122, 136), (190, 126)], (0.46, 0.38, 0.26, 0.38), 2.6)
    for bx, by in ((132, 158), (166, 146), (186, 160)):
        c.draw_ellipse(bx, by, 3.0, 3.0, fill=(0.045, 0.045, 0.047, 0.95))
        c.draw_ellipse(bx - 0.8, by - 0.8, 1.2, 1.2, fill=(0.34, 0.32, 0.29, 0.65))
    # barrel (pointing up-right)
    B = (160, 112)
    M = (306, 76)
    dx, dy = M[0] - B[0], M[1] - B[1]
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    hw_b, hw_m = 29.0, 19.0
    barrel_poly = [(B[0] + nx * hw_b, B[1] + ny * hw_b), (M[0] + nx * hw_m, M[1] + ny * hw_m),
                   (M[0] - nx * hw_m, M[1] - ny * hw_m), (B[0] - nx * hw_b, B[1] - ny * hw_b)]
    tex_poly(c, material("iron"), barrel_poly, uv_scale=(0.8, 0.35), uv_offset=(0.3, 0.2), brightness=1.35,
             tint=(0.95, 0.92, 0.86))
    # cylindrical shading: lit top side, dark lower side
    c.add(c.gradient_mask(B[0], B[1] - hw_b, M[0], M[1] + hw_b, axis="v", start=1.0, end=0.0) * 0.0, (0, 0, 0), 0.0)
    top_edge = [(B[0] + nx * hw_b, B[1] + ny * hw_b), (M[0] + nx * hw_m, M[1] + ny * hw_m)]
    bot_edge = [(B[0] - nx * hw_b, B[1] - ny * hw_b), (M[0] - nx * hw_m, M[1] - ny * hw_m)]
    c.draw_line([(top_edge[0][0] - 2, top_edge[0][1] + 7), (top_edge[1][0] - 2, top_edge[1][1] + 7)],
                (0.46, 0.42, 0.34, 0.55), 6.0)
    c.draw_line([(bot_edge[0][0] + 2, bot_edge[0][1] + 2), (bot_edge[1][0] + 2, bot_edge[1][1] + 2)],
                (0.01, 0.01, 0.012, 0.65), max(8.0, hw_b * 0.38))
    c.draw_line([bot_edge[0], bot_edge[1]], (0.018, 0.018, 0.02, 0.95), 4.0)
    c.draw_line([top_edge[0], top_edge[1]], (0.036, 0.036, 0.038, 0.95), 4.4)
    # raised bands / rings on the tube
    for t in (0.14, 0.34, 0.52, 0.72, 0.94):
        cx = lerp(B[0], M[0], t)
        cy = lerp(B[1], M[1], t)
        hw = lerp(hw_b, hw_m, t)
        p0 = (cx + nx * hw, cy + ny * hw)
        p1 = (cx - nx * hw, cy - ny * hw)
        c.draw_line([p0, p1], (0.018, 0.018, 0.02, 0.96), 8.0)
        c.draw_line([(p0[0] - dx / ln * 2.6, p0[1] - dy / ln * 2.6), (p1[0] - dx / ln * 2.6, p1[1] - dy / ln * 2.6)],
                    (0.48, 0.43, 0.34, 0.55), 2.4)
        # rivets
        for k in (0.28, 0.5, 0.72):
            rx_ = lerp(p0[0], p1[0], k)
            ry_ = lerp(p0[1], p1[1], k)
            c.draw_ellipse(rx_, ry_, 2.0, 2.0, fill=(0.27, 0.26, 0.24, 0.75))
    # muzzle opening and ring
    c.draw_ellipse(M[0] - dx / ln * 2, M[1] - dy / ln * 2, 12.0, hw_m * 1.02, fill=(0.075, 0.072, 0.068, 1.0))
    c.draw_ellipse(M[0] - dx / ln * 6, M[1] - dy / ln * 6, 7.5, hw_m * 0.72, fill=(0.012, 0.012, 0.013, 1.0))
    c.draw_ellipse(M[0] - dx / ln * 1, M[1] - dy / ln * 1, 12.5, hw_m * 1.05, outline=(0.34, 0.32, 0.28, 0.62), width=2.6)
    # cascabel at the breech
    c.draw_ellipse(B[0] - dx / ln * 10, B[1] - dy / ln * 10, 12, 12, fill=(0.10, 0.09, 0.075, 1.0))
    c.draw_ellipse(B[0] - dx / ln * 10, B[1] - dy / ln * 10, 12, 12, outline=(0.02, 0.02, 0.022, 0.9), width=3.2)
    c.draw_ellipse(B[0] - dx / ln * 13, B[1] - dy / ln * 15, 5, 5, fill=(0.26, 0.24, 0.21, 0.6))
    # dolphins (lift handles)
    for k, off in enumerate((0.32, 0.58)):
        px = lerp(B[0], M[0], off)
        py = lerp(B[1], M[1], off) - lerp(hw_b, hw_m, off) - 2
        c.draw_line([(px - 12, py + 2), (px - 6, py - 10), (px + 4, py - 9), (px + 9, py + 1)],
                    (0.04, 0.04, 0.043, 0.95), 4.2)
        c.draw_line([(px - 8, py - 2), (px - 5, py - 8), (px + 2, py - 8)], (0.42, 0.38, 0.31, 0.55), 1.8)
    # near wheel
    draw_wheel(c, 122, 172, 56, seed + 5, dim=0.98)
    # touch-hole / linstock? skip. Add powder residue
    c.add(c.mask_ellipse(M[0] + 6, M[1] - 2, 20, 12, blur=8.0), (0.05, 0.045, 0.04), 0.35)
    out = finish_sprite(c, seed + 7, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.58, 1), round(H * 0.24, 1)),
            "category": "camp"}


def make_supply_cart(name="supply_cart", W=420, H=300, seed=920):
    c = Canvas(W, H, 2)
    base_y = H - 14
    rng = random.Random(seed)
    contact_shadow(c, W * 0.48, base_y - 8, W * 0.38, 20.0, alpha=0.55, blur=12.0)
    # shafts to the left
    draw_beam(c, (120, 142), (26, base_y - 34), 16, seed + 1, mat="wood", brightness=0.76, shadow=True)
    draw_beam(c, (120, 170), (34, base_y - 12), 14, seed + 2, mat="wood", brightness=0.68, shadow=True)
    # cargo on the bed (drawn before the near side panel)
    # crates: top faces & fronts
    def cargo_crate(x0, y0, x1, y1, th, sd):
        top = [(x0 + 8, y0 - th), (x1 + 8, y0 - th * 0.65), (x1 + 10, y1 - th * 0.2), (x0 + 6, y1 - th * 0.55)]
        front = [(x0 + 6, y1 - th * 0.55), (x1 + 10, y1 - th * 0.2), (x1 + 10, y1 + 38), (x0 + 6, y1 + 32)]
        tex_poly(c, material("planks"), top, uv_scale=(0.65, 0.20), uv_offset=(rng.random(), rng.random()), brightness=1.02,
                 tint=(0.95, 0.88, 0.77))
        tex_poly(c, rot90_tex(material("planks")), front, uv_scale=(0.62, 0.42), uv_offset=(rng.random(), rng.random()),
                 brightness=0.82, tint=(0.93, 0.86, 0.75))
        c.draw_line(top + [top[0]], (0.03, 0.025, 0.02, 0.85), 2.8)
        c.draw_line(front + [front[0]], (0.03, 0.025, 0.02, 0.85), 2.8)
        c.draw_line([top[3], front[3]], (0.03, 0.025, 0.02, 0.85), 2.6)
        c.draw_line([top[2], front[1]], (0.03, 0.025, 0.02, 0.85), 2.6)
        draw_beam(c, front[0], front[1], 7, sd, mat="wood", brightness=0.82, shadow=False)
    cargo_crate(128, 132, 196, 168, 20, seed + 3)
    cargo_crate(206, 142, 270, 176, 18, seed + 4)
    # sack on top
    _sack(c, 236, 128, 76, 54, seed + 8, tilt=-0.10, brightness=1.0)
    # barrel lying at the rear
    c.draw_ellipse(300, 152, 28, 22, fill=(0.11, 0.085, 0.06, 1.0))
    c.draw_ellipse(300, 152, 28, 22, outline=(0.36, 0.30, 0.22, 0.7), width=3.0)
    c.draw_ellipse(300, 152, 18, 14, outline=(0.05, 0.04, 0.03, 0.65), width=2.2)
    # near side panel of the cart
    side = [(98, 108), (322, 128), (324, 208), (102, 186)]
    tex_poly(c, rot90_tex(material("planks")), side, uv_scale=(0.95, 0.52), uv_offset=(0.21, 0.37), brightness=0.82,
             tint=(0.94, 0.86, 0.74))
    sm = c.mask_poly(side)
    c.add(c.gradient_mask(98, 108, 324, 208, axis="v", start=1.0, end=0.0) * sm, (0.10, 0.08, 0.055), 0.65)
    c.multiply(c.gradient_mask(98, 108, 324, 208, axis="v", start=0.0, end=1.0) * sm, (0.52, 0.49, 0.45), 0.72)
    # top rim beams
    draw_beam(c, (96, 106), (324, 127), 14, seed + 5, mat="wood", brightness=0.88, shadow=True)
    draw_beam(c, (100, 184), (324, 207), 13, seed + 6, mat="wood", brightness=0.78, shadow=True)
    for bx, by in ((104, 110), (212, 122), (320, 130)):
        draw_beam(c, (bx, by - 5), (bx + 2, by + 98), 11, seed + 7 + bx, mat="wood", brightness=0.80, shadow=True)
    c.draw_line(side + [side[0]], (0.03, 0.026, 0.02, 0.85), 3.2)
    # iron corner brackets
    for bx, by in ((108, 114), (318, 132), (106, 180), (318, 202)):
        c.draw_line([(bx - 9, by), (bx + 9, by)], (0.04, 0.04, 0.043, 0.92), 4.6)
        c.draw_ellipse(bx - 4, by, 1.8, 1.8, fill=(0.31, 0.30, 0.27, 0.7))
        c.draw_ellipse(bx + 4, by, 1.8, 1.8, fill=(0.31, 0.30, 0.27, 0.7))
    # support strut under the bed
    draw_beam(c, (150, 190), (188, 232), 14, seed + 21, mat="wood", brightness=0.74, shadow=True)
    draw_beam(c, (274, 208), (242, 236), 14, seed + 22, mat="wood", brightness=0.70, shadow=True)
    # near wheel
    draw_wheel(c, 204, 218, 62, seed + 30, dim=1.0)
    # small canvas tarp corner flapping over the side
    tarp = [(248, 132), (314, 136), (310, 182), (286, 196), (272, 170), (250, 176)]
    tex_poly(c, material("canvas"), tarp, uv_scale=(0.40, 0.26), uv_offset=(0.2, 0.1), brightness=0.80,
             tint=(0.78, 0.82, 0.84))
    c.draw_line(tarp + [tarp[0]], (0.04, 0.035, 0.03, 0.7), 2.4)
    out = finish_sprite(c, seed + 31, grain=0.018, darken=0.98, silhouette_rim=0.5)
    save_png(out, CAMP_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.60, 1), round(H * 0.30, 1)),
            "category": "camp"}


# =====================================================================
# Fortifications
# =====================================================================
def _bag(c: Canvas, cx, cy, w, h, seed):
    rng = random.Random(seed)
    n = 14
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x = math.cos(a) * w * 0.5 * (1 + rng.uniform(-0.06, 0.06))
        y = math.sin(a) * h * 0.5 * (1 + rng.uniform(-0.06, 0.06))
        # flatten top/bottom slightly
        if abs(y) > h * 0.38:
            y = math.copysign(h * 0.38 + (abs(y) - h * 0.38) * 0.55, y)
        pts.append((cx + x, cy + y))
    c.draw_polygon([(p[0] + 2, p[1] + 4) for p in pts], fill=(0.012, 0.011, 0.009, 0.45))
    tex_poly(c, material("canvas"), pts, uv_scale=(w / 150.0, h / 130.0), uv_offset=(rng.random(), rng.random()),
             brightness=rng.uniform(0.72, 0.88), tint=(0.95, 0.88, 0.72))
    bm = c.mask_poly(pts)
    c.add(c.gradient_mask(cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5, axis="v", start=1.0, end=0.0) * bm,
          (0.14, 0.115, 0.08), 0.85)
    c.multiply(c.gradient_mask(cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5, axis="v", start=0.0, end=1.0) * bm,
               (0.52, 0.49, 0.43), 0.82)
    c.multiply(c.gradient_mask(cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5, axis="h", start=0.0, end=1.0) * bm,
               (0.58, 0.56, 0.52), 0.75)
    # seam + tied ends
    c.draw_line([(cx - w * 0.40, cy - 1), (cx - w * 0.1, cy + 2), (cx + w * 0.16, cy - 1)], (0.05, 0.04, 0.03, 0.45), 2.2)
    for side in (-1, 1):
        ex = cx + side * w * 0.48
        c.draw_ellipse(ex, cy + 2, w * 0.07, h * 0.23, fill=(0.33, 0.275, 0.19, 1.0))
        c.draw_ellipse(ex, cy + 2, w * 0.07, h * 0.23, outline=(0.05, 0.04, 0.03, 0.8), width=2.4)
        c.draw_line([(ex - side * w * 0.04, cy - h * 0.20), (ex + side * w * 0.02, cy + h * 0.20)],
                    (0.10, 0.08, 0.05, 0.85), 3.2)
    # dirt at the base
    nm = noise2d(c.pw, c.ph, 9 * c.s, 2, seed + 4)
    ym = np.clip((np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / c.s - (cy + h * 0.10)) / (h * 0.30), 0, 1)
    c.multiply(clamp01((nm - 0.35) * 1.6) * bm * ym, (0.42, 0.38, 0.32), 0.55)
    c.draw_line(pts + [pts[0]], (0.035, 0.03, 0.025, 0.78), 2.8)


def make_sandbag_wall(name, W, H, seed, rows=3, cols=4, torn=False):
    c = Canvas(W, H, 2)
    base_y = H - 12
    rng = random.Random(seed)
    contact_shadow(c, W * 0.5, base_y - 9, W * 0.43, 15.0, alpha=0.52, blur=10.0)
    bw = W / (cols + 0.30) * 1.22
    bh = H * 0.205
    # draw from top row (back) to bottom row (front)
    for r in range(rows - 1, -1, -1):
        y = base_y - bh * 0.5 - r * bh * 0.66
        offset = (bw * 0.5) if (r % 2) else 0.0
        for k in range(cols + (1 if r % 2 else 0)):
            cx = W * 0.07 + bw * (k + 0.5) + offset - (bw * 0.25 if (r % 2) else 0)
            if cx - bw * 0.5 < W * 0.015 or cx + bw * 0.5 > W * 0.985:
                continue
            if torn and r == 1 and k == 0:
                # torn bag: flatter, ragged top
                _bag(c, cx, y + bh * 0.10, bw * 0.92, bh * 0.55, seed + 100 + r * 17 + k)
                c.draw_polygon([(cx - bw * 0.3, y - 3), (cx - bw * 0.05, y - bh * 0.26), (cx + bw * 0.13, y - bh * 0.06),
                                (cx + bw * 0.30, y - bh * 0.16), (cx + bw * 0.22, y + 4)], fill=(0.22, 0.18, 0.11, 0.9))
                continue
            _bag(c, cx + rng.uniform(-3, 3), y + rng.uniform(-2, 2), bw * rng.uniform(0.94, 1.05), bh * rng.uniform(0.92, 1.06),
                 seed + r * 17 + k)
    # a few spilled sand grains at the foot
    for _ in range(20):
        sx = W * 0.5 + rng.uniform(-W * 0.36, W * 0.36)
        sy = base_y - 4 + rng.uniform(-3, 5)
        c.draw_ellipse(sx, sy, rng.uniform(1.5, 4), rng.uniform(1.0, 2.2), fill=(0.33, 0.28, 0.18, rng.uniform(0.3, 0.6)))
    out = finish_sprite(c, seed + 9, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, FORT_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.78, 1), round(H * 0.23, 1)),
            "category": "fort"}


def make_cheval(name="cheval_de_frise", W=300, H=200, seed=950):
    c = Canvas(W, H, 2)
    base_y = H - 12
    rng = random.Random(seed)
    contact_shadow(c, W * 0.5, base_y - 18, W * 0.43, 15.0, alpha=0.48, blur=10.0)
    # long spine log
    draw_beam(c, (24, base_y - 30), (W - 18, base_y - 54), 19, seed + 1, mat="wood", brightness=0.72, shadow=True)
    # crossing sharpened stakes at three points, back to front
    for i, t in enumerate((0.22, 0.52, 0.80)):
        px = lerp(24, W - 18, t)
        py = lerp(base_y - 30, base_y - 54, t) - 4
        for side in (-1, 1):
            bx = px + side * 44
            by = base_y - 2 + (i % 2) * 5
            tx = px - side * 26
            ty = H * 0.14 + (i * 9)
            # wooden shaft
            draw_beam(c, (bx, by), (tx, ty), 12, seed + 10 + i * 2 + (side > 0), mat="wood", brightness=0.80 + side * 0.04,
                      shadow=True)
            # iron pointed tip
            dx, dy = tx - bx, ty - by
            ln = math.hypot(dx, dy)
            ux, uy = dx / ln, dy / ln
            nx, ny = -uy, ux
            base_tip = (tx, ty)
            tip = (tx + ux * 26, ty + uy * 26)
            c.draw_polygon([(base_tip[0] + nx * 7, base_tip[1] + ny * 7), tip,
                            (base_tip[0] - nx * 7, base_tip[1] - ny * 7)], fill=(0.075, 0.075, 0.08, 1.0))
            c.draw_line([(base_tip[0] + nx * 5, base_tip[1] + ny * 5), tip], (0.40, 0.38, 0.34, 0.55), 2.0)
            c.draw_line([(base_tip[0] - nx * 6, base_tip[1] - ny * 6), tip], (0.01, 0.01, 0.012, 0.8), 2.6)
            # lashing at the crossing
            c.draw_line([(px - 8, py - 2), (px + 8, py + 3)], (0.36, 0.30, 0.19, 0.92), 5.0)
            c.draw_line([(px - 8, py + 3), (px + 8, py + 8)], (0.30, 0.25, 0.16, 0.85), 4.0)
    out = finish_sprite(c, seed + 9, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, FORT_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.72, 1), round(H * 0.22, 1)),
            "category": "fort"}


def make_fence(name, W=310, H=166, seed=970, broken=False):
    c = Canvas(W, H, 2)
    base_y = H - 12
    rng = random.Random(seed)
    contact_shadow(c, W * 0.5, base_y - 5, W * 0.42, 10.0, alpha=0.42, blur=8.0)
    # rails (back first)
    rails = [(30, 92, W - 28, 86, 10.0, 0.82), (28, 126, W - 26, 122, 11.0, 0.76)]
    if broken:
        # upper rail ends in a splintered break near 62%
        bxx = W * 0.62
        draw_beam(c, (30, 92), (bxx, 89), 10, seed + 1, mat="wood", brightness=0.82, shadow=True)
        c.draw_polygon([(bxx, 85), (bxx + 23, 82), (bxx + 11, 89), (bxx + 20, 96), (bxx, 94)], fill=(0.32, 0.25, 0.16, 1.0))
        c.draw_polygon([(bxx + 2, 90), (bxx + 16, 88), (bxx + 9, 92)], fill=(0.09, 0.07, 0.05, 0.95))
        draw_beam(c, (bxx + 34, 95), (W - 28, 86), 9, seed + 2, mat="wood", brightness=0.70, shadow=True)
        # lower rail sags and snaps too
        draw_beam(c, (28, 126), (W * 0.48, 134), 11, seed + 3, mat="wood", brightness=0.76, shadow=True)
        draw_beam(c, (W * 0.52, 128), (W * 0.72, 142), 10, seed + 4, mat="wood", brightness=0.70, shadow=True)
        c.draw_polygon([(W * 0.72, 138), (W * 0.78, 128), (W * 0.77, 142), (W * 0.80, 148), (W * 0.72, 146)],
                       fill=(0.28, 0.22, 0.14, 1.0))
    else:
        for i, (x0, y0, x1, y1, wd, br) in enumerate(rails):
            draw_beam(c, (x0, y0), (x1, y1), wd, seed + 1 + i, mat="wood", brightness=br, shadow=True)
    # posts
    posts = [(18, 40), (W * 0.52, 44), (W - 22, 36)]
    for i, (px, top) in enumerate(posts):
        lean = rng.uniform(-3, 3) + (7 if broken and i == 2 else 0)
        draw_beam(c, (px, base_y - 6), (px + lean, top), 15, seed + 20 + i, mat="wood", brightness=0.86 - i * 0.05,
                  shadow=True)
        # weathered top
        c.draw_polygon([(px + lean - 8, top), (px + lean, top - 9), (px + lean + 8, top)], fill=(0.20, 0.15, 0.095, 1.0))
        c.draw_line([(px + lean - 6, top - 1), (px + lean, top - 7)], (0.46, 0.38, 0.26, 0.4), 2.0)
        # iron nail heads at rail joints
        for yy in (top + 38, top + 76):
            c.draw_ellipse(px + 2, yy, 2.2, 2.2, fill=(0.04, 0.04, 0.04, 0.9))
    # moss at the feet
    for px in (18, W * 0.52, W - 22):
        c.draw_ellipse(px + 2, base_y - 6, 17, 6, fill=(0.11, 0.155, 0.07, 0.45))
    out = finish_sprite(c, seed + 9, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, FORT_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_rect": (round(W * 0.82, 1), round(H * 0.13, 1)),
            "category": "fort"}


FORT_BUILDERS = [
    ("sandbag_wall_a", lambda: make_sandbag_wall("sandbag_wall_a", 320, 152, 941, rows=3, cols=4)),
    ("sandbag_wall_b", lambda: make_sandbag_wall("sandbag_wall_b", 270, 148, 942, rows=3, cols=3, torn=True)),
    ("cheval_de_frise", make_cheval),
    ("fence_a", lambda: make_fence("fence_a", 320, 168, 971, broken=False)),
    ("fence_broken", lambda: make_fence("fence_broken", 320, 168, 972, broken=True)),
    ("cannon", make_cannon),
    ("supply_cart", make_supply_cart),
]


def run_simple(builders, meta_key="props_meta.json", preview_name="props_sheet.png", only=None):
    meta_path = Path(__file__).with_name(meta_key)
    meta = {}
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    preview = []
    t0 = time.time()
    for name, fn in builders:
        if only and name not in only:
            continue
        m = fn()
        meta[name] = m
        folder = FORT_DIR if m.get("category") == "fort" else CAMP_DIR
        p = folder / f"{name}.png"
        if p.exists():
            preview.append((name, np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255.0))
        print("prop", name, round(time.time() - t0, 1))
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if preview:
        contact_sheet(preview, PREVIEW / preview_name, cols=4, cell=(360, 360), bg=(38, 35, 30))
    print("props done in", round(time.time() - t0, 1), "s")
    return meta


if __name__ == "__main__":
    only = sys.argv[1:] or None
    builders = CAMP_BUILDERS + FORT_BUILDERS
    if only:
        sel = set(only)
        builders = [(n, f) for n, f in builders if n in sel]
    run_simple(builders, only=only, preview_name="props_sheet.png" if not only else "props_partial_sheet.png")
