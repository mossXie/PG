"""Procedural painterly nature sprites: dead trees, shrubs, logs, stumps, rocks, grass."""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from dw_art import (OUT, PREVIEW, Canvas, add_alpha, add_grain, blend, clamp01, contact_sheet, gaussian, luma,
                    noise2d, organic_blob_points, resize, save_png, to_pil)
from dw_building_parts import contact_shadow, finish_sprite
from dw_materials import material


NATURE_DIR = OUT / "nature"
NATURE_META = Path(__file__).with_name("nature_meta.json")


def _limb_ribbon(pts, w0, w1):
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        if i == 0:
            dx, dy = pts[1][0] - x, pts[1][1] - y
        elif i == n - 1:
            dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
        else:
            dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        t = i / (n - 1)
        w = (w0 + (w1 - w0) * t) * 0.5
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + list(reversed(right))


def _make_tree_layers(W, H, base_y, seed, style="classic"):
    S = 2
    PW, PH = W * S, H * S
    rng = random.Random(seed)
    mask_img = Image.new("L", (PW, PH), 0)
    tone_img = Image.new("RGB", (PW, PH), (0, 0, 0))
    dm = ImageDraw.Draw(mask_img)
    dt = ImageDraw.Draw(tone_img)

    cfg = {
        "classic": dict(trunk=0.34, width=0.115, depth=6, lean=0.05, spread=(0.38, 0.72), shrink=(0.62, 0.78),
                        low_prob=0.55, root=1.0, crown=(0.70, 0.86), up_bias=0.10),
        "gnarled": dict(trunk=0.31, width=0.135, depth=6, lean=0.16, spread=(0.45, 0.86), shrink=(0.58, 0.76),
                        low_prob=0.75, root=1.2, crown=(0.74, 0.90), up_bias=0.07),
        "sparse": dict(trunk=0.36, width=0.105, depth=5, lean=-0.08, spread=(0.42, 0.78), shrink=(0.60, 0.75),
                       low_prob=0.40, root=0.9, crown=(0.62, 0.78), up_bias=0.12),
        "young": dict(trunk=0.31, width=0.088, depth=5, lean=0.06, spread=(0.35, 0.68), shrink=(0.58, 0.74),
                      low_prob=0.40, root=0.75, crown=(0.58, 0.72), up_bias=0.14),
        "ancient": dict(trunk=0.35, width=0.15, depth=6, lean=-0.04, spread=(0.42, 0.82), shrink=(0.62, 0.80),
                        low_prob=0.85, root=1.4, crown=(0.78, 0.94), up_bias=0.08),
    }[style]

    cx = W * 0.5
    trunk_h = H * cfg["trunk"]
    trunk_w = W * cfg["width"]
    limbs = []

    def clamp_angle(a):
        lo, hi = -math.pi + 0.16, -0.16
        if a > hi:
            a = hi - (a - hi) * 0.5
        if a < lo:
            a = lo + (lo - a) * 0.5
        return max(lo, min(hi, a))

    def limb(start, ang, length, width, depth, curve=0.0, in_crown=0):
        nseg = 4 if depth < 2 else 3
        pts = [start]
        cur = start
        a = ang
        for i in range(nseg):
            a = clamp_angle(a + curve + rng.uniform(-0.10, 0.10))
            # gently bias upward
            ux, uy = math.cos(a), math.sin(a) + (-1.0 - math.sin(a)) * cfg["up_bias"]
            ln = math.hypot(ux, uy) or 1.0
            seg = length / nseg
            cur = (cur[0] + ux / ln * seg, cur[1] + uy / ln * seg)
            pts.append(cur)
        limbs.append({"pts": pts, "w0": width, "w1": width * 0.56, "depth": depth})
        if depth >= cfg["depth"] or width < 1.5 * S:
            return
        n_children = 2
        for c in range(n_children):
            t = rng.uniform(0.58, 1.0) if c == 0 else rng.uniform(0.42, 0.95)
            idx = max(1, min(nseg, int(round(t * nseg))))
            origin = pts[idx]
            base_dir = math.atan2(pts[idx][1] - pts[idx - 1][1], pts[idx][0] - pts[idx - 1][0])
            side = -1 if c == 0 else 1
            if rng.random() < 0.25:
                side *= -1
            child_ang = base_dir + side * rng.uniform(*cfg["spread"]) + rng.uniform(-0.16, 0.16)
            child_len = length * rng.uniform(*cfg["shrink"])
            child_w = width * rng.uniform(0.56, 0.68)
            limb(origin, child_ang, child_len, child_w, depth + 1, curve=rng.uniform(-0.11, 0.11) * side)
        # an occasional lower side branch for character
        if depth <= 2 and rng.random() < cfg["low_prob"]:
            idx = rng.randint(1, max(1, nseg - 1))
            origin = pts[idx]
            base_dir = math.atan2(pts[idx][1] - pts[idx - 1][1], pts[idx][0] - pts[idx - 1][0])
            side = rng.choice([-1, 1])
            child_ang = base_dir + side * rng.uniform(0.72, 1.15)
            limb(origin, child_ang, length * rng.uniform(0.45, 0.64), width * rng.uniform(0.40, 0.52),
                 depth + 1, curve=rng.uniform(0.0, 0.16) * side)
        # broken stub / twig cluster at the tip
        if depth >= cfg["depth"] - 2:
            tip = pts[-1]
            for k in range(rng.randint(1, 3)):
                a2 = a + rng.uniform(-0.9, 0.9)
                ln = max(6.0, length * rng.uniform(0.12, 0.26))
                p1 = (tip[0] + math.cos(a2) * ln, tip[1] + math.sin(a2) * ln)
                limbs.append({"pts": [tip, p1], "w0": max(1.6, width * 0.34), "w1": 0.8, "depth": depth + 1})

    # roots (extending slightly down-left/down-right from the base)
    root_y = base_y - 20
    for side in (-1, 1):
        n_roots = 2 if cfg["root"] < 1.1 else 3
        for k in range(n_roots):
            rl = W * rng.uniform(0.075, 0.145) * cfg["root"] * (1.0 if k == 0 else 0.7)
            ang = math.pi * 0.5 - side * rng.uniform(0.05, 0.42) - (0.18 * k * side)
            # build curved root with 3 points that dips toward the ground
            p0 = (cx + side * trunk_w * 0.14, root_y + rng.uniform(-6, 4))
            p1 = (p0[0] + math.cos(ang) * rl * 0.55, p0[1] + math.sin(ang) * rl * 0.45 - 4)
            p2 = (p0[0] + math.cos(ang - side * 0.22) * rl, p0[1] + math.sin(ang - side * 0.22) * rl * 0.8 + 4)
            limbs.append({"pts": [p0, p1, p2], "w0": trunk_w * rng.uniform(0.30, 0.44),
                          "w1": trunk_w * 0.08, "depth": -1})

    # trunk (tapered, drawn as a slightly twisting ribbon made of three segments)
    base = (cx + rng.uniform(-4, 4), base_y - 14)
    top = (cx + cfg["lean"] * trunk_h, base_y - 14 - trunk_h)
    mid1 = (base[0] + (top[0] - base[0]) * 0.36 + rng.uniform(-7, 7), base[1] + (top[1] - base[1]) * 0.36)
    mid2 = (base[0] + (top[0] - base[0]) * 0.70 + rng.uniform(-5, 5), base[1] + (top[1] - base[1]) * 0.70)
    limbs.append({"pts": [base, mid1, mid2, top], "w0": trunk_w, "w1": trunk_w * 0.62, "depth": 0})
    # main crown limbs branch from the top of the trunk
    n_main = 3 if style != "young" else 2
    for i in range(n_main):
        side = -1 if i % 2 == 0 else 1
        if i == n_main - 1 and n_main == 3:
            ang = -math.pi / 2 + rng.uniform(-0.16, 0.16)
            ln = trunk_h * rng.uniform(0.58, 0.72)
        else:
            ang = -math.pi / 2 + side * rng.uniform(0.34, 0.72)
            ln = trunk_h * rng.uniform(0.55, 0.76) * (0.95 if abs(side) else 1.0)
        limb(top if i != 2 else mid2, ang, ln, trunk_w * rng.uniform(0.46, 0.60), 1,
             curve=rng.uniform(-0.04, 0.04) * side)
    # a couple of lower trunk upright limbs
    for k in range(2 if style in ("gnarled", "ancient", "classic") else 1):
        side = -1 if k % 2 == 0 else 1
        origin = mid1 if k == 0 else mid2
        ang = -math.pi / 2 + side * rng.uniform(0.70, 1.00)
        limb(origin, ang, trunk_h * rng.uniform(0.40, 0.55), trunk_w * rng.uniform(0.34, 0.44), 1,
             curve=rng.uniform(0.0, 0.08) * side)

    # ---- paint layers back-to-front (deep twigs first, trunk last) ----
    # Draw roots behind trunk; depth -1 sorts after trunk? put roots first explicitly.
    draw_order = sorted(limbs, key=lambda l: (-(10 if l["depth"] == -1 else 0), -l["depth"]))
    for l in draw_order:
        pts = [(x * S, y * S) for x, y in l["pts"]]
        w0, w1 = l["w0"] * S, l["w1"] * S
        d = l["depth"]
        if d == -1:
            tone = (int(34 * rng.uniform(0.85, 1.1)), int(28 * rng.uniform(0.85, 1.1)), 21)
        elif d == 0:
            tone = (int(58 * rng.uniform(0.92, 1.06)), int(47 * rng.uniform(0.92, 1.06)), 35)
        else:
            k = max(0.55, 1.0 - d * 0.065) * rng.uniform(0.86, 1.14)
            # outer twigs are a little paler / greyer (dead wood look)
            pale = max(0.0, (d - 3) * 0.055)
            tone = (int((58 + 62 * pale) * k), int((47 + 54 * pale) * k), int((35 + 43 * pale) * k))
        ribbon = _limb_ribbon(pts, w0, w1)
        if len(ribbon) >= 3:
            dt.polygon(ribbon, fill=tone)
            dm.polygon(ribbon, fill=255)
            # round joints
            for j, (px, py) in enumerate(pts):
                rr = (w0 + (w1 - w0) * (j / max(len(pts) - 1, 1))) * 0.5
                dt.ellipse([px - rr, py - rr, px + rr, py + rr], fill=tone)
                dm.ellipse([px - rr, py - rr, px + rr, py + rr], fill=255)
    mask = np.asarray(mask_img, dtype=np.float32) / 255.0
    tone = np.asarray(tone_img, dtype=np.float32) / 255.0
    return mask, tone, S


def make_tree(name, W, H, seed, style="classic"):
    S = 2
    base_y = H - 26
    mask, tone, S = _make_tree_layers(W, H, base_y, seed, style)
    PH, PW = mask.shape
    # texture modulation from bark swatch
    bark = material("bark")
    reps_y = int(math.ceil(PH / bark.shape[0]))
    reps_x = int(math.ceil(PW / bark.shape[1]))
    bark_tiled = np.tile(bark, (reps_y, reps_x, 1))[:PH, :PW]
    bl = luma(bark_tiled) / max(float(luma(bark).mean()), 1e-4)
    rgb = tone * (0.50 + 0.50 * np.clip(bl, 0.4, 1.9))
    # cool/warm variation along large patches
    n = noise2d(PW, PH, 36 * S, 4, seed + 3)
    rgb *= (0.86 + 0.30 * n[..., None])
    rgb = blend(rgb, np.clip(bark_tiled * 2.8, 0, 0.45), 0.26)
    rgb = clamp01(rgb)
    # upper-left lighting and lower-right shade from the soft silhouette gradient
    mb = gaussian(mask, 1.6 * S)
    gy, gx = np.gradient(mb)
    gain = 5.0 * S
    lightm = clamp01((-gx * 0.78 - gy) * gain) * mask
    darkm = clamp01((gx * 0.78 + gy) * gain) * mask
    rgb = clamp01(rgb + lightm[..., None] * np.asarray([0.42, 0.36, 0.27], dtype=np.float32) * 0.72)
    rgb *= (1.0 - darkm[..., None] * 0.42)
    # moss at the base
    yy = np.mgrid[0:PH, 0:PW][0].astype(np.float32) / S
    basem = np.clip((yy - (base_y - 78)) / 78.0, 0, 1) * mask
    nm = noise2d(PW, PH, 14 * S, 3, seed + 7)
    mossm = clamp01((nm - 0.50) * 2.0) * basem * 0.55
    rgb = blend(rgb, np.tile(np.asarray([0.12, 0.16, 0.075], dtype=np.float32), (PH, PW, 1)), clamp01(mossm))
    # assemble RGBA and add soft contact shadow
    c = Canvas(W, H, S, bg=(0, 0, 0, 0))
    contact_shadow(c, W * 0.5, base_y + 2, W * 0.105, 11.0, alpha=0.48, blur=7.0)
    tree = np.dstack([rgb, mask])
    c.overlay_rgba(tree)
    out = finish_sprite(c, seed + 11, grain=0.016, darken=0.98, silhouette_rim=0.4)
    save_png(out, NATURE_DIR / f"{name}.png")
    return {
        "name": name, "w": W, "h": H, "anchor_y": base_y,
        "coll_r": round(W * (0.050 if style != "ancient" else 0.072), 1),
        "occ_half": (round(W * 0.19, 1), round(H * 0.26, 1)),
        "occ_y": round(-H * 0.27, 1),
        "sway_amp": round(0.010 + random.Random(seed).random() * 0.012, 4),
        "shadow_rx": round(W * 0.105, 1),
    }


def make_shrub(name, W, H, seed, style="bramble"):
    """Low wide dead shrubs built from many fine stems; no heavy trunk."""
    S = 2
    PW, PH = W * S, H * S
    base_y = H - 20
    rng = random.Random(seed)
    mask_img = Image.new("L", (PW, PH), 0)
    tone_img = Image.new("RGB", (PW, PH), (0, 0, 0))
    dm, dt = ImageDraw.Draw(mask_img), ImageDraw.Draw(tone_img)
    limbs = []
    n_stems = {"bramble": 15, "dry": 11, "fern": 9}[style]
    for i in range(n_stems):
        ang = -math.pi / 2 + rng.uniform(-1.10, 1.10)
        start = (W * 0.5 + rng.uniform(-W * 0.20, W * 0.20), base_y - rng.uniform(0, 8))
        ln = H * rng.uniform(0.40, 0.74) * (1.0 - 0.28 * abs(ang + math.pi / 2))
        width = rng.uniform(2.8, 5.6)

        def stem(p, a, length, wd, depth):
            nseg = 3
            pts = [p]
            cur = p
            for k in range(nseg):
                a = max(-math.pi + 0.2, min(-0.2, a + rng.uniform(-0.22, 0.22)))
                cur = (cur[0] + math.cos(a) * length / nseg, cur[1] + math.sin(a) * length / nseg)
                pts.append(cur)
            limbs.append({"pts": pts, "w0": wd, "w1": wd * 0.4, "depth": depth})
            if depth < 3 and wd > 1.3:
                for c in range(2):
                    idx = rng.randint(1, nseg)
                    a2 = a + rng.choice([-1, 1]) * rng.uniform(0.45, 0.95)
                    stem(pts[idx], a2, length * rng.uniform(0.50, 0.74), wd * rng.uniform(0.52, 0.68), depth + 1)
                # tiny twigs
                if depth >= 1:
                    for _ in range(rng.randint(1, 3)):
                        tip = pts[-1]
                        a3 = a + rng.uniform(-0.9, 0.9)
                        limbs.append({"pts": [tip, (tip[0] + math.cos(a3) * rng.uniform(6, 16),
                                                    tip[1] + math.sin(a3) * rng.uniform(6, 16))],
                                      "w0": 1.8, "w1": 0.7, "depth": depth + 1})
        stem(start, ang, ln, width, 0)
    for l in sorted(limbs, key=lambda l: -l["depth"]):
        pts = [(x * S, y * S) for x, y in l["pts"]]
        w0, w1 = l["w0"] * S, l["w1"] * S
        k = rng.uniform(0.85, 1.15) * (1.0 - l["depth"] * 0.04)
        pale = 0.18 if style == "dry" else 0.05
        tone = (int((56 + 40 * pale) * k), int((46 + 34 * pale) * k), int((32 + 28 * pale) * k))
        ribbon = _limb_ribbon(pts, w0, w1)
        dt.polygon(ribbon, fill=tone)
        dm.polygon(ribbon, fill=255)
    mask = np.asarray(mask_img, dtype=np.float32) / 255.0
    tone = np.asarray(tone_img, dtype=np.float32) / 255.0
    bark = material("bark")
    reps_y, reps_x = int(math.ceil(PH / 512)), int(math.ceil(PW / 512))
    bt = np.tile(bark, (reps_y, reps_x, 1))[:PH, :PW]
    rgb = clamp01(tone * (0.55 + 0.60 * np.clip(luma(bt) / max(float(luma(bark).mean()), 1e-4), 0.4, 1.9))
                  * (0.85 + 0.28 * noise2d(PW, PH, 24 * S, 3, seed + 2)[..., None]))
    mb = gaussian(mask, 1.4 * S)
    gy, gx = np.gradient(mb)
    lightm = clamp01((-gx * 0.78 - gy) * 5.0 * S) * mask
    rgb = clamp01(rgb + lightm[..., None] * np.asarray([0.36, 0.30, 0.22], dtype=np.float32) * 0.62)
    c = Canvas(W, H, S, bg=(0, 0, 0, 0))
    contact_shadow(c, W * 0.5, base_y + 1, W * 0.26, 10.0, alpha=0.38, blur=7.0)
    c.overlay_rgba(np.dstack([rgb, mask]))
    out = finish_sprite(c, seed + 5, grain=0.016, darken=0.98, silhouette_rim=0.35)
    save_png(out, NATURE_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 0.0,
            "occ_half": (round(W * 0.16, 1), round(H * 0.16, 1)), "occ_y": round(-H * 0.17, 1)}


def make_rock(name, W, H, seed, mossy=0.4):
    S = 2
    base_y = H - 16
    rng = random.Random(seed)
    c = Canvas(W, H, S)
    cx = W * 0.5
    contact_shadow(c, cx, base_y - 4, W * 0.37, 11.0, alpha=0.55, blur=8.0)
    contact_shadow(c, cx, base_y - 5, W * 0.31, 6.0, alpha=0.35, blur=3.0)
    # One solid, rounded boulder silhouette with a flat-ish buried base
    n = 18
    rx, ry = W * 0.345, H * 0.335
    cy = base_y - H * 0.33
    pts = []
    rot = rng.uniform(-0.12, 0.12)
    for i in range(n):
        t = 2 * math.pi * i / n
        k = 1.0 + rng.uniform(-0.11, 0.11)
        # flatten the lower part and make the right shoulder a bit lower
        x = math.cos(t) * rx * k
        y = math.sin(t) * ry * k
        if y > ry * 0.42:
            y = ry * 0.42 + (y - ry * 0.42) * 0.38
        if x > 0 and y < 0:
            y *= 0.84
        xr = x * math.cos(rot) - y * math.sin(rot)
        yr = x * math.sin(rot) + y * math.cos(rot)
        pts.append((cx + xr, cy + yr))
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(material("rock"), [(cx - rx, cy - ry), (cx + rx, cy - ry), (cx + rx, base_y), (cx - rx, base_y)],
               uv_scale=(W / 230.0, H / 190.0), uv_offset=(rng.random(), rng.random()), brightness=0.96,
               clip_points=pts)
    main_m = c.mask_poly(pts)
    c.arr[..., 3] = np.maximum(alpha_before, main_m)
    # irregular rock surface modulation
    nn = noise2d(c.pw, c.ph, 32 * S, 4, seed + 2)
    nn2 = noise2d(c.pw, c.ph, 9 * S, 3, seed + 5)
    c.arr[..., :3] *= (0.78 + 0.42 * nn[..., None])
    c.arr[..., :3] = clamp01(c.arr[..., :3])
    # big form shading: bright upper-left, deep underside and right flank
    gx = np.clip(1.0 - (np.mgrid[0:c.ph, 0:c.pw][1].astype(np.float32) / S - (cx - rx)) / (rx * 2.0), 0, 1)
    gy = np.clip(1.0 - (np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / S - (cy - ry)) / (ry * 2.0), 0, 1)
    c.add((gx ** 1.6) * main_m, (0.18, 0.16, 0.12), 0.95)
    c.add((gy ** 1.6) * main_m, (0.15, 0.135, 0.11), 0.85)
    underside = np.clip((np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / S - (cy + ry * 0.18)) / (ry * 0.8), 0, 1)
    c.multiply(underside * main_m, (0.38, 0.36, 0.34), 0.85)
    c.multiply((np.clip((np.mgrid[0:c.ph, 0:c.pw][1].astype(np.float32) / S - cx) / rx, 0, 1) ** 1.4) * main_m,
               (0.58, 0.57, 0.56), 0.8)
    # weather streak / soot from noise
    streak = clamp01((nn2 - 0.52) * 2.4) * main_m
    c.multiply(streak, (0.60, 0.58, 0.55), 0.45)
    # cracks: darker strokes on the lit face
    ov = Image.new("RGBA", (c.pw, c.ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(4):
        x, y = cx + rng.uniform(-rx * 0.55, rx * 0.45), cy + rng.uniform(-ry * 0.55, ry * 0.3)
        pts = [(x, y)]
        for _ in range(rng.randint(2, 5)):
            x += rng.uniform(-W * 0.035, W * 0.055)
            y += rng.uniform(H * 0.03, H * 0.10)
            pts.append((x, y))
        d.line(c.PS(pts), fill=(8, 7, 6, 170), width=max(2, int(rng.uniform(1.2, 2.2) * c.s)))
    lay = np.asarray(ov, dtype=np.float32) / 255.0
    lay[..., 3] *= main_m
    c.composite(lay)
    # moss caps on the top/upper-left
    ym = np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / S
    top_bias = np.clip(1.0 - (ym - (cy - ry * 0.95)) / (ry * 0.95), 0, 1)
    mossm = clamp01((nn2 - 0.44) * 2.6) * main_m * top_bias * mossy
    c.arr[..., :3] = blend(c.arr[..., :3], np.asarray([0.16, 0.21, 0.10], dtype=np.float32)[None, None, :], clamp01(mossm))
    # soft lichen highlights
    lich = clamp01((noise2d(c.pw, c.ph, 13 * S, 3, seed + 8) - 0.64) * 4.0) * main_m * top_bias
    c.add(lich, (0.24, 0.25, 0.17), 0.42)
    # silhouette edge darkening via gradient of soft mask
    mb = gaussian(main_m, 2.2 * S)
    gy2, gx2 = np.gradient(mb)
    rim = clamp01((gx2 * 0.7 + gy2) * 4.0 * S) * main_m
    c.multiply(rim, (0.30, 0.28, 0.26), 0.6)
    out = finish_sprite(c, seed + 7, grain=0.022, darken=0.98, silhouette_rim=0.35)
    save_png(out, NATURE_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": round(W * 0.25, 1),
            "occ_half": (round(W * 0.23, 1), round(H * 0.17, 1)), "occ_y": round(-H * 0.16, 1)}


def make_stump(name, W=200, H=170, seed=1):
    S = 2
    base_y = H - 20
    rng = random.Random(seed)
    c = Canvas(W, H, S)
    contact_shadow(c, W * 0.5, base_y - 4, W * 0.30, 12.0, alpha=0.48, blur=8.0)
    # roots
    for side in (-1, 1):
        for k in range(2):
            ang = math.pi / 2 - side * rng.uniform(0.2, 0.65)
            ln = W * rng.uniform(0.12, 0.20)
            p0 = (W * 0.5 + side * W * 0.09, base_y - 16)
            p1 = (p0[0] + math.cos(ang) * ln, p0[1] + math.sin(ang) * ln * 0.55 + 4)
            draw = [(p0[0] - 7, p0[1] - 6), (p0[0] + 7, p0[1] - 6), (p1[0] + 3, p1[1]), (p1[0] - 3, p1[1] + 1)]
            c.draw_polygon(draw, fill=(0.085, 0.07, 0.052, 1.0))
            c.draw_line([draw[0], draw[1]], (0.27, 0.22, 0.16, 0.45), 2.4)
    # cut face top (ellipse) and bark body
    cx, cy = W * 0.5, base_y - H * 0.36
    rx, ry = W * 0.30, H * 0.20
    body = [(cx - rx, cy), (cx - rx * 0.86, base_y - 4), (cx - rx * 0.3, base_y + 4), (cx + rx * 0.42, base_y + 1),
            (cx + rx * 0.92, base_y - 10), (cx + rx, cy)]
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(material("bark"), [(cx - rx, cy - ry), (cx + rx, cy - ry), (cx + rx, base_y + 2), (cx - rx, base_y + 2)],
               uv_scale=((rx * 2) / 170.0, (base_y - cy) / 260.0), brightness=1.0, mask=c.mask_poly(body), clip_points=body)
    c.arr[..., 3] = np.maximum(alpha_before, c.mask_poly(body))
    bm = c.mask_poly(body)
    c.multiply(c.gradient_mask(cx - rx, cy, cx + rx, base_y, axis="h", start=0.0, end=1.0) * bm, (0.5, 0.48, 0.45), 0.8)
    c.add(c.gradient_mask(cx - rx, cy, cx + rx, base_y, axis="h", start=1.0, end=0.0) * bm, (0.14, 0.11, 0.075), 0.75)
    # top cut face
    topm = c.mask_ellipse(cx, cy, rx, ry)
    c.paint_mask(topm, (0.34, 0.275, 0.185), 1.0)
    for k in range(1, 6):
        rr = k / 6.0
        c.draw_ellipse(cx, cy, rx * rr, ry * rr, outline=(0.13, 0.10, 0.065, 0.55), width=1.8)
    c.draw_ellipse(cx, cy, rx, ry, outline=(0.045, 0.036, 0.026, 0.9), width=3.2)
    c.add(c.mask_ellipse(cx - rx * 0.2, cy - ry * 0.25, rx * 0.55, ry * 0.5, blur=4.0) * topm, (0.24, 0.19, 0.11), 0.45)
    # moss on bark base
    nm = noise2d(c.pw, c.ph, 16 * c.s, 3, seed + 4)
    ym = np.clip((np.mgrid[0:c.ph, 0:c.pw][0].astype(np.float32) / c.s - (base_y - 46)) / 46.0, 0, 1)
    mm = clamp01((nm - 0.5) * 2.2) * bm * ym * 0.8
    c.arr[..., :3] = blend(c.arr[..., :3], np.asarray([0.15, 0.20, 0.095], dtype=np.float32)[None, None, :], clamp01(mm))
    c.draw_line([(cx - rx, cy), (cx - rx * 0.86, base_y - 4)], (0.03, 0.025, 0.02, 0.85), 3.0)
    c.draw_line([(cx + rx, cy), (cx + rx * 0.92, base_y - 10)], (0.02, 0.016, 0.012, 0.9), 3.4)
    out = finish_sprite(c, seed + 6, grain=0.018, darken=0.98, silhouette_rim=0.45)
    save_png(out, NATURE_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": round(rx * 0.8, 1),
            "occ_half": (round(rx * 0.8, 1), round(H * 0.15, 1)), "occ_y": round(-H * 0.14, 1)}


def make_log(name, W=360, H=190, seed=1):
    S = 2
    base_y = H - 22
    rng = random.Random(seed)
    c = Canvas(W, H, S)
    contact_shadow(c, W * 0.5, base_y - 8, W * 0.37, 15.0, alpha=0.5, blur=10.0, color=(0.01, 0.01, 0.008))
    # log body: leaning diagonal from bottom-left to upper-right
    p0 = (W * 0.10, base_y - 10)
    p1 = (W * 0.88, base_y - H * 0.50)
    hw0, hw1 = H * 0.19, H * 0.16
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    body = [(p0[0] + nx * hw0, p0[1] + ny * hw0), (p1[0] + nx * hw1, p1[1] + ny * hw1),
            (p1[0] - nx * hw1, p1[1] - ny * hw1), (p0[0] - nx * hw0, p0[1] - ny * hw0)]
    alpha_before = c.arr[..., 3].copy()
    c.tex_poly(material("bark"), [(p0[0] - 30, p0[1] - H * 0.45), (p1[0] + 30, p1[1] - H * 0.45),
                                  (p1[0] + 30, p1[1] + H * 0.25), (p0[0] - 30, p0[1] + H * 0.25)],
               uv_scale=(ln / 380.0, H / 260.0), uv_offset=(rng.random(), rng.random()), brightness=0.95)
    c.arr[..., 3] = np.maximum(alpha_before, c.mask_poly(body))
    bm = c.mask_poly(body)
    c.multiply(c.gradient_mask(p0[0], p1[1] - 30, p1[0], p0[1] + 20, axis="v", start=0.0, end=1.0) * bm, (0.42, 0.40, 0.38), 0.82)
    c.add(c.gradient_mask(p0[0], p1[1] - 40, p1[0], p0[1], axis="v", start=1.0, end=0.0) * bm, (0.14, 0.115, 0.08), 0.72)
    draw_beam_pts = [(p0[0], p0[1] - 12), (p1[0], p1[1] - 12)]
    c.draw_line([(p0[0] + nx * -hw0 * 0.75, p0[1] + ny * -hw0 * 0.75), (p1[0] - nx * hw1 * 0.75, p1[1] - ny * hw1 * 0.75)],
                (0.48, 0.42, 0.33, 0.32), 3.0)
    # end rings at the right end (ellipse rotated along normal)
    ex, ey = p1[0] + dx / ln * 6, p1[1] + dy / ln * 6
    c.draw_ellipse(ex, ey, hw1 * 0.72, hw1 * 0.95, fill=(0.31, 0.25, 0.165, 1.0))
    for k in range(1, 5):
        c.draw_ellipse(ex, ey, hw1 * 0.72 * k / 5, hw1 * 0.95 * k / 5, outline=(0.12, 0.09, 0.055, 0.55), width=2.0)
    c.draw_ellipse(ex, ey, hw1 * 0.72, hw1 * 0.95, outline=(0.04, 0.03, 0.022, 0.9), width=3.0)
    # branch stubs and broken top
    for t, side, sl in ((0.35, -1, 58), (0.62, 1, 46)):
        bx = lerp_(p0[0], p1[0], t)
        by = lerp_(p0[1], p1[1], t)
        tipx = bx + side * 22
        tipy = by - sl
        c.draw_polygon([(bx - 9, by - 3), (bx + 9, by + 3), (tipx + 4, tipy), (tipx - 3, tipy + 2)],
                       fill=(0.075, 0.06, 0.045, 1.0))
        c.draw_line([(bx, by - 3), (tipx, tipy)], (0.30, 0.24, 0.17, 0.4), 2.6)
    # jagged splinter at the left end
    c.draw_polygon([(p0[0] - 30, p0[1] - 4), (p0[0] + 30, p0[1] - 12), (p0[0] + 28, p0[1] + 14), (p0[0] - 18, p0[1] + 10),
                    (p0[0] - 48, p0[1] + 2)], fill=(0.30, 0.24, 0.155, 1.0))
    c.draw_line([(p0[0] - 22, p0[1] - 2), (p0[0] + 21, p0[1] - 6)], (0.5, 0.42, 0.29, 0.5), 2.2)
    # moss on the lower flank
    nm = noise2d(c.pw, c.ph, 20 * c.s, 3, seed + 3)
    mm = clamp01((nm - 0.46) * 2.4) * bm * 0.55
    c.arr[..., :3] = blend(c.arr[..., :3], np.asarray([0.15, 0.20, 0.09], dtype=np.float32)[None, None, :], clamp01(mm))
    c.draw_line([p0, p1], (0.12, 0.095, 0.065, 0.42), 3.0)
    c.draw_line([(p0[0] + nx * hw0, p0[1] + ny * hw0), (p1[0] + nx * hw1, p1[1] + ny * hw1)],
                (0.02, 0.017, 0.014, 0.9), 4.0)
    out = finish_sprite(c, seed + 5, grain=0.02, darken=0.98, silhouette_rim=0.4)
    save_png(out, NATURE_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 0.0,
            "occ_half": (round(ln * 0.3, 1), round(H * 0.12, 1)), "occ_y": round(-H * 0.22, 1),
            "coll_rect": (round(ln * 0.62, 1), round(H * 0.20, 1))}


def lerp_(a, b, t):
    return a + (b - a) * t


def make_grass(name, W, H, seed, straw=False):
    S = 2
    base_y = H - 6
    rng = random.Random(seed)
    mask_img = Image.new("L", (W * S, H * S), 0)
    rgb_img = Image.new("RGB", (W * S, H * S), (0, 0, 0))
    dm, dr = ImageDraw.Draw(mask_img), ImageDraw.Draw(rgb_img)
    n_blades = 34 if not straw else 26
    palette = [(88, 92, 52), (72, 80, 46), (104, 106, 62), (60, 66, 38), (116, 102, 62)] if not straw else \
              [(138, 116, 70), (120, 100, 58), (96, 82, 48), (152, 128, 80), (80, 68, 40)]
    for _ in range(n_blades):
        bx = W * 0.5 + rng.gauss(0, W * 0.16)
        ln = rng.uniform(0.35, 0.9) * H
        ang = -math.pi / 2 + rng.gauss(0, 0.38)
        bend = rng.uniform(-0.35, 0.35)
        pts = [(bx * S, base_y * S)]
        cur = (bx, base_y)
        a = ang
        for k in range(4):
            a += bend * 0.22 + rng.uniform(-0.08, 0.08)
            cur = (cur[0] + math.cos(a) * ln / 4, cur[1] + math.sin(a) * ln / 4)
            pts.append((cur[0] * S, cur[1] * S))
        col = rng.choice(palette)
        col = tuple(int(clamp01((v / 255.0) * rng.uniform(0.82, 1.12)) * 255) for v in col)
        wdt = rng.choice([2, 3, 3, 4]) * S // 2
        dr.line(pts, fill=col, width=max(1, wdt), joint="curve")
        dm.line(pts, fill=255, width=max(1, wdt), joint="curve")
    mask = np.asarray(mask_img, dtype=np.float32) / 255.0
    rgb = np.asarray(rgb_img, dtype=np.float32) / 255.0
    c = Canvas(W, H, S, bg=(0, 0, 0, 0))
    c.overlay_rgba(np.dstack([rgb, mask]))
    out = finish_sprite(c, seed + 3, grain=0.015, darken=0.98, silhouette_rim=0.2)
    save_png(out, NATURE_DIR / f"{name}.png")
    return {"name": name, "w": W, "h": H, "anchor_y": base_y, "coll_r": 0.0}


TREES = [
    ("tree_ancient", 430, 640, 101, "ancient"),
    ("tree_a", 370, 570, 102, "classic"),
    ("tree_b", 390, 590, 103, "gnarled"),
    ("tree_c", 320, 500, 104, "sparse"),
    ("tree_d", 290, 460, 105, "young"),
]

SHRUBS = [
    ("bush_bramble_a", 250, 210, 201, "bramble"),
    ("bush_bramble_b", 280, 230, 202, "bramble"),
    ("bush_dry_a", 230, 190, 203, "dry"),
    ("bush_dry_b", 250, 200, 204, "dry"),
]

ROCKS = [
    ("rock_a", 250, 200, 301, 0.5),
    ("rock_b", 190, 160, 302, 0.35),
    ("rock_c", 300, 230, 303, 0.55),
    ("rock_d", 150, 125, 304, 0.25),
]

GRASSES = [
    ("grass_tuft_a", 128, 128, 401, False),
    ("grass_tuft_b", 140, 140, 402, False),
    ("grass_tuft_c", 120, 120, 403, False),
    ("grass_dry_a", 128, 136, 404, True),
    ("grass_dry_b", 140, 148, 405, True),
]


def main(only=None):
    meta = {}
    if NATURE_META.exists():
        try:
            meta = json.loads(NATURE_META.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    preview = []
    t0 = time.time()
    for name, W, H, seed, style in TREES:
        if only and name not in only:
            continue
        meta[name] = make_tree(name, W, H, seed, style)
        print("tree", name, round(time.time() - t0, 1))
        preview.append((name, np.asarray(Image.open(NATURE_DIR / f"{name}.png").convert("RGBA"), dtype=np.float32) / 255.0))
    for name, W, H, seed, style in SHRUBS:
        if only and name not in only:
            continue
        meta[name] = make_shrub(name, W, H, seed, style)
        print("shrub", name, round(time.time() - t0, 1))
        preview.append((name, np.asarray(Image.open(NATURE_DIR / f"{name}.png").convert("RGBA"), dtype=np.float32) / 255.0))
    for name, W, H, seed, mossy in ROCKS:
        if only and name not in only:
            continue
        meta[name] = make_rock(name, W, H, seed, mossy)
        print("rock", name, round(time.time() - t0, 1))
        preview.append((name, np.asarray(Image.open(NATURE_DIR / f"{name}.png").convert("RGBA"), dtype=np.float32) / 255.0))
    for name, W, H, seed, straw in GRASSES:
        if only and name not in only:
            continue
        meta[name] = make_grass(name, W, H, seed, straw)
        preview.append((name, np.asarray(Image.open(NATURE_DIR / f"{name}.png").convert("RGBA"), dtype=np.float32) / 255.0))
    for name, fn, args in (("stump_a", make_stump, (200, 170, 501)), ("stump_b", make_stump, (170, 145, 502)),
                           ("log_fallen_a", make_log, (370, 190, 511)), ("log_fallen_b", make_log, (330, 175, 512))):
        if only and name not in only:
            continue
        if fn is make_log:
            meta[name] = fn(name, args[0], args[1], args[2])
        else:
            meta[name] = fn(name, args[0], args[1], args[2])
        preview.append((name, np.asarray(Image.open(NATURE_DIR / f"{name}.png").convert("RGBA"), dtype=np.float32) / 255.0))
    NATURE_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    contact_sheet(preview, PREVIEW / "nature_sheet.png", cols=4, cell=(360, 420), bg=(38, 35, 30))
    print("nature done in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)
