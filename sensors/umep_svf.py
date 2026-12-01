"""UMEP sky view factor (svfForProcessing153, no vegetation layer) in NumPy and Torch.

Port of UMEP svf_functions.svfForProcessing153 and shadowingfunctionglobalradiation (Lindberg & Grimmond). For each sky
patch the surface model is shifted step by step towards the patch azimuth and lowered by step * ds * tan(altitude); a
pixel sees the patch if no shifted value exceeds it. Outside the tile counts as zero height. SVF = sum of the annulus
weights of the visible patches + 3.0459e-4, clipped at 1; `compute --no_zenith_fix` drops the constant term, which
gives the released Geo3DVQA maps.

`svf_np` follows the UMEP code line by line (reference, slow); `svf_torch` is the same loop on the GPU. The early stop
at dz > max - min is exact when min(dsm) >= 0, so it is only used in that case.

    python -m sensors.umep_svf compute --dsm_root TILES --list list.txt --out_dir TILES/svf --patches 153 --no_zenith_fix
    python -m sensors.umep_svf check   --dsm_root TILES --list list.txt --n 2 --crop 300     (numpy against torch)
    python -m sensors.umep_svf compare --pred_dir D --ref_dir D_ref --list list.txt
"""
import argparse
import os
import sys
import time

import numpy as np


ZENITH_FIX = 3.0459e-4


def create_patches(option):
    annulino = np.array([0, 12, 24, 36, 48, 60, 72, 84, 90])
    alt = np.array([6, 18, 30, 42, 54, 66, 78, 90])
    azistart = np.array([0, 4, 2, 5, 8, 0, 10, 0])
    if option == 145:
        per_band = np.array([30, 30, 24, 24, 18, 12, 6, 1])
    elif option == 153:
        per_band = np.array([31, 30, 28, 24, 19, 13, 7, 1])
    else:
        raise ValueError(option)
    return annulino, alt, per_band, azistart


def patch_list(option):
    """[(altitude, azimuth, band index)] in UMEP's order."""
    annulino, alt, per_band, azistart = create_patches(option)
    step = np.array([360 / p for p in per_band])
    out = []
    for j in range(alt.shape[0]):
        for k in range(int(360 / step[j])):
            az = k * step[j] + azistart[j]
            if az > 360.:
                az -= 360.
            out.append((float(alt[j]), float(az), j))
    return out


def annulus_weight(altitude, aziinterval):
    n = 90.
    steprad = (360. / aziinterval) * (np.pi / 180.)
    annulus = 91. - altitude
    w = (1. / (2. * np.pi)) * np.sin(np.pi / (2. * n)) * np.sin((np.pi * (2. * annulus - 1.)) / (2. * n))
    return steprad * w


def band_weights(option):
    annulino, _, per_band, _ = create_patches(option)
    return [sum(annulus_weight(k, per_band[i]) for k in np.arange(annulino[i] + 1, annulino[i + 1] + 1))
            for i in range(len(per_band))]


def _steps(azimuth_deg, altitude_deg, scale):
    """UMEP's per-step offsets: yields (dx, dy, dz) for index = 1, 2, ... (unbounded)."""
    az = azimuth_deg * np.pi / 180.
    alt = altitude_deg * np.pi / 180.
    pibyfour = np.pi / 4.
    sinaz, cosaz, tanaz = np.sin(az), np.cos(az), np.tan(az)
    ssin, scos = np.sign(sinaz), np.sign(cosaz)
    with np.errstate(divide="ignore"):
        dssin, dscos = np.abs(1. / sinaz), np.abs(1. / cosaz)
    tanalt = np.tan(alt) / scale
    steep = pibyfour <= az < 3. * pibyfour or 5. * pibyfour <= az < 7. * pibyfour
    index = 1.
    while True:
        if steep:
            dy = ssin * index
            dx = -1. * scos * np.abs(np.round(index / tanaz))
            ds = dssin
        else:
            dy = ssin * np.abs(np.round(index * tanaz))
            dx = -1. * scos * index
            ds = dscos
        yield dx, dy, ds * index * tanalt
        index += 1.


def _slices(dx, dy, sx, sy):
    adx, ady = abs(dx), abs(dy)
    xc1, xc2 = int((dx + adx) / 2. + 1.) - 1, int(sx + (dx - adx) / 2.)
    yc1, yc2 = int((dy + ady) / 2. + 1.) - 1, int(sy + (dy - ady) / 2.)
    xp1, xp2 = int(-((dx - adx) / 2.) + 1.) - 1, int(sx - (dx + adx) / 2.)
    yp1, yp2 = int(-((dy - ady) / 2.) + 1.) - 1, int(sy - (dy + ady) / 2.)
    return (slice(xp1, xp2), slice(yp1, yp2)), (slice(xc1, xc2), slice(yc1, yc2))


def _limit(a_max, a_min, early_stop):
    return a_max - a_min if early_stop and a_min >= 0 else a_max


def shadow_np(a, azimuth, altitude, scale=1., early_stop=False):
    sx, sy = a.shape
    f = a
    temp = np.zeros((sx, sy))
    limit = _limit(a.max(), a.min(), early_stop)
    dx = dy = dz = 0.
    steps = _steps(azimuth, altitude, scale)
    while limit >= dz and abs(dx) < sx and abs(dy) < sy:
        dx, dy, dz = next(steps)
        temp[:, :] = 0.
        p, c = _slices(dx, dy, sx, sy)
        temp[p] = a[c] - dz
        f = np.fmax(f, temp)
    return np.double(np.logical_not(f - a))


def svf_np(dsm, scale=1., option=153, early_stop=False):
    annulino, _, per_band, _ = create_patches(option)
    svf = np.zeros(dsm.shape)
    for alt, az, i in patch_list(option):
        sh = shadow_np(dsm, az, alt, scale, early_stop)
        for k in np.arange(annulino[i] + 1, annulino[i + 1] + 1):
            svf = svf + annulus_weight(k, per_band[i]) * sh
    svf = svf + ZENITH_FIX
    svf[svf > 1.] = 1.
    return svf


def svf_torch(dsm, scale=1., option=153, early_stop=True, device="cuda", zenith_fix=ZENITH_FIX):
    import torch
    a = torch.as_tensor(np.ascontiguousarray(dsm), dtype=torch.float64, device=device)
    sx, sy = a.shape
    bw = band_weights(option)
    limit = _limit(float(a.max()), float(a.min()), early_stop)
    svf = torch.zeros_like(a)
    temp = torch.empty_like(a)
    for alt, az, i in patch_list(option):
        f = a.clone()
        dx = dy = dz = 0.
        steps = _steps(az, alt, scale)
        while limit >= dz and abs(dx) < sx and abs(dy) < sy:
            dx, dy, dz = next(steps)
            temp.zero_()
            p, c = _slices(dx, dy, sx, sy)
            temp[p] = a[c] - dz
            torch.fmax(f, temp, out=f)
        svf += bw[i] * (f == a).to(torch.float64)
    svf += zenith_fix
    svf.clamp_(max=1.)
    return svf.cpu().numpy()


def read_tif(path):
    try:
        import tifffile
        return tifffile.imread(path).astype(np.float64)
    except ImportError:
        from PIL import Image
        return np.array(Image.open(path), dtype=np.float64)


def list_images(path):
    """List lines are '<city>/<x>_<y>_dem_svf_umep.tif' (or _rgb.jp2); returns '<city>/<x>_<y>'."""
    out = []
    for line in open(path, encoding="utf-8").read().split():
        for suf in ("_dem_svf_umep.tif", "_rgb.jp2", "_dem.tif"):
            if line.endswith(suf):
                line = line[:-len(suf)]
        out.append(line)
    return out


def load_input(root, stem, src, dtm_k):
    dsm = read_tif(os.path.join(root, stem + "_dem.tif"))
    if src == "dsm":
        return dsm
    from heightprog import height_utils as H
    return np.maximum(dsm - H.dtm_from_dsm(dsm, dtm_k), 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("compute", "check", "compare"))
    ap.add_argument("--dsm_root", default="")
    ap.add_argument("--list", required=True)
    ap.add_argument("--out_dir", default="")
    ap.add_argument("--src", default="dsm", choices=("dsm", "ndsm"))
    ap.add_argument("--dtm_k", type=int, default=50)
    ap.add_argument("--patches", type=int, default=153, choices=(145, 153))
    ap.add_argument("--no_zenith_fix", action="store_true")
    ap.add_argument("--n", type=int, default=2)
    ap.add_argument("--crop", type=int, default=300, help="check on the top-left crop (literal numpy is slow)")
    ap.add_argument("--pred_dir", default="")
    ap.add_argument("--ref_dir", default="")
    args = ap.parse_args()
    stems = list_images(args.list)

    if args.mode == "compute":
        done = 0
        for s in stems:
            out = os.path.join(args.out_dir, s + "_svf.npy")
            if os.path.exists(out):
                continue
            t = time.time()
            a = load_input(args.dsm_root, s, args.src, args.dtm_k)
            v = svf_torch(a, option=args.patches, zenith_fix=0. if args.no_zenith_fix else ZENITH_FIX)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            np.save(out + ".tmp.npy", v.astype(np.float32))
            os.replace(out + ".tmp.npy", out)
            done += 1
            print(f"{s} {time.time() - t:.1f}s min={v.min():.4f} max={v.max():.4f}", flush=True)
        print(f"DONE new={done} total={len(stems)}", flush=True)

    elif args.mode == "check":
        for s in stems[:args.n]:
            a = load_input(args.dsm_root, s, args.src, args.dtm_k)[:args.crop, :args.crop]
            t = time.time()
            ref = svf_np(a, option=args.patches)
            t_np = time.time() - t
            t = time.time()
            got = svf_torch(a, option=args.patches)
            t_tc = time.time() - t
            d = np.abs(ref - got)
            print(f"{s} numpy {t_np:.0f}s torch {t_tc:.1f}s max|diff|={d.max():.2e} n>1e-9={(d > 1e-9).sum()}")

    else:
        from PIL import Image
        rows = []
        for s in stems:
            p = os.path.join(args.pred_dir, s + "_svf.npy")
            r = os.path.join(args.ref_dir, s + "_dem_svf_umep.tif")
            if not (os.path.exists(p) and os.path.exists(r)):
                continue
            a = np.load(p).astype(np.float64)
            b = np.array(Image.open(r), dtype=np.float64)
            d = a - b
            rows.append((s, np.abs(d).mean(), np.abs(d).max(), d.mean(), (np.abs(d) > 0.01).mean()))
            print(f"{s} MAE={rows[-1][1]:.4f} max={rows[-1][2]:.4f} bias={rows[-1][3]:+.4f} "
                  f"frac>0.01={rows[-1][4]:.4f}")
        m = np.array([r[1:] for r in rows])
        print(f"COMPARE n={len(rows)} MAE={m[:, 0].mean():.4f} max={m[:, 1].max():.4f} "
              f"bias={m[:, 2].mean():+.4f} frac>0.01={m[:, 3].mean():.4f}")


if __name__ == "__main__":
    main()
