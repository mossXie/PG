"""Paint all frontline outpost buildings as transparent 3/4-view sprites."""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from dw_art import (OUT, PREVIEW, Canvas, blend, clamp01, contact_sheet, lerp, noise2d, organic_blob_points,
                    save_png, to_pil)
from dw_building_parts import (chimney, contact_shadow, door, dormer, draw_beam, finish_sprite, ivy,
                               paint_moss, paint_roof, paint_roof_hole, paint_wall, texture_wall, timber_frame,
                               window)
from dw_materials import material, rot90_tex


def board_seams(c: Canvas, x0, x1, y0, y1, step, seed, mask, *, color=(6, 5, 4), alpha=(80, 140)):
    """Vertical board joints and grain scratches clipped to a wall mask."""
    rng = random.Random(seed)
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    x = x0 + step * rng.uniform(0.5, 1.0)
    while x < x1 - 2:
        xx = x + rng.uniform(-2, 2)
        d.line(c.PS([(xx, y0 + 2), (xx + rng.uniform(-1.5, 1.5), y1 - 2)]),
               fill=color + (rng.randint(*alpha),), width=max(1, int(rng.uniform(1.2, 2.4) * c.s)))
        d.line(c.PS([(xx + 2.5, y0 + 4), (xx + 2.5 + rng.uniform(-1, 1), y1 - 4)]),
               fill=(196, 166, 118, rng.randint(14, 34)), width=max(1, int(1.0 * c.s)))
        x += step * rng.uniform(0.78, 1.25)
    # occasional grain scratches
    for _ in range(int((x1 - x0) * (y1 - y0) / 1900)):
        sx = rng.uniform(x0 + 4, x1 - 4)
        sy = rng.uniform(y0 + 8, y1 - 12)
        ln = rng.uniform(8, 28)
        d.line(c.PS([(sx, sy), (sx + rng.uniform(-2, 2), sy + ln)]),
               fill=(30, 22, 14, rng.randint(40, 90)), width=1)
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= mask
    c.composite(lay)


def tarp_patch(c: Canvas, pts, seed=0, tint=(0.20, 0.25, 0.28), clip=None, brightness=0.85):
    """Patch of faded blue-grey oilcloth tied on the roof."""
    rng = random.Random(seed)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    alpha_before = c.arr[..., 3].copy()
    pm = c.mask_poly(pts)
    if clip is not None:
        pm = pm * clip
    c.tex_poly(material("canvas"), [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
               uv_scale=((x1 - x0) / 220.0, (y1 - y0) / 220.0), uv_offset=(rng.random(), rng.random()),
               brightness=brightness, tint=tint, clip_points=pts)
    c.arr[..., 3] = np.maximum(alpha_before, pm)
    # folds: darker ridges / lighter crests
    fm = pm
    c.multiply(c.gradient_mask(x0, y0, x1, y1, axis="h", start=0.0, end=1.0) * fm, (0.62, 0.64, 0.68), 0.55)
    c.add(c.gradient_mask(x0, y0, x1, y1, axis="h", start=1.0, end=0.0) * fm, (0.10, 0.11, 0.13), 0.65)
    for k in range(4):
        t = (k + 0.5) / 4.0
        p0 = (lerp(pts[0][0], pts[3][0], t), lerp(pts[0][1], pts[3][1], t))
        p1 = (lerp(pts[1][0], pts[2][0], t + 0.04), lerp(pts[1][1], pts[2][1], t + 0.04))
        ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        d.line(c.PS([p0, p1]), fill=(12, 14, 16, 85), width=max(1, int(2.0 * c.s)))
        d.line(c.PS([(p0[0] + 2.5, p0[1]), (p1[0] + 2.5, p1[1])]), fill=(146, 158, 164, 34), width=max(1, int(1.2 * c.s)))
        lay = np.asarray(ov, dtype=np.float32) / 255.0
        lay[..., 3] *= fm
        c.composite(lay)
    c.draw_line(pts + [pts[0]], (0.04, 0.045, 0.05, 0.78), 2.2)
    # stakes at corners
    for px, py in (pts[0], pts[1], pts[2], pts[3]):
        c.draw_ellipse(px, py, 3.5, 3.5, fill=(0.06, 0.055, 0.05, 0.95))
        c.draw_ellipse(px - 0.8, py - 0.8, 1.4, 1.4, fill=(0.42, 0.38, 0.32, 0.75))


def shadow_under_eave(c: Canvas, x0, x1, eave_y, wall_mask, depth=26.0, strength=0.82):
    g = c.gradient_mask(x0, eave_y, x1, eave_y + depth, axis="v", start=1.0, end=0.0, power=0.85)
    c.multiply(g * wall_mask, (0.30, 0.27, 0.24), strength)


def contact_shadows(c: Canvas, cx, cy, rx, ry, *, strong=0.58):
    contact_shadow(c, cx, cy + 1, rx * 1.04, ry * 1.55, alpha=strong * 0.5, blur=20.0)
    contact_shadow(c, cx, cy, rx, ry, alpha=strong, blur=8.0)


def tex_poly_solid(c: Canvas, tex, pts, **kw):
    """Warp a texture into an arbitrary polygon, keeping alpha strictly inside it."""
    alpha_before = c.arr[..., 3].copy()
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    quad = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
    kw.pop("clip_points", None)
    c.tex_poly(tex, quad, clip_points=pts, **kw)
    c.arr[..., 3] = np.maximum(alpha_before, c.mask_poly(pts))


# =====================================================================
# 1. 指挥农舍：石基 + 灰泥木构架 + 石板瓦 + 老虎窗，法军前哨的视觉核心
# =====================================================================
def build_command_house():
    W, H = 760, 626
    base_y, pad = 599, 27
    c = Canvas(W, H, 2)
    contact_shadows(c, 407, base_y - 2, 330, 23)

    # ---- side wing (right, slightly behind/drawn first) ----
    wx0, wx1 = 604, 712
    wing_top, wing_eave, wing_ridge, wing_back = 428, 434, 300, 250
    wm = paint_wall(c, wx0, wing_top, wx1, base_y - 2, "plaster", 310, exposure=0.18, base_h=27,
                    grime=0.45, moss=0.28, brightness=0.91)
    draw_beam(c, (wx0 + 5, wing_top), (wx0 + 5, base_y - 2), 11, 311, mat="wood", brightness=0.84, shadow=False)
    draw_beam(c, (wx1 - 5, wing_top), (wx1 - 5, base_y - 2), 12, 312, mat="wood", brightness=0.74, shadow=True)
    draw_beam(c, (wx0, wing_top + 4), (wx1, wing_top + 4), 10, 313, mat="wood", brightness=0.80, shadow=True)
    window(c, 660, 462, 64, 78, 314, frame="wood", shutters=None, lit=0.28, wall_mask=wm,
           soot=0.35, double=True, glow=0.85)
    ivy(c, [(613, 590), (618, 520), (608, 470), (620, 440)], wm, 315, density=0.65)
    paint_roof(c, wx0, wx1, wing_eave, wing_ridge, wing_back, "clay", 316, overhang=16, inset=20,
               back_inset=12, sag=4, damage=0.30, moss=0.36, ridge_w=9, brightness=0.93,
               uv_off=(0.21, 0.38))
    shadow_under_eave(c, wx0, wx1, wing_eave, wm, depth=22, strength=0.72)

    # ---- main walls ----
    x0, x1 = 94, 606
    wall_top, eave_y, ridge_y, back_y = 356, 363, 114, 30
    wall_mask = paint_wall(c, x0, wall_top, x1, base_y, "plaster", 320, exposure=0.24, base_h=44,
                           grime=0.52, moss=0.18, brightness=1.04)
    # timber frame
    timber_frame(c, x0, x1, wall_top, base_y, 321,
                 posts=[x0 + 7, 250, 450, x1 - 7],
                 rails=[wall_top + 9, 404, 550],
                 braces=[], post_w=13, rail_h=12)
    draw_beam(c, (245, 443), (293, 407), 10, 322, mat="wood", brightness=0.83, shadow=True)
    draw_beam(c, (455, 443), (407, 407), 10, 323, mat="wood", brightness=0.80, shadow=True)
    # little corner braces at sill
    draw_beam(c, (x0 + 8, 550), (x0 + 64, 476), 9, 324, mat="wood", brightness=0.78, shadow=True)
    draw_beam(c, (x1 - 8, 550), (x1 - 64, 476), 9, 325, mat="wood", brightness=0.74, shadow=True)

    # windows: blue-grey shutters, warm interior
    window(c, 172, 432, 88, 94, 330, frame="stone", shutters="blue", lit=0.72, wall_mask=wall_mask,
           soot=0.42, double=True, glow=1.0)
    window(c, 528, 432, 88, 94, 331, frame="stone", shutters="blue", lit=0.38, wall_mask=wall_mask,
           soot=0.38, double=True, glow=0.9)
    # door (closed heavy plank door with stone frame)
    door(c, 350, base_y, 96, 126, 332, frame="stone", open_dark=0.0, double=False, iron=True,
         wall_mask=wall_mask, step=True)
    # iron lantern bracket beside door
    c.draw_line([(414, 470), (446, 470)], (0.035, 0.033, 0.03, 0.95), 4.0)
    c.draw_line([(446, 470), (446, 482)], (0.035, 0.033, 0.03, 0.95), 2.2)
    c.draw_line([(414, 476), (432, 470)], (0.035, 0.033, 0.03, 0.85), 2.4)

    # bullet scars and small plaster chips on the facade
    rng = random.Random(333)
    for _ in range(9):
        bx = rng.uniform(x0 + 22, x1 - 22)
        by = rng.uniform(415, 548)
        c.draw_ellipse(bx, by, rng.uniform(2.0, 4.0), rng.uniform(2.0, 3.5), fill=(0.035, 0.03, 0.025, 0.78))
        c.draw_ellipse(bx - 1.0, by - 1.0, 1.4, 1.2, fill=(0.55, 0.48, 0.38, 0.25))
    ivy(c, [(104, 596), (100, 528), (112, 462), (100, 406), (118, 368)], wall_mask, 334, density=0.8)

    # ---- main roof ----
    dormer_cfg = {"cx": 286, "base_y": 324, "w": 112, "h": 92, "roof_h": 46, "seed": 341}
    hole_pts = [(405, 188), (441, 172), (475, 183), (487, 207), (466, 229), (431, 236), (404, 218), (394, 202)]

    # We need roof mask for the dormer; easiest is to paint the roof first, then the dormer directly.
    fm = paint_roof(c, x0, x1, eave_y, ridge_y, back_y, "slate", 340, overhang=27, inset=50,
                    back_inset=38, sag=8, holes=[], damage=0.26, moss=0.32, ridge_w=13,
                    brightness=1.02, uv_off=(0.13, 0.07))
    # roof damage holes (after roof, before dormer/chimney)
    paint_roof_hole(c, hole_pts, 342, ember=False, fmask=fm)
    # small second hole on the far right
    paint_roof_hole(c, [(496, 250), (520, 238), (538, 250), (529, 278), (504, 282), (490, 266)],
                    343, ember=True, fmask=fm)
    paint_moss(c, fm, 344, strength=0.28, eave_y=eave_y, ridge_y=ridge_y)
    # dormer sits on the roof (needs actual fm)
    dormer(c, dormer_cfg["cx"], dormer_cfg["base_y"], dormer_cfg["w"], dormer_cfg["h"], dormer_cfg["seed"],
           wall_mat="plaster", roof_mat="slate", lit=0.82, roof_h=dormer_cfg["roof_h"], roof_mask=fm, wall_mask=fm)
    # chimney (brick) above the ridge on the right; its base is on the roof slope
    smoke_anchor = chimney(c, 520, 2, 178, 46, 345, mat="brick", roof_mask=fm, cap_h=16)
    # ridge cap is painted inside paint_roof before these; add a short ridge accent behind chimney/dormer
    c.draw_line([(x0 + 52, ridge_y - 4), (x1 - 50, ridge_y - 4)], (0.34, 0.31, 0.27, 0.36), 4.0)
    c.draw_line([(x0 + 52, ridge_y + 2), (x1 - 50, ridge_y + 2)], (0.02, 0.02, 0.02, 0.45), 5.0)
    shadow_under_eave(c, x0, x1, eave_y, wall_mask, depth=25, strength=0.82)
    # dark contact shading where roof meets walls
    # finish
    out = finish_sprite(c, 350, grain=0.018, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "command_farmhouse.png")
    return {
        "name": "command_farmhouse", "w": W, "h": H, "anchor_y": base_y, "coll_w": 620, "coll_d": 132,
        "smoke_anchors": [(smoke_anchor[0] - W / 2, smoke_anchor[1] - base_y)],
        "lights": [
            {"x": 350 - W / 2, "y": 478 - base_y, "energy": 0.72, "scale": 1.55, "color": (1.0, 0.72, 0.40)},
            {"x": 520 - W / 2, "y": 442 - base_y, "energy": 0.36, "scale": 1.10, "color": (1.0, 0.68, 0.36)},
        ],
        "group": "fade_building",
    }


def _char_wall(c: Canvas, mask, seed, top_y, bottom_y, *, start=1.0, end=0.2, strength=0.84):
    n = noise2d(c.pw, c.ph, 58 * c.s, 4, seed)
    n2 = noise2d(c.pw, c.ph, 19 * c.s, 3, seed + 5)
    grad = c.gradient_mask(0, top_y, c.w, bottom_y, axis="v", start=start, end=end)
    m = clamp01((0.20 + 0.95 * grad) * (0.60 + 0.55 * n)) * mask
    c.multiply(m, (0.16, 0.15, 0.14), strength)
    ash = clamp01((n2 - 0.60) * 2.8) * mask * (0.35 + 0.65 * grad)
    c.add(ash, (0.30, 0.27, 0.24), 0.42)


def _rubble(c: Canvas, cx, cy, width, seed, count=18, mat="stone"):
    rng = random.Random(seed)
    for i in range(count):
        px = cx + rng.uniform(-width * 0.5, width * 0.5)
        py = cy + rng.uniform(-10, 14) - abs(px - cx) * 0.07
        r = rng.uniform(5, 14)
        pts = organic_blob_points(px, py, r * rng.uniform(1.1, 1.9), r * rng.uniform(0.6, 1.0), 7, rng, 0.25)
        c.draw_polygon([(x + 2, y + 3) for x, y in pts], fill=(0.02, 0.018, 0.016, 0.55))
        tone = rng.choice([(0.27, 0.25, 0.22), (0.20, 0.19, 0.17), (0.33, 0.29, 0.23), (0.17, 0.15, 0.13)])
        c.draw_polygon(pts, fill=tone + (1.0,))
        c.draw_line([pts[0], pts[1], pts[2]], (0.52, 0.47, 0.39, 0.30), 2.0)
        c.draw_line([pts[-2], pts[-1], pts[0]], (0.04, 0.035, 0.03, 0.65), 2.0)
    for _ in range(max(2, count // 5)):
        ang = rng.uniform(-0.7, 0.7)
        ln = rng.uniform(26, 58)
        x = cx + rng.uniform(-width * 0.3, width * 0.3)
        y = cy + rng.uniform(-6, 8)
        draw_beam(c, (x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln * 0.4),
                  rng.uniform(6, 9), seed + int(x), mat="burnt", brightness=0.9, shadow=True)


# =====================================================================
# 2. 大谷仓：厚茅草屋顶、木板墙、双开大门与干草阁楼
# =====================================================================
def build_barn_large():
    W, H = 900, 666
    base_y, pad = 634, 32
    c = Canvas(W, H, 2)
    contact_shadows(c, 430, base_y - 2, 362, 27)
    x0, x1 = 98, 766
    wall_top, eave_y, ridge_y, back_y = 360, 368, 108, 20
    wm = paint_wall(c, x0, wall_top, x1, base_y, "planks", 410, brightness=0.92, base_h=30,
                    grime=0.45, moss=0.22)
    board_seams(c, x0, x1, wall_top, base_y - 30, 26, 411, wm)
    timber_frame(c, x0, x1, wall_top, base_y, 412,
                 posts=[x0 + 8, 250, 596, x1 - 8], rails=[wall_top + 9, 404],
                 braces=[], post_w=15, rail_h=13)
    draw_beam(c, (256, 446), (300, 404), 11, 413, mat="wood", brightness=0.82, shadow=True)
    draw_beam(c, (590, 446), (546, 404), 11, 414, mat="wood", brightness=0.78, shadow=True)
    draw_beam(c, (x0 + 12, 404), (x0 + 58, 372), 10, 415, mat="wood", brightness=0.82, shadow=True)
    draw_beam(c, (x1 - 12, 404), (x1 - 58, 372), 10, 416, mat="wood", brightness=0.76, shadow=True)
    # hayloft hatch above the doors
    door(c, 430, 444, 78, 58, 417, frame="wood", open_dark=1.0, double=False, iron=False, step=False, wall_mask=wm)
    draw_beam(c, (430, 330), (430, 394), 13, 418, mat="wood", brightness=0.84, shadow=True)
    c.draw_line([(430, 388), (430, 401)], (0.04, 0.04, 0.04, 0.9), 3.0)
    # main double doors, one leaf swung inward
    door(c, 430, base_y, 184, 170, 419, frame="wood", open_dark=0.34, double=True, iron=True,
         x_braces=True, step=True, wall_mask=wm)
    # small dusty windows
    window(c, 198, 480, 64, 64, 420, frame="wood", shutters=None, lit=0.0, broken=False,
           wall_mask=wm, soot=0.45)
    window(c, 662, 486, 58, 58, 421, frame="wood", shutters=None, lit=0.0, broken=True,
           wall_mask=wm, soot=0.4)
    # iron tie plates at the big posts
    for px in (250, 596):
        c.draw_line([(px - 11, 430), (px + 11, 430)], (0.04, 0.04, 0.045, 0.92), 4.0)
        c.draw_ellipse(px - 8, 430, 2.0, 2.0, fill=(0.34, 0.31, 0.27, 0.75))
        c.draw_ellipse(px + 8, 430, 2.0, 2.0, fill=(0.34, 0.31, 0.27, 0.75))
    ivy(c, [(110, 630), (104, 566), (114, 500), (104, 448)], wm, 422, density=0.7)
    # roof: heavy sagging thatch with a burnt hole and an oilcloth patch
    fm = paint_roof(c, x0, x1, eave_y, ridge_y, back_y, "thatch", 430, overhang=35, inset=58,
                    back_inset=42, sag=15, damage=0.46, moss=0.48, ridge_w=19, brightness=0.97,
                    uv_off=(0.37, 0.22), back_dark=0.58)
    hole = [(214, 204), (254, 178), (303, 171), (342, 190), (352, 224), (322, 251),
            (272, 258), (228, 238), (204, 224)]
    paint_roof_hole(c, hole, 431, ember=False, fmask=fm)
    tarp_patch(c, [(586, 184), (664, 171), (700, 218), (684, 248), (622, 268), (588, 236)], 432,
               tint=(0.24, 0.29, 0.33), clip=fm, brightness=1.04)
    # hanging straw bundles / repairs at the eave
    rng = random.Random(433)
    for _ in range(22):
        sx = rng.uniform(x0 + 20, x1 - 20)
        sy = eave_y + 5 + rng.uniform(0, 8)
        c.draw_line([(sx, sy), (sx + rng.uniform(-8, 8), sy + rng.uniform(10, 26))],
                    (0.24, 0.19, 0.11, rng.uniform(0.35, 0.6)), rng.uniform(2, 4))
    shadow_under_eave(c, x0, x1, eave_y, wm, depth=32, strength=0.86)
    out = finish_sprite(c, 434, grain=0.018, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "barn_large.png")
    return {
        "name": "barn_large", "w": W, "h": H, "anchor_y": base_y, "coll_w": 670, "coll_d": 150,
        "smoke_anchors": [],
        "lights": [{"x": 430 - W / 2, "y": 560 - base_y, "energy": 0.26, "scale": 1.30, "color": (1.0, 0.62, 0.32)}],
        "group": "fade_building",
    }


# =====================================================================
# 3. 焚毁农舍：残墙、焦木屋架、塌落瓦片与烟囱
# =====================================================================
def build_farmhouse_ruined():
    W, H = 780, 664
    base_y, pad = 628, 36
    c = Canvas(W, H, 2)
    contact_shadows(c, 390, base_y - 2, 310, 25, strong=0.5)
    x0, x1 = 104, 674
    wall_top = 394
    rng = random.Random(510)
    # --- rear ragged wall standing behind the roofless interior ---
    rear_pts = [(x0 + 124, 248), (x0 + 126, 176), (x0 + 166, 160), (x0 + 196, 142), (x0 + 243, 156),
                (x0 + 287, 128), (x0 + 336, 148), (x0 + 378, 138), (x0 + 408, 166), (x0 + 450, 158),
                (x1 - 126, 182), (x1 - 110, 214), (x1 - 118, 252)]
    # fill rear wall via rectangular quad clipped to ragged silhouette
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(material("brick"), [(x0 + 118, 120), (x1 - 108, 120), (x1 - 108, 256), (x0 + 118, 256)],
               uv_scale=(1.5, 0.55), uv_offset=(0.21, 0.36), brightness=0.96, tint=(0.88, 0.82, 0.75),
               clip_points=rear_pts)
    rear_mask = c.mask_poly(rear_pts)
    c.arr[..., 3] = np.maximum(alpha_before, rear_mask)
    c.multiply(c.gradient_mask(x0 + 118, 130, x1 - 108, 254, axis="v", start=0.65, end=0.25) * rear_mask,
               (0.58, 0.54, 0.50), 0.6)
    c.draw_line(rear_pts, (0.02, 0.02, 0.02, 0.55), 2.4)
    # --- charred interior floor visible through the lost roof ---
    floor_poly = [(x0 + 98, 178), (x1 - 98, 178), (x1 - 12, wall_top + 24), (x0 + 12, wall_top + 24)]
    floor_tex = rot90_tex(material("planks"))
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(floor_tex, floor_poly, uv_scale=((x1 - x0) / 330.0, (wall_top - 170) / 520.0), uv_offset=(0.18, 0.3),
               brightness=0.86, tint=(0.80, 0.74, 0.66), clip_points=floor_poly)
    floor_m = c.mask_poly(floor_poly)
    c.arr[..., 3] = np.maximum(alpha_before, floor_m)
    # interior depth shading and ash
    c.multiply(c.gradient_mask(x0, 170, x1, wall_top + 24, axis="v", start=0.95, end=0.55) * floor_m,
               (0.58, 0.53, 0.48), 0.70)
    c.multiply(c.gradient_mask(x0, 170, x1, wall_top + 24, axis="h", start=1.0, end=0.0) * floor_m,
               (0.66, 0.62, 0.58), 0.62)
    c.add(c.gradient_mask(x0, 170, x1, wall_top + 24, axis="h", start=1.0, end=0.0) * floor_m,
          (0.06, 0.055, 0.05), 0.35)
    # ash drifts and ember bed in the interior
    for cx_, cy_, rx_, ry_ in ((360, 302, 96, 34), (300, 336, 68, 22), (470, 250, 54, 18)):
        am = c.mask_ellipse(cx_, cy_, rx_, ry_, blur=10.0) * floor_m
        c.paint_mask(am, (0.20, 0.185, 0.165), 0.80)
    c.add(c.mask_ellipse(370, 303, 42, 16, blur=14.0) * floor_m, (0.60, 0.22, 0.06), 0.42)
    for _ in range(26):
        ex = rng.gauss(370, 28)
        ey = rng.gauss(308, 10)
        c.draw_ellipse(ex, ey, rng.uniform(1.2, 3.0), rng.uniform(1.0, 2.2),
                       fill=(rng.uniform(0.75, 1.0), rng.uniform(0.25, 0.48), 0.06, rng.uniform(0.5, 0.9)))
    # --- a few surviving roof fragments on the left slope and rear right corner ---
    frag_l = [(x0 + 98, 177), (x0 + 150, 174), (x0 + 112, 258), (x0 + 74, 322), (x0 + 22, wall_top - 2),
              (x0 - 6, wall_top - 14), (x0 + 32, 292)]
    tex_poly_solid(c, material("slate"), [(x0 + 98, 174), (x0 + 150, 174), (x0 + 20, wall_top - 6), (x0 - 6, wall_top - 6)],
                   uv_scale=(0.55, 0.6), uv_offset=(0.2, 0.1), brightness=1.20, clip_points=frag_l)
    frag_lm = c.mask_poly(frag_l)
    c.multiply(frag_lm, (0.62, 0.58, 0.53), 0.55)
    c.draw_line(frag_l, (0.02, 0.02, 0.02, 0.7), 2.8)
    frag_r = [(x1 - 182, 178), (x1 - 99, 178), (x1 - 56, 250), (x1 - 96, 236), (x1 - 128, 264),
              (x1 - 158, 206)]
    tex_poly_solid(c, material("slate"), [(x1 - 182, 176), (x1 - 99, 176), (x1 - 60, 258), (x1 - 150, 258)],
                   uv_scale=(0.45, 0.4), uv_offset=(0.5, 0.4), brightness=1.12, clip_points=frag_r)
    frag_rm = c.mask_poly(frag_r)
    c.multiply(frag_rm, (0.58, 0.54, 0.49), 0.58)
    c.draw_line(frag_r, (0.02, 0.02, 0.02, 0.7), 2.6)
    # --- charred roof skeleton ---
    draw_beam(c, (238, 172), (470, 164), 14, 511, mat="wood", brightness=0.90, shadow=True,
              highlight=True, end_caps=True)
    rafters = [(248, 158, 184, 390, 11, 0.96), (292, 148, 238, 384, 12, 1.08),
               (346, 156, 300, 342, 11, 1.04), (404, 146, 382, 388, 12, 1.14),
               (458, 156, 452, 330, 11, 1.00), (512, 144, 548, 392, 12, 1.08),
               (566, 152, 612, 386, 11, 1.02), (618, 160, 660, 350, 11, 0.94)]
    for i, (tx, ty, bx, by, wdt, br) in enumerate(rafters):
        draw_beam(c, (tx, ty), (bx, by), wdt, 520 + i, mat="wood", brightness=br, shadow=True,
                  highlight=True, end_caps=True)
    draw_beam(c, (286, 282), (438, 260), 10, 531, mat="wood", brightness=0.84, shadow=True)
    draw_beam(c, (494, 222), (606, 288), 9, 532, mat="wood", brightness=0.80, shadow=True)
    # snapped stubs sticking out past the silhouette
    draw_beam(c, (620, 158), (704, 100), 10, 533, mat="wood", brightness=0.72, shadow=True)
    draw_beam(c, (208, 180), (146, 122), 10, 534, mat="wood", brightness=0.70, shadow=True)
    draw_beam(c, (696, 62), (704, 100), 6, 535, mat="wood", brightness=0.66, shadow=False)
    # chimney, broken at the crown
    chimney(c, 604, 44, 214, 54, 536, mat="brick", roof_mask=None, cap_h=13)
    c.multiply(c.mask_rect(574, 28, 642, 100), (0.42, 0.39, 0.36), 0.65)
    crown = [(575, 44), (583, 26), (598, 35), (610, 22), (624, 34), (634, 28), (634, 47), (575, 47)]
    c.draw_polygon([(p[0] + 2, p[1] - 12) for p in crown], fill=(0.075, 0.07, 0.065, 0.92))
    c.draw_line([(578, 44), (631, 44)], (0.02, 0.02, 0.02, 0.85), 3.0)
    smoke_anchor = (604, 30)
    # --- front wall ---
    wm = paint_wall(c, x0, wall_top, x1, base_y, "brick", 540, brightness=1.0, base_h=50, grime=0.82, moss=0.20)
    _char_wall(c, wm, 541, wall_top, base_y, start=1.0, end=0.18, strength=0.60)
    # broken windows
    window(c, 214, 460, 86, 96, 542, frame="stone", shutters=None, lit=0.0, broken=True, wall_mask=wm, soot=0.58)
    window(c, 570, 462, 80, 90, 543, frame="stone", shutters=None, lit=0.0, broken=True, wall_mask=wm, soot=0.58)
    # hanging charred shutter on the left window
    sh = [(166, 452), (200, 458), (198, 554), (172, 566), (158, 536)]
    tex_poly_solid(c, rot90_tex(material("burnt")), [(158, 452), (204, 452), (204, 568), (158, 568)],
                   uv_scale=(0.24, 0.55), uv_offset=(0.2, 0.2), brightness=1.22, clip_points=sh)
    c.draw_line(sh + [sh[0]], (0.02, 0.018, 0.016, 0.8), 2.4)
    for k in range(1, 5):
        yy = 452 + k * 23
        c.draw_line([(164, yy + 4), (198, yy)], (0.02, 0.018, 0.016, 0.55), 2.0)
    # empty doorway with a charred leaf hanging by one hinge
    door(c, 388, base_y, 110, 146, 544, frame="stone", open_dark=1.0, double=False, iron=False,
         step=True, wall_mask=wm)
    leaf = [(334, 486), (372, 490), (382, 606), (346, 620), (330, 578)]
    tex_poly_solid(c, rot90_tex(material("burnt")), [(330, 486), (386, 486), (386, 622), (330, 622)],
                   uv_scale=(0.26, 0.3), uv_offset=(0.3, 0.1), brightness=1.10, clip_points=leaf)
    c.draw_line(leaf + [leaf[0]], (0.02, 0.018, 0.016, 0.82), 2.6)
    c.draw_line([(334, 520), (370, 526)], (0.04, 0.04, 0.04, 0.9), 3.2)
    # remaining charred timber posts / lintel fragments
    draw_beam(c, (x0 + 6, wall_top), (x0 + 10, base_y - 10), 13, 545, mat="burnt", brightness=0.9, shadow=True)
    draw_beam(c, (x1 - 8, wall_top + 10), (x1 - 2, 536), 13, 546, mat="burnt", brightness=0.8, shadow=True)
    draw_beam(c, (442, 414), (500, 456), 11, 547, mat="burnt", brightness=0.82, shadow=True)
    # cracks across the wall
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for sx, sy in ((300, 430), (486, 418), (640, 470)):
        pts = [(sx, sy)]
        x, y = sx, sy
        for _ in range(7):
            x += rng.uniform(-14, 16)
            y += rng.uniform(10, 24)
            pts.append((x, y))
        d.line(c.PS(pts), fill=(6, 5, 4, 175), width=max(1, int(rng.uniform(1.6, 2.8) * c.s)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= wm
    c.composite(lay)
    # rubble spilling at the foot of the wall
    _rubble(c, 566, base_y - 12, 188, 548, count=20)
    _rubble(c, 288, base_y - 8, 120, 549, count=10)
    out = finish_sprite(c, 550, grain=0.02, darken=0.98, silhouette_rim=0.5)
    save_png(out, OUT / "buildings" / "farmhouse_ruined.png")
    return {
        "name": "farmhouse_ruined", "w": W, "h": H, "anchor_y": base_y, "coll_w": 574, "coll_d": 146,
        "smoke_anchors": [(smoke_anchor[0] - W / 2, smoke_anchor[1] - base_y),
                          (372 - W / 2, 302 - base_y)],
        "lights": [{"x": 372 - W / 2, "y": 312 - base_y, "energy": 0.42, "scale": 1.45, "color": (1.0, 0.45, 0.18)}],
        "group": "fade_building",
    }


def _arch_points(cx, bottom, half_w, spring_y, apex_y, n=9):
    ctrl_l = (cx - half_w * 0.92, apex_y + (spring_y - apex_y) * 0.26)
    left = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * (cx - half_w) + 2 * (1 - t) * t * ctrl_l[0] + t ** 2 * cx
        y = (1 - t) ** 2 * spring_y + 2 * (1 - t) * t * ctrl_l[1] + t ** 2 * apex_y
        left.append((x, y))
    pts = [(cx - half_w, bottom), (cx - half_w, spring_y)] + left[1:]
    right = [(2 * cx - x, y) for x, y in reversed(left[:-1])]
    pts += right + [(cx + half_w, spring_y), (cx + half_w, bottom)]
    return pts


def _arch_stone_frame(c: Canvas, cx, bottom, half_w, spring_y, apex_y, fw, seed, frame_col=(0.30, 0.28, 0.24)):
    outer = _arch_points(cx, bottom + 2, half_w + fw, spring_y - 2, apex_y - fw * 1.25, n=12)
    inner = _arch_points(cx, bottom, half_w, spring_y, apex_y, n=12)
    c.draw_polygon([(x + 5, y + 5) for x, y in outer], fill=(0.01, 0.01, 0.01, 0.45))
    c.draw_polygon(outer, fill=frame_col + (1.0,))
    # stone block joints along the arch
    outer_full = _arch_points(cx, bottom + 2, half_w + fw, spring_y - 2, apex_y - fw * 1.25, n=12)
    for i in range(2, len(outer_full) - 2, 2):
        p_out = outer_full[i]
        p_in = inner[min(i - 2, len(inner) - 1)]
        c.draw_line([p_out, p_in], (0.07, 0.065, 0.055, 0.65), 2.0)
    # highlight on the left arc, shadow on the right
    for i in range(2, len(outer) // 2):
        if i % 2 == 0:
            c.draw_line([outer[i], outer[i + 1]], (0.52, 0.48, 0.40, 0.55), 2.2)
    # inner shadow line
    c.draw_line(inner + [inner[0]], (0.025, 0.022, 0.02, 0.9), 3.2)
    return inner, outer


def _lancet_window(c: Canvas, cx, bottom, half_w, spring_y, apex_y, seed, *, lit=0.0, broken=False):
    inner, outer = _arch_stone_frame(c, cx, bottom, half_w, spring_y, apex_y, fw=max(8.0, half_w * 0.34), seed=seed)
    # glass
    glass = c.mask_poly(inner)
    c.draw_polygon(inner, fill=(0.022, 0.028, 0.034, 1.0))
    c.draw_polygon([(cx - half_w + 2, spring_y + 2), (cx - half_w + 2, bottom - 2),
                    (cx + half_w - 2, bottom - 2), (cx + half_w - 2, spring_y + 2)], fill=(0.038, 0.046, 0.052, 0.9))
    if lit > 0:
        c.paint_mask(c.mask_ellipse(cx, bottom - (bottom - apex_y) * 0.38, half_w * 0.9, (bottom - apex_y) * 0.34,
                                    blur=half_w * 0.5) * glass, (0.72, 0.40, 0.14), 0.65 * lit)
        c.paint_mask(c.mask_ellipse(cx, bottom - (bottom - apex_y) * 0.32, half_w * 0.5, (bottom - apex_y) * 0.16,
                                    blur=half_w * 0.3) * glass, (0.96, 0.68, 0.30), 0.6 * lit)
    else:
        # cold faint sky reflection
        c.paint_mask(c.mask_poly([(cx - half_w * 0.6, bottom - 10), (cx - half_w * 0.05, apex_y + 22),
                                  (cx + half_w * 0.2, apex_y + 30), (cx - half_w * 0.35, bottom - 8)]) * glass,
                     (0.16, 0.19, 0.20), 0.22)
    # stone mullion / tracery
    c.draw_line([(cx, spring_y - 6), (cx, bottom - 2)], (0.09, 0.085, 0.075, 0.9), max(2.4, half_w * 0.16))
    c.draw_line([(cx - half_w + 3, bottom - (bottom - spring_y) * 0.34),
                 (cx + half_w - 3, bottom - (bottom - spring_y) * 0.34)], (0.09, 0.085, 0.075, 0.85),
                max(2.0, half_w * 0.13))
    if broken:
        hole = [(cx, apex_y + 10), (cx + half_w - 3, spring_y - 14), (cx + half_w - 6, spring_y + 24),
                (cx + half_w * 0.25, spring_y + 12), (cx + half_w * 0.45, bottom - 26), (cx, bottom - 4)]
        c.draw_polygon(hole, fill=(0.006, 0.006, 0.006, 0.92))
    c.draw_line([(cx - half_w + 2, bottom + 1), (cx + half_w - 2, bottom + 1)], (0.5, 0.45, 0.37, 0.45), 2.2)
    c.draw_line([(cx - half_w - 8, bottom + 7), (cx + half_w + 8, bottom + 7)], (0.06, 0.055, 0.05, 0.8), 3.0)


# =====================================================================
# 4. 补给棚：木板棚屋，半开的库门，油布补丁屋顶
# =====================================================================
def build_supply_shed():
    W, H = 566, 500
    base_y, pad = 474, 26
    c = Canvas(W, H, 2)
    contact_shadows(c, 276, base_y - 2, 226, 20, strong=0.52)
    x0, x1 = 74, 470
    wall_top, eave_y, ridge_y, back_y = 286, 296, 130, 48
    wm = paint_wall(c, x0, wall_top, x1, base_y, "planks", 610, brightness=0.90, base_h=26,
                    grime=0.5, moss=0.28)
    board_seams(c, x0, x1, wall_top, base_y - 26, 24, 611, wm)
    timber_frame(c, x0, x1, wall_top, base_y, 612, posts=[x0 + 8, x1 - 8], rails=[wall_top + 9, 334],
                 post_w=14, rail_h=12)
    # open supply bay
    door(c, 334, base_y, 130, 130, 613, frame="wood", open_dark=0.96, double=True, iron=False,
         x_braces=False, step=True, wall_mask=wm)
    # supplies glimpsed inside the dark bay: a shelf, one crate and two sacks in deep shade
    c.draw_line([(274, base_y - 82), (394, base_y - 80)], (0.045, 0.035, 0.025, 0.75), 5.0)
    crate_pts = [(291, base_y - 54), (332, base_y - 52), (333, base_y - 11), (291, base_y - 9)]
    tex_poly_solid(c, rot90_tex(material("planks")), crate_pts, uv_scale=(0.22, 0.15), uv_offset=(0.24, 0.31),
                   brightness=0.62, tint=(0.86, 0.81, 0.72))
    c.draw_line([(291, base_y - 35), (332, base_y - 33)], (0.15, 0.11, 0.075, 0.85), 4.0)
    c.draw_line(crate_pts + [crate_pts[0]], (0.025, 0.02, 0.015, 0.88), 3.0)
    rng_s = random.Random(613)
    for sxx, syy, rxx, ryy in ((356, base_y - 27, 22, 20), (379, base_y - 23, 18, 17)):
        blob = organic_blob_points(sxx, syy, rxx, ryy, 12, rng_s, 0.08)
        tex_poly_solid(c, material("canvas"), blob, uv_scale=(0.2, 0.16), uv_offset=(rng_s.random(), 0.2),
                       brightness=0.56, tint=(0.90, 0.84, 0.70))
        c.draw_line(blob[-4:] + [blob[0]], (0.02, 0.018, 0.014, 0.85), 2.8)
        c.draw_line([(sxx - 8, syy - 8), (sxx + 2, syy - 4), (sxx - 2, syy + 6)], (0.05, 0.04, 0.03, 0.45), 2.0)
    # little dust glow in the doorway
    c.paint_mask(c.mask_ellipse(334, 412, 50, 48, blur=20) * c.mask_rect(276, 352, 394, 470),
                 (0.18, 0.13, 0.075), 0.30)
    window(c, 162, 342, 64, 66, 614, frame="wood", shutters="wood", lit=0.0, wall_mask=wm, soot=0.4)
    # roof
    fm = paint_roof(c, x0, x1, eave_y, ridge_y, back_y, "planks", 620, overhang=25, inset=36,
                    back_inset=26, sag=8, damage=0.42, moss=0.44, ridge_w=12, brightness=0.95,
                    uv_off=(0.22, 0.12))
    hole = [(156, 190), (188, 170), (228, 172), (248, 190), (236, 212), (198, 224), (164, 212)]
    paint_roof_hole(c, hole, 621, ember=False, fmask=fm)
    tarp_patch(c, [(368, 196), (440, 183), (458, 218), (426, 244), (382, 232)], 622,
               tint=(0.25, 0.29, 0.32), clip=fm, brightness=1.04)
    shadow_under_eave(c, x0, x1, eave_y, wm, depth=25, strength=0.82)
    out = finish_sprite(c, 623, grain=0.018, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "supply_shed.png")
    return {
        "name": "supply_shed", "w": W, "h": H, "anchor_y": base_y, "coll_w": 396, "coll_d": 110,
        "smoke_anchors": [], "lights": [],
        "group": "fade_building",
    }


# =====================================================================
# 5. 铁匠铺：石墙、砖石烟囱与被炉火映红的敞开工作间
# =====================================================================
def build_forge():
    W, H = 600, 534
    base_y, pad = 506, 28
    c = Canvas(W, H, 2)
    contact_shadows(c, 292, base_y - 2, 234, 22, strong=0.56)
    x0, x1 = 86, 500
    wall_top, eave_y, ridge_y, back_y = 300, 310, 146, 58
    wm = paint_wall(c, x0, wall_top, x1, base_y, "stone", 710, brightness=1.0, base_h=28,
                    grime=0.58, moss=0.2)
    # wooden lintel band under the eave
    draw_beam(c, (x0 - 6, wall_top + 16), (x1 + 6, wall_top + 16), 13, 711, mat="wood", brightness=0.84, shadow=True)
    # brick patches around the forge and chimney
    for (bx, by, bw, bh) in ((126, 392, 66, 44), (420, 342, 48, 38), (300, 322, 74, 28)):
        bm = c.mask_rect(bx, by, bx + bw, by + bh, radius=8, blur=3.0) * wm
        nb = noise2d(c.pw, c.ph, 12 * c.s, 3, 712)
        bm = clamp01((bm * (0.55 + 0.9 * nb) - 0.25) * 3.2)
        c.tex_rect(material("brick"), bx - 4, by - 4, bx + bw + 4, by + bh + 4,
                   uv_scale=(bw / 210.0, bh / 160.0), uv_offset=(0.2, 0.4), brightness=0.82,
                   tint=(0.9, 0.82, 0.76), mask=bm)
    # forge opening
    door(c, 380, base_y, 136, 144, 713, frame="stone", open_dark=1.0, double=False, iron=False,
         step=True, wall_mask=wm)
    open_m = c.mask_poly([(318, base_y - 2), (318, base_y - 136), (446, base_y - 136), (446, base_y - 2)])
    # coal glow and anvil silhouette
    glow = c.mask_ellipse(378, base_y - 40, 58, 50, blur=18.0) * open_m
    c.paint_mask(glow, (0.72, 0.30, 0.075), 0.80)
    c.paint_mask(c.mask_ellipse(372, base_y - 34, 32, 24, blur=11.0) * open_m, (0.98, 0.55, 0.16), 0.82)
    c.paint_mask(c.mask_ellipse(370, base_y - 30, 16, 12, blur=8.0) * open_m, (1.0, 0.86, 0.48), 0.60)
    # anvil
    c.draw_polygon([(396, base_y - 22), (428, base_y - 22), (424, base_y - 34), (400, base_y - 34)],
                   fill=(0.035, 0.032, 0.03, 0.95))
    c.draw_polygon([(384, base_y - 42), (434, base_y - 42), (444, base_y - 48), (428, base_y - 52),
                    (414, base_y - 52), (412, base_y - 38), (394, base_y - 38)], fill=(0.045, 0.043, 0.04, 0.96))
    c.draw_line([(388, base_y - 43), (432, base_y - 43)], (0.42, 0.30, 0.16, 0.55), 2.0)
    # sparks
    rng = random.Random(714)
    for _ in range(26):
        ex = 372 + rng.uniform(-44, 46)
        ey = base_y - 48 - rng.uniform(0, 78)
        c.draw_ellipse(ex, ey, rng.uniform(0.7, 1.8), rng.uniform(0.7, 1.6),
                       fill=(1.0, rng.uniform(0.5, 0.8), 0.22, rng.uniform(0.35, 0.9)))
    # soot plume above the forge mouth
    soot_pts = [(318, wall_top + 14), (446, wall_top + 14), (432, base_y - 130), (336, base_y - 130)]
    c.multiply(c.mask_poly(soot_pts, blur=9.0) * wm, (0.16, 0.145, 0.13), 0.55)
    # window with wooden shutters
    window(c, 178, 360, 72, 68, 715, frame="wood", shutters="wood", lit=0.22, wall_mask=wm, soot=0.65)
    # a rack of horseshoes / tools on the wall
    for k in range(4):
        hx = 228 + k * 19
        c.draw_line([(hx, 446), (hx, 470)], (0.06, 0.055, 0.05, 0.9), 3.4)
        c.draw_line([(hx - 6, 474), (hx + 6, 474)], (0.04, 0.04, 0.042, 0.9), 3.0)
    # roof
    fm = paint_roof(c, x0, x1, eave_y, ridge_y, back_y, "clay", 720, overhang=27, inset=42,
                    back_inset=30, sag=7, damage=0.30, moss=0.34, ridge_w=13, brightness=0.96,
                    uv_off=(0.32, 0.18))
    hole = [(432, 208), (462, 190), (488, 200), (498, 222), (478, 242), (446, 244), (428, 228)]
    paint_roof_hole(c, hole, 721, ember=False, fmask=fm)
    smoke_anchor = chimney(c, 204, 16, 242, 58, 722, mat="stone", roof_mask=fm, cap_h=15)
    c.multiply(c.mask_poly([(176, 16), (234, 16), (228, 86), (182, 82)], blur=5.0), (0.16, 0.15, 0.14), 0.55)
    # forge chimney breathing soot
    c.draw_ellipse(204, 22, 22, 6, fill=(0.015, 0.014, 0.013, 0.88))
    shadow_under_eave(c, x0, x1, eave_y, wm, depth=26, strength=0.84)
    ivy(c, [(x0 + 16, base_y - 2), (x0 + 12, 596), (x0 + 24, 536), (x0 + 16, 482)], wm, 723, density=0.55)
    out = finish_sprite(c, 724, grain=0.018, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "forge_shed.png")
    return {
        "name": "forge_shed", "w": W, "h": H, "anchor_y": base_y, "coll_w": 420, "coll_d": 114,
        "smoke_anchors": [(smoke_anchor[0] - W / 2, smoke_anchor[1] - base_y)],
        "lights": [{"x": 378 - W / 2, "y": base_y - 64 - base_y, "energy": 1.05, "scale": 1.75,
                    "color": (1.0, 0.54, 0.25)}],
        "group": "fade_building",
    }


# =====================================================================
# 6. 小教堂废墟：残存石砌山墙、尖拱窗、钟架与藤蔓
# =====================================================================
def build_chapel_ruin():
    W, H = 700, 750
    base_y, pad = 714, 36
    c = Canvas(W, H, 2)
    contact_shadows(c, 330, base_y - 2, 272, 24, strong=0.52)
    x0, x1 = 122, 532
    wall_top, apex_y = 418, 184
    cx = 327
    # snapped roof timbers and a slate remnant emerging from behind the right gable shoulder;
    # their inner ends are covered by the gable wall painted below
    frag = [(430, 302), (498, 272), (530, 318), (472, 352), (438, 334)]
    tex_poly_solid(c, material("slate"), [(430, 272), (530, 272), (530, 352), (430, 352)],
                   uv_scale=(0.42, 0.32), uv_offset=(0.32, 0.24), brightness=0.78, clip_points=frag)
    c.draw_line(frag[:3], (0.05, 0.04, 0.03, 0.72), 2.6)
    c.draw_line(frag[2:] + [frag[0]], (0.03, 0.025, 0.02, 0.82), 2.8)
    draw_beam(c, (432, 330), (606, 250), 13, 810, mat="burnt", brightness=0.82, shadow=True)
    draw_beam(c, (446, 362), (628, 318), 10, 811, mat="burnt", brightness=0.76, shadow=True)
    draw_beam(c, (606, 250), (640, 208), 6, 812, mat="burnt", brightness=0.76, shadow=True, end_caps=True)
    # main wall
    gable_poly = [(x0 - 2, wall_top), (x1 + 2, wall_top), (cx, apex_y)]
    # draw gable first (stone, textured) then wall rect so the base seam aligns
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(material("stone"), [(x0, wall_top - 4), (x1, wall_top - 4), (x1, apex_y), (x0, apex_y)],
               uv_scale=((x1 - x0) / 430.0, (wall_top - apex_y) / 320.0), uv_offset=(0.24, 0.12),
               brightness=1.02, clip_points=gable_poly)
    gm = c.mask_poly(gable_poly)
    c.arr[..., 3] = np.maximum(alpha_before, gm)
    c.add(c.gradient_mask(x0, apex_y, x1, wall_top, axis="h", start=1.0, end=0.0) * gm, (0.10, 0.085, 0.065), 0.8)
    c.multiply(c.gradient_mask(x0, apex_y, x1, wall_top, axis="h", start=0.0, end=1.0) * gm, (0.68, 0.67, 0.65), 0.85)
    c.multiply(c.gradient_mask(x0, apex_y, x1, wall_top, axis="v", start=0.82, end=1.0) * gm, (0.74, 0.72, 0.69), 0.7)
    wm_rect = paint_wall(c, x0, wall_top, x1, base_y, "stone", 820, brightness=0.99, base_h=42,
                         grime=0.62, moss=0.30)
    c.multiply(c.gradient_mask(x0, wall_top, x1, base_y, axis="v", start=0.75, end=1.0) * gm * (1.0 - np.clip(
        (np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / c.s - (wall_top - 2)) / 6.0, 0, 1)), (0.72, 0.70, 0.67), 0.8)
    wall_mask = np.maximum(wm_rect, gm)
    # gable coping stones along the two slopes
    for a, b, lit in (((x0 - 8, wall_top + 2), (cx, apex_y - 4), True), ((cx, apex_y - 4), (x1 + 8, wall_top + 2), False)):
        c.draw_line([(a[0], a[1] + 6), (b[0], b[1] + 6)], (0.025, 0.023, 0.02, 0.85), 17.0)
        c.draw_line([a, b], (0.29, 0.27, 0.235, 1.0), 13.0)
        c.draw_line([(a[0], a[1] - 3), (b[0], b[1] - 3)], (0.50, 0.46, 0.39, 0.42 if lit else 0.25), 3.0)
    for t in (0.2, 0.4, 0.6, 0.8):
        px = lerp(x0 - 8, cx, t)
        py = lerp(wall_top + 2, apex_y - 4, t)
        c.draw_line([(px - 4, py + 5), (px + 5, py - 5)], (0.06, 0.055, 0.05, 0.55), 2.0)
        qx = lerp(cx, x1 + 8, t)
        qy = lerp(apex_y - 4, wall_top + 2, t)
        c.draw_line([(qx - 5, qy - 5), (qx + 4, qy + 5)], (0.06, 0.055, 0.05, 0.55), 2.0)
    # buttresses
    for bx0, bx1, lit in ((x0 - 12, x0 + 10, True), (x1 - 10, x1 + 12, False)):
        c.draw_polygon([(bx0 + 6, 436), (bx1 + 8, 446), (bx1 + 9, base_y + 2), (bx0 + 5, base_y + 2)],
                       fill=(0.015, 0.014, 0.012, 0.42))
        c.tex_rect(material("stone"), bx0, 430, bx1, base_y, uv_scale=(0.26, (base_y - 430) / 300.0),
                   uv_offset=(0.1 if lit else 0.6, 0.3), brightness=0.98 if lit else 0.84)
        c.add(c.gradient_mask(bx0, 430, bx1, base_y, axis="h", start=1.0, end=0.0), (0.12, 0.10, 0.08), 0.85)
        c.draw_line([(bx0, 432), (bx1, 432)], (0.06, 0.055, 0.05, 0.8), 3.0)
        c.draw_line([(bx0, 432), (bx0, base_y)], (0.035, 0.03, 0.025, 0.75), 3.0)
        c.draw_line([(bx1, 432), (bx1, base_y)], (0.025, 0.022, 0.02, 0.8), 3.2)
    # gothic door (mostly intact, dark interior gap)
    door_cx, door_bottom = cx, base_y
    door_hw, door_spring, door_apex = 62, 590, 520
    inner, outer = _arch_stone_frame(c, door_cx, door_bottom, door_hw, door_spring, door_apex, fw=18, seed=830)
    c.draw_polygon(inner, fill=(0.018, 0.016, 0.014, 1.0))
    # door leaf in the arch (seen from below, slightly ajar)
    leaf_pts = [(door_cx - door_hw + 6, door_bottom - 2), (door_cx - door_hw + 6, door_spring + 12),
                (door_cx - 28, door_apex + 30), (door_cx + 10, door_bottom - 2)]
    tex_poly_solid(c, rot90_tex(material("planks")),
                   [(door_cx - door_hw, door_apex + 10), (door_cx + door_hw, door_apex + 10),
                    (door_cx + door_hw, door_bottom), (door_cx - door_hw, door_bottom)],
                   uv_scale=(0.42, 0.46), uv_offset=(0.25, 0.2), brightness=0.72, clip_points=leaf_pts)
    lm = c.mask_poly(leaf_pts)
    c.multiply(c.gradient_mask(door_cx - door_hw, door_apex, door_cx + door_hw, door_bottom, axis="v",
                               start=0.9, end=0.6) * lm, (0.55, 0.52, 0.48), 0.8)
    # gap showing darkness on the right side
    gap = [(door_cx + 12, door_bottom - 2), (door_cx + 8, door_apex + 34), (door_cx + door_hw - 4, door_spring + 14),
           (door_cx + door_hw - 4, door_bottom - 2)]
    c.draw_polygon(gap, fill=(0.008, 0.008, 0.008, 0.92))
    c.draw_line(leaf_pts + [leaf_pts[0]], (0.02, 0.018, 0.016, 0.82), 2.8)
    for yy, p0, p1 in ((door_bottom - 92, door_cx - 50, door_cx - 4), (door_bottom - 44, door_cx - 52, door_cx + 2)):
        c.draw_line([(p0, yy), (p1, yy)], (0.035, 0.035, 0.036, 0.92), 3.6)
        c.draw_ellipse(p0 + 4, yy, 3.2, 3.2, fill=(0.05, 0.05, 0.05, 0.95))
    c.draw_ellipse(door_cx - 18, door_bottom - 70, 6.0, 6.0, outline=(0.03, 0.03, 0.03, 0.95), width=2.6)
    # broad worn steps
    for i, (sw, sy) in enumerate(((96, 6), (112, 14))):
        c.draw_polygon([(door_cx - sw, door_bottom - 4 + i * 0), (door_cx + sw, door_bottom - 4),
                        (door_cx + sw + 10, door_bottom + sy + 4 + i * 6), (door_cx - sw - 10, door_bottom + sy + 4 + i * 6)],
                       fill=(0.19 + i * 0.025, 0.18 + i * 0.024, 0.155 + i * 0.02, 1.0))
        c.draw_line([(door_cx - sw, door_bottom - 3), (door_cx + sw, door_bottom - 3)],
                    (0.52, 0.47, 0.39, 0.48), 2.2)
        c.draw_line([(door_cx - sw - 10, door_bottom + sy + 4 + i * 6), (door_cx + sw + 10, door_bottom + sy + 4 + i * 6)],
                    (0.025, 0.022, 0.02, 0.72), 3.0)
    # side lancet windows
    _lancet_window(c, 194, 622, 28, 526, 466, 831, broken=False)
    _lancet_window(c, 460, 618, 28, 522, 462, 832, broken=True)
    # gable lancet and oculus
    _lancet_window(c, cx, 498, 38, 382, 310, 833, broken=True)
    c.draw_ellipse(cx, 250, 25, 25, fill=(0.24, 0.225, 0.20, 1.0))
    c.draw_ellipse(cx, 250, 17, 17, fill=(0.025, 0.03, 0.035, 1.0))
    c.draw_ellipse(cx, 250, 17, 17, outline=(0.06, 0.055, 0.05, 0.9), width=2.6)
    c.draw_line([(cx - 17, 250), (cx + 17, 250)], (0.07, 0.065, 0.055, 0.85), 3.0)
    c.draw_line([(cx, 233), (cx, 267)], (0.07, 0.065, 0.055, 0.85), 3.0)
    # bellcote at the apex
    for px0_, px1_ in ((cx - 31, cx - 17), (cx + 17, cx + 31)):
        c.tex_rect(material("stone"), px0_, 112, px1_, 196, uv_scale=(0.14, 0.28), uv_offset=(0.4, 0.2),
                   brightness=0.96)
        c.draw_line([(px0_, 112), (px0_, 196)], (0.42, 0.38, 0.32, 0.45), 2.0)
        c.draw_line([(px1_, 112), (px1_, 196)], (0.03, 0.028, 0.025, 0.78), 2.4)
    c.tex_rect(material("stone"), cx - 43, 96, cx + 43, 116, uv_scale=(0.3, 0.08), uv_offset=(0.1, 0.5),
               brightness=1.0)
    c.draw_line([(cx - 43, 97), (cx + 43, 97)], (0.5, 0.45, 0.38, 0.5), 2.4)
    c.draw_line([(cx - 43, 117), (cx + 43, 117)], (0.025, 0.022, 0.02, 0.8), 3.0)
    # little roof over the bell
    c.draw_polygon([(cx - 50, 96), (cx, 60), (cx + 50, 96)], fill=(0.085, 0.08, 0.075, 1.0))
    c.draw_line([(cx - 50, 96), (cx, 60)], (0.45, 0.40, 0.34, 0.5), 2.4)
    c.draw_line([(cx, 60), (cx + 50, 96)], (0.03, 0.027, 0.025, 0.8), 2.8)
    # bell silhouette
    c.draw_polygon([(cx - 5, 134), (cx + 5, 134), (cx + 9, 146), (cx + 13, 170), (cx + 18, 178),
                    (cx - 18, 178), (cx - 13, 170), (cx - 9, 146)], fill=(0.14, 0.125, 0.085, 1.0))
    c.draw_ellipse(cx, 136, 4, 5, outline=(0.06, 0.055, 0.045, 0.9), width=2.2)
    c.draw_ellipse(cx, 181, 4.0, 4.0, fill=(0.08, 0.072, 0.055, 1.0))
    c.draw_line([(cx - 15, 176), (cx + 15, 176)], (0.42, 0.34, 0.20, 0.42), 2.0)
    # ivy, cracks, bullet scars
    ivy(c, [(116, base_y - 10), (130, 600), (118, 512), (150, 456), (206, 432)], wall_mask, 840, density=0.95,
        leaf_color=(0.09, 0.14, 0.065))
    ivy(c, [(534, 700), (520, 616), (536, 548), (510, 486)], np.maximum(wall_mask, 0), 841, density=0.55,
        leaf_color=(0.085, 0.125, 0.06))
    rng = random.Random(842)
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    crack_paths = [[(250, 434), (264, 456), (256, 480), (276, 500)],
                   [(398, 240), (416, 262), (408, 292), (428, 316), (420, 340)],
                   [(354, 604), (370, 622), (364, 646), (386, 664), (380, 690)]]
    for pts in crack_paths:
        d.line(c.PS(pts), fill=(8, 7, 6, 165), width=max(1, int(2.2 * c.s)))
        for i in range(len(pts) - 1):
            mx = (pts[i][0] + pts[i + 1][0]) * 0.5
            my = (pts[i][1] + pts[i + 1][1]) * 0.5
            d.line(c.PS([(mx, my), (mx + rng.uniform(-14, 14), my + rng.uniform(6, 16))]),
                   fill=(8, 7, 6, 110), width=max(1, int(1.2 * c.s)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= wall_mask
    c.composite(lay)
    for _ in range(11):
        bx = rng.uniform(x0 + 26, x1 - 26)
        by = rng.uniform(470, base_y - 30)
        if abs(bx - cx) < 88 or abs(bx - 194) < 48 or abs(bx - 460) < 48:
            by = rng.uniform(450, 630)
        c.draw_ellipse(bx, by, rng.uniform(2.0, 3.8), rng.uniform(2.0, 3.4), fill=(0.03, 0.027, 0.024, 0.75))
        c.draw_ellipse(bx - 1, by - 1, 1.2, 1.0, fill=(0.53, 0.47, 0.38, 0.22))
    # rubble at both corners
    _rubble(c, 112, base_y - 4, 100, 850, count=11)
    _rubble(c, 562, base_y - 6, 150, 851, count=16)
    out = finish_sprite(c, 852, grain=0.02, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "chapel_ruin.png")
    return {
        "name": "chapel_ruin", "w": W, "h": H, "anchor_y": base_y, "coll_w": 444, "coll_d": 152,
        "smoke_anchors": [],
        "lights": [{"x": cx - W / 2, "y": 616 - base_y, "energy": 0.36, "scale": 1.32,
                    "color": (1.0, 0.66, 0.36)}],
        "group": "fade_building",
    }


# =====================================================================
# 7. 木制瞭望塔：高脚支架、平台、茅草顶岗亭与梯子
# =====================================================================
def build_watchtower():
    W, H = 440, 720
    base_y, pad = 690, 30
    c = Canvas(W, H, 2)
    contact_shadows(c, 220, base_y - 2, 152, 23, strong=0.58)
    cx = 218
    # dark void between the legs
    c.draw_polygon([(146, 372), (286, 372), (292, 678), (140, 678)], fill=(0.022, 0.02, 0.018, 0.93))
    # rear legs
    draw_beam(c, (158, 356), (172, 678), 15, 910, mat="wood", brightness=0.62, shadow=True)
    draw_beam(c, (278, 356), (262, 678), 15, 911, mat="wood", brightness=0.58, shadow=True)
    # horizontal girts and cross braces
    for yy in (422, 508, 596):
        draw_beam(c, (134, yy), (300, yy), 11, 912 + yy, mat="wood", brightness=0.72, shadow=True)
    draw_beam(c, (146, 676), (292, 520), 12, 916, mat="wood", brightness=0.80, shadow=True)
    draw_beam(c, (290, 676), (150, 520), 12, 917, mat="wood", brightness=0.76, shadow=True)
    draw_beam(c, (146, 506), (290, 428), 10, 918, mat="wood", brightness=0.74, shadow=True)
    # platform support struts
    draw_beam(c, (154, 412), (88, 356), 13, 919, mat="wood", brightness=0.78, shadow=True)
    draw_beam(c, (286, 412), (336, 356), 13, 920, mat="wood", brightness=0.70, shadow=True)
    # front legs
    draw_beam(c, (124, 688), (150, 360), 21, 921, mat="wood", brightness=0.94, shadow=True)
    draw_beam(c, (312, 688), (282, 360), 21, 922, mat="wood", brightness=0.80, shadow=True)
    # iron brackets on the legs
    for (bx, by) in ((134, 596), (154, 508), (300, 596), (280, 508)):
        c.draw_line([(bx - 13, by), (bx + 13, by)], (0.04, 0.04, 0.043, 0.92), 5.0)
        c.draw_ellipse(bx - 9, by, 2.0, 2.0, fill=(0.33, 0.31, 0.28, 0.7))
        c.draw_ellipse(bx + 9, by, 2.0, 2.0, fill=(0.33, 0.31, 0.28, 0.7))
    # deck: top plank plane and front fascia
    deck_top = [(92, 352), (348, 352), (318, 310), (122, 310)]
    tex_poly_solid(c, material("planks"), [(92, 310), (348, 310), (348, 354), (92, 354)],
                   uv_scale=(1.15, 0.16), uv_offset=(0.22, 0.11), brightness=0.82, clip_points=deck_top)
    dm = c.mask_poly(deck_top)
    c.multiply(c.gradient_mask(92, 310, 348, 354, axis="v", start=0.85, end=1.0) * dm, (0.7, 0.68, 0.65), 0.8)
    c.add(c.gradient_mask(92, 310, 348, 354, axis="h", start=1.0, end=0.0) * dm, (0.10, 0.085, 0.065), 0.7)
    draw_beam(c, (86, 356), (354, 356), 23, 923, mat="wood", brightness=0.90, shadow=True)
    c.draw_line([(84, 368), (356, 368)], (0.02, 0.018, 0.016, 0.8), 4.0)
    # guard rail: posts and top rail
    for (rx, ry0, ry1) in ((94, 356, 298), (350, 356, 298), (122, 352, 300), (320, 352, 300)):
        draw_beam(c, (rx, ry1), (rx + (rx - cx) * 0.02, ry0), 10, 924 + rx, mat="wood", brightness=0.86, shadow=True)
    draw_beam(c, (88, 304), (356, 304), 9, 930, mat="wood", brightness=0.88, shadow=True)
    # cabin
    cx0, cx1 = 134, 302
    cab_top, cab_eave, cab_ridge, cab_back = 206, 216, 116, 48
    cwm = paint_wall(c, cx0, cab_top, cx1, 334, "planks", 940, brightness=0.92, base_h=0,
                     grime=0.45, moss=0.15)
    board_seams(c, cx0, cx1, cab_top, 334, 22, 941, cwm)
    timber_frame(c, cx0, cx1, cab_top, 334, 942, posts=[cx0 + 7, cx1 - 7], rails=[cab_top + 8, 334],
                 post_w=11, rail_h=10)
    door(c, 256, 334, 52, 90, 943, frame="wood", open_dark=1.0, double=False, iron=False, step=False,
         wall_mask=cwm)
    window(c, 184, 246, 58, 54, 944, frame="wood", shutters=None, lit=0.78, wall_mask=cwm, soot=0.25)
    # roof
    fm = paint_roof(c, cx0, cx1, cab_eave, cab_ridge, cab_back, "thatch", 945, overhang=28, inset=30,
                    back_inset=22, sag=6, damage=0.34, moss=0.40, ridge_w=14, brightness=0.96,
                    uv_off=(0.42, 0.16))
    hole = [(196, 172), (224, 154), (254, 160), (268, 180), (252, 198), (218, 202), (198, 190)]
    paint_roof_hole(c, hole, 946, ember=False, fmask=fm)
    shadow_under_eave(c, cx0, cx1, cab_eave, cwm, depth=22, strength=0.8)
    # railing/sandbags in the foreground of the platform (in front of the cabin)
    draw_beam(c, (90, 308), (356, 308), 8, 947, mat="wood", brightness=0.84, shadow=False)
    # ladder leaning on the right
    draw_beam(c, (326, 348), (304, 688), 8, 950, mat="wood", brightness=0.82, shadow=True)
    draw_beam(c, (356, 348), (334, 688), 8, 951, mat="wood", brightness=0.74, shadow=True)
    for k in range(1, 12):
        t = k / 12.0
        lx0 = lerp(329, 308, t)
        lx1 = lerp(359, 338, t)
        ly = lerp(352, 684, t)
        draw_beam(c, (lx0 - 2, ly), (lx1 - 2, ly), 6, 952 + k, mat="wood", brightness=0.80, shadow=False)
    # hanging torn banner
    c.draw_polygon([(116, 320), (136, 324), (133, 392), (118, 378), (112, 402), (108, 350)],
                   fill=(0.085, 0.10, 0.125, 0.95))
    c.draw_line([(111, 322), (133, 329)], (0.55, 0.48, 0.38, 0.35), 2.0)
    out = finish_sprite(c, 953, grain=0.018, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "watchtower.png")
    return {
        "name": "watchtower", "w": W, "h": H, "anchor_y": base_y, "coll_w": 168, "coll_d": 94,
        "smoke_anchors": [],
        "lights": [{"x": 184 - W / 2, "y": 272 - base_y, "energy": 0.34, "scale": 1.05,
                    "color": (1.0, 0.67, 0.36)}],
        "group": "fade_building",
    }


# =====================================================================
# 8. 南侧农舍：低矮石木小屋、茅草/油布混合屋顶
# =====================================================================
def build_cottage():
    W, H = 600, 556
    base_y, pad = 524, 32
    c = Canvas(W, H, 2)
    contact_shadows(c, 292, base_y - 2, 236, 22, strong=0.55)
    x0, x1 = 84, 490
    wall_top, eave_y, ridge_y, back_y = 290, 300, 132, 48
    wm = paint_wall(c, x0, wall_top, x1, base_y, "plaster", 1010, brightness=0.97, exposure=0.24,
                    base_h=40, grime=0.52, moss=0.25)
    timber_frame(c, x0, x1, wall_top, base_y, 1011, posts=[x0 + 8, 242, 368, x1 - 8],
                 rails=[wall_top + 9, 386], post_w=12, rail_h=11)
    draw_beam(c, (92, 468), (136, 392), 10, 1012, mat="wood", brightness=0.80, shadow=True)
    draw_beam(c, (482, 468), (438, 392), 10, 1013, mat="wood", brightness=0.76, shadow=True)
    window(c, 172, 368, 76, 78, 1014, frame="stone", shutters="green", lit=0.58, wall_mask=wm, soot=0.4,
           broken=False)
    door(c, 326, base_y, 90, 110, 1015, frame="wood", open_dark=0.0, double=False, iron=True,
         wall_mask=wm, step=True)
    window(c, 432, 374, 52, 56, 1016, frame="wood", shutters=None, lit=0.0, boarded=True, wall_mask=wm,
           soot=0.35)
    # small boot-scraper / iron hook by the door
    c.draw_line([(376, 452), (398, 452)], (0.04, 0.038, 0.035, 0.9), 3.4)
    c.draw_line([(398, 452), (398, 466)], (0.04, 0.038, 0.035, 0.9), 2.4)
    # roof: storm (thatch with slate patches)
    fm = paint_roof(c, x0, x1, eave_y, ridge_y, back_y, "storm", 1020, overhang=28, inset=42,
                    back_inset=28, sag=11, damage=0.38, moss=0.44, ridge_w=16, brightness=0.95,
                    uv_off=(0.28, 0.33))
    hole = [(158, 206), (190, 184), (232, 186), (252, 206), (238, 228), (198, 236), (166, 226)]
    paint_roof_hole(c, hole, 1021, ember=False, fmask=fm)
    smoke_anchor = chimney(c, 424, 24, 182, 44, 1022, mat="brick", roof_mask=fm, cap_h=13)
    c.multiply(c.mask_poly([(401, 24), (447, 24), (444, 84), (405, 80)], blur=4.0), (0.15, 0.14, 0.13), 0.55)
    shadow_under_eave(c, x0, x1, eave_y, wm, depth=27, strength=0.83)
    ivy(c, [(x0 + 10, base_y - 4), (x0 + 8, 590), (x0 + 18, 520), (x0 + 8, 462), (x0 + 26, 404)],
        wm, 1023, density=0.75)
    # firewood stacked against the left side (painted as part of the scene)
    fw_x0, fw_y0 = x0 - 34, base_y - 58
    for row in range(3):
        for col in range(4):
            lx = fw_x0 + col * 19 + (row % 2) * 7
            ly = fw_y0 + row * 17
            c.draw_polygon([(lx + 2, ly), (lx + 16, ly - 1), (lx + 17, ly + 13), (lx + 2, ly + 14)],
                           fill=(0.16 - row * 0.012, 0.125 - row * 0.01, 0.08, 1.0))
            c.draw_ellipse(lx + 16, ly + 6.0, 4.0, 6.0, fill=(0.22, 0.18, 0.12, 1.0))
            c.draw_ellipse(lx + 16, ly + 6.0, 2.0, 3.0, fill=(0.10, 0.08, 0.055, 0.85))
            c.draw_line([(lx + 3, ly + 1), (lx + 14, ly)], (0.42, 0.35, 0.25, 0.22), 1.6)
    contact_shadow(c, fw_x0 + 36, base_y - 2, 46, 10, alpha=0.45, blur=6.0)
    out = finish_sprite(c, 1024, grain=0.018, darken=0.98, silhouette_rim=0.55)
    save_png(out, OUT / "buildings" / "cottage_small.png")
    return {
        "name": "cottage_small", "w": W, "h": H, "anchor_y": base_y, "coll_w": 406, "coll_d": 112,
        "smoke_anchors": [(smoke_anchor[0] - W / 2, smoke_anchor[1] - base_y)],
        "lights": [{"x": 172 - W / 2, "y": 420 - base_y, "energy": 0.34, "scale": 1.20,
                    "color": (1.0, 0.68, 0.38)}],
        "group": "fade_building",
    }


BUILDERS = [
    ("command_farmhouse", build_command_house),
    ("barn_large", build_barn_large),
    ("farmhouse_ruined", build_farmhouse_ruined),
    ("supply_shed", build_supply_shed),
    ("forge_shed", build_forge),
    ("chapel_ruin", build_chapel_ruin),
    ("watchtower", build_watchtower),
    ("cottage_small", build_cottage),
]


def main(only=None):
    meta = {}
    preview = []
    meta_path = Path(__file__).with_name("building_meta.json")
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    for name, fn in BUILDERS:
        if only and name not in only:
            continue
        if only and len(only) < len(BUILDERS) and not only:
            continue
        t0 = time.time()
        m = fn()
        meta[name] = m
        preview.append((name, np.asarray(__import__("PIL").Image.open(OUT / "buildings" / f"{name}.png").convert("RGBA"),
                                          dtype=np.float32) / 255.0))
        print(f"built {name} in {time.time() - t0:.1f}s ({m['w']}x{m['h']})")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if preview:
        contact_sheet(preview, PREVIEW / "buildings_sheet.png", cols=2, cell=(820, 800))
    return meta


if __name__ == "__main__":
    main(sys.argv[1:] or None)
