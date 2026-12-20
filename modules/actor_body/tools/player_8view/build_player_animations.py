"""Build 8-direction walk/run/crouch (and refresh idle) sheets from the new 8-view art.

The turnaround only provides standing views, so this is a 2D cutout-puppet setup:
legs are separated from the body and swing around the hip; the upper body bobs/leans.
All frames use the new art (no old pixel sheets).
"""
from pathlib import Path
import json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

WS = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫")
SRC = Path(r"F:\神罚瘟疫\modules\actor_body\tools\player_8view\clean")
OUT = Path(r"F:\神罚瘟疫\modules\actor_body\assets")
PREV = WS / "visual_check" / "player_8view" / "animations"
PREV.mkdir(parents=True, exist_ok=True)

FRAME_W, FRAME_H = 192, 288
FEET_Y, CENTER_X = 259, 96
TARGET_MAX_H = 252.0
PAD = 220
ROW_TO_REF = [3, 2, 1, 8, 7, 6, 5, 4]
F_X = [1.0, 0.70710678, 0.0, -0.70710678, -1.0, -0.70710678, 0.0, 0.70710678]

# Each leg is the full foreground inside a hand-picked ROI below the coat/hip line.
# mode "side" views have one visible leg; a darker ghost copy is used as the rear leg.
LEGS = {
    1: {"mode": "two", "ranges": [(58, 108), (108, 159)], "y_start": 344},
    2: {"mode": "two", "ranges": [(60, 112), (112, 168)], "y_start": 344},
    3: {"mode": "side", "ranges": [(80, 163)], "y_start": 388},
    4: {"mode": "two", "ranges": [(48, 104), (104, 159)], "y_start": 449},
    5: {"mode": "two", "ranges": [(49, 94), (94, 151)], "y_start": 452},
    6: {"mode": "two", "ranges": [(46, 104), (104, 155)], "y_start": 452},
    7: {"mode": "side", "ranges": [(52, 147)], "y_start": 388},
    8: {"mode": "two", "ranges": [(58, 121), (121, 180)], "y_start": 344},
}

ANIMS = {
    "walk": {"frames": 12, "rot": 15.0, "lift": 0.050, "splay": 3.0, "bob": 5.0, "lean": 1.5,
             "body_drop": 0.0, "scale_x": 1.0, "scale_y": 1.0, "rear_dark": 0.80},
    "run": {"frames": 12, "rot": 24.0, "lift": 0.080, "splay": 4.0, "bob": 9.0, "lean": 6.0,
            "body_drop": 0.0, "scale_x": 1.0, "scale_y": 1.0, "rear_dark": 0.80},
    "crouch": {"frames": 8, "rot": 10.0, "lift": 0.035, "splay": 2.5, "bob": 2.5, "lean": 4.0,
               "body_drop": 22.0, "scale_x": 0.97, "scale_y": 0.88, "rear_dark": 0.80},
}


def fill_holes(mask):
    h, w = mask.shape
    ff = mask.copy()
    m = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(ff, m, (0, 0), 128)
    out = mask.copy()
    out[ff == 0] = 255
    return out


def premult(rgba):
    f = rgba.astype(np.float32)
    a = f[..., 3:4] / 255.0
    return np.dstack([f[..., :3] * a, a])


def from_premult(pm):
    a = np.clip(pm[..., 3:4], 0.0, 1.0)
    rgb = np.zeros_like(pm[..., :3])
    nz = a[..., 0] > 1e-5
    rgb[nz] = pm[..., :3][nz] / a[nz]
    out = np.zeros(pm.shape[:2] + (4,), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(a[..., 0] * 255.0, 0, 255).astype(np.uint8)
    return out


def metrics(rgba):
    a = rgba[..., 3].astype(np.float32) / 255.0
    ys, xs = np.where(a > 0.2)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    band = a[max(0, y1 - 24):y1, :]
    yy, xx = np.mgrid[0:band.shape[0], 0:band.shape[1]]
    foot_x = float((band * xx).sum() / max(1e-6, band.sum()))
    return {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "w": x1 - x0, "h": y1 - y0,
            "foot_x": foot_x, "foot_y": float(y1)}


def build_layers(rgba, cfg):
    h, w = rgba.shape[:2]
    alpha = rgba[..., 3].astype(np.float32) / 255.0
    full = premult(rgba)
    leg_masks = []
    for (xmin, xmax) in cfg["ranges"]:
        m = np.zeros((h, w), np.float32)
        m[cfg["y_start"]:, xmin:xmax] = (alpha[cfg["y_start"]:, xmin:xmax] > 0.35)
        m = fill_holes((m * 255).astype(np.uint8)).astype(np.float32) / 255.0
        m = cv2.GaussianBlur(m, (3, 3), 0.7)
        leg_masks.append(m)
    union = np.maximum.reduce(leg_masks)
    body_mask = np.clip(1.0 - union, 0.0, 1.0)
    body = full.copy()
    body[..., :] *= body_mask[..., None]
    legs = []
    for m in leg_masks:
        layer = full.copy()
        layer[..., :] *= m[..., None]
        ys, xs = np.where(m > 0.5)
        top = int(ys.min())
        cx = float(xs.mean())
        legs.append({"layer": layer, "pivot": (cx, top + 5.0), "side": None, "ghost": False})
    if cfg["mode"] == "side":
        # rear leg ghost: same geometry, slightly darkened, at same pivot
        rear = legs[0]["layer"].copy()
        rear[..., :3] *= 0.78
        legs = [
            {"layer": rear, "pivot": legs[0]["pivot"], "side": None, "ghost": True},
            {"layer": legs[0]["layer"], "pivot": legs[0]["pivot"], "side": None, "ghost": False},
        ]
    else:
        legs[0]["side"] = -1.0
        legs[1]["side"] = 1.0
        # draw order: left then right
        legs = [legs[0], legs[1]]
    return {"body": body, "legs": legs, "meta": metrics(rgba), "size": (w, h)}


def leg_matrix(pivot, angle_deg, scale_y, offset):
    th = np.deg2rad(angle_deg)
    c, s = float(np.cos(th)), float(np.sin(th))
    cx = pivot[0]
    cy = pivot[1]
    # positive angle moves points below the pivot to the right
    a11, a12 = c, s
    a21, a22 = -scale_y * s, scale_y * c
    b1 = offset[0] + cx - a11 * cx - a12 * cy
    b2 = offset[1] + cy - a21 * cx - a22 * cy
    return np.array([[a11, a12, b1], [a21, a22, b2]], np.float32)


def body_matrix(dx, dy, offset):
    return np.array([[1, 0, dx + offset[0]], [0, 1, dy + offset[1]]], np.float32)


def over(dst, src):
    a = src[..., 3:4]
    dst[..., :3] = src[..., :3] + dst[..., :3] * (1.0 - a)
    dst[..., 3:4] = src[..., 3:4] + dst[..., 3:4] * (1.0 - a)


def render_frame(layers, anim, frame_idx, row, scale, common_meta):
    cfg = ANIMS[anim]
    n = cfg["frames"]
    phase = 2.0 * np.pi * frame_idx / n
    w, h = layers["size"]
    canvas = np.zeros((h + 2 * PAD, w + 2 * PAD, 4), np.float32)
    offset = (PAD, PAD)
    for li, leg in enumerate(layers["legs"]):
        ph = phase + (0.0 if li == 0 else np.pi)
        if li == 0 and len(layers["legs"]) == 2:
            ph = phase
        if len(layers["legs"]) == 2:
            # two-leg views: left/right alternate; side views: rear/front alternate
            ph = phase + (0.0 if li == 0 else np.pi)
        swing = float(np.cos(ph))
        sy = 1.0 - cfg["lift"] * max(0.0, swing)
        side = leg["side"] if leg["side"] is not None else 0.0
        angle = cfg["rot"] * F_X[row] * swing + cfg["splay"] * side * (1.0 - abs(F_X[row]))
        M = leg_matrix(leg["pivot"], angle, sy, offset)
        warped = cv2.warpAffine(leg["layer"], M, (canvas.shape[1], canvas.shape[0]),
                                flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        over(canvas, warped)
    dx = cfg["lean"] * F_X[row]
    dy = -cfg["bob"] * (np.sin(phase) ** 2) + cfg["body_drop"]
    M = body_matrix(dx, dy, offset)
    body = cv2.warpAffine(layers["body"], M, (canvas.shape[1], canvas.shape[0]),
                          flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    over(canvas, body)
    # crop-map to final frame using the *rest* foot anchor
    m = common_meta
    sx = scale * cfg["scale_x"]
    sy_final = scale * cfg["scale_y"]
    crop_x0 = PAD + m["foot_x"] - CENTER_X / sx
    crop_y0 = PAD + m["foot_y"] - FEET_Y / sy_final
    crop_w = FRAME_W / sx
    crop_h = FRAME_H / sy_final
    xi = int(round(crop_x0))
    yi = int(round(crop_y0))
    wi = int(round(crop_w))
    hi = int(round(crop_h))
    if xi < 0 or yi < 0 or xi + wi > canvas.shape[1] or yi + hi > canvas.shape[0]:
        raise ValueError(f"crop out of bounds fig? anim={anim} row={row} frame={frame_idx} "
                         f"crop=({xi},{yi},{wi},{hi}) canvas={canvas.shape}")
    crop = canvas[yi:yi + hi, xi:xi + wi]
    resized = cv2.resize(crop, (FRAME_W, FRAME_H), interpolation=cv2.INTER_AREA)
    return from_premult(resized)


def render_idle_frame(layers, scale, meta, breath):
    w, h = layers["size"]
    canvas = np.zeros((h + 2 * PAD, w + 2 * PAD, 4), np.float32)
    offset = (PAD, PAD)
    for leg in layers["legs"]:
        # side views contain a darkened rear-leg ghost for walk/run; idle only needs the front leg
        if leg.get("ghost", False):
            continue
        M = leg_matrix(leg["pivot"], 0.0, breath, offset)
        warped = cv2.warpAffine(leg["layer"], M, (canvas.shape[1], canvas.shape[0]),
                                flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        over(canvas, warped)
    M = body_matrix(0.0, 0.0, offset)
    body = cv2.warpAffine(layers["body"], M, (canvas.shape[1], canvas.shape[0]),
                          flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    over(canvas, body)
    # apply a tiny vertical breathing scale around feet through crop mapping
    sx = scale
    sy = scale * breath
    xi = int(round(PAD + meta["foot_x"] - CENTER_X / sx))
    yi = int(round(PAD + meta["foot_y"] - FEET_Y / sy))
    wi = int(round(FRAME_W / sx))
    hi = int(round(FRAME_H / sy))
    crop = canvas[yi:yi + hi, xi:xi + wi]
    resized = cv2.resize(crop, (FRAME_W, FRAME_H), interpolation=cv2.INTER_AREA)
    return from_premult(resized)


def check_bbox(frame):
    a = frame[..., 3]
    ys, xs = np.where(a > 12)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def main():
    raw = {}
    for ref_id in range(1, 9):
        rgba = np.asarray(Image.open(SRC / f"fig{ref_id}.png").convert("RGBA"), np.uint8)
        raw[ref_id] = rgba
    max_h = max(metrics(rgba)["h"] for rgba in raw.values())
    scale = TARGET_MAX_H / max_h
    print("max_h", max_h, "scale", scale)

    layers_by_ref = {}
    meta_by_ref = {}
    for ref_id, rgba in raw.items():
        layers_by_ref[ref_id] = build_layers(rgba, LEGS[ref_id])
        meta_by_ref[ref_id] = layers_by_ref[ref_id]["meta"]

    # idle (6 columns, breathing)
    breath = [0.997, 1.000, 1.003, 1.005, 1.003, 1.000]
    idle_sheet = Image.new("RGBA", (FRAME_W * 6, FRAME_H * 8), (0, 0, 0, 0))
    for row, ref_id in enumerate(ROW_TO_REF):
        for col, b in enumerate(breath):
            frame = render_idle_frame(layers_by_ref[ref_id], scale, meta_by_ref[ref_id], b)
            idle_sheet.paste(Image.fromarray(frame), (col * FRAME_W, row * FRAME_H))
    idle_sheet.save(OUT / "line_infantry2d_idle_hq.png")

    # animations
    for anim, cfg in ANIMS.items():
        n = cfg["frames"]
        sheet = Image.new("RGBA", (FRAME_W * n, FRAME_H * 8), (0, 0, 0, 0))
        strips = []
        for row, ref_id in enumerate(ROW_TO_REF):
            frames = []
            for col in range(n):
                frame = render_frame(layers_by_ref[ref_id], anim, col, row, scale, meta_by_ref[ref_id])
                sheet.paste(Image.fromarray(frame), (col * FRAME_W, row * FRAME_H))
                frames.append(frame)
                bb = check_bbox(frame)
                if bb and (bb[0] <= 0 or bb[1] <= 0 or bb[2] >= FRAME_W - 1 or bb[3] >= FRAME_H - 1):
                    print("EDGE_CLIP", anim, "row", row, "frame", col, "bbox", bb)
            # preview strip for this row (downscaled cells)
            strips.append((row, frames))
        sheet.save(OUT / f"line_infantry2d_{anim}_hq.png")
        # contact sheet: one selected direction per row? make 4 directions x frames at 128x192
        cw, ch = 128, 192
        sel_rows = [0, 2, 4, 6]
        prev = Image.new("RGBA", (n * cw, len(sel_rows) * ch), (30, 28, 25, 255))
        for si, row in enumerate(sel_rows):
            for col in range(n):
                im = Image.fromarray(strips[row][1][col]).resize((cw, ch), Image.LANCZOS)
                prev.alpha_composite(im, (col * cw, si * ch))
        prev.convert("RGB").save(PREV / f"{anim}_strip_0_2_4_6.jpg", quality=92)
        # full frame preview only walk row 2
        if anim == "walk":
            row = 2
            prev2 = Image.new("RGBA", (n * 192, 288), (30, 28, 25, 255))
            for col in range(n):
                prev2.alpha_composite(Image.fromarray(strips[row][1][col]), (col * 192, 0))
            prev2.convert("RGB").save(PREV / "walk_row2_full.jpg", quality=92)
        print("built", anim, "frames", n)
    print("done")


if __name__ == "__main__":
    main()
