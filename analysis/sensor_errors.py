"""Two direct checks of the sensors on the AltiBench test tiles (CPU only).

(a) Height scale. Per tile, on object pixels (reference or predicted object height >= 2.5 m), compare the predicted
    object height h_hat (AltiMap v2, scale 4) with the LiDAR object height h = max(DSM - DTM, 0): how much of the
    squared error one factor removes (one global factor, one factor per tile (h_hat ~ a h), one affine map per tile
    (h_hat ~ a h + b), one factor per tile and class (reference buildings and other object pixels)), and the spread of
    the per-tile factors.
(b) Ground. The ground layer of the executor, g_hat = D - beta * box31(h_hat) with D = GLO-30 bilinear to 1 m and
    beta = 1 (beta = 0 for comparison), against the LiDAR terrain model: bias, MAE and RMSE per pixel and for 100 m
    block means, and the slope (5 x 5 m mean filter, central differences, degrees) MAE and correlation of block means.
Statistics are accumulated tile by tile.

    python -m analysis.sensor_errors --root TILES --list TILES/list.txt --height_dir D --dem_dir GLO30 --out ch.txt
"""
import argparse
import os

import cv2
import numpy as np
import tifffile

OBJ = 2.5
BUILDING = 10


def slope(g):
    g = cv2.blur(g, (5, 5), borderType=cv2.BORDER_REFLECT)
    gy, gx = np.gradient(g)
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def blocks(a, k=100):
    n = a.shape[0] // k
    return a[:n * k, :n * k].reshape(n, k, n, k).mean(axis=(1, 3)).ravel()


def lsq_scale(x, y):
    return float((x * y).sum() / max((x * x).sum(), 1e-9))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--height_dir", required=True)
    ap.add_argument("--dem_dir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    stems = [l.strip().replace("_dem.tif", "") for l in open(a.list) if l.strip()]
    n = 0
    sxx = sxy = syy = sd = 0.0
    E0 = Et = Ea = Ec = 0.0
    scales = []
    G = {b: dict(n=0, s=0.0, a=0.0, q=0.0, bn=0, bs=0.0, ba=0.0, bq=0.0, sl=0.0, sb=[]) for b in (0.0, 1.0)}
    for s in stems:
        st = os.path.join(a.root, s)
        dsm = np.load(st + "_dsm.npy").astype(np.float64)
        dtm = np.load(st + "_dtm.npy").astype(np.float64)
        ok = np.isfinite(dsm) & np.isfinite(dtm)
        dtm0 = np.where(ok, dtm, np.nanmedian(dtm))
        h = np.where(ok, np.maximum(dsm - dtm0, 0), 0)
        del dsm
        h_pred = np.maximum(np.load(os.path.join(a.height_dir, s + "_height.npy")).astype(np.float64), 0)
        if h_pred.shape != h.shape:
            h_pred = cv2.resize(h_pred, (h.shape[1], h.shape[0]), interpolation=cv2.INTER_LINEAR)
        m = ok & ((h >= OBJ) | (h_pred >= OBJ))
        x, y = h[m], h_pred[m]
        if len(x) >= 100:
            n += len(x)
            sxx += (x * x).sum(); sxy += (x * y).sum(); syy += (y * y).sum(); sd += (y - x).sum()
            E0 += ((y - x) ** 2).sum()
            k = lsq_scale(x, y)
            scales.append(k)
            Et += ((y - k * x) ** 2).sum()
            A = np.stack([x, np.ones_like(x)], 1)
            coef, *_ = np.linalg.lstsq(A, y, rcond=None)
            Ea += ((y - A @ coef) ** 2).sum()
            if os.path.exists(st + "_seg.tif"):
                b = tifffile.imread(st + "_seg.tif")[m] == BUILDING
                for mask in (b, ~b):
                    if mask.any():
                        kk = lsq_scale(x[mask], y[mask])
                        Ec += ((y[mask] - kk * x[mask]) ** 2).sum()
            else:
                Ec += ((y - k * x) ** 2).sum()
        z = np.load(os.path.join(a.dem_dir, s + "_dem10.npy")).astype(np.float64)
        D = cv2.resize(z, (h.shape[1], h.shape[0]), interpolation=cv2.INTER_LINEAR)
        st_ = slope(dtm0)
        okb = blocks(ok.astype(np.float64)) > 0.99
        for beta in (0.0, 1.0):
            g = D - beta * cv2.blur(h_pred, (31, 31), borderType=cv2.BORDER_REFLECT)
            d = (g - dtm0)[ok]
            R = G[beta]
            R["n"] += len(d); R["s"] += d.sum(); R["a"] += np.abs(d).sum(); R["q"] += (d * d).sum()
            bd = blocks(g - dtm0)[okb]
            R["bn"] += len(bd); R["bs"] += bd.sum(); R["ba"] += np.abs(bd).sum(); R["bq"] += (bd * bd).sum()
            sg = slope(g)
            R["sl"] += np.abs(sg - st_)[ok].sum()
            R["sb"].append(np.stack([blocks(sg)[okb], blocks(st_)[okb]], 1))
    kg = sxy / sxx
    Eg = syy - 2 * kg * sxy + kg * kg * sxx
    sc = np.array(scales)
    L = [f"tiles {len(scales)}, object pixels {n:,}",
         f"height RMSE on object pixels {np.sqrt(E0 / n):.2f} m, bias {sd / n:+.2f} m",
         f"share of squared error removed: one global factor ({kg:.2f}) {100 * (1 - Eg / E0):.1f}%, "
         f"one factor per tile {100 * (1 - Et / E0):.1f}%, affine per tile {100 * (1 - Ea / E0):.1f}%, "
         f"factor per tile and class (buildings / other) {100 * (1 - Ec / E0):.1f}%",
         f"per-tile factor: median {np.median(sc):.2f}, IQR [{np.percentile(sc, 25):.2f}, {np.percentile(sc, 75):.2f}], "
         f"5-95% [{np.percentile(sc, 5):.2f}, {np.percentile(sc, 95):.2f}]"]
    for beta in (0.0, 1.0):
        R = G[beta]
        sb = np.concatenate(R["sb"])
        L.append(f"ground beta={beta:g}: pixel bias {R['s'] / R['n']:+.2f} m, MAE {R['a'] / R['n']:.2f}, "
                 f"RMSE {np.sqrt(R['q'] / R['n']):.2f}; 100 m blocks bias {R['bs'] / R['bn']:+.2f}, "
                 f"MAE {R['ba'] / R['bn']:.2f}, RMSE {np.sqrt(R['bq'] / R['bn']):.2f}; slope MAE {R['sl'] / R['n']:.1f} deg, "
                 f"block-slope r {np.corrcoef(sb[:, 0], sb[:, 1])[0, 1]:.3f}")
    L.append("DONE")
    open(a.out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
