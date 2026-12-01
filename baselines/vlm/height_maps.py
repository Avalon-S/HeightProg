"""The predicted height layers of every AltiBench tile as images, for a VLM that reads them next to the photograph
(baselines.vlm.api_vlm --input height_maps).

    python -m baselines.vlm.height_maps --bank questions.jsonl --tiles TILES --height_dir H --dem_dir GLO30 --out_dir MAPS

Per tile, two JPEGs with the photograph's pixel size plus a colour bar on the right:
  <stem>_objh.jpg    predicted object height above ground, viridis, 0 .. max(10, p99.5 rounded up to 5 m) metres;
  <stem>_ground.jpg  ground elevation above sea level as HeightProg reads it (GLO-30 resized, minus the 31 px box mean
                     of the object heights, beta = 1), viridis, floor / ceil to 10 m with a span of at least 20 m.
Only cv2, numpy and PIL are needed.
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image

BAR_W, LAB_W = 36, 92


def colour(v, lo, hi):
    u = np.clip((v - lo) / max(hi - lo, 1e-6), 0, 1)
    return cv2.applyColorMap((u * 255).astype(np.uint8), cv2.COLORMAP_VIRIDIS)


def with_bar(img, lo, hi, unit):
    h = img.shape[0]
    canvas = np.full((h, img.shape[1] + BAR_W + LAB_W + 16, 3), 255, np.uint8)
    canvas[:, :img.shape[1]] = img
    x0, top, bot = img.shape[1] + 12, 40, h - 20
    ramp = np.linspace(hi, lo, bot - top)[:, None].repeat(BAR_W, 1)
    canvas[top:bot, x0:x0 + BAR_W] = colour(ramp, lo, hi)
    cv2.rectangle(canvas, (x0, top), (x0 + BAR_W - 1, bot - 1), (0, 0, 0), 1)
    fs = max(0.5, h / 1600)
    cv2.putText(canvas, unit, (x0 - 4, top - 14), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 0, 0), 2, cv2.LINE_AA)
    for k in range(6):
        val = lo + (hi - lo) * k / 5
        y = int(round(bot - 1 - (bot - 1 - top) * k / 5))
        cv2.line(canvas, (x0 + BAR_W, y), (x0 + BAR_W + 6, y), (0, 0, 0), 2)
        cv2.putText(canvas, f"{val:.0f}", (x0 + BAR_W + 10, y + 8), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 0, 0), 2,
                    cv2.LINE_AA)
    return canvas


def render(h, dem, size):
    """h: predicted object height (m), dem: GLO-30 on its own grid, size: (W, H) of the photograph."""
    h = np.maximum(h.astype(np.float64), 0)
    g = cv2.resize(dem.astype(np.float64), (h.shape[1], h.shape[0]), interpolation=cv2.INTER_LINEAR)
    g = g - cv2.blur(h, (31, 31), borderType=cv2.BORDER_REFLECT)
    hi = max(10.0, np.ceil(np.percentile(h, 99.5) / 5) * 5)
    glo, ghi = np.floor(g.min() / 10) * 10, np.ceil(g.max() / 10) * 10
    if ghi - glo < 20:
        mid = (ghi + glo) / 2
        glo, ghi = np.floor((mid - 10) / 10) * 10, np.ceil((mid + 10) / 10) * 10
    out = []
    for v, lo, top, unit in ((h, 0.0, hi, "m"), (g, glo, ghi, "m asl")):
        img = cv2.resize(colour(v, lo, top), size, interpolation=cv2.INTER_NEAREST)
        out.append(with_bar(img, lo, top, unit))
    return out, (0.0, hi, glo, ghi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", required=True)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--height_dir", required=True)
    ap.add_argument("--dem_dir", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--quality", type=int, default=92)
    a = ap.parse_args()
    images = sorted({json.loads(l)["image"] for l in open(a.bank, encoding="utf-8") if l.strip()})
    log = []
    for im in images:
        stem = im.replace("_rgb.jp2", "")
        size = Image.open(os.path.join(a.tiles, im)).size
        h = np.load(os.path.join(a.height_dir, stem + "_height.npy"))
        dem = np.load(os.path.join(a.dem_dir, stem + "_dem10.npy"))
        (objh, ground), rng = render(h, dem, size)
        os.makedirs(os.path.dirname(os.path.join(a.out_dir, stem)) or a.out_dir, exist_ok=True)
        for img, sfx in ((objh, "_objh.jpg"), (ground, "_ground.jpg")):
            cv2.imwrite(os.path.join(a.out_dir, stem + sfx), img, [cv2.IMWRITE_JPEG_QUALITY, a.quality])
        log.append({"image": im, "objh_range": rng[:2], "ground_range": rng[2:]})
    with open(os.path.join(a.out_dir, "ranges.jsonl"), "w", encoding="utf-8") as f:
        for x in log:
            f.write(json.dumps(x) + "\n")
    print(f"DONE {len(images)} tiles -> {a.out_dir}")


if __name__ == "__main__":
    main()
