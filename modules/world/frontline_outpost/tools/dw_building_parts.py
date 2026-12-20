"""Reusable painterly building parts: roofs, walls, windows, doors, beams, damage."""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from dw_art import (Canvas, add_alpha, add_grain, blend, brush_strokes, clamp01, gaussian, lerp, lerp_pt,
                    noise2d, organic_blob_points, resize, soft_shadow_layer, to_pil)
from dw_materials import material, rot90_tex


INK = (0.055, 0.047, 0.038)
WARM_GLASS = (0.82, 0.48, 0.18)
DIM_GLASS = (0.035, 0.040, 0.044)


def _scaled_noise(c: Canvas, scale: float, seed: int, octaves: int = 4) -> np.ndarray:
    return noise2d(c.pw, c.ph, scale * c.s, octaves, seed)


def _solid_mask(c: Canvas, pts) -> np.ndarray:
    return c.mask_poly(pts)


def beam_quad(p0, p1, width: float):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width * 0.5, dx / ln * width * 0.5
    return [(p0[0] - nx, p0[1] - ny), (p1[0] - nx, p1[1] - ny),
            (p1[0] + nx, p1[1] + ny), (p0[0] + nx, p0[1] + ny)]


def draw_beam(c: Canvas, p0, p1, width: float, seed: int = 0, *, mat: str = "wood",
              brightness: float = 1.0, shadow: bool = True, clip: np.ndarray | None = None,
              highlight: bool = True, end_caps: bool = True) -> None:
    """A textured timber beam laid along p0->p1 with a soft drop shadow."""
    tex = material(mat)
    quad = beam_quad(p0, p1, width)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = max(math.hypot(dx, dy), 1.0)
    nx, ny = -dy / ln, dx / ln
    if shadow and clip is None:
        sh = [(x + 2.5, y + 3.5) for x, y in quad]
        smask = c.mask_poly(sh, blur=1.2)
        c.multiply(smask, (0.25, 0.22, 0.19), 0.72)
    rng = random.Random(seed + int(ln * 3 + width * 7))
    uv_scale = (max(0.12, width / 190.0), max(0.25, ln / 360.0))
    uv_offset = (rng.random(), rng.random())
    c.tex_poly(tex, quad, uv_scale=uv_scale, uv_offset=uv_offset, brightness=brightness, mask=clip)
    if highlight:
        # lit edge (upper/left side depending on normal) and dark opposite edge
        edge_light = [(p0[0] - nx * width * 0.38, p0[1] - ny * width * 0.38),
                      (p1[0] - nx * width * 0.38, p1[1] - ny * width * 0.38)]
        edge_dark = [(p0[0] + nx * width * 0.42, p0[1] + ny * width * 0.42),
                     (p1[0] + nx * width * 0.42, p1[1] + ny * width * 0.42)]
        ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        d.line(c.PS(edge_light), fill=(236, 207, 156, 40), width=max(1, int(width * 0.12 * c.s)))
        d.line(c.PS(edge_dark), fill=(12, 9, 6, 110), width=max(1, int(width * 0.16 * c.s)))
        lay = np.asarray(ov, dtype=np.float32) / 255.0
        if clip is not None:
            lay[..., 3] *= clip
        c.composite(lay)
    if end_caps and clip is None:
        c.draw_line([quad[0], quad[3]], (0.06, 0.045, 0.03, 0.85), max(1.2, width * 0.11))
        c.draw_line([quad[1], quad[2]], (0.06, 0.045, 0.03, 0.75), max(1.2, width * 0.11))


def texture_wall(c: Canvas, x0, y0, x1, y1, mat_name: str, seed: int, *, brightness=1.0,
                 tint=(1.0, 1.0, 1.0), mask: np.ndarray | None = None, clip=None) -> np.ndarray:
    """Fill rectangle with a material, return the fill mask."""
    w, h = x1 - x0, y1 - y0
    if mat_name in ("planks", "burnt", "charred_planks"):
        name = "burnt" if mat_name in ("burnt", "charred_planks") else "planks"
        tex = rot90_tex(material(name))
        uv_scale = (max(0.1, w / 260.0), max(0.1, h / 560.0))
    elif mat_name in ("plaster", "brick", "stone"):
        tex = material(mat_name)
        if mat_name == "plaster":
            uv_scale = (max(0.1, w / 400.0), max(0.1, h / 400.0))
        elif mat_name == "brick":
            uv_scale = (max(0.1, w / 390.0), max(0.1, h / 280.0))
        else:
            uv_scale = (max(0.1, w / 420.0), max(0.1, h / 310.0))
    else:
        tex = material(mat_name)
        uv_scale = (max(0.1, w / 400.0), max(0.1, h / 400.0))
    rng = random.Random(seed)
    uv_offset = (rng.random() * 2.0, rng.random() * 2.0)
    m = _solid_mask(c, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    if mask is not None:
        m = m * mask
    c.tex_poly(tex, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], uv_scale=uv_scale, uv_offset=uv_offset,
               brightness=brightness, tint=tint, mask=m if mask is not None else None)
    return m


def paint_roof(c: Canvas, x0, x1, eave_y, ridge_y, back_y, mat_name: str, seed: int, *,
               overhang: float = 22.0, inset: float = 46.0, back_inset: float = 34.0,
               sag: float = 7.0, holes=(), hole_specs=None, damage: float = 0.2, moss: float = 0.30,
               uv_off=(0.0, 0.0), brightness: float = 1.0, dormer_fn=None, ridge_w: float = 12.0,
               back_dark: float = 0.62, shape: str = "gable", ragged: float | None = None,
               extra_slope: bool = True) -> np.ndarray:
    """Paint a 3/4-view roof with visible front slope and a compressed back slope.

    mat_name: slate | clay | thatch | burnt | planks | storm (thatch with tarp)
    Returns the mask of the front slope.
    """
    rng = random.Random(seed)
    eave_l, eave_r = x0 - overhang, x1 + overhang
    ridge_l, ridge_r = x0 + inset, x1 - inset
    # back slope polygon (just above front slope; dark compressed plane)
    back_top_l, back_top_r = ridge_l + back_inset, ridge_r - back_inset
    if extra_slope:
        back_poly = [(back_top_l, back_y), (back_top_r, back_y), (ridge_r, ridge_y), (ridge_l, ridge_y)]
        # slightly curved top edge
        m_back = c.mask_poly(back_poly)
        if mat_name in ("thatch", "storm"):
            bm = "thatch"
        elif mat_name == "burnt":
            bm = "burnt"
        elif mat_name == "clay":
            bm = "clay"
        else:
            bm = mat_name if mat_name in ("slate", "planks") else "slate"
        c.tex_poly(material(bm), [(back_top_l, back_y), (back_top_r, back_y), (ridge_r, ridge_y), (ridge_l, ridge_y)],
                   uv_scale=(max(0.2, (ridge_r - ridge_l) / 360.0), 0.34),
                   uv_offset=(rng.random(), rng.random()), brightness=back_dark * brightness, clip_points=back_poly)
        # back slope shading: lighter at top silhouette, dark near ridge
        c.multiply(c.gradient_mask(back_top_l - 10, back_y, ridge_r + 10, ridge_y, axis="v", start=0.86, end=1.0) * m_back,
                   (0.7, 0.68, 0.65), 0.7)
        c.add(c.gradient_mask(back_top_l - 10, back_y, ridge_r + 10, back_y + 18, axis="v", start=0.22, end=0.0) * m_back,
              (0.42, 0.36, 0.28), 1.0)
        # silhouette edge
        c.draw_line([(back_top_l, back_y), (back_top_r, back_y)], (0.07, 0.06, 0.05, 0.75), 2.0)
        c.draw_line([(back_top_l, back_y), (ridge_l, ridge_y)], (0.07, 0.06, 0.05, 0.55), 1.8)
        c.draw_line([(back_top_r, back_y), (ridge_r, ridge_y)], (0.07, 0.06, 0.05, 0.62), 1.8)
    # front slope with a slightly curved sagging eave
    def sag_point(t: float) -> float:
        return eave_y + sag * math.sin(math.pi * t)

    curve_n = 16
    eave_curve = []
    for i in range(curve_n + 1):
        t = i / curve_n
        x = lerp(eave_l, eave_r, t)
        eave_curve.append((x, sag_point(t)))
    front_poly = [(ridge_l, ridge_y), (ridge_r, ridge_y)] + list(reversed(eave_curve))
    quad = [(ridge_l, ridge_y), (ridge_r, ridge_y), (eave_r, eave_y + sag), (eave_l, eave_y + sag)]
    if mat_name == "thatch":
        roof_mat = material("thatch")
        uvs = (max(0.3, (eave_r - eave_l) / 420.0) * 1.15, max(0.25, (eave_y - ridge_y) / 360.0))
        tex_bright = 0.98
    elif mat_name == "storm":
        roof_mat = material("thatch")
        uvs = (max(0.3, (eave_r - eave_l) / 380.0) * 1.1, max(0.25, (eave_y - ridge_y) / 340.0))
        tex_bright = 0.86
    elif mat_name == "slate":
        roof_mat = material("slate")
        uvs = (max(0.3, (eave_r - eave_l) / 330.0), max(0.3, (eave_y - ridge_y) / 300.0))
        tex_bright = 1.35
    elif mat_name == "clay":
        roof_mat = material("clay")
        uvs = (max(0.3, (eave_r - eave_l) / 360.0), max(0.3, (eave_y - ridge_y) / 300.0))
        tex_bright = 1.12
    elif mat_name == "burnt":
        roof_mat = rot90_tex(material("burnt"))
        uvs = (max(0.3, (eave_r - eave_l) / 330.0), max(0.3, (eave_y - ridge_y) / 500.0))
        tex_bright = 1.1
    elif mat_name == "planks":
        roof_mat = material("planks")
        uvs = (max(0.3, (eave_r - eave_l) / 330.0), max(0.3, (eave_y - ridge_y) / 480.0))
        tex_bright = 0.94
    else:
        roof_mat = material("slate")
        uvs = (1.6, 1.0)
        tex_bright = 1.2
    c.tex_poly(roof_mat, quad, uv_scale=uvs, uv_offset=uv_off, brightness=tex_bright * brightness,
               clip_points=front_poly)
    fm = c.mask_poly(front_poly)
    # broad painting light: lit on upper-left, darker to right and eave
    c.multiply(c.gradient_mask(ridge_l - 10, ridge_y, ridge_r + 10, eave_y + sag, axis="h",
                               start=1.0, end=0.0) * fm, (0.80, 0.79, 0.77), 0.75)
    c.add(c.gradient_mask(ridge_l - 10, ridge_y, ridge_r + 10, eave_y + sag, axis="h",
                          start=1.0, end=0.0) * fm, (0.14, 0.12, 0.09), 0.8)
    c.multiply(c.gradient_mask(ridge_l, ridge_y, ridge_r, eave_y + sag, axis="v",
                               start=0.88, end=1.0) * fm, (0.78, 0.76, 0.73), 0.8)
    c.add(c.gradient_mask(ridge_l, ridge_y, ridge_r, ridge_y + 26, axis="v", start=0.10, end=0.0) * fm,
          (0.5, 0.42, 0.3), 1.0)
    # brush texture
    rngb = random.Random(seed + 31)
    if mat_name in ("thatch", "storm"):
        brush_strokes(c, fm, rngb, count=320, length=(18, 60), width=(1.2, 3.0), angle=math.pi / 2,
                      angle_jitter=0.18, light=0.15, alpha=(0.10, 0.30))
    else:
        brush_strokes(c, fm, rngb, count=240, length=(6, 18), width=(1.2, 3.2), angle=0.0,
                      angle_jitter=0.6, light=0.10, alpha=(0.08, 0.22))
    # material-specific course lines / bundles
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    slope_h = max(eave_y - ridge_y, 1.0)

    def slope_pt(t: float, u: float, y_extra: float = 0.0):
        lx = lerp(eave_l, ridge_l, t)
        rx = lerp(eave_r, ridge_r, t)
        x = lerp(lx, rx, u)
        y = lerp(eave_y + sag * math.sin(math.pi * u), ridge_y, t) + y_extra
        return x * c.s, y * c.s

    if mat_name in ("slate", "clay"):
        rows = 7 if mat_name == "slate" else 6
        for r_i in range(1, rows):
            t = (r_i / rows) ** 0.92
            pts = [slope_pt(t, u / 18.0) for u in range(19)]
            d.line(pts, fill=(8, 8, 8, 120), width=max(1, int(1.5 * c.s)))
            pts_hi = [slope_pt(min(1.0, t + 0.014), u / 18.0) for u in range(19)]
            d.line(pts_hi, fill=(214, 198, 165, 26), width=max(1, int(0.9 * c.s)))
        seam_rows = rows * 4
        for k in range(seam_rows):
            t = rng.uniform(0.05, 0.93)
            t2 = min(1.0, t + 1.0 / rows * 0.95)
            if mat_name == "clay":
                u = rng.uniform(0.02, 0.98)
                p0 = slope_pt(t, u)
                p1 = slope_pt(t2, u + rng.uniform(-0.01, 0.01))
                d.line([p0, p1], fill=(10, 8, 7, 70), width=max(1, int(1.1 * c.s)))
            else:
                u = rng.randint(0, 9) / 10.0 + 0.02
                p0 = slope_pt(t, u)
                p1 = slope_pt(t2, u)
                d.line([p0, p1], fill=(8, 8, 9, 95), width=max(1, int(1.2 * c.s)))
    elif mat_name in ("thatch", "storm"):
        # horizontal straw bindings
        for _ in range(4):
            t = rng.uniform(0.15, 0.9)
            pts = [slope_pt(t + rng.uniform(-0.008, 0.008), u / 16.0) for u in range(17)]
            d.line(pts, fill=(42, 34, 22, 85), width=max(1, int(1.8 * c.s)))
        # straw fringe along eave
        for _ in range(150):
            u = rng.uniform(0.0, 1.0)
            x, y = slope_pt(0.0, u)
            ln = rng.uniform(4, 13) * c.s
            d.line([(x, y), (x + rng.uniform(-3, 3) * c.s, y + ln)],
                   fill=(rng.randint(25, 70), rng.randint(20, 54), rng.randint(12, 34), rng.randint(110, 190)),
                   width=rng.choice([1, 2, 2]))
    elif mat_name in ("planks", "burnt"):
        for i in range(1, 7):
            u = i / 7.0 + rng.uniform(-0.025, 0.025)
            pts = [slope_pt(v / 10.0, u) for v in range(11)]
            d.line(pts, fill=(5, 4, 3, 125), width=max(1, int(1.6 * c.s)))
            pts2 = [slope_pt(v / 10.0, min(1.0, u + 0.008)) for v in range(11)]
            d.line(pts2, fill=(200, 170, 120, 20), width=max(1, int(0.8 * c.s)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= fm
    c.composite(lay)
    # storm roof: patches of dark oilcloth / mismatched slate
    if mat_name == "storm":
        for _ in range(3):
            u0 = rng.uniform(0.05, 0.72)
            u1 = min(0.98, u0 + rng.uniform(0.14, 0.26))
            t0 = rng.uniform(0.28, 0.62)
            t1 = min(0.95, t0 + rng.uniform(0.20, 0.32))
            patch = [slope_pt(t0, u0), slope_pt(t0, u1), slope_pt(t1, u1 + 0.02), slope_pt(t1, u0 - 0.01)]
            patch_pts = [(p[0] / c.s, p[1] / c.s) for p in patch]
            pm = c.mask_poly(patch_pts) * fm
            alpha_before = c.arr[..., 3].copy()
            c.tex_poly(material("slate"), patch_pts, uv_scale=(0.55, 0.25), uv_offset=(rng.random(), rng.random()),
                       brightness=1.15, mask=pm, clip_points=patch_pts)
            c.arr[..., 3] = np.maximum(alpha_before, pm)
            c.draw_line(patch_pts + [patch_pts[0]], (0.05, 0.045, 0.04, 0.72), 2.0)
    # damage: torn / discolored material spots
    if damage > 0:
        dm = clamp01((_scaled_noise(c, 46.0, seed + 41) - (0.70 - damage * 0.22)) * 3.0) * fm
        c.multiply(dm, (0.40, 0.36, 0.30), 0.55)
        # a couple of missing patches: exposed battens / dark gaps
        for _ in range(max(0, int(damage * 3.0))):
            u = rng.uniform(0.08, 0.86)
            t = rng.uniform(0.18, 0.82)
            w_u = rng.uniform(0.035, 0.075)
            h_t = rng.uniform(0.035, 0.075)
            pp = [slope_pt(t, u), slope_pt(t, u + w_u), slope_pt(t + h_t, u + w_u), slope_pt(t + h_t, u)]
            ppts = [(p[0] / c.s, p[1] / c.s) for p in pp]
            c.draw_polygon(ppts, fill=(0.025, 0.022, 0.02, 0.92))
            c.draw_line(ppts + [ppts[0]], (0.16, 0.14, 0.12, 0.8), 1.6)
    # holes
    specs = hole_specs or [{} for _ in holes]
    for hp, hs in zip(holes, specs):
        paint_roof_hole(c, hp, seed + 100 + len(hp), ember=hs.get("ember", False), fmask=fm)
    # moss / lichen
    if moss > 0:
        paint_moss(c, fm, seed + 55, strength=moss, eave_y=eave_y, ridge_y=ridge_y)
    # dormer
    if dormer_fn is not None:
        dormer_fn()
    # ridge cap
    ridge_pts_top = [(lerp(ridge_l, ridge_l + 0, 0.0), ridge_y - ridge_w * 0.45),
                     (lerp(ridge_r, ridge_r, 0.0), ridge_y - ridge_w * 0.45)]
    cap_poly = [(ridge_l - ridge_w * 0.5, ridge_y - ridge_w * 0.75),
                (ridge_r + ridge_w * 0.5, ridge_y - ridge_w * 0.75),
                (ridge_r + ridge_w * 0.3, ridge_y + ridge_w * 0.65),
                (ridge_l - ridge_w * 0.3, ridge_y + ridge_w * 0.65)]
    if mat_name in ("thatch", "storm"):
        cap_poly = [(ridge_l - ridge_w * 0.9, ridge_y - ridge_w * 0.9),
                    (ridge_r + ridge_w * 0.9, ridge_y - ridge_w * 0.9),
                    (ridge_r + ridge_w * 0.55, ridge_y + ridge_w * 1.05),
                    (ridge_l - ridge_w * 0.55, ridge_y + ridge_w * 1.05)]
        c.fill_poly(cap_poly, (0.17, 0.14, 0.09, 1.0))
        c.fill_poly([(ridge_l, ridge_y - ridge_w * 0.55), (ridge_r, ridge_y - ridge_w * 0.55),
                     (ridge_r, ridge_y - ridge_w * 0.1), (ridge_l, ridge_y - ridge_w * 0.1)],
                    (0.26, 0.21, 0.14, 0.55))
        ov2 = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
        d2 = ImageDraw.Draw(ov2)
        for _ in range(90):
            x = rng.uniform(ridge_l - ridge_w, ridge_r + ridge_w)
            y = ridge_y + rng.uniform(-ridge_w, ridge_w)
            d2.line(c.PS([(x, y), (x + rng.uniform(-8, 8), y + rng.uniform(8, 20))]),
                    fill=(rng.randint(90, 160), rng.randint(74, 130), rng.randint(42, 82), rng.randint(50, 110)),
                    width=rng.choice([1, 2]))
        lay2 = np.asarray(ov2, dtype=np.float32) / 255.0
        lay2[..., 3] *= (c.mask_poly(cap_poly) * fm)
        c.composite(lay2)
        c.draw_line([(ridge_l - ridge_w * 0.9, ridge_y - ridge_w * 0.9), (ridge_r + ridge_w * 0.9, ridge_y - ridge_w * 0.9)],
                    (0.05, 0.04, 0.03, 0.62), 2.0)
    else:
        c.fill_poly(cap_poly, (0.085, 0.08, 0.075, 1.0))
        c.draw_line([(ridge_l - ridge_w * 0.4, ridge_y - ridge_w * 0.55), (ridge_r + ridge_w * 0.4, ridge_y - ridge_w * 0.55)],
                    (0.40, 0.36, 0.30, 0.7), max(1.5, ridge_w * 0.14))
        c.draw_line([(ridge_l - ridge_w * 0.3, ridge_y + ridge_w * 0.55), (ridge_r + ridge_w * 0.3, ridge_y + ridge_w * 0.55)],
                    (0.02, 0.02, 0.02, 0.7), max(1.5, ridge_w * 0.16))
    # eave edge: dark underside with warm highlight
    ov3 = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d3 = ImageDraw.Draw(ov3)
    eave_line = [c.P(x, sag_point(i / curve_n)) for i, (x, _) in enumerate(eave_curve)]
    d3.line(eave_line, fill=(9, 8, 7, 220), width=max(2, int(4.0 * c.s)))
    d3.line([(x, y - 3.0 * c.s) for x, y in eave_line], fill=(196, 168, 124, 48), width=max(1, int(1.2 * c.s)))
    d3.line([(x, y + 3.0 * c.s) for x, y in eave_line], fill=(4, 4, 4, 190), width=max(1, int(3.0 * c.s)))
    c.composite(np.asarray(ov3, dtype=np.float32) / 255.0)
    # left silhouette edge (whitish rim) and right edge (dark)
    c.draw_line([(ridge_l, ridge_y - ridge_w * 0.5), (eave_l, eave_y)], (0.06, 0.05, 0.04, 0.72), 2.2)
    c.draw_line([(ridge_l + 2.5, ridge_y), (eave_l + 2.5, eave_y - 2)], (0.78, 0.68, 0.52, 0.18), 1.4)
    c.draw_line([(ridge_r, ridge_y - ridge_w * 0.3), (eave_r, eave_y)], (0.035, 0.03, 0.025, 0.82), 2.6)
    return fm


def paint_roof_hole(c: Canvas, pts, seed: int = 0, ember: bool = False, fmask: np.ndarray | None = None) -> None:
    """A burnt-through roof hole with charred rim and exposed rafters."""
    rng = random.Random(seed)
    pts = [(float(x), float(y)) for x, y in pts]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hm = c.mask_poly(pts)
    if fmask is not None:
        hm = hm * fmask
    # soot halo
    halo = c.mask_poly(pts, blur=9.0)
    if fmask is not None:
        halo = halo * fmask
    c.multiply(halo, (0.22, 0.19, 0.16), 0.78)
    # interior dark fill with a soft gradient
    c.paint_mask(hm, (0.018, 0.016, 0.014), 0.97, "normal")
    inner = c.mask_poly(pts, blur=3.0) * hm
    c.add(inner * (1 - inner), (0.04, 0.035, 0.03), 0.4)
    # exposed interior floor / lighter far edge
    fill = c.mask_poly([(x0 + 12, y0 + 14), (x1 - 14, y0 + 10), (x1 - 26, y1 - 22), (x0 + 20, y1 - 16)], blur=4.0)
    c.add(np.clip(fill * hm - hm * 0.5, 0, 1), (0.10, 0.075, 0.05), 0.55)
    # exposed rafters
    n_rafters = max(2, int((x1 - x0) / 46))
    for i in range(n_rafters):
        fx = (i + 0.5 + rng.uniform(-0.22, 0.22)) / n_rafters
        cx = lerp(x0 + 8, x1 - 8, fx)
        top = (cx + rng.uniform(-10, 10), y0 + rng.uniform(-2, 8))
        bot = (cx + rng.uniform(-16, 16), y1 - rng.uniform(-2, 10))
        draw_beam(c, top, bot, rng.uniform(7.0, 12.0), seed + i, mat="burnt", brightness=1.0 + rng.uniform(-0.1, 0.2),
                  shadow=True, clip=hm, highlight=True, end_caps=False)
    # cross batten
    midy = (y0 + y1) * 0.5 + rng.uniform(-12, 12)
    draw_beam(c, (x0 + rng.uniform(2, 12), midy), (x1 - rng.uniform(2, 12), midy + rng.uniform(-10, 10)),
              rng.uniform(7.0, 11.0), seed + 77, mat="burnt", brightness=0.95, clip=hm, end_caps=False)
    # charred rim (multiple jittered strokes) and pale ash flecks
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    closed = pts + [pts[0]]
    for k in range(3):
        off = [(x + rng.uniform(-3.0, 3.0), y + rng.uniform(-3.0, 3.0)) for x, y in closed]
        d.line(c.PS(off), fill=(rng.randint(8, 22), rng.randint(7, 18), rng.randint(6, 14), rng.randint(150, 220)),
               width=max(2, int(rng.uniform(2.5, 5.0) * c.s)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= np.maximum(hm, c.mask_poly(pts, blur=4.0) * 0.6 * (fmask if fmask is not None else 1.0))
    c.composite(lay)
    # pale ash edge highlights on the upper-left rim
    ov2 = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(ov2)
    for i in range(len(pts)):
        p0 = pts[i]
        p1 = pts[(i + 1) % len(pts)]
        if p0[1] + p1[1] < y0 + y1 and rng.random() < 0.45:
            d2.line([c.P(*p0), c.P(*p1)], fill=(186, 160, 122, rng.randint(40, 95)), width=max(1, int(1.5 * c.s)))
    c.composite(np.asarray(ov2, dtype=np.float32) / 255.0)
    if ember:
        # faint smouldering orange along the lower rim
        ov3 = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
        d3 = ImageDraw.Draw(ov3)
        for _ in range(18):
            i = rng.randrange(len(pts))
            p0 = lerp_pt(pts[i], pts[(i + 1) % len(pts)], rng.uniform(0, 0.8))
            p1 = lerp_pt(pts[i], pts[(i + 1) % len(pts)], rng.uniform(0.2, 1.0))
            if (p0[1] + p1[1]) * 0.5 < (y0 + y1) * 0.62:
                continue
            d3.line([c.P(*p0), c.P(*p1)], fill=(255, rng.randint(90, 150), 24, rng.randint(110, 190)),
                    width=max(1, int(rng.uniform(1.5, 3.2) * c.s)))
        lay3 = np.asarray(ov3, dtype=np.float32) / 255.0
        lay3[..., 3] *= np.maximum(hm, c.mask_poly(pts, blur=3.0)) * (fmask if fmask is not None else 1.0)
        c.composite(lay3)
        glow_m = c.mask_poly(pts, blur=12.0) * (fmask if fmask is not None else 1.0)
        c.add(glow_m * 0.07, (0.95, 0.38, 0.08), 1.0)


def paint_moss(c: Canvas, mask: np.ndarray, seed: int, *, strength: float = 0.3, eave_y: float | None = None,
               ridge_y: float | None = None, color=(0.15, 0.205, 0.085)) -> None:
    """Organic moss/lichen stains clipped by mask, with a bias toward the eave."""
    n = _scaled_noise(c, 58.0, seed)
    n2 = _scaled_noise(c, 16.0, seed + 3)
    m = clamp01((n - (0.58 - strength * 0.12)) * 2.6) * mask
    if eave_y is not None and ridge_y is not None:
        yy = np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / c.s
        bias = np.clip((yy - lerp(ridge_y, eave_y, 0.35)) / max(eave_y - ridge_y, 1.0), 0, 1)
        m *= (0.40 + 0.60 * bias)
    m = clamp01(m * (0.65 + 0.65 * n2))
    col = np.asarray(color, dtype=np.float32)[None, None, :]
    c.arr[..., :3] = blend(c.arr[..., :3], col, clamp01(m * 1.2))
    # small bright lichen specks
    n3 = _scaled_noise(c, 9.0, seed + 17)
    speck = clamp01((n3 - 0.68) * 5.0) * mask * strength
    c.add(speck, (0.22, 0.25, 0.14), 0.5)


def paint_wall(c: Canvas, x0, y0, x1, y1, mat_name: str, seed: int, *, brightness: float = 1.0,
               exposure: float = 0.0, base_stone: bool = True, base_h: float = 26.0,
               grime: float = 0.4, moss: float = 0.2) -> np.ndarray:
    """Paint a front-facing wall with weathering and optional exposed brick patches."""
    wm = texture_wall(c, x0, y0, x1, y1, mat_name, seed, brightness=brightness)
    w, h = x1 - x0, y1 - y0
    if mat_name == "plaster" and exposure > 0:
        rng = random.Random(seed + 8)
        for _ in range(max(1, int(exposure * 4))):
            cx = rng.uniform(x0 + 30, x1 - 30)
            cy = rng.uniform(y0 + 24, y1 - 40)
            rx = rng.uniform(14, 36) * max(0.6, exposure * 2.2)
            ry = rng.uniform(10, 26) * max(0.6, exposure * 2.2)
            blob = c.mask_ellipse(cx, cy, rx, ry, blur=3.0)
            nb = _scaled_noise(c, 14.0, seed + 21)
            bm = clamp01((blob * (0.55 + 0.9 * nb) - 0.38) * 4.5) * wm
            if bm.max() < 0.05:
                continue
            c.tex_poly(material("brick"), [(cx - rx, cy - ry), (cx + rx, cy - ry), (cx + rx, cy + ry), (cx - rx, cy + ry)],
                       uv_scale=(max(0.15, rx * 2 / 240.0), max(0.15, ry * 2 / 180.0)),
                       uv_offset=(rng.random(), rng.random()), brightness=0.8, mask=bm)
            c.draw_line([(cx - rx * 0.7, cy + ry * 0.6), (cx + rx * 0.2, cy + ry * 0.2)],
                        (0.07, 0.055, 0.04, 0.5), 1.4)
    # aesthetic light: upper-left catchlight, right side + bottom damp
    c.add(c.gradient_mask(x0, y0, x1, y1, axis="h", start=1.0, end=0.0) * wm, (0.09, 0.075, 0.055), 0.85)
    c.multiply(c.gradient_mask(x0, y0, x1, y1, axis="h", start=0.0, end=1.0) * wm, (0.76, 0.75, 0.73), 0.85)
    # grime: blotchy vertical streaks
    n = _scaled_noise(c, 52.0, seed + 31)
    g = clamp01((n - 0.50) * 2.2) * wm * grime
    c.multiply(g, (0.58, 0.55, 0.50), 0.65)
    yy = np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / c.s
    base_ramp = np.clip((yy - (y1 - 70)) / 70.0, 0, 1) * wm
    c.multiply(base_ramp, (0.66, 0.64, 0.59), 0.72)
    if moss > 0:
        nm = _scaled_noise(c, 24.0, seed + 43)
        mm = clamp01((nm - 0.56) * 2.4) * base_ramp * moss * 2.0
        c.arr[..., :3] = blend(c.arr[..., :3], np.asarray([0.15, 0.21, 0.09], dtype=np.float32)[None, None, :], clamp01(mm))
    # cracks
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rng = random.Random(seed + 67)
    for _ in range(max(2, int(w / 150))):
        x = rng.uniform(x0 + 12, x1 - 12)
        y = rng.uniform(y0 + 20, y1 - 40)
        pts = [(x, y)]
        ang = rng.uniform(1.0, 2.2)
        for _ in range(rng.randint(2, 5)):
            ang += rng.uniform(-0.7, 0.7)
            x += math.cos(ang) * rng.uniform(10, 26)
            y += abs(math.sin(ang)) * rng.uniform(8, 22)
            if x < x0 + 4 or x > x1 - 4 or y > y1 - 3:
                break
            pts.append((x, y))
        if len(pts) > 1:
            d.line(c.PS(pts), fill=(10, 8, 6, rng.randint(90, 150)), width=max(1, int(rng.uniform(1.0, 2.2) * c.s)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= wm
    c.composite(lay)
    # base stone course
    if base_stone and base_h > 0:
        by0 = y1 - base_h
        bm = c.mask_rect(x0, by0, x1, y1)
        # slightly irregular top edge
        nb = _scaled_noise(c, 20.0, seed + 83)
        yy2 = np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / c.s
        edge = by0 + (nb - 0.5) * 12.0
        bm = np.where(yy2 >= edge, bm, 0.0).astype(np.float32)
        bm = c.mask_rect(x0, by0 - 12, x1, y1) * bm
        c.tex_rect(material("stone"), x0, by0 - 8, x1, y1, uv_scale=(max(0.2, w / 280.0), max(0.15, base_h / 150.0)),
                   uv_offset=(rng.random(), rng.random()), brightness=0.82, tint=(0.94, 0.92, 0.88), mask=bm)
        c.draw_line([(x0, by0), (x1, by0)], (0.05, 0.045, 0.04, 0.55), 2.0)
        c.add(c.mask_rect(x0, y1 - 6, x1, y1) * wm, (0.02, 0.02, 0.015), 0.5)
    return wm


def window(c: Canvas, cx: float, top: float, w: float, h: float, seed: int, *, frame: str = "wood",
           shutters: str | None = "wood", lit: float = 0.0, broken: bool = False, boarded: bool = False,
           double: bool = True, arched: bool = False, soot: float = 0.45, wall_mask: np.ndarray | None = None,
           glow: float = 1.0) -> None:
    """A recessed 3/4-view window. frame: wood | stone; shutters: None | wood | green | blue."""
    rng = random.Random(seed)
    left, right = cx - w / 2, cx + w / 2
    bottom = top + h
    # frame shadow and top soot on the wall
    if wall_mask is not None:
        halo = c.mask_rect(left - 12, top - 10, right + 12, bottom + 12, blur=5.0) * wall_mask
        c.multiply(halo, (0.5, 0.47, 0.42), 0.45)
        if soot > 0:
            so = c.mask_poly([(left - 4, top - 34), (right + 5, top - 30), (right - 2, top - 3), (left + 2, top - 3)], blur=6.0)
            c.multiply(so * wall_mask, (0.22, 0.2, 0.17), soot)
    frame_col = {"wood": (0.10, 0.075, 0.05), "stone": (0.27, 0.25, 0.22)}[frame]
    fw = max(5.0, w * 0.085)
    if frame == "stone":
        # lintel and sill
        c.draw_polygon([(left - 9, top - 12), (right + 9, top - 12), (right + 7, top), (left - 7, top)],
                       fill=(0.27, 0.25, 0.21, 1.0))
        c.draw_line([(left - 8, top - 11), (right + 8, top - 11)], (0.46, 0.42, 0.35, 0.65), 2.0)
        c.draw_line([(left - 6, top), (right + 6, top)], (0.03, 0.025, 0.02, 0.75), 2.2)
        c.draw_polygon([(left - 10, bottom), (right + 10, bottom), (right + 8, bottom + 8), (left - 8, bottom + 8)],
                       fill=(0.24, 0.22, 0.19, 1.0))
        c.draw_line([(left - 9, bottom + 1), (right + 9, bottom + 1)], (0.44, 0.4, 0.34, 0.55), 1.6)
    # outer frame
    c.draw_polygon([(left - fw, top - fw), (right + fw, top - fw), (right + fw, bottom + fw), (left - fw, bottom + fw)],
                   fill=frame_col + (1.0,))
    # recess shadow
    c.draw_polygon([(left - 1, top - 1), (right + 1, top - 1), (right + 1, bottom + 1), (left - 1, bottom + 1)],
                   fill=(0.02, 0.018, 0.016, 1.0))
    gx0, gy0, gx1, gy1 = left + 1.5, top + 1.5, right - 1.5, bottom - 1.5
    # glass base
    if lit > 0:
        base = np.asarray([0.22, 0.13, 0.055], dtype=np.float32)
        c.draw_polygon([(gx0, gy0), (gx1, gy0), (gx1, gy1), (gx0, gy1)],
        fill=(0.14, 0.09, 0.045, 1.0))
        glass_m = c.mask_rect(gx0, gy0, gx1, gy1)
        # glow behind curtains (soft, gradient-like via blurred masks)
        c.paint_mask(c.mask_ellipse(cx, bottom - h * 0.42, w * 0.36, h * 0.38, blur=w * 0.13) * glass_m,
                     (0.70, 0.40, 0.13), 0.88 * lit * glow)
        c.paint_mask(c.mask_ellipse(cx - w * 0.03, bottom - h * 0.46, w * 0.20, h * 0.26, blur=w * 0.10) * glass_m,
                     (0.98, 0.68, 0.28), 0.85 * lit * glow)
        c.paint_mask(c.mask_ellipse(cx + w * 0.02, bottom - h * 0.40, w * 0.09, h * 0.15, blur=w * 0.06) * glass_m,
                     (1.0, 0.86, 0.58), 0.55 * lit * glow)
        # curtain folds / darker lower sill
        if double:
            for off in (-0.16, 0.16):
                c.draw_line([(cx + off * w, gy0), (cx + off * w, gy1)], (0.36, 0.21, 0.08, 0.35), max(1.2, w * 0.035))
        c.add(c.mask_rect(gx0, gy1 - h * 0.28, gx1, gy1) * c.mask_rect(gx0, gy0, gx1, gy1),
              (0.10, 0.05, 0.02), 0.5)
    else:
        c.draw_polygon([(gx0, gy0), (gx1, gy0), (gx1, gy1), (gx0, gy1)], fill=(0.028, 0.031, 0.034, 1.0))
        c.draw_polygon([(gx0, gy0), (gx1, gy0), (gx1, gy0 + (gy1 - gy0) * 0.5), (gx0, gy0 + (gy1 - gy0) * 0.42)],
                       fill=(0.055, 0.062, 0.068, 0.8))
        # cold sky reflection streak
        c.draw_line([(gx0 + 2, gy1 - h * 0.15), (gx0 + w * 0.44, gy0 + h * 0.14)], (0.36, 0.39, 0.38, 0.18), max(1.5, w * 0.07))
        c.draw_line([(gx0 + w * 0.22, gy1 - h * 0.13), (gx0 + w * 0.55, gy0 + h * 0.12)], (0.32, 0.34, 0.33, 0.10), max(1.0, w * 0.035))
    # mullions
    bar = (0.055, 0.04, 0.028, 1.0)
    if double:
        c.draw_line([(cx, gy0), (cx, gy1)], bar, max(2.0, w * 0.035))
        c.draw_line([(cx + 1.2, gy0), (cx + 1.2, gy1)], (0.30, 0.22, 0.13, 0.45), max(1.0, w * 0.012))
    c.draw_line([(gx0, (gy0 + gy1) * 0.5), (gx1, (gy0 + gy1) * 0.5)], bar, max(2.0, h * 0.035))
    c.draw_line([(gx0, (gy0 + gy1) * 0.5 + 1.2), (gx1, (gy0 + gy1) * 0.5 + 1.2)], (0.30, 0.22, 0.13, 0.4), max(1.0, h * 0.012))
    if broken:
        # shattered panes: jagged black hole on one pane with pale glass shards
        hole = [(cx, gy0), (gx1, gy0), (gx1, (gy0 + gy1) * 0.48), (cx + w * 0.16, (gy0 + gy1) * 0.40),
                (cx + w * 0.24, (gy0 + gy1) * 0.5), (cx, gy1)]
        c.draw_polygon(hole, fill=(0.006, 0.006, 0.006, 0.94))
        for _ in range(4):
            px = rng.uniform(cx + 2, gx1 - 3)
            py = rng.uniform(gy0 + 3, (gy0 + gy1) * 0.46)
            c.draw_line([(px, py), (px + rng.uniform(-8, 8), py + rng.uniform(5, 16))],
                        (0.55, 0.58, 0.55, 0.35), 1.2)
    if boarded:
        for ang, off in ((-0.22, -h * 0.16), (0.22, h * 0.14)):
            p0 = (left - 16, top + h * 0.5 + off - math.sin(ang) * (w * 0.5 + 14))
            p1 = (right + 16, top + h * 0.5 + off + math.sin(ang) * (w * 0.5 + 14))
            draw_beam(c, p0, p1, max(9.0, h * 0.14), seed + 5, mat="planks", brightness=0.86,
                      shadow=True, end_caps=True)
        c.draw_ellipse(cx - w * 0.4, top + h * 0.44, 2.4, 2.4, fill=(0.04, 0.04, 0.04, 0.9))
        c.draw_ellipse(cx + w * 0.4, bottom - h * 0.3, 2.4, 2.4, fill=(0.04, 0.04, 0.04, 0.9))
    # shutters
    if shutters and not boarded:
        sh_col = {"wood": (0.17, 0.125, 0.08), "green": (0.12, 0.17, 0.12), "blue": (0.11, 0.15, 0.20),
                  "red": (0.24, 0.11, 0.085)}.get(shutters, (0.17, 0.125, 0.08))
        sw = w * 0.34
        for side in (-1, 1):
            sx0 = left - fw - sw if side < 0 else right + fw
            sx1 = sx0 + sw
            skew = rng.uniform(-2.0, 2.0)
            pts = [(sx0 + skew, top - 2), (sx1 + skew, top - 4 if rng.random() < 0.5 else top),
                   (sx1, bottom + 2), (sx0, bottom + 4)]
            c.draw_polygon([(p[0] + 3, p[1] + 3) for p in pts], fill=(0.01, 0.01, 0.01, 0.35))
            c.draw_polygon(pts, fill=sh_col + (1.0,))
            # slats
            for k in range(1, 7):
                yy = lerp(top, bottom, k / 7.0)
                c.draw_line([(sx0 + 3, yy), (sx1 - 3, yy)], (0.03, 0.025, 0.02, 0.55), max(1.2, h * 0.02))
                c.draw_line([(sx0 + 3, yy + 1.8), (sx1 - 3, yy + 1.8)], (0.38, 0.31, 0.22, 0.18), max(1.0, h * 0.012))
            # iron hinges
            hy1, hy2 = top + h * 0.24, bottom - h * 0.24
            hx0, hx1 = (sx0 + 2, sx0 + sw * 0.6) if side < 0 else (sx1 - 2, sx1 - sw * 0.6)
            c.draw_line([(hx0, hy1), (hx1, hy1)], (0.035, 0.035, 0.035, 0.9), 2.6)
            c.draw_line([(hx0, hy2), (hx1, hy2)], (0.035, 0.035, 0.035, 0.9), 2.6)
            c.draw_line([(sx0 + 2, top), (sx1 - 2, top)], (0.04, 0.03, 0.02, 0.65), 2.0)
            c.draw_line([(sx0 + 2, bottom - 1), (sx1 - 2, bottom - 1)], (0.02, 0.015, 0.01, 0.8), 2.4)
            for leaf_x in (sx0 + sw * 0.2, sx0 + sw * 0.8):
                c.draw_line([(leaf_x, top + 2), (leaf_x, bottom - 2)], (0.02, 0.015, 0.01, 0.45), 1.6)
    # bottom frame sill line and lit rim
    c.draw_line([(left - fw, bottom + fw), (right + fw, bottom + fw)], (0.035, 0.028, 0.022, 0.85), max(2.0, fw * 0.4))
    c.draw_line([(left - fw, top - fw), (right + fw, top - fw)], (0.44, 0.36, 0.25, 0.40), max(1.0, fw * 0.2))
    if lit > 0:
        # warm spill on the sill
        c.draw_line([(left - fw + 1, bottom + fw * 0.6), (right + fw - 1, bottom + fw * 0.6)],
                    (1.0, 0.64, 0.28, 0.35 * lit * glow), max(1.5, h * 0.035))


def door(c: Canvas, cx: float, base_y: float, w: float, h: float, seed: int, *, frame: str = "stone",
         style: str = "panel", open_dark: float = 0.0, double: bool = False, iron: bool = True,
         boarded: bool = False, wall_mask: np.ndarray | None = None, step: bool = True,
         x_braces: bool = False) -> None:
    """A doorway with threshold; open_dark (0..1) shows a dark interior gap."""
    rng = random.Random(seed)
    top = base_y - h
    left, right = cx - w / 2, cx + w / 2
    fw = max(7.0, w * 0.14)
    if wall_mask is not None:
        halo = c.mask_rect(left - 14, top - 10, right + 14, base_y + 4, blur=4.0) * wall_mask
        c.multiply(halo, (0.55, 0.52, 0.47), 0.35)
    if step:
        # worn stone step at the base
        c.draw_polygon([(left - 16, base_y - 7), (right + 16, base_y - 7), (right + 20, base_y + 2), (left - 20, base_y + 2)],
                       fill=(0.20, 0.19, 0.165, 1.0))
        c.draw_line([(left - 16, base_y - 6), (right + 16, base_y - 6)], (0.46, 0.42, 0.35, 0.55), 2.0)
        c.draw_line([(left - 18, base_y + 2), (right + 18, base_y + 2)], (0.03, 0.028, 0.025, 0.72), 2.8)
    # outer surround
    if frame == "stone":
        col = (0.24, 0.225, 0.19)
        c.draw_polygon([(left - fw, top - fw), (left, top), (left, base_y), (left - fw, base_y)], fill=col + (1.0,))
        c.draw_polygon([(right, top), (right + fw, top - fw), (right + fw, base_y), (right, base_y)],
                       fill=(col[0] * 0.82, col[1] * 0.82, col[2] * 0.82, 1.0))
        c.draw_polygon([(left - fw, top - fw), (right + fw, top - fw), (right + fw * 0.8, top - fw * 0.15),
                        (left - fw * 0.8, top - fw * 0.15)], fill=(0.26, 0.24, 0.205, 1.0))
        c.draw_line([(left - fw, top - fw), (right + fw, top - fw)], (0.48, 0.44, 0.37, 0.6), 2.0)
        # block seams
        for yy in (base_y - h * 0.66, base_y - h * 0.33):
            c.draw_line([(left - fw, yy), (left, yy)], (0.05, 0.045, 0.035, 0.45), 1.4)
            c.draw_line([(right, yy + 7), (right + fw, yy + 7)], (0.04, 0.035, 0.03, 0.5), 1.4)
    else:
        # timber frame posts and lintel
        draw_beam(c, (left - fw * 0.5, top - fw), (left - fw * 0.5, base_y - 2), fw, seed + 1, mat="wood", brightness=0.9,
                  shadow=False)
        draw_beam(c, (right + fw * 0.5, top - fw), (right + fw * 0.5, base_y - 2), fw, seed + 2, mat="wood", brightness=0.8,
                  shadow=False)
        draw_beam(c, (left - fw, top - fw * 0.5), (right + fw, top - fw * 0.5), fw, seed + 3, mat="wood", brightness=0.88,
                  shadow=True)
    # dark interior recess
    c.draw_polygon([(left, top), (right, top), (right, base_y), (left, base_y)], fill=(0.022, 0.019, 0.016, 1.0))
    if open_dark > 0:
        # deep interior, a little warm/blue gradient
        c.draw_polygon([(left, top), (right, top), (right, base_y), (left, base_y)], fill=(0.012, 0.011, 0.010, 1.0))
        c.draw_polygon([(left + 2, base_y - h * 0.5), (right - 2, base_y - h * 0.58), (right - 2, base_y),
                        (left + 2, base_y)], fill=(0.028, 0.024, 0.019, 0.85))
        if open_dark > 0.5:
            c.draw_polygon([(left + w * 0.15, base_y - h * 0.42), (right - w * 0.2, base_y - h * 0.46),
                            (right - w * 0.2, base_y - h * 0.06), (left + w * 0.15, base_y - h * 0.04)],
                           fill=(0.09, 0.062, 0.036, 0.6 * open_dark))
    # door leaf
    if open_dark < 0.98:
        leaf_l, leaf_r = left + (w * open_dark if not double else w * open_dark * 0.5), right
        if not double and open_dark > 0.05:
            leaf_l = left + w * 0.55  # single leaf swung inward leaving a dark gap on the left
        lm = c.mask_rect(leaf_l + 1, top + 1, leaf_r - 1, base_y - 1)
        tex = rot90_tex(material("planks"))
        c.tex_rect(tex, leaf_l + 1, top + 1, leaf_r - 1, base_y - 1,
                   uv_scale=(max(0.12, (leaf_r - leaf_l) / 160.0), max(0.2, h / 480.0)),
                   uv_offset=(rng.random(), rng.random()), brightness=0.92 if style != "hospital" else 0.78, mask=lm)
        # panel framing / braces
        if x_braces:
            draw_beam(c, (leaf_l + 6, top + 8), (leaf_r - 6, base_y - 8), 10.0, seed + 11, mat="wood", brightness=0.76,
                      shadow=False, clip=lm)
            draw_beam(c, (leaf_r - 6, top + 8), (leaf_l + 6, base_y - 8), 10.0, seed + 12, mat="wood", brightness=0.70,
                      shadow=False, clip=lm)
        else:
            for yy in (top + h * 0.34, top + h * 0.68):
                draw_beam(c, (leaf_l + 3, yy), (leaf_r - 3, yy), 8.0, seed + int(yy), mat="wood", brightness=0.78,
                          shadow=False, clip=lm)
            for xx in (leaf_l + w * 0.18, leaf_l + w * 0.52, leaf_l + w * 0.84):
                c.draw_line([(xx, top + 2), (xx, base_y - 2)], (0.03, 0.022, 0.015, 0.55), 1.6)
        if iron:
            hy1, hy2 = top + h * 0.25, top + h * 0.76
            hx0, hx1 = leaf_l + 2, leaf_l + w * 0.58
            for hy in (hy1, hy2):
                if leaf_r - leaf_l < w * 0.4:
                    hx1 = leaf_l + (leaf_r - leaf_l) * 0.8
                c.draw_line([(hx0, hy), (hx1, hy)], (0.035, 0.036, 0.038, 0.95), 3.0)
                c.draw_ellipse(hx0 + 1, hy, 3.0, 3.0, fill=(0.05, 0.05, 0.05, 1.0))
                c.draw_ellipse(hx0, hy - 0.8, 1.2, 1.2, fill=(0.35, 0.34, 0.30, 0.55))
            # ring handle near the leading edge
            rx = (leaf_r - 9) if not double else (leaf_l + (leaf_r - leaf_l) * 0.5)
            c.draw_ellipse(rx, top + h * 0.54, 6.0, 6.0, outline=(0.03, 0.03, 0.03, 0.95), width=2.4)
            c.draw_ellipse(rx - 0.8, top + h * 0.53, 2.0, 2.0, fill=(0.25, 0.23, 0.20, 0.8))
        # leaf edge dark line
        c.draw_line([(leaf_l + 1, top + 1), (leaf_l + 1, base_y - 1)], (0.02, 0.018, 0.015, 0.85), 2.2)
    if double:
        # center seam for double doors when closed/afloat
        if open_dark < 0.1:
            c.draw_line([(cx, top + 2), (cx, base_y - 2)], (0.015, 0.012, 0.01, 0.9), 3.0)
    if boarded:
        for yy, sk in ((top + h * 0.25, -0.05), (top + h * 0.58, 0.06)):
            draw_beam(c, (left - 10, yy), (right + 10, yy + sk * w), 12.0, seed + int(yy), mat="planks",
                      brightness=0.8, shadow=True)
    # frame edge highlights
    c.draw_line([(left, top), (left, base_y)], (0.02, 0.018, 0.015, 0.75), 2.0)
    c.draw_line([(right, top), (right, base_y)], (0.02, 0.018, 0.015, 0.75), 2.0)
    c.draw_line([(left, top), (right, top)], (0.02, 0.018, 0.015, 0.75), 2.0)


def timber_frame(c: Canvas, x0, x1, y0, y1, seed: int, *, posts=(), rails=(), braces=(),
                 post_w: float = 12.0, rail_h: float = 11.0) -> None:
    """Add timber beams: posts=[x...], rails=[y...], braces=[(index_x0, index_x1, rail_y, side)...]."""
    for i, px in enumerate(posts):
        draw_beam(c, (px, y0), (px, y1), post_w, seed + i * 13, mat="wood", brightness=0.90, shadow=True)
    for j, ry in enumerate(rails):
        draw_beam(c, (x0, ry), (x1, ry), rail_h, seed + 100 + j * 17, mat="wood", brightness=0.88, shadow=True)
    for k, (xa, xb, ry, side) in enumerate(braces):
        if side == 0:
            draw_beam(c, (xa, ry), (xb, y1), 9.0, seed + 200 + k, mat="wood", brightness=0.80, shadow=True)
        else:
            draw_beam(c, (xb, ry), (xa, y1), 9.0, seed + 200 + k, mat="wood", brightness=0.80, shadow=True)


def chimney(c: Canvas, cx: float, top_y: float, base_y: float, w: float, seed: int, *, mat: str = "brick",
            roof_mask: np.ndarray | None = None, cap_h: float = 14.0, smoke_anchor: tuple | None = None) -> tuple:
    """Stone/brick chimney drawn over the roof. Returns smoke anchor (x, y)."""
    h = base_y - top_y
    left, right = cx - w / 2, cx + w / 2
    # shadow on roof to lower-right
    if roof_mask is not None:
        sm = c.mask_poly([(left + 8, top_y + 10), (right + 26, top_y + 16), (right + 34, base_y + 34), (left + 12, base_y + 26)],
                         blur=5.0) * roof_mask
        c.multiply(sm, (0.28, 0.25, 0.22), 0.7)
    # stack
    tex = material(mat)
    tint = (0.94, 0.91, 0.86)
    m = c.mask_rect(left, top_y, right, base_y)
    c.tex_rect(tex, left, top_y, right, base_y, uv_scale=(w / 150.0, h / 180.0), uv_offset=(0.31, 0.47),
               brightness=0.90, tint=tint)
    c.add(c.gradient_mask(left, top_y, right, base_y, axis="h", start=1.0, end=0.0), (0.12, 0.10, 0.075), 0.75)
    c.multiply(c.gradient_mask(left, top_y, right, base_y, axis="h", start=0.0, end=1.0), (0.60, 0.59, 0.57), 0.85)
    # soot toward top
    c.multiply(c.gradient_mask(left, top_y, right, top_y + h * 0.38, axis="v", start=1.0, end=0.0), (0.35, 0.33, 0.30), 0.65)
    # cap
    c.draw_polygon([(left - 6, top_y - cap_h), (right + 6, top_y - cap_h), (right + 3, top_y + 2), (left - 3, top_y + 2)],
                   fill=(0.19, 0.185, 0.175, 1.0))
    c.draw_line([(left - 6, top_y - cap_h), (right + 6, top_y - cap_h)], (0.52, 0.48, 0.42, 0.65), 2.4)
    c.draw_line([(left - 4, top_y - cap_h + 2), (left - 2, top_y + 1)], (0.07, 0.065, 0.06, 0.6), 2.0)
    # dark flue opening from above
    c.draw_polygon([(left + 7, top_y - cap_h + 2), (right - 7, top_y - cap_h + 2), (right - 11, top_y - cap_h + 9),
                    (left + 11, top_y - cap_h + 9)], fill=(0.025, 0.022, 0.02, 0.9))
    c.draw_line([(left, top_y), (left, base_y)], (0.03, 0.028, 0.025, 0.75), 2.2)
    c.draw_line([(right, top_y), (right, base_y)], (0.025, 0.022, 0.02, 0.8), 2.6)
    return (cx, top_y - cap_h + 2)


def dormer(c: Canvas, cx: float, base_y: float, w: float, h: float, seed: int, *, wall_mat: str = "planks",
           roof_mat: str = "slate", lit: float = 1.0, roof_h: float = 38.0, roof_mask: np.ndarray | None = None,
           wall_mask: np.ndarray | None = None) -> None:
    """A gabled dormer sitting on the front roof slope."""
    left, right = cx - w / 2, cx + w / 2
    top = base_y - h
    # cast shadow
    if roof_mask is not None:
        sm = c.mask_poly([(left + 12, base_y - 6), (right + 20, base_y - 6), (right + 26, base_y + 24), (left + 16, base_y + 20)],
                         blur=5.0) * roof_mask
        c.multiply(sm, (0.2, 0.18, 0.16), 0.75)
    # dormer front wall
    wm = c.mask_rect(left, top, right, base_y)
    tex = material(wall_mat)
    if wall_mat == "plaster":
        tex = material("plaster")
        uvs = (w / 240.0, h / 240.0)
    else:
        tex = rot90_tex(tex)
        uvs = (w / 160.0, h / 420.0)
    c.tex_rect(tex, left, top, right, base_y, uv_scale=uvs, uv_offset=(0.17, 0.33), brightness=0.86, mask=wm)
    c.multiply(c.mask_rect(left, top, left + 8, base_y), (0.5, 0.47, 0.42), 0.55)
    # tympanum triangle above window
    c.draw_polygon([(left - 10, top), (right + 10, top), (cx, top - roof_h * 0.72)], fill=(0.09, 0.075, 0.055, 1.0))
    # little roof slopes (two quads)
    peak = (cx, top - roof_h)
    eave_l = (left - 16, top + 2)
    eave_r = (right + 16, top + 2)
    c.draw_polygon([eave_l, peak, (cx, top - roof_h * 0.76), (left - 4, top - 1)], fill=(0.16, 0.14, 0.12, 1.0))
    c.draw_polygon([peak, eave_r, (right + 4, top - 1), (cx, top - roof_h * 0.76)], fill=(0.11, 0.10, 0.09, 1.0))
    c.draw_line([eave_l, peak], (0.5, 0.43, 0.33, 0.45), 2.0)
    c.draw_line([peak, eave_r], (0.03, 0.025, 0.02, 0.7), 2.2)
    c.draw_line([eave_l, eave_r], (0.03, 0.025, 0.02, 0.85), 3.0)
    # window
    ww = w * 0.46
    wh = h * 0.56
    window(c, cx, top + h * 0.20, ww, wh, seed + 9, frame="wood", shutters=None, lit=lit, broken=False,
           boarded=False, double=True, soot=0.25, wall_mask=wm, glow=0.9)
    # brackets at dormer base
    for bx in (left + 4, right - 4):
        c.draw_line([(bx, base_y - 6), (bx, base_y + 10)], (0.055, 0.04, 0.028, 0.9), 5.0)
    c.draw_line([(left, base_y), (right, base_y)], (0.02, 0.018, 0.015, 0.75), 2.4)


def ivy(c: Canvas, pts, mask: np.ndarray, seed: int, *, density: float = 0.8, leaf_color=(0.10, 0.15, 0.07)) -> None:
    """Ivy vines climbing along the given path, clipped to mask."""
    rng = random.Random(seed)
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # main stems
    for k in range(max(1, int(len(pts) - 1))):
        p0, p1 = pts[k], pts[k + 1]
        segments = 6
        for s in range(segments):
            a = lerp_pt(p0, p1, s / segments)
            b = lerp_pt(p0, p1, (s + 1) / segments)
            a = (a[0] + rng.uniform(-3, 3), a[1] + rng.uniform(-3, 3))
            b = (b[0] + rng.uniform(-3, 3), b[1] + rng.uniform(-3, 3))
            d.line([c.P(*a), c.P(*b)], fill=(22, 20, 13, 205), width=max(1, int(rng.uniform(1.4, 2.6) * c.s)))
            # leaves
            for _ in range(int(rng.uniform(2, 5) * density)):
                t = rng.random()
                lp = lerp_pt(a, b, t)
                lx = (lp[0] + rng.uniform(-11, 11)) * c.s
                ly = (lp[1] + rng.uniform(-9, 7)) * c.s
                r = rng.uniform(2.5, 6.0) * c.s
                col = tuple(int(clamp01(v * rng.uniform(0.7, 1.35)) * 255) for v in leaf_color) + (rng.randint(130, 225),)
                d.ellipse([lx - r, ly - r * 0.7, lx + r, ly + r * 0.7], fill=col)
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= mask
    c.composite(lay)


def finish_sprite(c: Canvas, seed: int, *, grain: float = 0.02, darken: float = 1.0, silhouette_rim: float = 0.5) -> np.ndarray:
    """Final grade + soft silhouette rim, downsample to design size."""
    arr = c.arr.copy()
    a = arr[..., 3:4]
    arr[..., :3] = clamp01(arr[..., :3] * darken)
    # darken just along the outer silhouette for definition
    if silhouette_rim > 0:
        am = arr[..., 3]
        er = np.asarray(Image.fromarray((am * 255).astype(np.uint8), "L")
                        .filter(ImageFilter.GaussianBlur(1.4 * c.s)),
                        dtype=np.float32) / 255.0
        edge = clamp01((am - er) * 2.2) * a[..., 0]
        arr[..., :3] *= (1.0 - silhouette_rim * edge[..., None] * 0.45)
    out = arr
    out[..., :3] = add_grain(out[..., :3], grain, seed)
    out = resize(out, (c.w, c.h))
    out[out[..., 3] < 0.004, 3] = 0.0
    return clamp01(out)


def contact_shadow(c: Canvas, cx: float, cy: float, rx: float, ry: float, *, alpha: float = 0.52,
                   blur: float = 11.0, color=(0.015, 0.012, 0.01)) -> None:
    m = c.mask_ellipse(cx, cy, rx, ry, blur=blur)
    lay = np.zeros_like(c.arr)
    lay[..., :3] = np.asarray(color, dtype=np.float32)
    lay[..., 3] = clamp01(m * alpha)
    c.overlay_rgba(lay)
