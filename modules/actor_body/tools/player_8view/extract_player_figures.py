"""Extract the eight turnaround views from the reference sheet with BiRefNet_lite ONNX."""
from pathlib import Path
from PIL import Image
import numpy as np
import onnxruntime as ort
import cv2

BASE = Path(r"C:\Users\Administrator\Desktop\神罚瘟疫\_downloads\ref_player")
MODEL = r"C:\Users\Administrator\Desktop\神罚瘟疫\_downloads\models\birefnet_lite.onnx"
BOXES = {
    1: (0, 88, 195, 697),
    2: (170, 88, 360, 697),
    3: (335, 88, 528, 697),
    4: (490, 88, 682, 697),
    5: (660, 88, 846, 697),
    6: (815, 88, 1000, 697),
    7: (975, 88, 1165, 697),
    8: (1120, 88, 1344, 697),
}
im = Image.open(BASE / "ref_8view.jpg").convert("RGB")
so = ort.SessionOptions()
so.intra_op_num_threads = 6
sess = ort.InferenceSession(MODEL, sess_options=so, providers=["CPUExecutionProvider"])
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def mask_for(box):
    x0, y0, x1, y1 = box
    crop = im.crop(box)
    w, h = crop.size
    side = max(w, h)
    padded = Image.new("RGB", (side, side), (32, 32, 32))
    ox, oy = (side - w) // 2, (side - h) // 2
    padded.paste(crop, (ox, oy))
    inp = np.asarray(padded.resize((1024, 1024), Image.LANCZOS), np.float32) / 255.0
    inp = (inp - MEAN) / STD
    inp = np.transpose(inp, (2, 0, 1))[None].astype(np.float32)
    out = sess.run(None, {"input_image": inp})[0][0, 0]
    alpha = 1.0 / (1.0 + np.exp(-np.clip(out, -30, 30)))
    a_img = Image.fromarray((alpha * 255).astype(np.uint8)).resize((side, side), Image.LANCZOS)
    a = np.asarray(a_img, np.float32) / 255.0
    return np.asarray(crop), a[oy:oy + h, ox:ox + w]


for i, box in BOXES.items():
    crop, a = mask_for(box)
    rgba = np.dstack([crop, (a * 255).astype(np.uint8)])
    Image.fromarray(rgba).save(BASE / f"bi{i}.png")
    binary = (a > 0.5).astype(np.uint8)
    n, labels, stats, cents = cv2.connectedComponentsWithStats(binary, 8)
    comps = sorted([(stats[j, cv2.CC_STAT_AREA], j) for j in range(1, n)], reverse=True)[:6]
    print("fig", i, "size", crop.shape[1], "x", crop.shape[0], "raw mean", round(float(a.mean()), 3),
          "components", [(int(ar), [int(v) for v in stats[j, :4]]) for ar, j in comps])
    bg = np.zeros_like(crop, np.float32)
    bg[:] = (255, 0, 255)
    comp = (crop.astype(np.float32) * a[..., None] + bg * (1 - a[..., None])).astype(np.uint8)
    Image.fromarray(comp).save(BASE / f"bipreview{i}.png")
