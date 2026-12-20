# -*- coding: utf-8 -*-
"""生成与背包 UI 风格接近的自定义鼠标指针（32×32，最近邻放大）。"""
import os
import sys
from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8")
OUT_DIR = r"F:\神罚瘟疫\assets\ui\cursors"

O = (24, 19, 14, 255)
CREAM = (226, 211, 174, 255)
GOLD = (190, 150, 80, 255)
BROWN = (110, 78, 46, 255)

def upscale(img):
    return img.resize((32, 32), Image.NEAREST)

def make_arrow():
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(1, 1), (1, 11), (4, 8), (6, 13), (8, 12), (6, 7), (11, 7)], fill=CREAM, outline=O)
    d.line([(2, 3), (2, 8)], fill=GOLD)
    d.point((2, 2), fill=GOLD)
    d.line([(4, 9), (5, 11)], fill=BROWN)
    return upscale(img)

def make_hand():
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 手掌
    d.polygon([(3, 7), (11, 6), (13, 9), (12, 14), (4, 14), (2, 10)], fill=CREAM, outline=O)
    # 食指
    d.rectangle([(6, 1), (8, 8)], fill=CREAM, outline=O)
    d.line([(7, 2), (7, 7)], fill=GOLD)
    # 拇指
    d.polygon([(2, 8), (5, 7), (5, 10), (3, 11)], fill=CREAM, outline=O)
    # 掌纹
    d.line([(4, 11), (11, 11)], fill=BROWN)
    d.line([(6, 7), (6, 10)], fill=GOLD)
    return upscale(img)

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    arrow = make_arrow()
    hand = make_hand()
    arrow.save(os.path.join(OUT_DIR, "cursor_arrow.png"))
    hand.save(os.path.join(OUT_DIR, "cursor_hand.png"))
    print("saved cursors to", OUT_DIR)

if __name__ == "__main__":
    main()
