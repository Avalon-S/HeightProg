"""Geo3DVQA composite metrics and tile loading for the executor.

load_tile reads the layers of a tile (SVF, surface heights, land cover, RGB) from the reference data or from predicted
maps. The composite categories follow the scoring formulas of the benchmark; window sizes, edge operator and viewshed
details are not specified there and are settings of this module. GeoNRW classes: 1 forest, 2 water, 3 agriculture,
4 residential / commercial / industrial, 5 grass / shrub, 6 railway, 7 highways / squares, 8 airport / shipyard,
9 roads, 10 buildings.

  openness_assessment  O = 0.5 OI + 0.25 mean(SVF)
                       OI = (mean(SVF) + 0.5 std(SVF)) / 1.25
  sky_visibility       V = 0.7 SVF(point); the building-share term of the benchmark formula is not used
  urban_density        D = 0.4 BCR + 0.3 FAR + 0.15 SVFc + 0.10 edge density + 0.05 (1 - brightness)
                       FAR = BCR * min(20, mean building height / 3.5) / 5; SVFc = 1 - mean(SVF), 0 if nature share > 0.5
  visibility_range     R = 0.6 viewshed + 0.25 SVF(point) + 0.15 roughness
                       viewshed = mean over 8 directions of the free line-of-sight length / 100 m, eye height 1.7 m;
                       roughness from the height std in a 21 x 21 window

    python -m heightprog.composite_metrics test --tiles GEONRW [--svf_dir D --height_dir D --seg_dir D] [--out out.jsonl]
"""
import argparse
import collections
import json
import os
import sys

import numpy as np
from PIL import Image

from heightprog import height_utils as H
from geo3dvqa import data as A
from heightprog import regions as R
from geo3dvqa import official_scorer as S

CATS = ("openness_assessment", "sky_visibility", "urban_density", "visibility_range")
BUILDING, NATURE = 10, (1, 2, 3, 5)
DIRS = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]


def px(x, y):
    return min(int(round(y / 100 * R.H)), R.H - 1), min(int(round(x / 100 * R.W)), R.W - 1)


def window(a, r, c, w):
    return a[max(r - w, 0):r + w + 1, max(c - w, 0):c + w + 1]


def edges(rgb, op):
    import cv2
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    if op == "canny":
        return (cv2.Canny(g, 100, 200) > 0).astype(np.float64)
    gx, gy = cv2.Sobel(g, cv2.CV_64F, 1, 0), cv2.Sobel(g, cv2.CV_64F, 0, 1)
    return np.hypot(gx, gy)


def viewshed(h, r, c, eye, max_dist):
    z0 = h[r, c] + eye
    out = []
    for dr, dc in DIRS:
        step = np.hypot(dr, dc)
        d = 0
        for k in range(1, max_dist + 1):
            rr, cc = r + dr * k, c + dc * k
            if not (0 <= rr < h.shape[0] and 0 <= cc < h.shape[1]) or h[rr, cc] > z0:
                break
            d = k
        out.append(min(d * step, max_dist) / max_dist)
    return float(np.mean(out))


def program(row, t):
    cat, text = row["category"], row["text"]
    svf, hgt, seg = t["svf"], t["h"], t["seg"]
    bld = (seg == BUILDING).astype(np.float64)
    if cat == "openness_assessment":
        sc = {}
        for k, b in R.labelled_boxes(text).items():
            r0, r1, c0, c1 = R.box_px(b)
            s = svf[r0:r1, c0:c1]
            o = 0.5 * (s.mean() + 0.5 * s.std()) / 1.25 + 0.25 * s.mean()
            sc[k] = o
        return "Region " + max(sc, key=sc.get)
    if cat == "sky_visibility":
        opts = R.point_options(text)
        vals = []
        for _, x, y in opts:
            r, c = px(x, y)
            vals.append(0.7 * svf[r, c])
        return opts[int(np.argmax(vals))][0]
    if cat == "urban_density":
        sc = {}
        for k, b in R.labelled_boxes(text).items():
            r0, r1, c0, c1 = R.box_px(b)
            bb, s = bld[r0:r1, c0:c1], svf[r0:r1, c0:c1]
            bcr = bb.mean()
            hb = t["nd"][r0:r1, c0:c1][bb > 0].mean() if bcr > 0 else 0.
            far = bcr * min(20, hb / 3.5) / 5
            nat = np.isin(seg[r0:r1, c0:c1], NATURE).mean()
            svfc = 0. if nat > 0.5 else 1 - s.mean()
            ed = (t["canny"][r0:r1, c0:c1]).mean()
            br = t["gray"][r0:r1, c0:c1].mean() / 255
            sc[k] = 0.4 * bcr + 0.3 * far + 0.15 * svfc + 0.10 * ed + 0.05 * (1 - br)
        return "Region " + max(sc, key=sc.get)
    if cat == "visibility_range":
        opts = R.point_options(text)
        vals = []
        for _, x, y in opts:
            r, c = px(x, y)
            vs = viewshed(t["vh"], r, c, 1.7, 100)
            sd = window(t["vh"], r, c, 10).std()
            rough = np.exp(-(sd - 10) ** 2 / (2 * 10 ** 2))
            vals.append(0.6 * vs + 0.25 * svf[r, c] + 0.15 * rough)
        return opts[int(np.argmax(vals))][0]
    raise KeyError(cat)


def load_tile(row, args):
    stem = row["image"].replace("_rgb.jp2", "")
    svf = (np.load(os.path.join(args.svf_dir, stem + "_svf.npy")).astype(np.float64) if args.svf_dir
           else A.svf_map(row["svf"]))
    dsm = H.read_tif(os.path.join(args.tiles, stem + "_dem.tif"))
    if args.height_dir:
        h = np.maximum(np.load(os.path.join(args.height_dir, stem + "_height.npy")).astype(np.float64), 0)
        nd = h
    else:
        h = dsm
        nd = np.maximum(dsm - H.dtm_from_dsm(dsm, 100), 0)
    if args.seg_dir:
        p = np.load(os.path.join(args.seg_dir, stem + "_seg.npy"))
        seg = np.select([p == 7, p == 4, p == 5, p == 6, p == 1], [BUILDING, 1, 2, 3, 5], 0)
    else:
        seg = np.array(Image.open(os.path.join(args.tiles, stem + "_seg.tif")))
    rgb = np.array(Image.open(os.path.join(args.tiles, stem + "_rgb.jp2")).convert("RGB"))
    import cv2
    t = {"svf": svf, "h": h, "nd": nd, "vh": h, "seg": seg,
         "edge": edges(rgb, "sobel"), "canny": edges(rgb, "canny"),
         "gray": cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float64)}
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=("dev", "test"))
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--svf_dir", default="", help="own / predicted SVF (.npy); default: released maps")
    ap.add_argument("--height_dir", default="", help="predicted heights; default: GT DSM")
    ap.add_argument("--seg_dir", default="", help="predicted OEM classes; default: GeoNRW GT seg")
    ap.add_argument("--cats", default=",".join(CATS))
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    cats = set(args.cats.split(","))
    rows = sorted([r for r in A.load_rows(args.split) if r["category"] in cats], key=lambda r: r["image"])
    res = []
    cur, t = None, None
    for r in rows:
        if r["image"] != cur:
            cur, t = r["image"], load_tile(r, args)
        p = program(r, t)
        res.append({"question_id": r["question_id"], "category": r["category"], "image": r["image"],
                    "pred": p, "answer": r["answer"], "correct": S.score_one(r, p)[0]})
    agg = collections.defaultdict(lambda: [0, 0])
    for x in res:
        agg[x["category"]][0] += x["correct"]
        agg[x["category"]][1] += 1
    print("  ".join(f"{c}={100 * k / n:.2f} ({k}/{n})" for c, (k, n) in sorted(agg.items())), flush=True)
    if args.out:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            for x in res:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
