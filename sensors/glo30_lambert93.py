"""GLO-30 grids for the AltiBench-FR tiles (Lambert-93), as sensors.glo30 does for the LV95 and UTM tiles.

A 100 x 100 grid (10 m) of bilinear GLO-30 samples per kept tile of <root>/manifest.jsonl, saved as
<out>/<area>/<x>_<y>_dem10.npy. Lambert-93 (EPSG:2154) tile x-y covers x * 1000 .. x * 1000 + 1000 east and
y * 1000 - 1000 .. y * 1000 north, row 0 at the top.

    python -m sensors.glo30_lambert93 --roots TILES_A,TILES_B --out GLO30 [--raw GLO30/cop30]
"""
import argparse
import json
import math
import os
import sys

import numpy as np

from sensors.glo30 import GRID, fetch, name, read_dem, sample


def lamb93_to_wgs84(x, y):
    a, f = 6378137.0, 1 / 298.257222101
    e = math.sqrt(2 * f - f * f)
    p1, p2, p0, l0 = map(math.radians, (44.0, 49.0, 46.5, 3.0))
    m = lambda p: math.cos(p) / math.sqrt(1 - (e * math.sin(p)) ** 2)
    t = lambda p: math.tan(math.pi / 4 - p / 2) / ((1 - e * math.sin(p)) / (1 + e * math.sin(p))) ** (e / 2)
    n = (math.log(m(p1)) - math.log(m(p2))) / (math.log(t(p1)) - math.log(t(p2)))
    F = m(p1) / (n * t(p1) ** n)
    rho0 = a * F * t(p0) ** n
    dx, dy = x - 700000.0, rho0 - (y - 6600000.0)
    rho = np.hypot(dx, dy)
    th = np.arctan2(dx, dy)
    tt = (rho / (a * F)) ** (1 / n)
    lat = np.pi / 2 - 2 * np.arctan(tt)
    for _ in range(8):
        es = e * np.sin(lat)
        lat = np.pi / 2 - 2 * np.arctan(tt * ((1 - es) / (1 + es)) ** (e / 2))
    return np.degrees(lat), np.degrees(th / n + l0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--roots", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--raw", default="", help="folder of downloaded Copernicus tiles (default <out>/cop30)")
    args = ap.parse_args()
    raw = args.raw or os.path.join(args.out, "cop30")
    os.makedirs(raw, exist_ok=True)
    tiles = []
    for root in args.roots.split(","):
        for r in map(json.loads, open(os.path.join(root, "manifest.jsonl"), encoding="utf-8")):
            if r["kept"]:
                e, n = map(int, r["cell"].split("-"))
                tiles.append((r["area"], e, n))
    s = (np.arange(GRID) + 0.5) * (1000.0 / GRID)
    grids, need = {}, set()
    for area, e, n in tiles:
        xx, yy = np.broadcast_arrays(e * 1000.0 + s[None, :], n * 1000.0 - s[:, None])
        lat, lon = lamb93_to_wgs84(xx, yy)
        grids[(area, e, n)] = (lat, lon)
        need |= {(int(a), int(b)) for a, b in zip(np.floor(lat).ravel(), np.floor(lon).ravel())}
    print(f"{len(tiles)} tiles, DEM tiles {sorted(need)}", flush=True)
    dems = {k: read_dem(fetch(name(*k), raw)) for k in sorted(need)}
    for key, (lat, lon) in grids.items():
        z = sample(dems, lat, lon).astype(np.float32)
        if np.isnan(z).any():
            raise RuntimeError(f"no DEM for part of {key}")
        d = os.path.join(args.out, key[0])
        os.makedirs(d, exist_ok=True)
        np.save(os.path.join(d, f"{key[1]}_{key[2]}_dem10.npy"), z)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
