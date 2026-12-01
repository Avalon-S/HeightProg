"""RGB and surface model of the selected AltiBench-CH tiles, in the GeoNRW layout that the executor reads.

    python -m altibench.ch.build_tiles --root TILES

For every kept tile of manifest.jsonl (altibench.ch.select_tiles):
  <area>/<x>_<y>_rgb.jp2   SWISSIMAGE 10 cm block-averaged to 1 m (10 x 10), lossless JPEG 2000
  <area>/<x>_<y>_dem.tif   swissSURFACE3D at 1 m (float32); no-data pixels are filled with the DTM, since the SVF and
                           the viewshed cannot take NaN
The answer layers stay in <x>_<y>_{dsm,dtm}.npy (with NaN). Writes build.jsonl with the no-data share of each tile.
"""
import argparse
import json
import os

import numpy as np
import tifffile
from PIL import Image

from altibench.ch.select_tiles import get


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    args = ap.parse_args()
    man = [json.loads(l) for l in open(os.path.join(args.root, "manifest.jsonl")) if l.strip()]
    out = []
    for r in (x for x in man if x["kept"]):
        e, n = r["cell"].split("-")
        stem = os.path.join(args.root, r["area"], f"{e}_{n}")
        if not os.path.exists(stem + "_rgb.jp2"):
            raw = stem + "_rgb_raw.tif"
            with open(raw, "wb") as f:
                f.write(get(r["rgb_url"]))
            a = tifffile.imread(raw, key=0)
            os.remove(raw)
            assert a.shape == (10000, 10000, 3), a.shape
            rgb = a.reshape(1000, 10, 1000, 10, 3).mean(axis=(1, 3)).round().astype(np.uint8)
            Image.fromarray(rgb).save(stem + "_rgb.jp2", irreversible=False)
        rgb = np.array(Image.open(stem + "_rgb.jp2"))
        dsm, dtm = np.load(stem + "_dsm.npy"), np.load(stem + "_dtm.npy")
        hole = ~np.isfinite(dsm)
        fill = np.where(hole, dtm, dsm)
        fill = np.where(np.isfinite(fill), fill, np.nanmedian(dsm)).astype(np.float32)
        tifffile.imwrite(stem + "_dem.tif", fill)
        rec = {"area": r["area"], "cell": r["cell"], "dsm_holes": int(hole.sum()),
               "rgb_black": float((rgb.max(axis=2) == 0).mean()), "rgb_white": float((rgb.min(axis=2) == 255).mean())}
        out.append(rec)
        print(json.dumps(rec), flush=True)
    with open(os.path.join(args.root, "build.jsonl"), "w") as f:
        for x in out:
            f.write(json.dumps(x) + "\n")
    print("DONE")


if __name__ == "__main__":
    main()
