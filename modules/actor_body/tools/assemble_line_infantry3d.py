"""Assemble rendered 3D frames into 8-direction animation sheets.

Frames: visual_check/render3d/{anim}_{dir}_{frame}.png (160x240 RGBA).
Rows: 0=right, 1=down_right, 2=down, 3=down_left, 4=left, 5=up_left, 6=up, 7=up_right.
Also measures the musket-less calibration frame to derive feet baseline and height scale.
"""
from PIL import Image
import os
import random

SRC = r"C:\Users\Administrator\Desktop\神罚瘟疫\visual_check\render3d"
OUT = r"F:\神罚瘟疫\modules\actor_body\assets"
PREVIEW = r"C:\Users\Administrator\Desktop\神罚瘟疫\visual_check"

W, H = 192, 288
ANIMS = {"idle": 4, "walk": 8, "run": 8, "crouch": 6}


def postprocess(img, seed):
    """Muted, gritty Darkwood-ish finish while keeping soft rendered edges."""
    rng = random.Random(seed)
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            # desaturate toward a painterly, dirty palette
            gray = (r * 0.299 + g * 0.587 + b * 0.114)
            r = int(r * 0.86 + gray * 0.14)
            g = int(g * 0.86 + gray * 0.14)
            b = int(b * 0.86 + gray * 0.14)
            # contrast + slight grime
            roll = rng.random()
            f = 1.0
            if roll < 0.09:
                f = rng.uniform(0.86, 0.97)
            elif roll < 0.13:
                f = rng.uniform(1.02, 1.07)
            px[x, y] = (
                int(max(0, min(255, ((r - 128) * 1.06 + 128) * f))),
                int(max(0, min(255, ((g - 128) * 1.06 + 128) * f))),
                int(max(0, min(255, ((b - 128) * 1.06 + 128) * f))),
                a,
            )
    return img


def build_sheet(anim):
    n = ANIMS[anim]
    sheet = Image.new("RGBA", (W * n, H * 8), (0, 0, 0, 0))
    for d in range(8):
        for i in range(n):
            frame = Image.open(os.path.join(SRC, f"{anim}_{d}_{i}.png")).convert("RGBA")
            sheet.alpha_composite(frame, (i * W, d * H))
    return postprocess(sheet, (hash(anim) & 0xFFFF))


def contact(sheet, rows, cols, anim):
    """rows: list of direction indices; cols: list of frame indices."""
    out = Image.new("RGBA", (W * len(cols), H * len(rows)), (44, 46, 40, 255))
    for ri, d in enumerate(rows):
        for ci, i in enumerate(cols):
            frame = Image.open(os.path.join(SRC, f"{anim}_{d}_{i}.png")).convert("RGBA")
            out.alpha_composite(frame, (ci * W, ri * H))
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)

    cal = Image.open(os.path.join(SRC, "calibration.png")).convert("RGBA")
    left, top, right, bottom = cal.getchannel("A").getbbox()
    body_height_px = bottom - top
    print("calibration", (left, top, right, bottom), "body_height_px=", body_height_px)
    print("sprite_feet_pixel_y=", bottom, "sprite_pixel_scale=", 82.0 / body_height_px)

    for anim in ANIMS:
        sheet = build_sheet(anim)
        sheet.save(os.path.join(OUT, f"line_infantry3d_{anim}.png"))
        print("saved", anim, sheet.size)

    # 8-direction idle preview (all rows, idle frame 0)
    idle = Image.open(os.path.join(OUT, "line_infantry3d_idle.png")).convert("RGBA")
    prev = Image.new("RGBA", (W * 8, H), (44, 46, 40, 255))
    for d in range(8):
        prev.alpha_composite(idle.crop((0, d * H, W, (d + 1) * H)), (d * W, 0))
    prev.save(os.path.join(PREVIEW, "line_infantry3d_8dir_idle_preview.png"))

    # compact walk/run preview: front and side rows, 6 frames each
    rows = [2, 0]
    combo = Image.new("RGBA", (W * 8, H * 4), (44, 46, 40, 255))
    walk_sheet = Image.open(os.path.join(OUT, "line_infantry3d_walk.png")).convert("RGBA")
    run_sheet = Image.open(os.path.join(OUT, "line_infantry3d_run.png")).convert("RGBA")
    for row_i, d in enumerate([2, 0]):
        for col_i in range(8):
            combo.alpha_composite(walk_sheet.crop((col_i * W, d * H, (col_i + 1) * W, (d + 1) * H)), (col_i * W, row_i * H))
        for col_i in range(8):
            combo.alpha_composite(run_sheet.crop((col_i * W, d * H, (col_i + 1) * W, (d + 1) * H)), (col_i * W, (row_i + 2) * H))
    combo.save(os.path.join(PREVIEW, "line_infantry3d_walkrun_preview.png"))
    print("previews saved")
