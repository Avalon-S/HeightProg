"""Reference land cover per AltiBench tile, in the GeoNRW layout that the executor reads (<x>_<y>_seg.tif).

    python -m altibench.reference_layers --root TILES --tlm SWISSTLM3D_SHP

10 = buildings (the generator's building mask), 1 = trees (its tree mask), 2 = water, 0 = everything else. Grass and
farmland are not in the reference layers, so the NATURE layer covers trees and water only.
"""
import argparse
import json
import os

import numpy as np
import tifffile

from altibench.generate import WATER, Cell, bridge_masks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--tlm", required=True)
    args = ap.parse_args()
    man = [json.loads(l) for l in open(os.path.join(args.root, "manifest.jsonl")) if l.strip()]
    cells = [(r["area"], *map(int, r["cell"].split("-"))) for r in man if r["kept"]]
    fps = {(r["area"], *map(int, r["cell"].split("-"))): r["footprints"]
           for r in map(json.loads, open(os.path.join(args.root, "tlm_buildings.jsonl")))}
    codes = json.load(open(os.path.join(args.root, "tlm_lc_codes.json")))
    water_codes = [codes[w] for w in WATER if w in codes]
    bridges = bridge_masks(args.tlm, cells)
    for key in cells:
        c = Cell(args.root, *key, fps[key], codes, bridges[key])
        stem = os.path.join(args.root, key[0], f"{key[1]}_{key[2]}")
        seg = np.zeros(c.B.shape, np.uint8)
        seg[c.tree] = 1
        for code, r, a, b in np.load(stem + "_tlm.npz")["lc_spans"]:
            if code in water_codes:
                seg[r, a:b] = 2
        seg[c.B] = 10
        tifffile.imwrite(stem + "_seg.tif", seg)
    print(f"DONE n={len(cells)}")


if __name__ == "__main__":
    main()
