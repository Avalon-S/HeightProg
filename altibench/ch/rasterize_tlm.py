"""swissTLM3D building footprints and land cover rasterised onto the 1 m grid of every kept AltiBench-CH tile.

    python -m altibench.ch.rasterize_tlm --root TILES --tlm SWISSTLM3D_SHP

Tile x-y (km) covers x * 1000 .. x * 1000 + 1000 m east and y * 1000 .. y * 1000 + 1000 m north, row 0 at the north
edge (swisstopo tile naming). A pixel belongs to a polygon when its centre lies inside it under the even-odd rule, so
inner rings stay holes. Writes
  <area>/<x>_<y>_tlm.npz  bld int32: 0 = none, i = footprint i-1 of the tile's line in tlm_buildings.jsonl
                          (a later footprint overwrites an earlier one; overlaps are counted)
                          lc uint8: 0 = not mapped, else a code of tlm_lc_codes.json
                          bld_spans, lc_spans int32 (k, 4): (footprint index i / land-cover code, row, first column,
                          end column) runs of every polygon before any overwrite; footprints overlap a lot (stepped
                          buildings have one footprint per level), so rules that need single buildings start from these
  tlm_buildings.jsonl     per tile: OBJEKTART, UUID, REVISION_J, full footprint area and pixels in the tile
  tlm_lc_codes.json       land-cover OBJEKTART -> code
All TLM classes are kept; which of them count as buildings, forest or water is part of the answer rules. Then prints an
alignment check (Gebaeude footprints against objects above 2.5 m) and writes two overlay crops (tlm_check_<area>.png).
"""
import argparse
import json
import os

import numpy as np
import shapefile
from PIL import Image

N_PX = 1000
SHIFT = 3
OBJ_M = 2.5


def record_bboxes(stem):
    """(n, 4) xmin, ymin, xmax, ymax of every record, read straight from the .shp at the .shx offsets
    (NaN for null shapes), so that a cell only reads the records that can reach it."""
    off = np.fromfile(stem + ".shx", dtype=">i4")[25:].reshape(-1, 2)[:, 0].astype(np.int64) * 2
    shp = np.memmap(stem + ".shp", dtype=np.uint8, mode="r")
    out = np.full((len(off), 4), np.nan)
    for a in range(0, len(off), 200000):
        o = off[a:a + 200000]
        typ = shp[(o + 8)[:, None] + np.arange(4)].view("<i4")[:, 0]
        box = shp[(o + 12)[:, None] + np.arange(32)].view("<f8")
        out[a:a + len(o)][typ != 0] = box[typ != 0]
    return out


def polygon_area(shape):
    """Net area in m^2 (shapefile outer rings are clockwise, holes counter-clockwise)."""
    p = np.asarray(shape.points, dtype=np.float64)[:, :2]
    starts = list(shape.parts) + [len(p)]
    s = 0.0
    for a, b in zip(starts[:-1], starts[1:]):
        x, y = p[a:b, 0] - p[a, 0], p[a:b, 1] - p[a, 1]
        s += 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    return abs(s)


def spans(shape, x0, y1):
    """(k, 3) runs (row, first col, end col) of the pixels whose centres lie inside the polygon."""
    p = np.asarray(shape.points, dtype=np.float64)[:, :2]
    u, v = p[:, 0] - x0, y1 - p[:, 1]
    starts = list(shape.parts) + [len(p)]
    a = np.concatenate([np.arange(s, e) for s, e in zip(starts[:-1], starts[1:])])
    b = np.concatenate([np.roll(np.arange(s, e), -1) for s, e in zip(starts[:-1], starts[1:])])
    ua, va, ub, vb = u[a], v[a], u[b], v[b]
    keep = (np.maximum(va, vb) > 0) & (np.minimum(va, vb) < N_PX)
    ua, va, ub, vb = ua[keep], va[keep], ub[keep], vb[keep]
    if not len(ua):
        return np.zeros((0, 3), np.int64)
    r0 = max(int(np.floor(min(va.min(), vb.min()) - 0.5)), 0)
    r1 = min(int(np.ceil(max(va.max(), vb.max()) - 0.5)) + 1, N_PX)
    out = [np.zeros((0, 3), np.int64)]
    for c0 in range(r0, r1, 64):
        yc = np.arange(c0, min(c0 + 64, r1)) + 0.5
        ri, ei = np.nonzero((va[None] <= yc[:, None]) != (vb[None] <= yc[:, None]))
        x = ua[ei] + (yc[ri] - va[ei]) * (ub[ei] - ua[ei]) / (vb[ei] - va[ei])
        o = np.lexsort((x, ri))
        ri, x = ri[o], x[o]
        cs = np.clip(np.ceil(x[0::2] - 0.5), 0, N_PX).astype(np.int64)
        ce = np.clip(np.ceil(x[1::2] - 0.5), 0, N_PX).astype(np.int64)
        k = ce > cs
        out.append(np.stack([ri[0::2][k] + c0, cs[k], ce[k]], 1))
    return np.concatenate(out)


def edge(m):
    e = np.zeros_like(m)
    e[1:-1, 1:-1] = m[1:-1, 1:-1] & ~(m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:])
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--tlm", required=True)
    args = ap.parse_args()
    man = [json.loads(l) for l in open(os.path.join(args.root, "manifest.jsonl")) if l.strip()]
    cells = [(r["area"], *map(int, r["cell"].split("-"))) for r in man if r["kept"]]
    bld = {c: np.zeros((N_PX, N_PX), np.int32) for c in cells}
    lc = {c: np.zeros((N_PX, N_PX), np.uint8) for c in cells}
    meta = {c: [] for c in cells}
    runs = {c: {"bld": [np.zeros((0, 4), np.int32)], "lc": [np.zeros((0, 4), np.int32)]} for c in cells}
    over = {c: {"bld": 0, "lc": 0} for c in cells}
    codes = {}
    for layer, kind in (("GEBAEUDE_FOOTPRINT", "bld"), ("BODENBEDECKUNG", "lc")):
        for side in ("OST", "WEST"):
            stem = os.path.join(args.tlm, f"swissTLM3D_TLM_{layer}_{side}")
            box = record_bboxes(stem)
            rd = shapefile.Reader(stem, encodingErrors="replace")
            n_hit = 0
            for c in cells:
                x0, y0 = c[1] * 1000, c[2] * 1000
                hit = np.nonzero((box[:, 2] > x0) & (box[:, 0] < x0 + N_PX) & (box[:, 3] > y0) & (box[:, 1] < y0 + N_PX))[0]
                for i in hit:
                    shape = rd.shape(int(i))
                    sp = spans(shape, x0, y0 + N_PX)
                    if not len(sp):
                        continue
                    n_hit += 1
                    rec = rd.record(int(i))
                    if kind == "bld":
                        meta[c].append({"objektart": rec["OBJEKTART"], "uuid": rec["UUID"], "revision_j": rec["REVISION_J"],
                                        "area_m2": round(polygon_area(shape), 1), "px_in_cell": int((sp[:, 2] - sp[:, 1]).sum())})
                        val, img = len(meta[c]), bld[c]
                    else:
                        val, img = codes.setdefault(rec["OBJEKTART"], len(codes) + 1), lc[c]
                    runs[c][kind].append(np.hstack([np.full((len(sp), 1), val), sp]).astype(np.int32))
                    for r, s, t in sp:
                        over[c][kind] += int(np.count_nonzero(img[r, s:t]))
                        img[r, s:t] = val
            print(f"{layer}_{side}: {len(box)} records, {n_hit} reach a cell", flush=True)
    with open(os.path.join(args.root, "tlm_lc_codes.json"), "w") as f:
        json.dump(codes, f, indent=1)
    with open(os.path.join(args.root, "tlm_buildings.jsonl"), "w") as f:
        for c in cells:
            np.savez_compressed(os.path.join(args.root, c[0], f"{c[1]}_{c[2]}_tlm.npz"), bld=bld[c], lc=lc[c],
                                bld_spans=np.concatenate(runs[c]["bld"]), lc_spans=np.concatenate(runs[c]["lc"]))
            f.write(json.dumps({"area": c[0], "cell": f"{c[1]}-{c[2]}", "footprints": meta[c]}, ensure_ascii=False) + "\n")

    S, wald = SHIFT, codes.get("Wald", -1)
    pool_hit, pool_n, share0, best, shown = np.zeros((2 * S + 1,) * 2), np.zeros((2 * S + 1,) * 2), [], [], set()
    for c in cells:
        stem = os.path.join(args.root, c[0], f"{c[1]}_{c[2]}")
        nd = np.load(stem + "_dsm.npy") - np.load(stem + "_dtm.npy")
        obj, ok = nd > OBJ_M, np.isfinite(nd)
        geb = np.array([False] + [m["objektart"] == "Gebaeude" for m in meta[c]])[bld[c]]
        hit, n = np.zeros((2 * S + 1,) * 2), np.zeros((2 * S + 1,) * 2)
        for dy in range(-S, S + 1):
            for dx in range(-S, S + 1):
                g = geb[S + dy:N_PX - S + dy, S + dx:N_PX - S + dx] & ok[S:-S, S:-S]
                hit[dy + S, dx + S], n[dy + S, dx + S] = (g & obj[S:-S, S:-S]).sum(), g.sum()
        pool_hit, pool_n = pool_hit + hit, pool_n + n
        sh = hit / np.maximum(n, 1)
        by, bx = np.unravel_index(np.argmax(sh), sh.shape)
        share0.append(sh[S, S])
        best.append((int(by) - S, int(bx) - S))
        w = (lc[c] == wald) & ok
        print(json.dumps({"area": c[0], "cell": f"{c[1]}-{c[2]}", "n_gebaeude": int(sum(m["objektart"] == "Gebaeude" for m in meta[c])),
                          "geb_px": int(geb.sum()), "share_obj_in_geb": round(float(sh[S, S]), 3), "best_shift": best[-1],
                          "share_obj_in_wald": round(float(obj[w].mean()), 3) if w.any() else None,
                          "wald_px": int(w.sum()), "overlap_px": over[c]}), flush=True)
        if c[0] in ("zurich", "davos") and c[0] not in shown:
            shown.add(c[0])
            rgb = np.array(Image.open(stem + "_rgb.jp2"))
            rgb[edge(geb)] = (255, 0, 0)
            rgb[edge(lc[c] == wald)] = (0, 255, 0)
            Image.fromarray(rgb[300:700, 300:700]).resize((800, 800), Image.NEAREST).save(
                os.path.join(args.root, f"tlm_check_{c[0]}.png"))
    pool = pool_hit / np.maximum(pool_n, 1)
    pb = np.unravel_index(np.argmax(pool), pool.shape)
    med = float(np.median(share0))
    pooled_best = (int(pb[0]) - S, int(pb[1]) - S)
    print(f"median share_obj_in_geb {med:.3f}; pooled best shift {pooled_best} "
          f"(share {pool.max():.3f} vs {pool[S, S]:.3f} at 0,0); cells with best shift 0,0: {best.count((0, 0))}/{len(best)}")
    print("ALIGN", "PASS" if med >= 0.8 and pooled_best == (0, 0) else "FAIL")
    print("DONE")


if __name__ == "__main__":
    main()
