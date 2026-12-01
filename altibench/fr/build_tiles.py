"""Surface model input of the AltiBench-FR tiles with the rule of altibench.ch.build_tiles: <x>_<y>_dem.tif is the DSM at
1 m with no-data pixels filled with the DTM and any pixel still missing with the tile's median DSM (float32).

    python -m altibench.fr.build_tiles --root TILES

The answer layers stay in <x>_<y>_{dsm,dtm}.npy (with NaN).
"""
import argparse
import json
import os

import numpy as np
import tifffile

ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
args = ap.parse_args()

out = []
for line in open(os.path.join(args.root, "manifest.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    if not r["kept"]:
        continue
    e, n = r["cell"].split("-")
    stem = os.path.join(args.root, r["area"], f"{e}_{n}")
    dsm, dtm = np.load(stem + "_dsm.npy"), np.load(stem + "_dtm.npy")
    hole = ~np.isfinite(dsm)
    fill = np.where(hole, dtm, dsm)
    fill = np.where(np.isfinite(fill), fill, np.nanmedian(dsm)).astype(np.float32)
    tifffile.imwrite(stem + "_dem.tif", fill)
    out.append({"area": r["area"], "cell": r["cell"], "dsm_holes": int(hole.sum())})
with open(os.path.join(args.root, "build.jsonl"), "w", encoding="utf-8") as f:
    for o in out:
        f.write(json.dumps(o) + "\n")
print(len(out), "cells; with DSM holes:", sum(o["dsm_holes"] > 0 for o in out), "DONE")
