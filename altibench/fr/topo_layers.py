"""BD TOPO footprints, water and bridges of every kept AltiBench-FR tile, in the layout of altibench.ch.rasterize_tlm, with
the class names mapped to those of swissTLM3D as listed in altibench/fr/CLASS_MAP.md.

    python -m altibench.fr.topo_layers --root TILES_FR/test

Writes <root>/manifest.jsonl (all areas, kept tiles in selection order), <root>/tlm_buildings.jsonl,
<root>/tlm_lc_codes.json and per tile <area>/<x>_<y>_tlm.npz (bld, lc, bld_spans, lc_spans) and _bridge.npy. The 1 m
grid is the LiDAR HD grid of the tile: x from x * 1000 - 0.25, y from y * 1000 + 0.25 down. A pixel belongs to a polygon
when its centre lies inside it (even-odd rule, inner rings are holes). BD TOPO `reservoir` features (tanks, silos,
water towers) are footprints of class Lagertank (the tank class of swissTLM3D: a footprint, not a building); the sea,
which BD TOPO keeps out of surface_hydrographique, is standing water, cut off from the land by the high-water line of
`limite_terre_mer`.
"""
import argparse
import json
import os
import time
import urllib.parse
import urllib.request

import cv2
import numpy as np

WFS = "https://data.geopf.fr/wfs/ows"
N_PX = 1000
TOWNS = ("grenoble", "annecy", "chambery", "chamonix", "briancon", "nice")
NATURE = {"Indifférenciée": "Gebaeude", "Industriel, agricole ou commercial": "Gebaeude", "Château": "Gebaeude",
          "Fort, blockhaus, casemate": "Gebaeude", "Silo": "Gebaeude", "Eglise": "Sakrales Gebaeude",
          "Religieux": "Sakrales Gebaeude", "Chapelle": "Kapelle", "Tour, donjon": "Turm", "Serre": "Treibhaus",
          "Tribune": "Offenes Gebaeude"}
STANDING = ("Lac", "Retenue", "Plan d'eau", "Mare", "Bassin", "Réservoir", "Mer")
FLOWING = ("Ecoulement", "Canal", "Estuaire")
LC_CODES = {"Stehende Gewaesser": 1, "Fliessgewaesser": 2}


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return r.read()
        except Exception as ex:
            last = ex
            time.sleep(3 * (k + 1))
    raise RuntimeError(f"failed: {url[:120]} ({last})")


def wfs(layer, box):
    out, start = [], 0
    while True:
        q = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": layer, "COUNT": 2000,
             "STARTINDEX": start, "OUTPUTFORMAT": "application/json", "SRSNAME": "urn:ogc:def:crs:EPSG::2154",
             "BBOX": f"{box[0]},{box[1]},{box[2]},{box[3]},urn:ogc:def:crs:EPSG::2154"}
        fs = json.loads(get(WFS + "?" + urllib.parse.urlencode(q)))["features"]
        out += fs
        if len(fs) < 2000:
            return out
        start += 2000


def rings(geom):
    t, c = geom["type"], geom["coordinates"]
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else []
    return [[np.asarray(r, np.float64)[:, :2] for r in p] for p in polys]


def lines(geom):
    t, c = geom["type"], geom["coordinates"]
    ls = [c] if t == "LineString" else c if t == "MultiLineString" else []
    return [np.asarray(l, np.float64)[:, :2] for l in ls]


def poly_spans(rs, x0, y0):
    """[(row, a, b)] of pixels whose centre lies inside the rings (even-odd), columns [a, b)."""
    edges = np.concatenate([np.stack([r[:-1], r[1:]], 1).reshape(-1, 4) for r in rs if len(r) > 1])
    ys = np.concatenate([r[:, 1] for r in rs])
    r0 = max(0, int(np.floor(y0 - ys.max() - 0.5)))
    r1 = min(N_PX - 1, int(np.ceil(y0 - ys.min() - 0.5)))
    out = []
    if r1 < r0:
        return out
    rows = np.arange(r0, r1 + 1)
    yc = y0 - (rows + 0.5)
    xa, ya, xb, yb = edges.T
    cross = (ya[None, :] > yc[:, None]) != (yb[None, :] > yc[:, None])
    with np.errstate(divide="ignore", invalid="ignore"):
        xs = xa[None, :] + (yc[:, None] - ya[None, :]) * (xb - xa)[None, :] / (yb - ya)[None, :]
    for k, r in enumerate(rows):
        x = np.sort(xs[k][cross[k]])
        for s, e in zip(x[0::2], x[1::2]):
            a = max(0, int(np.ceil(s - x0 - 0.5)))
            b = min(N_PX, int(np.ceil(e - x0 - 0.5)))
            if b > a:
                out.append((int(r), a, b))
    return out


def objektart(p):
    st = p.get("etat_de_l_objet") or ""
    if st == "En construction":
        return "Im Bau"
    if st == "En projet":
        return None
    if st == "En ruine":
        return "Ruine"
    return NATURE.get(p.get("nature") or "", "Andere")


def water_class(nature):
    nature = nature or ""
    if any(nature.startswith(s) for s in STANDING):
        return "Stehende Gewaesser"
    if any(nature.startswith(s) for s in FLOWING):
        return "Fliessgewaesser"
    return None


def sea_mask(x0, y0, dtm):
    """Sea pixels of a cell: the parts the BD TOPO high-water line ("Plus hautes eaux") cuts off that touch the cell
    edge and lie at sea level (median DTM <= 1 m); the 2 px line itself goes to the sea next to it."""
    ls = [l for f in wfs("BDTOPO_V3:limite_terre_mer", (x0 - 20, y0 - 1020, x0 + 1020, y0 + 20))
          if f["geometry"] and f["properties"].get("niveau") == "Plus hautes eaux" for l in lines(f["geometry"])]
    sea = np.zeros((N_PX, N_PX), bool)
    if not ls:
        return sea
    line = np.zeros((N_PX, N_PX), np.uint8)
    for l in ls:
        pts = np.round(np.stack([l[:, 0] - x0 - 0.5, y0 - l[:, 1] - 0.5], 1)).astype(np.int32)
        cv2.polylines(line, [pts], False, 1, thickness=2)
    n, lab = cv2.connectedComponents((line == 0).astype(np.uint8), connectivity=4)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    for k in edge:
        if k == 0:
            continue
        comp = lab == k
        if np.nanmedian(dtm[comp]) <= 1.0:
            sea |= comp
    return sea | (cv2.dilate(sea.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & (line > 0))


def above(p):
    try:
        return int(str(p.get("position_par_rapport_au_sol", "0"))) > 0
    except ValueError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    args = ap.parse_args()
    man = []
    for area in TOWNS:
        p = os.path.join(args.root, f"manifest_{area}.jsonl")
        if os.path.exists(p):
            man += [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    with open(os.path.join(args.root, "manifest.jsonl"), "w", encoding="utf-8") as f:
        for r in man:
            f.write(json.dumps(r) + "\n")
    json.dump(LC_CODES, open(os.path.join(args.root, "tlm_lc_codes.json"), "w"))
    fb = open(os.path.join(args.root, "tlm_buildings.jsonl"), "w", encoding="utf-8")
    disk3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    for r in man:
        if not r["kept"]:
            continue
        e, n = map(int, r["cell"].split("-"))
        x0, y0 = e * 1000 - 0.25, n * 1000 + 0.25
        box = (x0 - 20, y0 - 1020, x0 + 1020, y0 + 20)
        stem = os.path.join(args.root, r["area"], f"{e}_{n}")
        bld = np.zeros((N_PX, N_PX), np.int32)
        bspans, fps = [], []
        feats = [(f, objektart(f["properties"])) for f in wfs("BDTOPO_V3:batiment", box)]
        feats += [(f, None if f["properties"].get("etat_de_l_objet") == "En projet" else "Lagertank")
                  for f in wfs("BDTOPO_V3:reservoir", box)]
        for f, oa in feats:
            if oa is None or f["geometry"] is None:
                continue
            sp = []
            for rs in rings(f["geometry"]):
                sp += poly_spans(rs, x0, y0)
            if not sp:
                continue
            fps.append({"objektart": oa, "nature": f["properties"].get("nature"), "uuid": f["properties"].get("cleabs"),
                        "pixels": int(sum(b - a for _, a, b in sp))})
            i = len(fps)
            for row, a, b in sp:
                bspans.append((i, row, a, b))
                bld[row, a:b] = i
        lc = np.zeros((N_PX, N_PX), np.uint8)
        lspans = []
        for f in wfs("BDTOPO_V3:surface_hydrographique", box):
            w = water_class(f["properties"].get("nature"))
            if w is None or f["geometry"] is None:
                continue
            for rs in rings(f["geometry"]):
                for row, a, b in poly_spans(rs, x0, y0):
                    lspans.append((LC_CODES[w], row, a, b))
                    lc[row, a:b] = LC_CODES[w]
        dtm = np.load(stem + "_dtm.npy")
        sea = sea_mask(x0, y0, dtm) & (lc == 0)
        for row in np.flatnonzero(sea.any(1)):
            d = np.diff(np.concatenate([[0], sea[row].astype(np.int8), [0]]))
            for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
                lspans.append((LC_CODES["Stehende Gewaesser"], int(row), int(a), int(b)))
        lc[sea] = LC_CODES["Stehende Gewaesser"]
        bridge = np.zeros((N_PX, N_PX), np.uint8)

        def draw(ls, half):
            for l in ls:
                pts = np.round(np.stack([l[:, 0] - x0 - 0.5, y0 - l[:, 1] - 0.5], 1)).astype(np.int32)
                cv2.polylines(bridge, [pts], False, 1, thickness=max(1, int(round(2 * half))))
        nb = 0
        for f in wfs("BDTOPO_V3:troncon_de_route", box):
            if f["geometry"] and above(f["properties"]):
                w = f["properties"].get("largeur_de_chaussee") or 6.0
                draw(lines(f["geometry"]), float(w) / 2 + 3)
                nb += 1
        for f in wfs("BDTOPO_V3:troncon_de_voie_ferree", box):
            if f["geometry"] and above(f["properties"]):
                draw(lines(f["geometry"]), 5.0 / 2 + 3)
                nb += 1
        pont = np.zeros((N_PX, N_PX), np.uint8)
        for f in wfs("BDTOPO_V3:construction_surfacique", box):
            if f["geometry"] and (f["properties"].get("nature") or "").startswith("Pont"):
                for rs in rings(f["geometry"]):
                    for row, a, b in poly_spans(rs, x0, y0):
                        pont[row, a:b] = 1
                nb += 1
        bridge = bridge | cv2.dilate(pont, disk3)
        np.savez_compressed(stem + "_tlm.npz", bld=bld, lc=lc, bld_spans=np.array(bspans, np.int32).reshape(-1, 4),
                            lc_spans=np.array(lspans, np.int32).reshape(-1, 4))
        np.save(stem + "_bridge.npy", bridge.astype(bool))
        fb.write(json.dumps({"area": r["area"], "cell": r["cell"], "footprints": fps}, ensure_ascii=False) + "\n")
        nd = np.load(stem + "_dsm.npy") - dtm
        gb = np.isin(bld, [i + 1 for i, m in enumerate(fps) if m["objektart"] == "Gebaeude"])
        ok = float(np.nanmean(nd[gb] > 2.5)) if gb.any() else float("nan")
        print(f"{r['area']} {r['cell']}: {len(fps)} footprints ({sum(m['objektart'] == 'Lagertank' for m in fps)} tanks), "
              f"water px {int((lc > 0).sum())} (sea {int(sea.sum())}), bridge features {nb}, "
              f"Gebaeude pixels with nDSM > 2.5 m {ok:.3f}", flush=True)
    fb.close()
    print("DONE")


if __name__ == "__main__":
    main()
