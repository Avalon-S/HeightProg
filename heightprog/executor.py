"""Executor: runs GeoDSL programs on the layers of each tile and scores the answers on Geo3DVQA.

    python -m heightprog.executor test --programs programs.jsonl --tiles GEONRW [--svf_dir D --height_dir D --seg_dir D] --out exec.jsonl
    python -m heightprog.executor test --reference --tiles GEONRW ...     (the benchmark's formulas written in GeoDSL)

--tiles is the image folder (<city>/<x>_<y>_{rgb.jp2,dem.tif,seg.tif}; GeoNRW for Geo3DVQA, the AltiBench tile folder
through heightprog.bank_io). Without --svf_dir / --height_dir / --seg_dir the layers come from the reference data
(released SVF maps, GeoNRW surface model and land cover). With predicted heights the ground is flat at 0, so HEIGHT
(elevation) is the predicted object height plus --surface_prior, a constant chosen on the training split;
heightprog.ground_sensor replaces it by the GLO-30 ground. Predicted land cover is the AltiMap segmentation head
(OpenEarthMap classes), mapped to GeoNRW classes by LC_MAP.
"""
import argparse
import collections
import json
import os
import sys

from heightprog import composite_metrics as C
from geo3dvqa import data as A
from geo3dvqa import official_scorer as S
from heightprog import geodsl_base as G
import numpy as np

CATS = ("hard_pixel", "sun_exposure", "hard_ranking", "regional_svf_variability",
        "openness_assessment", "sky_visibility", "urban_density", "visibility_range",
        "height_average", "highest_region", "land_use", "landcover_type")
LC_MAP = {0: 9, 1: 5, 2: 4, 3: 9, 4: 1, 5: 2, 6: 3, 7: 10}


def add_layers(t, row, args):
    """Land-cover ids and absolute HEIGHT for the GeoDSL executor."""
    stem = row["image"].replace("_rgb.jp2", "")
    if args.seg_dir:
        oem = np.load(os.path.join(args.seg_dir, stem + "_seg.npy"))
        lut = np.zeros(256, np.int64)
        for k, v in LC_MAP.items():
            lut[k] = v
        t["lc"] = lut[oem]
        t["lc_extra"] = ()
    else:
        t["lc"] = t["seg"]
    if args.height_dir:
        t["vh"] = t["vh"] + args.surface_prior
    return t


def reference(row):
    p = G.reference_programs()[row["category"]]
    if p is None:
        p = "pick_max(std(SVF, o))" if "highest" in row["text"].split("\n")[0] else "pick_min(std(SVF, o))"
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=("dev", "test"))
    ap.add_argument("--programs", default="")
    ap.add_argument("--reference", action="store_true")
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--svf_dir", default="")
    ap.add_argument("--height_dir", default="")
    ap.add_argument("--seg_dir", default="")
    ap.add_argument("--surface_prior", type=float, default=70.0)
    ap.add_argument("--cats", default=",".join(CATS))
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    cats = set(args.cats.split(","))
    rows = [r for r in A.load_rows(args.split) if r["category"] in cats]
    progs = {}
    if args.programs:
        with open(args.programs, encoding="utf-8") as f:
            progs = {json.loads(l)["question_id"]: json.loads(l) for l in f if l.strip()}
        rows = [r for r in rows if r["question_id"] in progs]
    rows.sort(key=lambda r: r["image"])
    agg = collections.defaultdict(lambda: [0, 0, 0])
    out = []
    cur, t = None, None
    for r in rows:
        if r["image"] != cur:
            cur, t = r["image"], add_layers(C.load_tile(r, args), r, args)
        src = reference(r) if args.reference else progs[r["question_id"]].get("program", "")
        ctx = G.options_of(r["text"])
        try:
            pred, err = G.run_checked(src, ctx, t), ""
        except G.ProgramError as e:
            pred, err = "", str(e)
        ok = S.score_one(r, pred)[0]
        agg[r["category"]][0] += ok
        agg[r["category"]][1] += 1
        agg[r["category"]][2] += bool(err)
        out.append({"question_id": r["question_id"], "category": r["category"], "image": r["image"],
                    "program": src, "pred": pred, "answer": r["answer"], "correct": ok, "error": err})
    tot = [sum(v[i] for v in agg.values()) for i in range(3)]
    print(f"split={args.split} n={tot[1]} acc={100 * tot[0] / max(tot[1], 1):.2f} invalid={tot[2]}")
    for c, (k, n, e) in sorted(agg.items()):
        print(f"  {c:26s} {k:4d}/{n:4d} = {100 * k / n:6.2f}  invalid={e}")
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            for x in out:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
