"""Ground sensor input: Copernicus GLO-30 heights on a 10 m grid per tile, for AltiBench-CH and Geo3DVQA.

    python -m sensors.glo30 --out GLO30 [--ch_roots TILES_A,TILES_B] [--geonrw GEONRW] [--check]

Tiles: the AltiBench-CH tiles listed in <root>/list.txt of every --ch_roots folder (LV95 1 km tiles, files
<x>_<y>_*) and, with --geonrw, the Geo3DVQA test and development images (GeoNRW, UTM zone 32N 1 km tiles). A tile
covers [x, x+1] x [y, y+1] km with row 0 at the north edge. Corner coordinates are converted to latitude / longitude
(LV95: swisstopo's approximate formulas, about 1 m; UTM: Krueger series), the 1-degree GLO-30 tiles they touch are
downloaded from the public AWS bucket, and GLO-30 is sampled bilinearly at the centres of a 100 x 100 grid (10 m) per
tile, saved as <out>/<area>/<x>_<y>_dem10.npy (float32, metres above the EGM2008 geoid). With --check each grid is
compared with the ground estimated from the surface model (heightprog.height_utils.dtm_from_dsm), a test of the
georeferencing.
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif"
GRID = 100


def lv95_to_wgs84(e, n):
    y, x = (e - 2600000.0) / 1e6, (n - 1200000.0) / 1e6
    lam = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3
    phi = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.0140 * x ** 3
    return phi * 100 / 36, lam * 100 / 36


def utm_to_wgs84(e, n, zone=32):
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    b = a * (1 - f)
    e2 = 1 - (b / a) ** 2
    ep2 = e2 / (1 - e2)
    x, y = e - 500000.0, n
    m = y / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - np.sqrt(1 - e2)) / (1 + np.sqrt(1 - e2))
    p1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * np.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * np.sin(4 * mu)
          + (151 * e1 ** 3 / 96) * np.sin(6 * mu) + (1097 * e1 ** 4 / 512) * np.sin(8 * mu))
    n1 = a / np.sqrt(1 - e2 * np.sin(p1) ** 2)
    t1 = np.tan(p1) ** 2
    c1 = ep2 * np.cos(p1) ** 2
    r1 = a * (1 - e2) / (1 - e2 * np.sin(p1) ** 2) ** 1.5
    d = x / (n1 * k0)
    lat = p1 - (n1 * np.tan(p1) / r1) * (d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
                                          + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) \
        / np.cos(p1)
    return np.degrees(lat), (zone - 1) * 6 - 180 + 3 + np.degrees(lon)


def tiles(ch_roots, geonrw):
    """[(bench, area, stem, E_km, N_km)] of every tile of both benchmarks."""
    out = []
    for root in filter(None, ch_roots.split(",")):
        for line in open(os.path.join(root, "list.txt")):
            area, f = line.strip().split("/")
            e, n = f.split("_")[:2]
            out.append(("ch", root, area, f"{e}_{n}", int(e), int(n)))
    if not geonrw:
        return out
    from geo3dvqa import official_scorer as S
    imgs = {r["image"] for r in S.load_test()} | set(open(os.path.join(S.DATA, "splits", "dev_images.txt")).read().split())
    for im in sorted(imgs):
        area, f = im.split("/")
        e, n = f.split("_")[:2]
        out.append(("g3d", geonrw, area, f"{e}_{n}", int(e), int(n)))
    return out


def centres(bench, e_km, n_km):
    s = (np.arange(GRID) + 0.5) * (1000.0 / GRID)
    ee = e_km * 1000.0 + s[None, :]
    nn = (n_km + 1) * 1000.0 - s[:, None]
    ee, nn = np.broadcast_arrays(ee, nn)
    return lv95_to_wgs84(ee, nn) if bench == "ch" else utm_to_wgs84(ee, nn)


def name(lat, lon):
    return (f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_"
            f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM")


def fetch(nm, folder, tries=8):
    path = os.path.join(folder, nm + ".tif")
    if os.path.exists(path) and os.path.getsize(path) > 1e6:
        return path
    for k in range(tries):
        try:
            with urllib.request.urlopen(URL.format(n=nm), timeout=120) as r, open(path + ".part", "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
            os.replace(path + ".part", path)
            return path
        except Exception as ex:
            print(f"  retry {k + 1} {nm}: {ex}", flush=True)
            time.sleep(5 * (k + 1))
    raise RuntimeError(f"download failed: {nm}")


def read_dem(path):
    """(array, lat of row 0 pixel centre, lon of col 0 pixel centre, dlat, dlon)."""
    import tifffile
    with tifffile.TiffFile(path) as tf:
        pg = tf.pages[0]
        z = pg.asarray().astype(np.float64)
        tie = pg.tags["ModelTiepointTag"].value
        sc = pg.tags["ModelPixelScaleTag"].value
        raster_type = 1
        if pg.tags.get("GeoKeyDirectoryTag") is not None:
            g = pg.tags["GeoKeyDirectoryTag"].value
            for i in range(4, len(g), 4):
                if g[i] == 1025:
                    raster_type = g[i + 3]
    i0, j0, lon0, lat0 = tie[0], tie[1], tie[3], tie[4]
    dlon, dlat = sc[0], sc[1]
    shift = 0.5 if raster_type == 1 else 0.0
    return z, lat0 - (shift - j0) * dlat, lon0 + (shift - i0) * dlon, dlat, dlon


def sample(dems, lat, lon):
    out = np.full(lat.shape, np.nan)
    for (la, lo), (z, lat_c0, lon_c0, dlat, dlon) in dems.items():
        m = (np.floor(lat) == la) & (np.floor(lon) == lo)
        if not m.any():
            continue
        r = (lat_c0 - lat[m]) / dlat
        c = (lon[m] - lon_c0) / dlon
        r0 = np.clip(np.floor(r).astype(int), 0, z.shape[0] - 2)
        c0 = np.clip(np.floor(c).astype(int), 0, z.shape[1] - 2)
        fr, fc = np.clip(r - r0, 0, 1), np.clip(c - c0, 0, 1)
        out[m] = (z[r0, c0] * (1 - fr) * (1 - fc) + z[r0 + 1, c0] * fr * (1 - fc)
                  + z[r0, c0 + 1] * (1 - fr) * fc + z[r0 + 1, c0 + 1] * fr * fc)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--ch_roots", default="", help="comma-separated AltiBench-CH tile folders with list.txt")
    ap.add_argument("--geonrw", default="", help="GeoNRW root: also the Geo3DVQA test and development images")
    args = ap.parse_args()
    raw = os.path.join(args.out, "cop30")
    os.makedirs(raw, exist_ok=True)
    tl = tiles(args.ch_roots, args.geonrw)
    need = set()
    grids = {}
    for t in tl:
        lat, lon = centres(t[0], t[4], t[5])
        grids[t] = (lat, lon)
        need |= {(int(a), int(b)) for a, b in zip(np.floor(lat).ravel(), np.floor(lon).ravel())}
    print(f"{len(tl)} tiles, {len(need)} DEM tiles: {sorted(need)}", flush=True)
    dems = {k: read_dem(fetch(name(*k), raw)) for k in sorted(need)}
    stats = []
    for t in tl:
        z = sample(dems, *grids[t]).astype(np.float32)
        if np.isnan(z).any():
            raise RuntimeError(f"no DEM for part of {t}")
        d = os.path.join(args.out, t[2])
        os.makedirs(d, exist_ok=True)
        np.save(os.path.join(d, f"{t[3]}_dem10.npy"), z)
        if args.check:
            from heightprog import height_utils as H
            dsm = H.read_tif(os.path.join(t[1], t[2], f"{t[3]}_dem.tif"))
            g = H.dtm_from_dsm(dsm, 100)
            g10 = g.reshape(GRID, 10, GRID, 10).mean((1, 3))
            corr = lambda a, b: float(np.corrcoef(a.ravel(), b.ravel())[0, 1]) if a.std() > 0 and b.std() > 0 else float("nan")
            stats.append({"bench": t[0], "tile": f"{t[2]}/{t[3]}", "offset": float(np.mean(z - g10)),
                          "rmse": float(np.sqrt(np.mean((z - g10 - np.mean(z - g10)) ** 2))),
                          "relief": float(g10.max() - g10.min()), "corr": corr(z, g10),
                          "corr_flipud": corr(z[::-1], g10), "corr_fliplr": corr(z[:, ::-1], g10)})
    if args.check:
        with open(os.path.join(args.out, "check.jsonl"), "w") as f:
            for s in stats:
                f.write(json.dumps(s) + "\n")
        for b in ("ch", "g3d"):
            s = [x for x in stats if x["bench"] == b and x["relief"] > 20]
            if s:
                med = lambda k: float(np.nanmedian([x[k] for x in s]))
                print(f"CHECK {b}: {len(s)} tiles with relief > 20 m; median corr {med('corr'):.3f} "
                      f"(flipped up-down {med('corr_flipud'):.3f}, left-right {med('corr_fliplr'):.3f}); "
                      f"median offset {med('offset'):+.1f} m, median rmse {med('rmse'):.1f} m", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
