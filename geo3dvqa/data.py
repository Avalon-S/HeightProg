"""Geo3DVQA questions and SVF helpers.

load_rows("test") returns the test questions with the path of each image's released SVF map; load_rows("dev") returns
the labelled training questions of the development images (geo3dvqa.make_dev_split). Image paths in the Geo3DVQA
training file start with /workspace/GeoNRW/, the path prefix inside the upstream Geo3DVQA files; it is removed, which
leaves the GeoNRW path <city>/<x>_<y>_rgb.jp2. The functions below compute the SVF categories from an SVF map:
  hard_pixel                mean SVF in the box, rounded to 0.1
  sun_exposure              the box with the largest mean SVF
  hard_ranking              boxes sorted by mean SVF, descending
  regional_svf_variability  the box with the largest or smallest SVF std (by the question wording)
  sky_visibility            the point with the largest SVF (an SVF-only proxy of the benchmark's score)

    python -m geo3dvqa.data test --box center --pt pixel [--out out.jsonl]
"""
import argparse
import collections
import json
import os
import re
import sys

import numpy as np
from PIL import Image

from heightprog import regions as R
from geo3dvqa import official_scorer as S
from geo3dvqa import constant_baseline as B

CATS = ("hard_pixel", "sun_exposure", "hard_ranking", "regional_svf_variability", "sky_visibility")


def load_rows(split):
    if split == "test":
        rows = S.load_test()
        for r in rows:
            r["svf"] = os.path.join(S.DATA, "svf_test", r["image"].replace("_rgb.jp2", "_dem_svf_umep.tif"))
        return rows
    dev = set(open(os.path.join(S.DATA, "splits", "dev_images.txt")).read().split())
    with open(B.TRAIN_FILE, encoding="utf-8") as f:
        tr = json.load(f)
    rows = []
    for i, x in enumerate(tr):
        img = x["images"][0].replace("/workspace/GeoNRW/", "")
        m = re.match(r"\s*<category>\s*(.*?)\s*</category>\s*(.*)$", x["messages"][1]["content"], re.S)
        if img not in dev or not m:
            continue
        ans = m.group(2).strip()
        ans = re.sub(r"^(Region [A-D]):\s*\[.*?\]$", r"\1", ans)
        rows.append({"question_id": f"train{i}", "image": img, "category": m.group(1), "answer": ans,
                     "text": x["messages"][0]["content"].replace("<image>\n", ""),
                     "svf": os.path.join(S.DATA, "svf_train", img.replace("_rgb.jp2", "_dem_svf_umep.tif"))})
    return rows


_cache = {}


def svf_map(path):
    if path not in _cache:
        _cache.clear()
        _cache[path] = np.array(Image.open(path), dtype=np.float64)
    return _cache[path]


def crop(a, box, size, mode):
    r0, r1, c0, c1 = R.box_px(box, size, mode)
    return a[r0:r1, c0:c1]


def point_val(a, x, y, mode):
    c = min(int(round(x / 100 * R.W)), R.W - 1)
    r = min(int(round(y / 100 * R.H)), R.H - 1)
    if mode == "pixel":
        return a[r, c]
    k = int(mode[1:])
    h = k // 2
    return a[max(r - h, 0):r + h + 1, max(c - h, 0):c + h + 1].mean()


def program(row, a, box_mode, pt_mode):
    cat, text = row["category"], row["text"]
    if cat == "hard_pixel":
        v = crop(a, R.single_box(text), R.region_size(text), box_mode).mean()
        return f"{round(v, 1):.1f}"
    if cat in ("sun_exposure", "hard_ranking", "regional_svf_variability"):
        boxes = R.labelled_boxes(text)
        mode = box_mode if box_mode != "center" else "edges"
        if cat == "regional_svf_variability":
            sd = {k: crop(a, b, None, mode).std() for k, b in boxes.items()}
            pick = max if "highest" in text.split("\n")[0] else min
            return "Region " + pick(sd, key=sd.get)
        mu = {k: crop(a, b, None, mode).mean() for k, b in boxes.items()}
        if cat == "sun_exposure":
            return "Region " + max(mu, key=mu.get)
        return ", ".join("Region " + k for k in sorted(mu, key=mu.get, reverse=True))
    if cat == "sky_visibility":
        opts = R.point_options(text)
        vals = [point_val(a, x, y, pt_mode) for _, x, y in opts]
        return opts[int(np.argmax(vals))][0]
    raise KeyError(cat)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=("dev", "test"))
    ap.add_argument("--box", default="edges", choices=("edges", "center"))
    ap.add_argument("--pt", default="pixel")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    rows = [r for r in load_rows(args.split) if r["category"] in CATS]
    rows.sort(key=lambda r: r["svf"])
    res, missing = [], 0
    for r in rows:
        if not os.path.exists(r["svf"]):
            missing += 1
            continue
        p = program(r, svf_map(r["svf"]), args.box, args.pt)
        ok, fe = S.score_one(r, p)
        res.append({"question_id": r["question_id"], "category": r["category"], "image": r["image"],
                    "pred": p, "answer": r["answer"], "correct": ok})
    agg = collections.defaultdict(lambda: [0, 0])
    for x in res:
        agg[x["category"]][0] += x["correct"]
        agg[x["category"]][1] += 1
    print(f"split={args.split} box={args.box} pt={args.pt} scored={len(res)} missing_svf={missing}")
    for c in CATS:
        if agg[c][1]:
            print(f"  {c:26s} {agg[c][0]:4d}/{agg[c][1]:4d} = {100 * agg[c][0] / agg[c][1]:6.2f}")
    if args.out:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            for x in res:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
