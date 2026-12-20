"""Build the player's new 8-direction idle sheet from the supplied turnaround art.

Inputs:  _downloads/ref_player/bi{1..8}.png  (BiRefNet raw RGBA, padded crops)
Outputs: modules/actor_body/assets/line_infantry2d_idle_hq.png  (8 rows x 6 cols, 192x288 frames)
         visual_check/player_8view/* preview images and cleaned single views.

Engine row order: 0=right,1=down_right,2=down,3=down_left,4=left,5=up_left,6=up,7=up_right
Reference view order: 1=front,2=front-right,3=right,4=rear-right,5=rear,6=rear-left,7=left,8=front-left
"""
from pathlib import Path
import json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

WS = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫")
REF = WS / "_downloads" / "ref_player"
OUT = Path(r"F:\神罚瘟疫\modules\actor_body\assets")
PREVIEW = WS / "visual_check" / "player_8view"
CLEAN = REF / "clean"
PREVIEW.mkdir(parents=True, exist_ok=True)
CLEAN.mkdir(parents=True, exist_ok=True)

FRAME_W, FRAME_H = 192, 288
FEET_Y = 259
CENTER_X = 96
TARGET_MAX_H = 252.0
IDLE_COLUMNS = 6
IDLE_BREATH = [0.997, 1.000, 1.003, 1.005, 1.003, 1.000]
# engine row -> reference figure number
ROW_TO_REF = [3, 2, 1, 8, 7, 6, 5, 4]
REF_LABELS = {
    1: ("正前", "FRONT"), 2: ("前右45°", "FRONT-RIGHT"), 3: ("右侧", "RIGHT"), 4: ("后右45°", "REAR-RIGHT"),
    5: ("正后", "REAR"), 6: ("后左45°", "REAR-LEFT"), 7: ("左侧", "LEFT"), 8: ("前左45°", "FRONT-LEFT"),
}


def fill_holes(mask):
    ff = mask.copy()
    h, w = mask.shape
    m = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(ff, m, (0, 0), 128)
    out = mask.copy()
    out[ff == 0] = 255
    return out


def clean_cutout(path):
    rgba = np.asarray(Image.open(path).convert("RGBA"), dtype=np.uint8).copy()
    alpha = rgba[..., 3].astype(np.float32) / 255.0
    binary = (alpha > 0.5).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    main_id = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    main = (labels == main_id).astype(np.uint8)
    allow = cv2.dilate(main, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1)
    a = alpha * allow.astype(np.float32)
    # contrast the soft matte; keep a thin feathered edge but make the interior solid
    a = np.clip((a - 0.06) / (0.88 - 0.06), 0.0, 1.0)
    filled = fill_holes(main * 255)
    a[filled > 0] = np.maximum(a[filled > 0], 0.0)
    core = cv2.erode(filled, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=1)
    a[core > 0] = 1.0
    # drop tiny disconnected specks in the alpha fringe
    specks = (a > 0.05).astype(np.uint8)
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(specks, 8)
    keep = np.zeros_like(specks)
    for j in range(1, n2):
        if st2[j, cv2.CC_STAT_AREA] > 30:
            keep[lab2 == j] = 1
    a *= keep.astype(np.float32)
    rgba[..., 3] = np.clip(a * 255.0, 0, 255).astype(np.uint8)
    # zero RGB under fully transparent pixels
    rgba[rgba[..., 3] == 0, :3] = 0
    return rgba


def metrics(rgba):
    a = rgba[..., 3].astype(np.float32) / 255.0
    ys, xs = np.where(a > 0.2)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    # foot center from the lowest 24 rows of the silhouette
    band = a[max(0, y1 - 24):y1, :]
    yy, xx = np.mgrid[0:band.shape[0], 0:band.shape[1]]
    foot_x = float((band * xx).sum() / max(1e-6, band.sum()))
    return {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "w": x1 - x0, "h": y1 - y0, "foot_x": foot_x,
            "foot_y": float(y1)}


def resize_premult(rgba, new_w, new_h):
    """Resize RGBA (uint8) with premultiplied alpha to avoid edge halos."""
    a = rgba[..., 3].astype(np.float32) / 255.0
    pm = np.dstack([rgba[..., :3].astype(np.float32) * a[..., None], a])
    pm = cv2.resize(pm, (new_w, new_h), interpolation=cv2.INTER_AREA)
    a2 = np.clip(pm[..., 3], 0.0, 1.0)
    rgb = np.zeros((new_h, new_w, 3), np.float32)
    nz = a2 > 1e-5
    rgb[nz] = pm[..., :3][nz] / a2[nz, None]
    out = np.zeros((new_h, new_w, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(a2 * 255.0, 0, 255).astype(np.uint8)
    out[out[..., 3] == 0, :3] = 0
    return out


def main():
    cutouts = {}
    metas = {}
    for i in range(1, 9):
        rgba = clean_cutout(REF / f"bi{i}.png")
        cutouts[i] = rgba
        metas[i] = metrics(rgba)
        Image.fromarray(rgba).save(CLEAN / f"fig{i}.png")
        print("fig", i, metas[i])
    max_h = max(m["h"] for m in metas.values())
    scale = TARGET_MAX_H / max_h
    print("max_h", max_h, "common scale", round(scale, 5))

    sheet = Image.new("RGBA", (FRAME_W * IDLE_COLUMNS, FRAME_H * 8), (0, 0, 0, 0))
    for row, ref_id in enumerate(ROW_TO_REF):
        rgba = cutouts[ref_id]
        m = metas[ref_id]
        for col, breath in enumerate(IDLE_BREATH):
            sw = max(1, int(round(rgba.shape[1] * scale)))
            sh = max(1, int(round(rgba.shape[0] * scale * breath)))
            resized = resize_premult(rgba, sw, sh)
            # foot anchor after resampling
            fy = m["foot_y"] * scale * breath
            fx = m["foot_x"] * scale
            top = int(round(FEET_Y - fy))
            left = int(round(CENTER_X - fx))
            frame = np.zeros((FRAME_H, FRAME_W, 4), np.uint8)
            # paste with clipping
            sx0 = max(0, -left)
            sy0 = max(0, -top)
            dx0 = max(0, left)
            dy0 = max(0, top)
            cw = min(resized.shape[1] - sx0, FRAME_W - dx0)
            ch = min(resized.shape[0] - sy0, FRAME_H - dy0)
            frame[dy0:dy0 + ch, dx0:dx0 + cw] = resized[sy0:sy0 + ch, sx0:sx0 + cw]
            sheet.paste(Image.fromarray(frame), (col * FRAME_W, row * FRAME_H))
            if col == 0:
                # check clipping
                print(" row", row, "ref", ref_id, "frame bbox", metrics(frame)["w"], "x", metrics(frame)["h"],
                      "top", metrics(frame)["y0"], "bottom", metrics(frame)["y1"])
    out_path = OUT / "line_infantry2d_idle_hq.png"
    sheet.save(out_path)
    # sheet preview with labels
    prev = Image.new("RGBA", (sheet.width, sheet.height), (27, 25, 22, 255))
    prev.alpha_composite(sheet)
    draw = ImageDraw.Draw(prev)
    font_path = next((p for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
                                  r"C:\Windows\Fonts\consola.ttf") if Path(p).exists()), None)
    font = ImageFont.truetype(font_path, 16) if font_path else ImageFont.load_default()
    for row, ref_id in enumerate(ROW_TO_REF):
        label = f"row {row}  {REF_LABELS[ref_id][0]} / {REF_LABELS[ref_id][1]}"
        draw.text((8, row * FRAME_H + 10), label, font=font, fill=(235, 225, 205, 255))
    prev.convert("RGB").save(PREVIEW / "idle_sheet_hq_preview.jpg", quality=92)

    # horizontal 8-view turnaround preview in reference order (large)
    cell_w, cell_h = 230, 360
    turn = Image.new("RGBA", (cell_w * 8, cell_h), (30, 29, 26, 255))
    draw2 = ImageDraw.Draw(turn)
    label_font = ImageFont.truetype(font_path, 16) if font_path else ImageFont.load_default()
    for idx in range(1, 9):
        rgba = cutouts[idx]
        m = metas[idx]
        s = 330.0 / m["h"]
        sw, sh = int(round(rgba.shape[1] * s)), int(round(rgba.shape[0] * s))
        res = Image.fromarray(resize_premult(rgba, sw, sh))
        cx = (idx - 1) * cell_w + cell_w // 2
        foot_y = 300
        left = cx - int(round(m["foot_x"] * s))
        top = foot_y - int(round(m["foot_y"] * s))
        turn.alpha_composite(res, (left, top))
        # crop out transparent region outside cell
        zh, en = REF_LABELS[idx]
        tw = draw2.textlength(zh, font=label_font)
        draw2.text((cx - tw / 2, 312), zh, font=label_font, fill=(230, 221, 200, 255))
        tw2 = draw2.textlength(en, font=label_font)
        draw2.text((cx - tw2 / 2, 334), en, font=label_font, fill=(170, 160, 140, 255))
    turn.convert("RGB").save(PREVIEW / "player_8view_turnaround.jpg", quality=93)
    # also an engine-row version
    turn2 = Image.new("RGBA", (cell_w * 8, cell_h), (30, 29, 26, 255))
    draw3 = ImageDraw.Draw(turn2)
    for idx, ref_id in enumerate(ROW_TO_REF):
        rgba = cutouts[ref_id]
        m = metas[ref_id]
        s = 330.0 / m["h"]
        sw, sh = int(round(rgba.shape[1] * s)), int(round(rgba.shape[0] * s))
        res = Image.fromarray(resize_premult(rgba, sw, sh))
        cx = idx * cell_w + cell_w // 2
        left = cx - int(round(m["foot_x"] * s))
        top = 300 - int(round(m["foot_y"] * s))
        turn2.alpha_composite(res, (left, top))
        label = f"{idx}: {REF_LABELS[ref_id][0]}"
        tw = draw3.textlength(label, font=label_font)
        draw3.text((cx - tw / 2, 316), label, font=label_font, fill=(230, 221, 200, 255))
    turn2.convert("RGB").save(PREVIEW / "player_8view_engine_rows.jpg", quality=93)
    # metadata for future animation work
    meta = {
        "frame": [FRAME_W, FRAME_H], "feet_y": FEET_Y, "center_x": CENTER_X, "target_max_h": TARGET_MAX_H,
        "common_scale": scale, "row_to_ref": ROW_TO_REF, "idle_columns": IDLE_COLUMNS,
        "idle_breath": IDLE_BREATH,
        "figures": {str(k): {kk: round(vv, 2) for kk, vv in v.items()} for k, v in metas.items()},
    }
    (PREVIEW / "player_8view_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", out_path)


if __name__ == "__main__":
    main()
