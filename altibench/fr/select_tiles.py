"""AltiBench-FR tile selection from IGN open data, with 1 m DSM, DTM and RGB of the kept tiles.

    python -m altibench.fr.select_tiles --out TILES_FR [--per_area 10] [--dev_per_area 4]

Six areas around the Alps, a 12 x 12 km box of Lambert-93 1 km tiles around each town (as the Swiss boxes). Tile x-y
covers x * 1000 .. x * 1000 + 1000, y * 1000 - 1000 .. y * 1000 (IGN LiDAR HD tile naming), row 0 at the north edge.
Candidates: tiles whose LiDAR HD tile exists; the orthophoto is the BD ORTHO year closest to the LiDAR acquisition year
(from the IGN mosaic graphs), and the pair is used only if the years differ by <= 2. Candidates are shuffled with
random.Random(0) per area and checked in that order with the keep rule of AltiBench-CH: no-data <= 1% and objects
(DSM - DTM > 2.5 m) >= 10% on the 1 m grid, where pixels on a BD TOPO glacier or permanent snow field do not count as
objects (ice seracs rise above the DTM). The first per_area kept tiles form the test split; continuing down the same
order, development tiles skip every test tile and its 8 neighbours. DSM / DTM (LiDAR HD MNS / MNT, 0.5 m) -> 1 m by
2 x 2 means; RGB (BD ORTHO 0.2 m, JPEG from the WMS) -> 1 m by 5 x 5 means, saved as lossless JPEG 2000 like the Swiss
tiles. Data: IGN, Licence Ouverte Etalab 2.0. Writes <out>/<split>/<area>/<x>_<y>_{dsm,dtm}.npy, _rgb.jp2, _dem.tif
(the DSM, as the GeoNRW layout), and <out>/<split>/manifest_<area>.jsonl with every checked candidate (areas can run
in parallel).
"""
import argparse
import io
import json
import math
import os
import random
import time
import urllib.parse
import urllib.request

import cv2
import numpy as np
from PIL import Image

WFS = "https://data.geopf.fr/wfs/ows"
WMS = "https://data.geopf.fr/wms-r"
TOWNS = {"grenoble": (45.188, 5.724), "annecy": (45.899, 6.129), "chambery": (45.566, 5.921),
         "chamonix": (45.924, 6.869), "briancon": (44.897, 6.635), "nice": (43.703, 7.266)}
HALF_KM = 6
OBJ_M, MAX_NODATA, MIN_OBJ, MAX_YEARS = 2.5, 0.01, 0.10, 2
ORTHO_YEARS = (2021, 2022, 2023, 2024)


def lamb93(lat, lon):
    """WGS84 / GRS80 -> Lambert-93 (EPSG:2154), Lambert conformal conic with two standard parallels."""
    a, f = 6378137.0, 1 / 298.257222101
    e = math.sqrt(2 * f - f * f)
    p1, p2, p0, l0 = map(math.radians, (44.0, 49.0, 46.5, 3.0))
    m = lambda p: math.cos(p) / math.sqrt(1 - (e * math.sin(p)) ** 2)
    t = lambda p: math.tan(math.pi / 4 - p / 2) / ((1 - e * math.sin(p)) / (1 + e * math.sin(p))) ** (e / 2)
    n = (math.log(m(p1)) - math.log(m(p2))) / (math.log(t(p1)) - math.log(t(p2)))
    F = m(p1) / (n * t(p1) ** n)
    rho = lambda p: a * F * t(p) ** n
    th = n * (math.radians(lon) - l0)
    return 700000 + rho(math.radians(lat)) * math.sin(th), 6600000 + rho(p0) - rho(math.radians(lat)) * math.cos(th)


def get(url, tries=12, timeout=180):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return r.read()
        except Exception as ex:
            last = ex
            time.sleep(min(60, 5 * (k + 1)))
    raise RuntimeError(f"failed: {url[:120]} ({last})")


def wfs(layer, x0, y0, x1, y1, count=1000, props=""):
    q = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": layer, "COUNT": count,
         "OUTPUTFORMAT": "application/json", "BBOX": f"{x0},{y0},{x1},{y1},urn:ogc:def:crs:EPSG::2154",
         "SRSNAME": "urn:ogc:def:crs:EPSG::2154"}
    if props:
        q["PROPERTYNAME"] = props
    return json.loads(get(WFS + "?" + urllib.parse.urlencode(q)))["features"]


def wms(layer, bbox, size, fmt):
    q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": layer, "FORMAT": fmt, "STYLES": "",
         "CRS": "EPSG:2154", "BBOX": ",".join(f"{v:.2f}" for v in bbox), "WIDTH": size, "HEIGHT": size}
    return get(WMS + "?" + urllib.parse.urlencode(q))


def lidar_tiles(box):
    """{(E, N): (year, bbox of the 0.5 m grid)} of LiDAR HD tiles in the box."""
    out = {}
    for f in wfs("IGNF_LIDAR-HD_METADONNEE:metadata", *box):
        u = f["properties"]["url_mns"]
        name = u.split("FILENAME=")[1]
        e, n = int(name.split("_")[2]), int(name.split("_")[3])
        bb = [float(v) for v in urllib.parse.parse_qs(urllib.parse.urlparse(u).query)["BBOX"][0].split(",")]
        out[(e, n)] = (int(f["properties"]["date_debut_acquisition"][:4]), bb)
    return out


def ortho_years(e, n, lidar_year):
    """BD ORTHO flight years the mosaic graphs report near the cell centre, within MAX_YEARS of lidar_year, closest
    first (the graph query matches by bounding box, so a year is confirmed only when its mosaic covers the cell)."""
    x, y = e * 1000 + 500, n * 1000 - 500
    years = set()
    for layer in ("ORTHOIMAGERY.ORTHOPHOTOS.GRAPHE.2021-2023:graphe_bdortho",
                  "ORTHOIMAGERY.ORTHOPHOTOS.GRAPHE-MOSAIQUAGE:graphe_bdortho"):
        for f in wfs(layer, x - 1, y - 1, x + 1, y + 1, count=20, props="date_vol"):
            d = f["properties"].get("date_vol")
            if d:
                years.add(int(d[:4]))
    years = [yy for yy in years if yy in ORTHO_YEARS and abs(yy - lidar_year) <= MAX_YEARS]
    return sorted(years, key=lambda yy: (abs(yy - lidar_year), -yy))


def glacier_mask(e, n):
    """1 m pixels of the cell whose centre lies on a BD TOPO glacier / permanent snow polygon."""
    from altibench.fr.topo_layers import poly_spans, rings
    x0, y0 = e * 1000 - 0.25, n * 1000 + 0.25
    m = np.zeros((1000, 1000), bool)
    for f in wfs("BDTOPO_V3:surface_hydrographique", x0, y0 - 1000, x0 + 1000, y0):
        if f["geometry"] and (f["properties"].get("nature") or "").startswith("Glacier"):
            for rs in rings(f["geometry"]):
                for row, a, b in poly_spans(rs, x0, y0):
                    m[row, a:b] = True
    return m


def raster(layer, bb):
    a = cv2.imdecode(np.frombuffer(wms(layer, bb, 2000, "image/geotiff"), np.uint8), cv2.IMREAD_UNCHANGED)
    a = a.astype(np.float64)
    bad = ~np.isfinite(a) | (a < -1000) | (a > 9000)
    a[bad] = np.nan
    return a.reshape(1000, 2, 1000, 2).mean(axis=(1, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per_area", type=int, default=10)
    ap.add_argument("--dev_per_area", type=int, default=4)
    ap.add_argument("--areas", default=",".join(TOWNS))
    args = ap.parse_args()
    for split in ("test", "dev"):
        os.makedirs(os.path.join(args.out, split), exist_ok=True)
    for area in args.areas.split(","):
        lat, lon = TOWNS[area]
        cx, cy = lamb93(lat, lon)
        e0, n0 = int(cx // 1000) - HALF_KM, int(cy // 1000) - HALF_KM + 1
        box = (e0 * 1000, (n0 - 1) * 1000, (e0 + 2 * HALF_KM) * 1000, (n0 - 1 + 2 * HALF_KM) * 1000)
        tiles = lidar_tiles(box)
        cand = sorted((e, n) for e, n in tiles if e0 <= e < e0 + 2 * HALF_KM and n0 <= n < n0 + 2 * HALF_KM)
        random.Random(0).shuffle(cand)
        print(f"{area}: box E {e0}-{e0 + 2 * HALF_KM - 1} N {n0}-{n0 + 2 * HALF_KM - 1}, {len(cand)} LiDAR cells", flush=True)
        kept = {"test": [], "dev": []}
        near, done = set(), set()
        for split in ("test", "dev"):
            mp = os.path.join(args.out, split, f"manifest_{area}.jsonl")
            for r in (json.loads(l) for l in open(mp, encoding="utf-8") if l.strip()) if os.path.exists(mp) else []:
                e, n = map(int, r["cell"].split("-"))
                done.add((e, n))
                if r["kept"]:
                    kept[r["split"]].append((e, n))
                    if r["split"] == "test":
                        near |= {(e + de, n + dn) for de in (-1, 0, 1) for dn in (-1, 0, 1)}
        for e, n in cand:
            if (e, n) in done:
                continue
            split = "test" if len(kept["test"]) < args.per_area else "dev"
            if split == "dev" and ((e, n) in near or len(kept["dev"]) >= args.dev_per_area):
                if len(kept["dev"]) >= args.dev_per_area:
                    break
                continue
            rec = {"area": area, "cell": f"{e}-{n}", "lidar_year": tiles[(e, n)][0], "split": split}
            years = ortho_years(e, n, tiles[(e, n)][0])
            rec["ortho_year"] = None
            if not years:
                rec["kept"], rec["why"] = False, "no orthophoto within 2 years"
            else:
                bb = tiles[(e, n)][1]
                dsm = raster("IGNF_LIDAR-HD_MNS_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", bb)
                dtm = raster("IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", bb)
                bad = np.isnan(dsm) | np.isnan(dtm)
                ice = glacier_mask(e, n)
                obj = float((((dsm - dtm) > OBJ_M) & ~ice)[~bad].mean()) if (~bad).any() else 0.0
                rec.update(nodata=float(bad.mean()), objects=obj)
                rec["kept"] = bool(bad.mean() <= MAX_NODATA and obj >= MIN_OBJ)
                if not rec["kept"]:
                    rec["why"] = "no-data" if bad.mean() > MAX_NODATA else "objects < 10%"
                else:
                    rgb = None
                    for oy in years:
                        jpg = wms(f"ORTHOIMAGERY.ORTHOPHOTOS{oy}", bb, 5000, "image/jpeg")
                        im = np.asarray(Image.open(io.BytesIO(jpg)).convert("RGB"))
                        white = float((im.min(-1) == 255).mean())
                        if white <= MAX_NODATA:
                            rgb, rec["ortho_year"], rec["white"] = im.astype(np.float64), oy, white
                            break
                    if rgb is None:
                        rec["kept"], rec["why"] = False, "orthophoto gap"
                if rec["kept"]:
                    rgb = rgb.reshape(1000, 5, 1000, 5, 3).mean(axis=(1, 3))
                    d = os.path.join(args.out, split, area)
                    os.makedirs(d, exist_ok=True)
                    stem = os.path.join(d, f"{e}_{n}")
                    np.save(stem + "_dsm.npy", np.where(bad, np.nan, dsm).astype(np.float32))
                    np.save(stem + "_dtm.npy", np.where(bad, np.nan, dtm).astype(np.float32))
                    cv2.imwrite(stem + "_dem.tif", np.where(bad, np.nan, dsm).astype(np.float32))
                    Image.fromarray(np.clip(np.round(rgb), 0, 255).astype(np.uint8)).save(
                        stem + "_rgb.jp2", "JPEG2000", irreversible=False)
                    kept[split].append((e, n))
                    if split == "test":
                        near |= {(e + de, n + dn) for de in (-1, 0, 1) for dn in (-1, 0, 1)}
            with open(os.path.join(args.out, split, f"manifest_{area}.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"  {rec['cell']} {split} lidar {rec['lidar_year']} ortho {rec['ortho_year']} "
                  f"kept={rec['kept']} {rec.get('why', '')} obj={rec.get('objects', float('nan')):.2f}", flush=True)
        print(f"{area}: test {len(kept['test'])}, dev {len(kept['dev'])}", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
