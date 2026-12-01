"""AltiBench-CH tile selection from swisstopo open data (test split).

    python -m altibench.ch.select_tiles --out TILES [--per_area 10]

Rules:
  - six areas, each a box of 1 km tiles in LV95 (AREAS below);
  - a tile is a candidate when SWISSIMAGE 10 cm, swissSURFACE3D raster 0.5 m and swissALTI3D 0.5 m all exist; RGB and
    surface vintages are paired by the smallest year gap (ties: newest), the gap must be <= 2 years; the terrain
    vintage is the one closest to the surface year (ties: newest);
  - candidates are shuffled with seed 0 per area and taken in that order; a tile is kept when, on the 1 m grid,
    no-data covers <= 1% and objects above ground (DSM - DTM > 2.5 m) cover >= 10%;
  - the first --per_area kept tiles of each area form the split.
DSM and DTM are block-averaged from 0.5 m to 1 m and stored as float32 .npy (1000 x 1000); the raw files are deleted.
The RGB is fetched by altibench.ch.build_tiles for the kept tiles only.
"""
import argparse
import json
import os
import random
import time
import urllib.request

import numpy as np
import tifffile

STAC = "https://data.geo.admin.ch/api/stac/v0.9/collections/{}/items?bbox={}&limit=100"
COLS = {"rgb": "ch.swisstopo.swissimage-dop10", "dsm": "ch.swisstopo.swisssurface3d-raster",
        "dtm": "ch.swisstopo.swissalti3d"}
AREAS = {"zurich": (2678, 2689, 1242, 1253), "geneve": (2494, 2505, 1112, 1123),
         "basel": (2606, 2617, 1261, 1272), "bern": (2595, 2606, 1194, 1205),
         "lugano": (2712, 2723, 1090, 1101), "davos": (2779, 2788, 1181, 1190)}


def lv95_to_wgs84(e, n):
    """swisstopo approximate formulas (metre-level accuracy, enough for a bbox query)."""
    y, x = (e - 2600000) / 1e6, (n - 1200000) / 1e6
    lam = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3
    phi = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.0140 * x ** 3
    return lam * 100 / 36, phi * 100 / 36


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))


def list_items(col, box):
    e0, e1, n0, n1 = box
    lo, la = lv95_to_wgs84(e0 * 1000 - 500, n0 * 1000 - 500)
    hi, ha = lv95_to_wgs84(e1 * 1000 + 500, n1 * 1000 + 500)
    url = STAC.format(col, f"{lo:.5f},{la:.5f},{hi:.5f},{ha:.5f}")
    out = {}
    while url:
        d = json.loads(get(url))
        for f in d["features"]:
            year, cell = f["id"].split("_")[1:3]
            e, n = map(int, cell.split("-"))
            if not (e0 <= e < e1 and n0 <= n < n1):
                continue
            href = [a["href"] for k, a in f["assets"].items() if k.endswith(".tif") and ("_0.1_" in k or "_0.5_" in k)]
            if href:
                out.setdefault((e, n), {})[int(year[:4])] = href[0]
        url = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
    return out


def pair(rgb, dsm, dtm):
    best = min(((abs(a - b), -max(a, b), a, b) for a in rgb for b in dsm))
    if best[0] > 2:
        return None
    ya, yb = best[2], best[3]
    yc = min(dtm, key=lambda y: (abs(y - yb), -y))
    return ya, yb, yc


def fetch_1m(url, path):
    with open(path, "wb") as f:
        f.write(get(url))
    a = tifffile.imread(path).astype(np.float64)
    os.remove(path)
    nodata = (a < -1000) | ~np.isfinite(a)
    a[nodata] = np.nan
    a = a.reshape(1000, 2, 1000, 2)
    return np.nanmean(a, axis=(1, 3)).astype(np.float32), nodata.reshape(1000, 2, 1000, 2).all(axis=(1, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per_area", type=int, default=10)
    args = ap.parse_args()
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
        print(f"{area}: {len(cand)} candidate cells", flush=True)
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
