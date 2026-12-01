"""AltiBench-CH training split, disjoint from the test and development tiles (rules of altibench.ch.select_tiles
otherwise).

    python -m altibench.ch.select_train_tiles --exclude TILES_TEST TILES_DEV --out TILES_TRAIN [--per_area 50]

Skipped: every tile the test or development selection looked at and every tile touching a kept test or development
tile (8 neighbours). Raw GeoTIFFs are deleted once the 1 m arrays are saved. Writes the layout of the test split.
"""
import argparse
import json
import os
import random

import numpy as np

from altibench.ch.select_tiles import AREAS, COLS, fetch_1m, list_items, pair


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exclude", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per_area", type=int, default=50)
    args = ap.parse_args()
    seen, near = set(), set()
    for root in args.exclude:
        for r in map(json.loads, filter(str.strip, open(os.path.join(root, "manifest.jsonl")))):
            e, n = map(int, r["cell"].split("-"))
            seen.add((e, n))
            if r["kept"]:
                near |= {(e + de, n + dn) for de in (-1, 0, 1) for dn in (-1, 0, 1)}
    os.makedirs(args.out, exist_ok=True)
    done = {}
    mpath = os.path.join(args.out, "manifest.jsonl")
    if os.path.exists(mpath):
        done = {(r["area"], r["cell"]): r for r in map(json.loads, filter(str.strip, open(mpath)))}
    for area, box in AREAS.items():
        items = {k: list_items(c, box) for k, c in COLS.items()}
        cand = []
        for cell in sorted(set(items["rgb"]) & set(items["dsm"]) & set(items["dtm"])):
            p = pair(items["rgb"][cell], items["dsm"][cell], items["dtm"][cell])
            if p:
                cand.append((cell, p))
        random.Random(0).shuffle(cand)
        cand = [(c, p) for c, p in cand if c not in seen and c not in near]
        print(f"{area}: {len(cand)} candidate cells after excluding test / dev cells and their neighbours", flush=True)
        os.makedirs(os.path.join(args.out, area), exist_ok=True)
        kept = sum(r["kept"] for (a, _), r in done.items() if a == area)
        for (e, n), (ya, yb, yc) in cand:
            if kept >= args.per_area:
                break
            if (area, f"{e}-{n}") in done:
                continue
            stem = os.path.join(args.out, area, f"{e}_{n}")
            dsm, nd1 = fetch_1m(items["dsm"][(e, n)][yb], stem + "_dsm_raw.tif")
            dtm, nd2 = fetch_1m(items["dtm"][(e, n)][yc], stem + "_dtm_raw.tif")
            nodata = float((nd1 | nd2).mean())
            obj = float(np.nanmean((dsm - dtm) > 2.5))
            ok = nodata <= 0.01 and obj >= 0.10
            rec = {"area": area, "cell": f"{e}-{n}", "rgb_year": ya, "dsm_year": yb, "dtm_year": yc,
                   "nodata": round(nodata, 4), "object_share": round(obj, 4), "kept": ok,
                   "rgb_url": items["rgb"][(e, n)][ya]}
            if ok:
                np.save(stem + "_dsm.npy", dsm)
                np.save(stem + "_dtm.npy", dtm)
                kept += 1
            for s in ("_dsm_raw.tif", "_dtm_raw.tif"):
                if os.path.exists(stem + s):
                    os.remove(stem + s)
            with open(mpath, "a") as f:
                f.write(json.dumps(rec) + "\n")
        print(f"{area}: kept {kept}", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
