"""Build the player's four pixel-art animation sheets from the HQ sheets.

Scope: player only.  Every 192×288 frame is reduced to 32×48 art pixels
(one art pixel = 6×6 image pixels), colour-boosted, quantised, then
nearest-upscaled back to 192×288.  ActorBody's frame layout, feet anchor,
row mapping and animation frame counts are unchanged.

Run:
    python make_player_pixel_sheets.py
Outputs:
    modules/actor_body/assets/line_infantry2d_{idle,walk,run,crouch}_pixel.png
    visual_check/player_8view/pixel_sheets/*
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parents[4]
ASSETS = ROOT / "modules/actor_body/assets"
PREVIEW = ROOT / "visual_check/player_8view/pixel_sheets"
FRAME_W, FRAME_H = 192, 288
ART_W, ART_H = 32, 48
ACTIONS = {
    "idle": ("line_infantry2d_idle_hq.png", 6),
    "walk": ("line_infantry2d_walk_hq.png", 12),
    "run": ("line_infantry2d_run_hq.png", 12),
    "crouch": ("line_infantry2d_crouch_hq.png", 8),
}
DIR_NAMES = ["右", "右下", "下", "左下", "左", "左上", "上", "右上"]
ACTION_NAMES = {"idle": "待机", "walk": "行走", "run": "奔跑", "crouch": "潜行"}


def enhance(rgb: Image.Image) -> Image.Image:
    rgb = ImageEnhance.Color(rgb).enhance(1.9)
    rgb = ImageEnhance.Brightness(rgb).enhance(1.2)
    return ImageEnhance.Contrast(rgb).enhance(1.1)


def pixel_frame(frame: Image.Image) -> Image.Image:
    small = frame.resize((ART_W, ART_H), Image.Resampling.LANCZOS)
    arr = np.array(small)
    alpha = arr[..., 3] > 110
    rgb = enhance(Image.fromarray(arr[..., :3], "RGB"))
    q = rgb.quantize(colors=24, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    qarr = np.array(q)
    plate = np.zeros((ART_H, ART_W, 4), dtype=np.uint8)
    plate[..., :3] = qarr
    plate[..., 3] = np.where(alpha, 255, 0)
    return Image.fromarray(plate, "RGBA").resize((FRAME_W, FRAME_H), Image.Resampling.NEAREST)


def font(size: int, bold=False):
    candidates = [r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
                  r"C:\Windows\Fonts\simhei.ttf"]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_action_board(sheets: dict[str, Image.Image]) -> Image.Image:
    cols, cell_w, cell_h = 8, 124, 168
    left, top = 86, 104
    img = Image.new("RGBA", (left + cols * cell_w + 20, top + 4 * (cell_h + 36) + 20), (232, 226, 210, 255))
    d = ImageDraw.Draw(img)
    d.text((18, 14), "像素玩家八视图 · 四套动作", font=font(26, True), fill=(42, 34, 25))
    d.text((18, 54), "生产版：idle / walk / run / crouch 各 8 方向；每帧 192×288，内部 32×48 艺术像素，最近邻放大 6 倍。",
           font=font(14), fill=(107, 95, 79))
    for row, direction in enumerate(DIR_NAMES):
        d.text((left + row * cell_w + 34, top - 28), direction, font=font(16, True), fill=(60, 50, 38))
    for a_idx, action in enumerate(["idle", "walk", "run", "crouch"]):
        sheet = sheets[action]
        cols_in_src = sheet.width // FRAME_W
        mid = cols_in_src // 2
        y0 = top + a_idx * (cell_h + 36)
        d.text((12, y0 + 64), ACTION_NAMES[action], font=font(19, True), fill=(42, 34, 25))
        for dir_idx in range(8):
            frame = sheet.crop((mid * FRAME_W, dir_idx * FRAME_H, (mid + 1) * FRAME_W, (dir_idx + 1) * FRAME_H))
            art = frame.resize((ART_W, ART_H), Image.Resampling.NEAREST)
            big = art.resize((ART_W * 4, ART_H * 4), Image.Resampling.NEAREST)
            img.alpha_composite(big, (left + dir_idx * cell_w + 18, y0 + 8))
    return img


def main():
    PREVIEW.mkdir(parents=True, exist_ok=True)
    sheets: dict[str, Image.Image] = {}
    for action, (src_name, cols) in ACTIONS.items():
        src = Image.open(ASSETS / src_name).convert("RGBA")
        expected = (cols * FRAME_W, 8 * FRAME_H)
        if src.size != expected:
            raise ValueError(f"{src_name}: expected {expected}, got {src.size}")
        out = Image.new("RGBA", src.size)
        for row in range(8):
            for col in range(cols):
                frame = src.crop((col * FRAME_W, row * FRAME_H, (col + 1) * FRAME_W, (row + 1) * FRAME_H))
                out.alpha_composite(pixel_frame(frame), (col * FRAME_W, row * FRAME_H))
        out_name = src_name.replace("_hq.png", "_pixel.png")
        out.save(ASSETS / out_name)
        sheets[action] = out
        print(action, "->", out_name, out.size)
    board = make_action_board(sheets)
    board.convert("RGB").save(PREVIEW / "pixel_player_actions_board.png")
    board.convert("RGB").save(PREVIEW / "pixel_player_actions_board.jpg", quality=95)
    print("action board ->", PREVIEW / "pixel_player_actions_board.png")


if __name__ == "__main__":
    main()
