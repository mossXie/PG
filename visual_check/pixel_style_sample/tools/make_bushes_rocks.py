"""Pixel undergrowth bushes and field rocks for the style sample."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pixel_style_common import (
    COL, blank, nearest_preview, outline_mask, save_png,
)

OUT = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")


def render_bush(w: int, h: int, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    mimg = Image.new("L", (w, h), 0)
    specs = [
        (0.50, 0.62, 0.42, 0.34), (0.28, 0.70, 0.27, 0.25),
        (0.72, 0.68, 0.28, 0.25), (0.40, 0.46, 0.25, 0.24),
        (0.62, 0.46, 0.25, 0.24), (0.50, 0.76, 0.30, 0.20),
    ]
    for sx, sy, rx, ry in specs:
        sx += rng.uniform(-0.02, 0.02)
        sy += rng.uniform(-0.02, 0.02)
        ImageDraw.Draw(mimg).ellipse(
            [(sx - rx) * w, (sy - ry) * h, (sx + rx) * w, (sy + ry) * h], fill=255)
    m = np.asarray(mimg) > 127
    # ragged leaf tips
    for _ in range(30):
        ys, xs = np.nonzero(m)
        i = int(rng.integers(0, len(xs)))
        x, y = int(xs[i]), int(ys[i])
        ang = rng.uniform(0, 6.283185)
        px, py = x + np.cos(ang) * rng.uniform(1.0, 3.0), y + np.sin(ang) * rng.uniform(1.0, 3.0)
        rr = rng.uniform(1.0, 2.2)
        ImageDraw.Draw(mimg).ellipse([px - rr, py - rr, px + rr, py + rr], fill=255)
    m = np.asarray(mimg) > 127
    # keep a slightly uneven flat-ish base
    m[int(h * 0.93):, :] = False
    ring = outline_mask(m, 1)
    color = blank(w, h, COL["leaf_dark"] + (255,))
    d = ImageDraw.Draw(color)
    # darker bottom and lighter upper-left
    for sx, sy, rx, ry in specs:
        bias = (0.7 - sy) + (0.5 - sx) * 0.25
        if bias > 0.1:
            c1, c2, c3 = COL["leaf_dark"], COL["leaf_mid"], COL["leaf_light"]
        else:
            c1, c2, c3 = COL["leaf_deep"], COL["leaf_dark"], COL["leaf_mid"]
        d.ellipse([(sx - rx * 0.85) * w, (sy - ry * 0.85) * h,
                   (sx + rx * 0.8) * w, (sy + ry * 0.8) * h], fill=c1 + (255,))
        d.ellipse([(sx - rx * 0.6) * w, (sy - ry * 0.65) * h,
                   (sx + rx * 0.35) * w, (sy + ry * 0.25) * h], fill=c2 + (255,))
        for _ in range(2):
            hx = (sx + rng.uniform(-0.35, 0.05) * rx) * w
            hy = (sy + rng.uniform(-0.45, 0.0) * ry) * h
            hrx, hry = rx * w * rng.uniform(0.10, 0.22), ry * h * rng.uniform(0.08, 0.18)
            d.ellipse([hx - hrx, hy - hry, hx + hrx, hy + hry], fill=c3 + (255,))
    ys, xs = np.nonzero(m)
    for _ in range(int(w * h * 0.035)):
        i = int(rng.integers(0, len(xs)))
        x, y = int(xs[i]), int(ys[i])
        roll = rng.random()
        c = COL["leaf_light"] if roll < 0.35 else (COL["leaf_mid"] if roll < 0.6 else
                                                   (COL["leaf_hi"] if roll < 0.78 else COL["leaf_dark"]))
        rr = int(rng.integers(1, 3))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c + (255,))
    arr = np.array(color)
    final = np.zeros((h, w, 4), dtype=np.uint8)
    final[m, :3] = arr[m, :3]
    final[ring, :3] = COL["leaf_deep"]
    final[m | ring, 3] = 255
    return Image.fromarray(final, "RGBA")


def render_rock(w: int, h: int, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    # irregular boulder polygon
    cx, cy = w * 0.5, h * 0.58
    pts = [
        (0.14, 0.86), (0.20, 0.43), (0.40, 0.24), (0.67, 0.20),
        (0.86, 0.40), (0.92, 0.76), (0.72, 0.96), (0.38, 0.98),
    ]
    pts = [(cx + (px - 0.5) * w * rng.uniform(0.88, 1.0),
            cy + (py - 0.54) * h * rng.uniform(0.88, 1.0)) for px, py in pts]
    mimg = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mimg).polygon(pts, fill=255)
    m = np.asarray(mimg) > 127
    ring = outline_mask(m, 1)
    layer = blank(w, h, COL["stone_mid"] + (255,))
    d = ImageDraw.Draw(layer)
    # sunlit top-left plane
    d.polygon([(pts[1][0] + 1, pts[1][1] + 2), (pts[2][0], pts[2][1]), (pts[3][0], pts[3][1]),
               (pts[4][0], pts[4][1]), (pts[0][0] + w * 0.36, pts[0][1] - h * 0.18),
               (pts[0][0] + w * 0.08, pts[0][1] - h * 0.34)], fill=COL["stone_light"] + (255,))
    d.line([pts[1][0] + 3, pts[1][1] + 3, pts[2][0], pts[2][1] + 2], fill=COL["stone_hi"] + (255,), width=2)
    # shaded lower-right
    d.polygon([(px + w * 0.08, py - h * 0.02) for px, py in (pts[3], pts[4], pts[5], pts[6], pts[7])],
              fill=COL["stone_dark"] + (255,))
    # small cracks / moss
    for _ in range(4):
        x = rng.integers(int(w * 0.25), int(w * 0.75))
        y = rng.integers(int(h * 0.35), int(h * 0.85))
        d.line([x, y, x + int(rng.integers(2, 5)), y + int(rng.integers(1, 3))],
               fill=COL["stone_deep"] + (255,))
    if rng.random() < 0.5:
        for _ in range(18):
            x = rng.integers(int(w * 0.2), int(w * 0.55))
            y = rng.integers(int(h * 0.25), int(h * 0.55))
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=COL["leaf_mid"] + (255,))
    arr = np.array(layer)
    final = np.zeros((h, w, 4), dtype=np.uint8)
    final[m, :3] = arr[m, :3]
    final[ring, :3] = COL["stone_deep"]
    final[m | ring, 3] = 255
    return Image.fromarray(final, "RGBA")


def main():
    previews = []
    for i, (w, h) in enumerate([(86, 64), (68, 52), (52, 40)]):
        img = render_bush(w, h, 101 + i)
        save_png(img, OUT / f"bush_{'abc'[i]}.png")
        previews.append(img)
    for i, (w, h) in enumerate([(40, 28), (30, 22), (22, 17)]):
        img = render_rock(w, h, 201 + i)
        save_png(img, OUT / f"rock_{'abc'[i]}.png")
        previews.append(img)
    sheet = Image.new("RGBA", (sum(p.width for p in previews) * 2 + 90, 150), (212, 207, 187, 255))
    x = 10
    for p in previews:
        sheet.alpha_composite(nearest_preview(p, 2), (x, 20))
        x += p.width * 2 + 10
    save_png(sheet, OUT / "bushes_rocks_preview.png")
    print("bushes/rocks done")


if __name__ == "__main__":
    main()
