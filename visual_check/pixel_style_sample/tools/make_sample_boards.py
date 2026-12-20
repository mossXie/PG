"""Presentation boards for the pixel-art style sample."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"
PAPER = (232, 226, 210, 255)
INK = (42, 34, 25, 255)
MUTED = (107, 95, 79, 255)


def font(size: int, bold=False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def load(name: str) -> Image.Image:
    return Image.open(SRC / name).convert("RGBA")


def fit_paste(dst: Image.Image, img: Image.Image, box, nearest=False):
    x, y, w, h = box
    scale = min(w / img.width, h / img.height)
    nw, nh = max(1, int(img.width * scale)), max(1, int(img.height * scale))
    resample = Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS
    im = img.resize((nw, nh), resample)
    dst.alpha_composite(im, (x + (w - nw) // 2, y + (h - nh) // 2))


def make_player_board():
    sheet = load("player_idle_pixel_8view.png")
    W, H = 1920, 620
    img = Image.new("RGBA", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.text((60, 38), "像素风样张 · 玩家八视图", font=font(40, True), fill=INK)
    d.text((60, 100), "第一轮：由现有高清八视图降采样为像素样张，保留朝向映射与尺寸；正式替换时需按此像素密度重绘整套动作。",
           font=font(21), fill=MUTED)
    labels = ["右", "右下", "下", "左下", "左", "左上", "上", "右上"]
    cw = 210
    x0 = 60
    for row in range(8):
        frame = sheet.crop((0, row * 288, 192, (row + 1) * 288))
        art = frame.resize((32, 48), Image.Resampling.NEAREST)
        big = art.resize((160, 240), Image.Resampling.NEAREST)
        cx = x0 + row * cw
        img.alpha_composite(big, (cx + 20, 175))
        d.text((cx + 20 + 48, 435), labels[row], font=font(23, True), fill=INK)
    d.text((60, 535), "↑ 实际游戏内显示高度仍沿用当前角色约 66 像素（画面放大后为像素块），不改变碰撞与玩法。",
           font=font(19), fill=MUTED)
    img.convert("RGB").save(SRC / "pixel_style_player_board.png")
    img.convert("RGB").save(SRC / "pixel_style_player_board.jpg", quality=95)


def make_assets_board():
    W, H = 1920, 900
    img = Image.new("RGBA", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.text((60, 34), "像素风样张 · 环境素材板", font=font(40, True), fill=INK)
    d.text((60, 94), "3/4 视角保留；草地、茂密绿林、石砌星形工事、木骨架农舍、玩家八视图。全部为本样张新绘/自制，不使用参考图游戏素材。",
           font=font(21), fill=MUTED)

    # ground swatch
    ground = load("ground_art.png").crop((520, 520, 1030, 810))
    fit_paste(img, ground, (40, 160, 500, 290), nearest=True)
    d.text((40, 470), "草地 / 土路 / 林地地表", font=font(22, True), fill=INK)
    # fort
    fort = load("fort_star.png")
    fit_paste(img, fort, (580, 135, 470, 365), nearest=True)
    d.text((580, 520), "石砌星形工事（3/4 视角，可作场景地标）", font=font(22, True), fill=INK)
    # farmhouse
    farm = load("farmhouse_pixel_drawn.png")
    fit_paste(img, farm, (1110, 155, 322, 272), nearest=True)
    d.text((1080, 460), "木骨架农舍", font=font(22, True), fill=INK)
    # trees and undergrowth
    tree_sheet = Image.new("RGBA", (350, 350), (0, 0, 0, 0))
    tree_sheet.alpha_composite(load("tree_broad_a.png"), (0, 10))
    tree_sheet.alpha_composite(load("tree_small_a.png"), (155, 150))
    tree_sheet.alpha_composite(load("bush_a.png"), (255, 280))
    tree_sheet.alpha_composite(load("rock_a.png"), (160, 320))
    fit_paste(img, tree_sheet, (1480, 130, 400, 370), nearest=True)
    d.text((1480, 500), "像素林木 / 灌木 / 石块（可作远景与林缘）", font=font(22, True), fill=INK)

    # palette strip
    y = 610
    d.text((60, y - 42), "主色板", font=font(24, True), fill=INK)
    pal = [
        ("草地", [(62, 98, 53), (80, 120, 63), (106, 149, 80), (132, 174, 98), (160, 196, 117)]),
        ("林地", [(29, 61, 37), (38, 81, 43), (55, 108, 53), (83, 137, 62), (114, 165, 74)]),
        ("泥土", [(86, 63, 43), (116, 88, 59), (148, 117, 78), (175, 144, 101), (201, 173, 124)]),
        ("石材", [(41, 45, 42), (62, 68, 64), (95, 102, 96), (133, 140, 131), (168, 174, 161)]),
        ("屋顶", [(46, 50, 52), (62, 72, 74), (83, 99, 100), (112, 130, 128), (141, 158, 152)]),
        ("人物", [(29, 33, 46), (44, 66, 92), (60, 88, 118), (126, 44, 35), (226, 218, 192)]),
    ]
    x = 60
    for name, colors in pal:
        d.text((x, y), name, font=font(19, True), fill=INK)
        for i, c in enumerate(colors):
            d.rectangle([x + i * 58, y + 32, x + i * 58 + 50, y + 92], fill=c + (255,))
        x += 305
    d.text((60, 780), "说明：这是风格样张，不是最终地图。正式换肤需重绘现有 8 类建筑、约 59 件道具、背景树与枯树、玩家四套动作及其全部方向帧。",
           font=font(20), fill=MUTED)
    d.text((60, 818), "画面宽高比受当前 1152×648 逻辑分辨率与相机缩放影响；本次保留 3/4 视角、Darkwood 视野与玩法，不改为参考图的正俯视/部队玩法。",
           font=font(20), fill=MUTED)
    img.convert("RGB").save(SRC / "pixel_style_assets_board.png")
    img.convert("RGB").save(SRC / "pixel_style_assets_board.jpg", quality=95)


def main():
    make_player_board()
    make_assets_board()
    print("boards done")


if __name__ == "__main__":
    main()
