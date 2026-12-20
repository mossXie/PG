"""Ground tile, macro terrain overlay, decals, mist and lighting/FX textures."""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from dw_art import (OUT, PREVIEW, Canvas, add_grain, blend, clamp01, contact_sheet, gaussian, grade, lerp, load_cc0,
                    noise_tex, noise2d, organic_blob_points, periodic_noise, quantize_painterly, resize, save_png,
                    to_pil)
from dw_building_parts import finish_sprite
from dw_materials import make_ground_forest, material


TERRAIN_DIR = OUT / "terrain"
FX_DIR = OUT / "fx"
TERRAIN_META = Path(__file__).with_name("terrain_meta.json")

MAP_HALF = 2048.0
OVR = 2048  # overlay pixels, 2 world px per px
SCALE = OVR / (MAP_HALF * 2.0)


def w2p(x, y):
    return ((x + MAP_HALF) * SCALE, (y + MAP_HALF) * SCALE)


def wlen(v):
    return v * SCALE


MAIN_ROAD_SOUTH = [(148, 2048), (128, 1660), (96, 1340), (72, 1080), (58, 850), (64, 660), (76, 520), (66, 400)]
MAIN_ROAD_COURT = [(66, 400), (48, 270), (26, 160), (0, 60), (-38, -60)]
MAIN_ROAD_NORTH = [(-38, -60), (-84, -240), (-128, -420), (-156, -640), (-180, -820), (-204, -1000), (-196, -1160),
                   (-216, -1390), (-300, -1650), (-400, -2048)]
ROAD_BARN = [(-100, -120), (-330, -142), (-640, -190), (-900, -230), (-1010, -170), (-1090, -60)]
ROAD_RUIN = [(14, -40), (260, -150), (560, -210), (830, -255), (985, -300), (1080, -180)]
ROAD_SHED = [(-60, 470), (-280, 500), (-470, 525), (-640, 560)]
ROAD_FORGE = [(190, 430), (390, 462), (560, 478), (675, 510)]
ROAD_TOWER = [(430, 530), (660, 630), (880, 710), (1060, 760)]
ROAD_COTTAGE = [(56, 720), (64, 900), (72, 1030), (86, 1140)]
ROAD_CHAPEL = [(-176, -660), (-160, -786), (-152, -900), (-140, -1010), (-152, -1088)]


def catmull(pts, per=8):
    if len(pts) < 3:
        return pts
    out = []
    ext = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(pts[-1])
    return out


def offset_polyline(pts, dist):
    out = []
    n = len(pts)
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        out.append((p[0] - dy / ln * dist, p[1] + dx / ln * dist))
    return out


def _tile_tex(tex, w, h, period_px, offset=(0, 0)):
    period = max(8, int(round(period_px)))
    small = np.asarray(to_pil(tex[..., :3]).resize((period, period), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    reps_y = int(math.ceil(h / period)) + 1
    reps_x = int(math.ceil(w / period)) + 1
    t = np.tile(small, (reps_y, reps_x, 1))
    return np.ascontiguousarray(t[offset[1]:offset[1] + h, offset[0]:offset[0] + w])


def _line_mask(w, h, polylines, widths, blur=3.0, closed=False):
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    for pts, wd in zip(polylines, widths):
        if isinstance(wd, (list, tuple)):
            for i in range(len(pts) - 1):
                ww = wd[min(i, len(wd) - 1)]
                d.line([pts[i], pts[i + 1]], fill=255, width=max(1, int(round(ww))))
                r = ww * 0.5
                d.ellipse([pts[i][0] - r, pts[i][1] - r, pts[i][0] + r, pts[i][1] + r], fill=255)
        else:
            d.line(pts, fill=255, width=max(1, int(round(wd))), joint="curve")
            r = wd * 0.5
            for p in (pts[0], pts[-1]):
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=255)
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(img, dtype=np.float32) / 255.0


def build_overlay():
    W = H = OVR
    c = Canvas(W, H, 1)
    rng = random.Random(20261220)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    wx = xx / SCALE - MAP_HALF
    wy = yy / SCALE - MAP_HALF
    # world textures (all tile seamlessly enough at macro scale)
    forest_tex = grade(load_cc0("Ground106", 1024), sat=0.40, brightness=0.42, contrast=1.06, tint=(0.82, 0.86, 0.76))
    clear_tex = grade(blend(load_cc0("Ground106", 1024), load_cc0("Ground111", 1024), 0.28),
                      sat=0.36, brightness=0.88, contrast=1.10, tint=(0.92, 0.92, 0.84))
    rubble_tex = grade(load_cc0("Ground111", 1024), sat=0.32, brightness=0.76, contrast=1.12, tint=(0.91, 0.90, 0.82))
    wet_tex = grade(load_cc0("Ground100", 1024), sat=0.32, brightness=0.92, contrast=1.18, tint=(0.86, 0.89, 0.82))
    road_tex = blend(rubble_tex, wet_tex, 0.40)
    road_tex = grade(road_tex, sat=0.36, brightness=1.02, contrast=1.10, tint=(0.95, 0.94, 0.86))
    court_tex = grade(blend(wet_tex, rubble_tex, 0.35), sat=0.34, brightness=0.96, contrast=1.12, tint=(0.93, 0.93, 0.85))

    tile_f = _tile_tex(forest_tex, W, H, 512, (64, 32))
    tile_c = _tile_tex(clear_tex, W, H, 512, (192, 96))
    tile_r = _tile_tex(road_tex, W, H, 512, (300, 80))
    tile_w = _tile_tex(court_tex, W, H, 512, (420, 100))

    def add_layer(rgb, alpha_mask):
        a = clamp01(alpha_mask)
        rgb_arr = np.asarray(rgb, dtype=np.float32)
        if rgb_arr.ndim == 1:
            rgb_arr = rgb_arr[None, None, :]
        if rgb_arr.shape[0] == 1 and rgb_arr.shape[1] == 1:
            rgb_arr = np.broadcast_to(rgb_arr, a.shape + (3,))
        c.composite(np.dstack([clamp01(rgb_arr), a]))

    # ---- 1. darker leaf-litter floor toward map edges ----
    edge_d = np.maximum(np.abs(wx) / 2048.0, np.abs(wy) / 2048.0)
    outer = np.clip((edge_d - 0.58) / 0.42, 0, 1) ** 1.4
    nedge = noise2d(W, H, 180, 4, 11)
    outer_a = clamp01(outer * (0.45 + 0.55 * nedge)) * 0.42
    add_layer(tile_f * 0.88, outer_a)

    # ---- 2. broad clearing & trampled yard ----
    clear_m = c.mask_ellipse(*w2p(20, 260), wlen(1240), wlen(1010), blur=55.0)
    nclr = noise2d(W, H, 150, 4, 21)
    nr = noise2d(W, H, 55, 4, 22)
    clear_a = clamp01((clear_m * (0.62 + 0.50 * nclr) - 0.14) * 2.0) * 0.66
    add_layer(tile_c, clear_a)
    # slightly lighter, dusty trampled ellipse around the camp
    yard_m = c.mask_ellipse(*w2p(80, 320), wlen(590), wlen(470), blur=65.0)
    yard_a = clamp01(yard_m * (0.55 + 0.45 * nclr)) * 0.44
    add_layer(tile_w * 1.04, yard_a)
    # dark earth immediately under trees / outside clearing
    nmoss = periodic_noise(W, H, 128, 4, 31)
    moss_m = clamp01((nmoss - 0.53) * 2.2) * np.clip((0.98 - clear_m) * 1.2, 0, 0.8)
    moss_rgb = np.asarray([0.23, 0.27, 0.145], dtype=np.float32)[None, None, :] * (0.75 + 0.5 * nmoss[..., None])
    add_layer(moss_rgb, clamp01(moss_m * 0.47))

    # ---- 3. roads ----
    roads = [  # (world pts, world width, opacity, tex_mix)
        (MAIN_ROAD_SOUTH, 156, 0.96, 1.0),
        (MAIN_ROAD_COURT, 138, 0.55, 0.6),
        (MAIN_ROAD_NORTH, 124, 0.92, 1.0),
        (ROAD_BARN, 104, 0.88, 0.9),
        (ROAD_RUIN, 100, 0.86, 0.9),
        (ROAD_SHED, 82, 0.80, 0.85),
        (ROAD_FORGE, 88, 0.82, 0.85),
        (ROAD_TOWER, 80, 0.78, 0.8),
        (ROAD_COTTAGE, 114, 0.92, 1.0),
        (ROAD_CHAPEL, 88, 0.82, 0.85),
    ]
    road_all = np.zeros((H, W), dtype=np.float32)
    nroute = noise2d(W, H, 26, 4, 41)
    for pts, width, opacity, mix_ in roads:
        sm = catmull(pts, per=10)
        px = [w2p(*p) for p in sm]
        widths = [wlen(width) * (0.86 + 0.24 * math.sin(i * 0.35 + road_all.sum() * 0.0001)) for i in range(len(px) - 1)]
        m = _line_mask(W, H, [px], [widths], blur=5.0)
        # break up the edges with noise, keep the centre solid
        m = clamp01(m * (1.15 + 0.35 * (nroute - 0.5)) - 0.08)
        m = clamp01(m * 1.25)
        alpha = m * opacity
        if mix_ >= 0.6:
            rgb = tile_r * 0.98
        else:
            rgb = blend(tile_w, tile_r, 0.45)
        add_layer(rgb, alpha)
        road_all = np.maximum(road_all, m * 0.9)
    # worn darker centre + wheel ruts on major roads
    ruts = []
    for pts, width in ((MAIN_ROAD_SOUTH, 156), (MAIN_ROAD_NORTH, 124), (MAIN_ROAD_COURT, 138)):
        sm = catmull(pts, per=14)
        for side in (-1, 1):
            off = offset_polyline(sm, side * width * 0.22)
            ruts.append([w2p(*p) for p in off])
    rut_m = _line_mask(W, H, ruts, [5.0, 5.0] * (len(ruts) // 2), blur=2.2)
    add_layer(np.asarray([0.13, 0.105, 0.075], dtype=np.float32)[None, None, :] * (0.8 + 0.4 * nr[..., None]),
              clamp01(rut_m * 0.42) * np.maximum(road_all, 0.25))
    # hoof/foot churn flecks along roads
    for _ in range(360):
        idx = rng.randrange(len(ruts))
        pnt = ruts[idx][rng.randrange(len(ruts[idx]))]
        px_ = pnt[0] + rng.uniform(-54, 54)
        py_ = pnt[1] + rng.uniform(-30, 30)
        rr = rng.uniform(2.0, 6.5)
        c.draw_ellipse(px_, py_, rr, rr * 0.45, fill=rng.choice(
            [(0.10, 0.08, 0.055, rng.uniform(0.2, 0.45)), (0.36, 0.30, 0.21, rng.uniform(0.15, 0.32))]))

    # ---- 4. scorched / burnt areas ----
    scorches = [
        (1030, -260, 390, 280, 0.80), (1370, 250, 230, 180, 0.70), (-1330, 470, 250, 190, 0.68),
        (1470, 1120, 260, 200, 0.62), (820, 1430, 210, 170, 0.58), (-1180, -1330, 230, 190, 0.55),
        (-1160, 560, 190, 140, 0.5), (560, -950, 200, 150, 0.45), (-380, 1340, 170, 120, 0.45),
    ]
    nsc = noise2d(W, H, 46, 4, 51)
    for i, (sx, sy, rx, ry, strength) in enumerate(scorches):
        blob = organic_blob_points(*w2p(sx, sy), wlen(rx), wlen(ry), 26, random.Random(500 + i), 0.26)
        m_u = c.mask_poly(blob, blur=10.0)
        m_s = clamp01(m_u * (0.68 + 0.55 * nsc) - 0.08) * strength
        add_layer(np.asarray([0.085, 0.076, 0.066], dtype=np.float32)[None, None, :] *
                  (0.75 + 0.5 * noise2d(W, H, 20, 3, 60 + i)[..., None]), clamp01(m_s))
        # pale ash streaks in the middle
        ash_m = c.mask_ellipse(*w2p(sx + rx * 0.12, sy + ry * 0.08), wlen(rx * 0.40), wlen(ry * 0.30), blur=18.0)
        ash_s = clamp01(ash_m * (0.40 + 0.70 * noise2d(W, H, 14, 3, 70 + i)) - 0.18) * strength
        add_layer(np.asarray([0.27, 0.25, 0.22], dtype=np.float32)[None, None, :], clamp01(ash_s * 0.62))
        # flying soot streaks radiating out
        pts = [w2p(sx, sy)] * 0
        for k in range(14):
            ang = rng.uniform(0, math.tau)
            r0 = rng.uniform(0.45, 0.72)
            p0 = w2p(sx + math.cos(ang) * rx * r0, sy + math.sin(ang) * ry * r0)
            p1 = w2p(sx + math.cos(ang) * rx * rng.uniform(0.88, 1.22), sy + math.sin(ang) * ry * rng.uniform(0.88, 1.22))
            ox = rng.uniform(-12, 12)
            c.draw_line([p0, (p1[0] + ox, p1[1] + ox * 0.4)], (0.07, 0.062, 0.052, rng.uniform(0.18, 0.4)),
                        rng.uniform(2.0, 6.0))

    # ---- 5. wet patches, mud sinks ----
    wets = [(-140, 790, 150, 70), (150, 1250, 140, 60), (-620, 250, 170, 86), (680, 200, 150, 66),
            (-250, -350, 145, 62), (430, -760, 160, 70), (1250, 640, 150, 60), (-1000, 880, 170, 75)]
    for i, (sx, sy, rx, ry) in enumerate(wets):
        blob = organic_blob_points(*w2p(sx, sy), wlen(rx), wlen(ry), 22, random.Random(700 + i), 0.20)
        m = c.mask_poly(blob, blur=12.0) * (0.65 + 0.40 * noise2d(W, H, 16, 3, 720 + i))
        add_layer(np.asarray([0.075, 0.083, 0.08], dtype=np.float32)[None, None, :] *
                  (0.85 + 0.30 * noise2d(W, H, 8, 3, 740 + i)[..., None]), clamp01(m * 0.62))
        # faint cold glint
        gl = c.mask_ellipse(*w2p(sx - rx * 0.12, sy - ry * 0.12), wlen(rx * 0.38), wlen(ry * 0.22), blur=12.0)
        add_layer(np.asarray([0.27, 0.30, 0.29], dtype=np.float32)[None, None, :], clamp01(gl * m * 0.26))

    # ---- 6. fine debris strokes across the whole map ----
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(2600):
        x = rng.uniform(40, W - 40)
        y = rng.uniform(40, H - 40)
        if rng.random() < 0.55:
            ang = rng.uniform(0, math.tau)
            ln = rng.uniform(3, 12)
            col = rng.choice([(18, 14, 10, rng.randint(60, 150)), (42, 33, 22, rng.randint(50, 120)),
                              (70, 60, 43, rng.randint(40, 100)), (20, 25, 13, rng.randint(40, 95))])
            d.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)], fill=col, width=rng.choice([1, 1, 2]))
        else:
            rx_ = rng.uniform(1.2, 4.0)
            ry_ = rng.uniform(0.8, 2.4)
            col = rng.choice([(15, 13, 10, rng.randint(80, 160)), (46, 38, 26, rng.randint(50, 110)),
                              (77, 66, 45, rng.randint(40, 100)), (28, 34, 16, rng.randint(40, 100))])
            d.ellipse([x - rx_, y - ry_, x + rx_, y + ry_], fill=col)
    # small pale bones / pebbles near ruins
    for _ in range(110):
        x = rng.uniform(W * 0.25, W * 0.80)
        y = rng.uniform(H * 0.25, H * 0.80)
        if rng.random() < 0.30:
            d.line([(x, y), (x + rng.uniform(4, 10), y + rng.uniform(-3, 3))], fill=(150, 138, 112, rng.randint(35, 80)), width=2)
        else:
            d.ellipse([x, y, x + rng.uniform(1.5, 3.5), y + rng.uniform(1.2, 2.8)],
                      fill=(rng.randint(95, 140), rng.randint(88, 126), rng.randint(72, 104), rng.randint(45, 90)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    # fade decorative debris near the outer boundary (keeps edges calm)
    edge_fade = np.clip((1.0 - edge_d) * 12.0, 0.0, 1.0)
    lay[..., 3] *= edge_fade
    c.composite(lay)

    # ---- 7. outer boundary shadow / fog of the forest ----
    edge_m = np.clip((edge_d - 0.76) / 0.24, 0, 1) ** 1.6
    edge_m = clamp01(edge_m * (0.75 + 0.45 * nedge))
    add_layer(np.asarray([0.045, 0.05, 0.038], dtype=np.float32)[None, None, :], clamp01(edge_m * 0.62))
    # subtle blue-green dampness variation
    nvar = noise2d(W, H, 260, 3, 91)
    add_layer(np.asarray([0.09, 0.11, 0.09], dtype=np.float32)[None, None, :], clamp01(nvar - 0.55) * 0.35)
    out = c.arr
    out[..., :3] = add_grain(out[..., :3], 0.010, 99)
    save_png(out, TERRAIN_DIR / "ground_overlay.png", optimize=False)
    return out


def overlay_preview(overlay, ground):
    W, H = overlay.shape[1], overlay.shape[0]
    base = _tile_tex(ground, W, H, 512, (0, 0))
    comp = base * (1 - overlay[..., 3:4]) + overlay[..., :3] * overlay[..., 3:4]
    comp = clamp01(comp)
    save_png(comp, PREVIEW / "terrain_preview.png")
    return comp


def _tex_layer(c: Canvas, tex, mask, x0, y0, x1, y1, *, uv_scale, uv_offset=(0.0, 0.0), brightness=1.0,
               tint=(1.0, 1.0, 1.0)):
    """Fill a rectangular area with texture where mask>0, preserving existing alpha outside mask."""
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(tex, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], uv_scale=uv_scale, uv_offset=uv_offset,
               brightness=brightness, tint=tint, mask=clamp01(mask))
    c.arr[..., 3] = np.maximum(alpha_before, clamp01(mask))


def make_crater(name, W, H, seed, water=True):
    c = Canvas(W, H, 2)
    S = 2
    rng = random.Random(seed)
    cx, cy = W * 0.5, H * 0.52
    rx, ry = W * 0.34, H * 0.29
    # soot halo
    halo = c.mask_poly(organic_blob_points(cx, cy, rx * 1.42, ry * 1.42, 26, random.Random(seed + 1), 0.22), blur=14.0)
    c.paint_mask(halo, (0.075, 0.067, 0.058), 0.52)
    # ejecta rays
    for _ in range(26):
        a = rng.uniform(0, math.tau)
        r0 = rng.uniform(0.62, 0.86)
        r1 = rng.uniform(0.95, 1.35)
        p0 = (cx + math.cos(a) * rx * r0, cy + math.sin(a) * ry * r0)
        p1 = (cx + math.cos(a) * rx * r1, cy + math.sin(a) * ry * r1)
        c.draw_line([p0, p1], (0.07, 0.06, 0.05, rng.uniform(0.18, 0.5)), rng.uniform(2.0, 5.0))
    # raised outer rim
    outer_pts = organic_blob_points(cx, cy, rx, ry, 28, random.Random(seed + 2), 0.14)
    om = c.mask_poly(outer_pts, blur=2.2)
    _tex_layer(c, material("rock"), om, cx - rx - 8, cy - ry - 8, cx + rx + 8, cy + ry + 8,
               uv_scale=((rx * 2) / 280.0, (ry * 2) / 200.0), uv_offset=(rng.random(), rng.random()),
               brightness=0.82, tint=(0.95, 0.89, 0.79))
    c.add(c.gradient_mask(cx - rx, cy - ry, cx + rx, cy + ry, axis="v", start=1.0, end=0.0) * om, (0.14, 0.12, 0.085), 0.8)
    c.multiply(c.gradient_mask(cx - rx, cy - ry, cx + rx, cy + ry, axis="h", start=0.0, end=1.0) * om, (0.58, 0.56, 0.53), 0.75)
    # inner bowl
    bowl = organic_blob_points(cx + 2, cy + ry * 0.10, rx * 0.74, ry * 0.66, 24, random.Random(seed + 3), 0.12)
    bm = c.mask_poly(bowl, blur=4.5)
    _tex_layer(c, material("bark"), bm, cx - rx, cy - ry, cx + rx, cy + ry, uv_scale=(0.9, 0.7),
               uv_offset=(rng.random(), rng.random()), brightness=0.55, tint=(0.82, 0.77, 0.69))
    c.paint_mask(c.gradient_mask(cx - rx, cy - ry, cx + rx, cy + ry, axis="v", start=1.0, end=0.0) * bm,
                 (0.04, 0.035, 0.03), 0.70)
    c.multiply(c.gradient_mask(cx - rx * 0.6, cy - ry * 0.6, cx + rx * 0.8, cy + ry, axis="h", start=1.0, end=0.0) * bm,
               (0.55, 0.52, 0.48), 0.75)
    # scorched inner slope ring
    ring = clamp01(c.mask_poly(organic_blob_points(cx + 2, cy + ry * 0.12, rx * 0.86, ry * 0.78, 24, random.Random(seed + 4), 0.12),
                               blur=7.0) - bm * 0.55)
    c.multiply(ring * om, (0.30, 0.27, 0.24), 0.65)
    if water:
        wm = c.mask_ellipse(cx + rx * 0.03, cy + ry * 0.20, rx * 0.46, ry * 0.40, blur=6.0) * bm
        c.paint_mask(wm, (0.055, 0.072, 0.074), 0.86)
        c.paint_mask(c.mask_ellipse(cx - rx * 0.10, cy + ry * 0.12, rx * 0.28, ry * 0.15, blur=8.0) * wm,
                     (0.16, 0.19, 0.185), 0.46)
        c.paint_mask(c.mask_ellipse(cx - rx * 0.16, cy + ry * 0.08, rx * 0.10, ry * 0.035, blur=2.0) * wm,
                     (0.32, 0.34, 0.32), 0.40)
        # mud clods poking out of the water
        for _ in range(7):
            px = cx + rng.uniform(-rx * 0.4, rx * 0.42)
            py = cy + ry * 0.16 + rng.uniform(-ry * 0.25, ry * 0.28)
            blob = organic_blob_points(px, py, rng.uniform(5, 13), rng.uniform(3, 7), 8, rng, 0.2)
            c.draw_polygon(blob, fill=(0.11, 0.085, 0.06, 0.95))
            c.draw_line(blob[:3], (0.36, 0.30, 0.22, 0.4), 1.8)
    else:
        # dry crater floor: cracked mud and ash
        c.add(c.mask_ellipse(cx, cy + ry * 0.14, rx * 0.38, ry * 0.26, blur=8.0) * bm, (0.16, 0.14, 0.11), 0.4)
        for _ in range(9):
            ax = cx + rng.uniform(-rx * 0.5, rx * 0.5)
            ay = cy + rng.uniform(-ry * 0.2, ry * 0.5)
            c.draw_line([(ax, ay), (ax + rng.uniform(-18, 18), ay + rng.uniform(6, 20))], (0.03, 0.025, 0.02, 0.55), 2.0)
    # rim highlights and debris chunks
    for _ in range(20):
        a = rng.uniform(0, math.tau)
        rr = rng.uniform(0.86, 1.10)
        px = cx + math.cos(a) * rx * rr
        py = cy + math.sin(a) * ry * rr
        blob = organic_blob_points(px, py, rng.uniform(3.5, 9), rng.uniform(2.5, 6), 8, rng, 0.22)
        c.draw_polygon([(x + 2, y + 2.5) for x, y in blob], fill=(0.025, 0.022, 0.02, 0.5))
        c.draw_polygon(blob, fill=rng.choice([(0.26, 0.22, 0.16, 1.0), (0.17, 0.15, 0.12, 1.0), (0.32, 0.27, 0.19, 1.0)]))
        c.draw_line(blob[:3], (0.48, 0.41, 0.30, 0.35), 1.6)
    # rim lit edge
    top_arc = [(cx + math.cos(a) * rx * 1.0, cy + math.sin(a) * ry * 1.0) for a in np.linspace(math.pi * 1.08, math.pi * 1.92, 12)]
    c.draw_line(top_arc, (0.50, 0.44, 0.34, 0.30), 3.0)
    out = finish_sprite(c, seed + 5, grain=0.014, darken=0.99, silhouette_rim=0.2)
    save_png(out, TERRAIN_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor": "center"}


def make_scorch(name, W, H, seed):
    c = Canvas(W, H, 2)
    rng = random.Random(seed)
    cx, cy = W * 0.5, H * 0.5
    for layer in range(3):
        pts = organic_blob_points(cx + rng.uniform(-8, 8), cy + rng.uniform(-6, 6), W * (0.46 - layer * 0.10),
                                  H * (0.42 - layer * 0.09), 24, rng, 0.24)
        n = noise2d(c.pw, c.ph, 36 * c.s, 4, seed + layer)
        c.paint_mask(c.mask_poly(pts, blur=9.0), (0.05 + layer * 0.015, 0.043 + layer * 0.013, 0.036 + layer * 0.012),
                     0.46 + layer * 0.10)
    m = c.mask_ellipse(cx, cy, W * 0.22, H * 0.18, blur=22.0)
    c.paint_mask(m, (0.24, 0.22, 0.195), 0.38)
    # streaks and flecks
    for _ in range(30):
        a = rng.uniform(0, math.tau)
        r0 = rng.uniform(0.24, 0.38)
        r1 = rng.uniform(0.45, 0.62)
        c.draw_line([(cx + math.cos(a) * W * r0, cy + math.sin(a) * H * r0),
                     (cx + math.cos(a) * W * r1, cy + math.sin(a) * H * r1)],
                    (0.04, 0.036, 0.03, rng.uniform(0.2, 0.5)), rng.uniform(2, 6))
    for _ in range(70):
        px = cx + rng.gauss(0, W * 0.20)
        py = cy + rng.gauss(0, H * 0.17)
        c.draw_ellipse(px, py, rng.uniform(1.5, 5.0), rng.uniform(1.2, 3.0),
                       fill=rng.choice([(0.03, 0.028, 0.024, rng.uniform(0.4, 0.85)), (0.20, 0.185, 0.16, rng.uniform(0.25, 0.5))]))
    out = finish_sprite(c, seed + 3, grain=0.012, darken=0.99, silhouette_rim=0.15)
    save_png(out, TERRAIN_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor": "center"}


def make_puddle(name, W, H, seed):
    c = Canvas(W, H, 2)
    rng = random.Random(seed)
    cx, cy = W * 0.5, H * 0.52
    # mud rim
    outer = organic_blob_points(cx, cy, W * 0.44, H * 0.40, 26, rng, 0.16)
    c.paint_mask(c.mask_poly(outer, blur=6.0), (0.085, 0.073, 0.052), 0.75)
    # water
    wpts = organic_blob_points(cx + 2, cy + 2, W * 0.38, H * 0.32, 26, random.Random(seed + 5), 0.14)
    wm = c.mask_poly(wpts, blur=3.0)
    c.paint_mask(wm, (0.055, 0.070, 0.070), 0.92)
    c.paint_mask(c.mask_ellipse(cx - W * 0.05, cy - H * 0.06, W * 0.28, H * 0.16, blur=12.0) * wm,
                 (0.145, 0.17, 0.165), 0.60)
    # reflections: pale sky streaks + darker tree reflections
    for k in range(5):
        t = (k + 0.5) / 5.0
        yy = cy - H * 0.2 + H * 0.38 * t
        x0 = cx - W * (0.24 - 0.05 * abs(t - 0.5))
        x1 = cx + W * (0.20 - 0.07 * abs(t - 0.5))
        c.draw_line([(x0, yy), ((x0 + x1) * 0.5, yy - 2 + rng.uniform(-2, 2)), (x1, yy + 1)],
                    (0.30, 0.32, 0.30, rng.uniform(0.15, 0.35)), rng.uniform(3.0, 7.0))
        c.draw_line([(x0 + 20, yy + 7), ((x0 + x1) * 0.5, yy + 7), (x1 - 16, yy + 8)],
                    (0.02, 0.025, 0.025, 0.22), rng.uniform(3.0, 6.0))
    # thin pale rim along upper-left
    c.draw_line(wpts[4:13], (0.33, 0.34, 0.29, 0.28), 2.4)
    # grass / mud bits at edges
    for _ in range(18):
        a = rng.uniform(0, math.tau)
        px = cx + math.cos(a) * W * rng.uniform(0.34, 0.43)
        py = cy + math.sin(a) * H * rng.uniform(0.30, 0.40)
        c.draw_line([(px, py), (px + rng.uniform(-4, 4), py - rng.uniform(5, 12))],
                    rng.choice([(0.15, 0.19, 0.09, 0.65), (0.10, 0.086, 0.06, 0.6)]), 2.0)
    out = finish_sprite(c, seed + 3, grain=0.008, darken=0.99, silhouette_rim=0.2)
    save_png(out, TERRAIN_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor": "center"}


def make_rubble(name, W, H, seed):
    c = Canvas(W, H, 2)
    rng = random.Random(seed)
    cx, cy = W * 0.5, H * 0.55
    c.paint_mask(c.mask_ellipse(cx, cy + 8, W * 0.38, H * 0.20, blur=12.0), (0.05, 0.043, 0.034), 0.62)
    # broken bricks and rocks
    for i in range(22):
        px = cx + rng.gauss(0, W * 0.20)
        py = cy + rng.gauss(0, H * 0.12) - abs(px - cx) * 0.10
        is_brick = rng.random() < 0.45
        if is_brick:
            bw, bh = rng.uniform(14, 30), rng.uniform(7, 13)
            ang = rng.uniform(-0.6, 0.6)
            pts = [(px - bw / 2, py - bh / 2), (px + bw / 2, py - bh / 2), (px + bw / 2, py + bh / 2), (px - bw / 2, py + bh / 2)]
            cr, sr = math.cos(ang), math.sin(ang)
            pts = [(px + x * cr - y * sr, py + x * sr + y * cr) for x, y in pts]
            c.draw_polygon([(x + 2, y + 3) for x, y in pts], fill=(0.015, 0.013, 0.01, 0.5))
            tex_poly_local(c, material("brick"), pts, uv_scale=(0.25, 0.10), uv_offset=(rng.random(), rng.random()),
                           brightness=rng.uniform(0.65, 0.9))
            tone = (0.14, 0.10, 0.075, 0.75)
            c.draw_line(pts + [pts[0]], tone, 2.0)
            c.draw_line([pts[0], pts[1]], (0.35, 0.29, 0.22, 0.35), 1.6)
        else:
            rx, ry = rng.uniform(7, 16), rng.uniform(5, 11)
            blob = organic_blob_points(px, py, rx, ry, 9, rng, 0.22)
            c.draw_polygon([(x + 2, y + 3) for x, y in blob], fill=(0.015, 0.013, 0.01, 0.5))
            c.draw_polygon(blob, fill=rng.choice([(0.25, 0.235, 0.21, 1.0), (0.18, 0.17, 0.155, 1.0), (0.31, 0.28, 0.23, 1.0)]))
            c.draw_line(blob[:3], (0.48, 0.43, 0.35, 0.4), 2.0)
            c.draw_line(blob[-3:], (0.02, 0.018, 0.015, 0.85), 2.2)
    # splintered timber
    for _ in range(5):
        ang = rng.uniform(-0.5, 0.5)
        ln = rng.uniform(26, 60)
        x = cx + rng.uniform(-W * 0.22, W * 0.22)
        y = cy + rng.uniform(-6, 10)
        p0 = (x, y)
        p1 = (x + math.cos(ang) * ln, y + math.sin(ang) * ln * 0.45)
        c.draw_line([(p0[0] + 2, p0[1] + 3), (p1[0] + 2, p1[1] + 3)], (0.015, 0.013, 0.01, 0.5), 7.0)
        c.draw_line([p0, p1], (0.12, 0.09, 0.06, 1.0), 6.0)
        c.draw_line([(p0[0] - 1, p0[1] - 2), (p1[0] - 1, p1[1] - 2)], (0.37, 0.29, 0.19, 0.45), 2.0)
    # pale ash and dust
    for _ in range(35):
        px = cx + rng.gauss(0, W * 0.24)
        py = cy + rng.gauss(0, H * 0.13)
        c.draw_ellipse(px, py, rng.uniform(1.2, 3.6), rng.uniform(0.8, 2.2),
                       fill=rng.choice([(0.22, 0.20, 0.175, rng.uniform(0.3, 0.6)), (0.10, 0.092, 0.08, rng.uniform(0.3, 0.6))]))
    out = finish_sprite(c, seed + 3, grain=0.015, darken=0.99, silhouette_rim=0.2)
    save_png(out, TERRAIN_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor": "center"}


def tex_poly_local(c: Canvas, tex, pts, *, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0), brightness=1.0,
                   tint=(1.0, 1.0, 1.0)):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    m = c.mask_poly(pts)
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(tex, [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))],
               uv_scale=uv_scale, uv_offset=uv_offset, brightness=brightness, tint=tint, clip_points=pts, mask=m)
    c.arr[..., 3] = np.maximum(alpha_before, m)


def make_mist(name, W, H, seed, density=0.46):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx / (W - 1) - 0.5) * 2.0
    ny = (yy / (H - 1) - 0.5) * 2.0
    # elliptical falloff so the patch never shows a hard rectangular edge
    falloff = np.clip(1.0 - (nx ** 2 * 1.02 + ny ** 2 * 1.08), 0.0, 1.0) ** 0.9
    n1 = periodic_noise(W, H, 256, 4, seed)
    n2 = periodic_noise(W, H, 64, 3, seed + 7)
    # stretch noise horizontally for drifting ground fog
    cloud = clamp01((n1 * 0.72 + n2 * 0.28 - 0.36) * 2.1)
    alpha = clamp01(falloff * cloud * density * (0.70 + 0.55 * n2))
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[:] = np.asarray([0.56, 0.61, 0.58], dtype=np.float32)
    rgb *= (0.85 + 0.30 * n1[..., None])
    out = np.dstack([clamp01(rgb), alpha])
    save_png(out, FX_DIR / f"{name}.png")
    return out


def make_light_texture():
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dx = (xx - S / 2 + 0.5) / (S / 2)
    dy = (yy - S / 2 + 0.5) / (S / 2)
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    # organic wobble around the edge
    wobble = 1.0 + 0.035 * np.sin(ang * 3.0 + 0.8) + 0.022 * np.sin(ang * 7.0 - 1.3)
    r = r / wobble
    a = np.clip(1.0 - r, 0.0, 1.0)
    alpha = (a ** 2.05) * 0.96
    alpha += np.exp(-((r / 0.16) ** 2)) * 0.10  # hotter core
    alpha = clamp01(alpha)
    rgb = np.ones((S, S, 3), dtype=np.float32)
    out = np.dstack([rgb, alpha])
    save_png(out, FX_DIR / "light_soft.png", optimize=False)
    # small warm glow for particles
    S2 = 128
    yy, xx = np.mgrid[0:S2, 0:S2].astype(np.float32)
    r = np.sqrt(((xx - S2 / 2 + 0.5) / (S2 / 2)) ** 2 + ((yy - S2 / 2 + 0.5) / (S2 / 2)) ** 2)
    a = clamp01(1 - r) ** 1.8
    save_png(np.dstack([np.ones((S2, S2, 3), dtype=np.float32), a]), FX_DIR / "glow_soft.png")


def make_fx_textures():
    # smoke puff (soft noisy white blob)
    S = 128
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    nx = (xx - S / 2 + 0.5) / (S / 2)
    ny = (yy - S / 2 + 0.5) / (S / 2)
    r = np.sqrt(nx ** 2 + ny ** 2)
    n = noise2d(S, S, 26, 4, 1301)
    n2 = noise2d(S, S, 9, 3, 1302)
    a = clamp01(1.0 - r * (0.86 + 0.28 * n)) ** 1.5
    a *= clamp01((n2 * 0.55 + n * 0.6 - 0.14) * 1.6)
    a = clamp01(a * 0.72)
    rgb = np.ones((S, S, 3), dtype=np.float32) * (0.84 + 0.16 * n[..., None])
    save_png(np.dstack([rgb, a]), FX_DIR / "smoke_puff.png")
    # flame particle: teardrop, white core (tinted by particle colour)
    W, H = 40, 64
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2 + 0.5) / (W * 0.36)
    # tip at the top, round base at the bottom
    t = 1.0 - yy / (H - 1)  # 0 bottom, 1 top
    half_w = np.clip(1.0 - t, 0.0, 1.0) ** 0.55 * (0.55 + 0.55 * np.sin(np.clip(t * 1.25, 0, 1) * math.pi))
    half_w = np.maximum(half_w, 0.02)
    d = np.abs(nx) / half_w
    core = clamp01(1.0 - d) ** 1.2
    vertical = clamp01((t - 0.02) * 8.0) * clamp01((1.0 - t) * 6.0)
    alpha = clamp01(core * vertical)
    rgb = np.ones((H, W, 3), dtype=np.float32)
    save_png(np.dstack([rgb, alpha]), FX_DIR / "flame_particle.png")
    # ember / spark
    S = 16
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    r = np.sqrt(((xx - S / 2 + 0.5) / (S / 2)) ** 2 + ((yy - S / 2 + 0.5) / (S / 2)) ** 2)
    a = clamp01(1.0 - r) ** 1.5
    save_png(np.dstack([np.ones((S, S, 3), dtype=np.float32), a]), FX_DIR / "ember_particle.png")


def make_forest_surround(size=1024):
    """A giant soft dark-forest ring that hides the tiled ground beyond the authored overlay."""
    forest = grade(load_cc0("Ground106", 1024), sat=0.40, brightness=0.36, contrast=1.08, tint=(0.78, 0.84, 0.72))
    forest = quantize_painterly(forest, 30, 0.5)
    rgb = _tile_tex(forest, size, size, size, (0, 0))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2.0
    ny = (yy / (size - 1) - 0.5) * 2.0
    # rounded-square distance, then add organic noise so the boundary is not a clean square
    p = 7.0
    d = (np.abs(nx) ** p + np.abs(ny) ** p) ** (1.0 / p)
    n = periodic_noise(size, size, 128, 4, 1501)
    n2 = periodic_noise(size, size, 28, 3, 1502)
    edge = 0.455 + (n - 0.5) * 0.075 + (n2 - 0.5) * 0.025
    alpha = np.clip((d - edge) / 0.19, 0.0, 1.0)
    alpha = alpha * alpha * (3 - 2 * alpha)
    # darker, colder deep-forest tint toward the outside
    forest_col = forest[:1, :1, :].mean(axis=(0, 1))
    rgb = rgb * (0.90 + 0.25 * n[..., None])
    rgb = rgb * (1.0 - 0.30 * alpha[..., None]) + np.asarray([0.035, 0.045, 0.035], dtype=np.float32) * (0.30 * alpha[..., None])
    # scatter silhouettes of distant tree crowns / undergrowth into the alpha (dark clumps)
    clump = clamp01((periodic_noise(size, size, 22, 3, 1503) - 0.48) * 2.6)
    alpha = clamp01(alpha * (0.82 + 0.30 * clump))
    out = np.dstack([clamp01(rgb), alpha])
    save_png(out, TERRAIN_DIR / "forest_surround.png", optimize=False)
    return out


def main(only=None):
    meta = {}
    t0 = time.time()
    if not only or "ground" in only:
        g = make_ground_forest(20, 1024)
        save_png(np.dstack([g, np.ones(g.shape[:2], dtype=np.float32)]), TERRAIN_DIR / "ground.png", optimize=False)
        print("ground", round(time.time() - t0, 1))
    if not only or "overlay" in only:
        ov = build_overlay()
        print("overlay", round(time.time() - t0, 1))
        overlay_preview(ov, make_ground_forest(20, 1024))
        print("overlay preview", round(time.time() - t0, 1))
    if not only or "decals" in only:
        meta["crater_a"] = make_crater("crater_a", 300, 214, 1101, water=True)
        meta["crater_b"] = make_crater("crater_b", 250, 190, 1102, water=False)
        meta["crater_c"] = make_crater("crater_c", 360, 250, 1103, water=True)
        meta["scorch_a"] = make_scorch("scorch_a", 380, 280, 1111)
        meta["scorch_b"] = make_scorch("scorch_b", 280, 220, 1112)
        meta["scorch_c"] = make_scorch("scorch_c", 460, 320, 1113)
        meta["puddle_a"] = make_puddle("puddle_a", 300, 148, 1121)
        meta["puddle_b"] = make_puddle("puddle_b", 220, 118, 1122)
        meta["rubble_a"] = make_rubble("rubble_a", 240, 166, 1131)
        meta["rubble_b"] = make_rubble("rubble_b", 190, 138, 1132)
        meta["rubble_c"] = make_rubble("rubble_c", 300, 180, 1133)
        print("decals", round(time.time() - t0, 1))
    if not only or "fx" in only:
        make_light_texture()
        make_fx_textures()
        make_forest_surround()
        make_mist("mist_a", 1024, 512, 1201, 0.52)
        make_mist("mist_b", 1024, 512, 1202, 0.44)
        make_mist("mist_c", 1024, 512, 1203, 0.36)
        print("fx", round(time.time() - t0, 1))
    TERRAIN_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    # previews
    prev = []
    for n in ("crater_a", "crater_b", "crater_c", "scorch_a", "scorch_b", "scorch_c", "puddle_a", "puddle_b",
              "rubble_a", "rubble_b", "rubble_c"):
        p = TERRAIN_DIR / f"{n}.png"
        if p.exists():
            prev.append((n, np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255.0))
    if prev:
        contact_sheet(prev, PREVIEW / "terrain_decals_sheet.png", cols=4, cell=(360, 280), bg=(42, 37, 30))
    print("terrain done in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)
