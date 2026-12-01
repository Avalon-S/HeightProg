"""AltiBench-CH development split, disjoint from the test tiles (rules of altibench.ch.select_tiles otherwise).

    python -m altibench.ch.select_dev_tiles --test_root TILES_TEST --out TILES_DEV [--per_area 4]

Same areas, candidate pairing, seed-0 order and keep rule as the test split. Skipped: every tile the test selection
looked at and every tile touching a kept test tile (8 neighbours), so development and test tiles never share an edge.
Writes the layout of the test split (<area>/<x>_<y>_{dsm,dtm}.npy and manifest.jsonl).
"""
import argparse
import json
import os
import random

import numpy as np

from altibench.ch.select_tiles import AREAS, COLS, fetch_1m, list_items, pair


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test_root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per_area", type=int, default=4)
    args = ap.parse_args()
    test = [json.loads(l) for l in open(os.path.join(args.test_root, "manifest.jsonl")) if l.strip()]
    seen = {tuple(map(int, r["cell"].split("-"))) for r in test}
    near = {(e + de, n + dn) for r in test if r["kept"] for e, n in [tuple(map(int, r["cell"].split("-")))]
            for de in (-1, 0, 1) for dn in (-1, 0, 1)}
    os.makedirs(args.out, exist_ok=True)
    manifest = []
    for area, box in AREAS.items():
        items = {k: list_items(c, box) for k, c in COLS.items()}
        cand = []
        for cell in sorted(set(items["rgb"]) & set(items["dsm"]) & set(items["dtm"])):
            p = pair(items["rgb"][cell], items["dsm"][cell], items["dtm"][cell])
            if p:
                cand.append((cell, p))
        random.Random(0).shuffle(cand)
        cand = [(c, p) for c, p in cand if c not in seen and c not in near]
        print(f"{area}: {len(cand)} candidate cells after excluding test cells and their neighbours", flush=True)
        os.makedirs(os.path.join(args.out, area), exist_ok=True)
        kept = 0
        for (e, n), (ya, yb, yc) in cand:
            stem = os.path.join(args.out, area, f"{e}_{n}")
            dsm, nd1 = fetch_1m(items["dsm"][(e, n)][yb], stem + "_dsm_raw.tif")
            dtm, nd2 = fetch_1m(items["dtm"][(e, n)][yc], stem + "_dtm_raw.tif")
            nodata = float((nd1 | nd2).mean())
            obj = float(np.nanmean((dsm - dtm) > 2.5))
            ok = nodata <= 0.01 and obj >= 0.10
            rec = {"area": area, "cell": f"{e}-{n}", "rgb_year": ya, "dsm_year": yb, "dtm_year": yc,
                   "nodata": round(nodata, 4), "object_share": round(obj, 4), "kept": ok,
                   "rgb_url": items["rgb"][(e, n)][ya]}
            manifest.append(rec)
            print(json.dumps(rec), flush=True)
            if ok:
                np.save(stem + "_dsm.npy", dsm)
                np.save(stem + "_dtm.npy", dtm)
                kept += 1
                if kept == args.per_area:
                    break
        print(f"{area}: kept {kept}", flush=True)
    with open(os.path.join(args.out, "manifest.jsonl"), "w") as f:
        for r in manifest:
            f.write(json.dumps(r) + "\n")
    print("DONE")


if __name__ == "__main__":
    main()
