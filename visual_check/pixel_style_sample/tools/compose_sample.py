"""Assemble the pixel-style sample map and a quick art-only preview."""
from __future__ import annotations

from pathlib import Path

from PIL import Image

SRC = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\pixel_style_sample_src")
FW, FH = 192, 288


def load(name: str) -> Image.Image:
    return Image.open(SRC / name).convert("RGBA")


def paste(base: Image.Image, img: Image.Image, xy, flip=False):
    if flip:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    base.alpha_composite(img, (int(xy[0]), int(xy[1])))


def main():
    W, H = 1700, 1150
    map_img = load("ground_art.png")
    # (asset, base_x, base_y, flip)
    trees = [
        # extra deep forest row (mostly only canopy visible at the top edge)
        ("tree_tall_a.png", 205, 262, False),
        ("tree_broad_a.png", 485, 270, False),
        ("tree_tall_b.png", 760, 258, True),
        ("tree_broad_b.png", 1035, 270, False),
        ("tree_tall_a.png", 1310, 262, True),
        ("tree_broad_a.png", 1590, 270, True),
        # back forest line
        ("tree_tall_b.png", 170, 320, False),
        ("tree_broad_b.png", 300, 300, False),
        ("tree_tall_a.png", 430, 315, True),
        ("tree_broad_a.png", 560, 295, False),
        ("tree_tall_b.png", 690, 310, True),
        ("tree_broad_b.png", 820, 290, False),
        ("tree_tall_a.png", 950, 305, False),
        ("tree_broad_a.png", 1080, 290, True),
        ("tree_tall_b.png", 1210, 310, False),
        ("tree_broad_b.png", 1340, 300, True),
        ("tree_tall_a.png", 1470, 310, False),
        ("tree_broad_a.png", 1600, 300, False),
        # left forest edge
        ("tree_tall_a.png", 265, 430, False),
        ("tree_broad_a.png", 220, 550, True),
        ("tree_tall_b.png", 300, 700, False),
        ("tree_broad_b.png", 245, 840, False),
        ("tree_tall_a.png", 310, 1000, True),
        ("tree_broad_a.png", 230, 1130, False),
        # right forest edge
        ("tree_tall_b.png", 1470, 430, True),
        ("tree_broad_a.png", 1550, 555, False),
        ("tree_tall_a.png", 1435, 690, False),
        ("tree_broad_b.png", 1535, 825, True),
        ("tree_tall_b.png", 1460, 960, False),
        ("tree_broad_a.png", 1570, 1100, True),
        # midground framing
        ("tree_small_a.png", 395, 775, False),
        ("tree_small_b.png", 1335, 790, True),
    ]
    bushes = [
        ("bush_a.png", 150, 350, False), ("bush_b.png", 255, 335, True),
        ("bush_c.png", 345, 360, False), ("bush_a.png", 455, 345, True),
        ("bush_b.png", 565, 355, False), ("bush_c.png", 675, 340, True),
        ("bush_a.png", 785, 358, False), ("bush_b.png", 895, 342, True),
        ("bush_c.png", 1005, 356, False), ("bush_a.png", 1115, 342, True),
        ("bush_b.png", 1225, 358, False), ("bush_c.png", 1335, 341, True),
        ("bush_a.png", 1445, 355, False), ("bush_b.png", 1550, 342, True),
        ("bush_b.png", 245, 485, True), ("bush_c.png", 300, 620, False),
        ("bush_a.png", 245, 760, False), ("bush_b.png", 330, 905, False),
        ("bush_c.png", 250, 1060, True), ("bush_a.png", 1485, 470, False),
        ("bush_c.png", 1540, 640, True), ("bush_b.png", 1440, 770, False),
        ("bush_c.png", 1525, 905, False), ("bush_a.png", 1455, 1055, True),
        ("bush_c.png", 520, 840, False), ("bush_b.png", 1035, 835, True),
        ("bush_c.png", 1285, 885, False), ("bush_b.png", 625, 560, False),
    ]
    rocks = [
        ("rock_a.png", 690, 735, False), ("rock_b.png", 1110, 770, True),
        ("rock_c.png", 965, 565, False), ("rock_b.png", 480, 640, True),
        ("rock_a.png", 1230, 1040, False), ("rock_c.png", 390, 955, True),
    ]
    farmhouse = load("farmhouse_pixel_drawn.png")
    fort = load("fort_star.png")
    player_sheet = load("player_idle_pixel_8view.png")

    # Build sprite list with z order = base y.
    sprites = []
    for name, bx, by, flip in trees:
        img = load(name)
        sprites.append((by, img, (bx - img.width / 2, by - img.height), flip))
    for name, bx, by, flip in bushes:
        img = load(name)
        sprites.append((by, img, (bx - img.width / 2, by - img.height), flip))
    for name, bx, by, flip in rocks:
        img = load(name)
        sprites.append((by, img, (bx - img.width / 2, by - img.height), flip))
    sprites.append((612, farmhouse, (1190 - farmhouse.width / 2, 612 - farmhouse.height), False))
    sprites.append((635, fort, (485, 300), False))

    base = Image.new("RGBA", (W, H))
    base.alpha_composite(map_img, (0, 0))
    # Keep a map without the preview player for the engine.
    for _, img, xy, flip in sorted(sprites, key=lambda s: s[0]):
        paste(base, img, xy, flip)
    base.save(SRC / "sample_map_art.png")

    # preview with the player standing in front of the fort
    preview = base.copy()
    player_art = player_sheet.crop((0, 2 * FH, FW, 3 * FH)).resize((32, 48), Image.Resampling.NEAREST)
    bbox = player_art.getbbox()
    sprite = player_art.crop(bbox)
    paste(preview, sprite, (850 - sprite.width / 2, 650 - sprite.height))
    # visible art crop (camera at 1920x1080, zoom 0.70)
    crop = preview.crop((164, 224, 1536, 996))
    crop.save(SRC / "sample_map_preview_art.png")
    crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.NEAREST).save(
        SRC / "sample_map_preview_2x.png")
    print("composed", base.size, "preview", crop.size)


if __name__ == "__main__":
    main()
