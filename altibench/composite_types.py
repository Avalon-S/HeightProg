"""Questions of the four composite types, which no prompt, metric note or development question contains, from the same
reference layers, region sampler and margins as altibench.generate.

  largest_tree_volume          pick_max  sum of object height over tree pixels       top >= 1.25 x second
  building_minus_tree_cover    pick_max  building share minus tree share             gap >= 0.10
  building_tree_height_ratio   pick_max  mean building height / mean tree height     top >= 1.25 x second,
                                                                                     both covers >= 10%
  order_by_svf_minus_slope     ordering  mean SVF - 0.02 x mean slope (degrees)      neighbours >= 0.05

One question per type and tile, at most --cap per type (0 = every tile), tiles in manifest order; seeds
(3000 + type, tile), so a capped file is a prefix of the full one. Question ids are ch_composite_0000, ... and, with
--fr_bridges (the French tiles), fr_composite_0000, ...

    python -m altibench.composite_types --root TILES_CH --tlm SWISSTLM3D_SHP --cap 0 --out composite_types_ch.jsonl
    python -m altibench.composite_types --root TILES_FR --tlm unused --fr_bridges --cap 0 --out composite_types_fr.jsonl
"""
import argparse
import collections
import json
import os
import sys

import numpy as np

from altibench import generate as G

PH = {
    "largest_tree_volume": ["Which of the regions below holds the largest total volume of tree canopy?",
                            "Among these regions, which one contains the greatest volume of trees?"],
    "building_minus_tree_cover": ["Which region is the most built-up rather than green, i.e. has the largest building share minus tree share?",
                                  "Identify the region where building cover exceeds tree cover by the widest margin."],
    "building_tree_height_ratio": ["In which region are the buildings tallest relative to the trees around them?",
                                   "Which region has the highest ratio of mean building height to mean tree height?"],
    "order_by_svf_minus_slope": ["Rank the regions by how open their sky is once steep ground is penalised, from best to worst.",
                                 "Order the regions from best to worst by sky openness with a penalty for slope."],
}
G.DEFS.update({
    "largest_tree_volume": "the tree volume of a region is the canopy height above the ground summed over all tree area inside the region (trees are vegetation taller than 2.5 m).",
    "building_minus_tree_cover": "the score of a region is the share of its area covered by building roofs minus the share covered by tree canopy.",
    "building_tree_height_ratio": "the score of a region is the average roof height of its buildings above the ground divided by the average canopy height of its trees above the ground.",
    "order_by_svf_minus_slope": "the score of a region is its average sky view factor minus 0.02 times the average slope of its bare ground in degrees; rank from the highest score to the lowest.",
})
CAP = 25


class ComposeBank(G.Bank):
    def gen_largest_tree_volume(self, c):
        return self.choose(c, "largest_tree_volume", 4, lambda r: G.rsum(c.S["ndT"], r), self.top_gap(None, ratio=1.25), np.argmax)

    def gen_building_minus_tree_cover(self, c):
        return self.choose(c, "building_minus_tree_cover", 4, lambda r: c.mean("B", r) - c.mean("tree", r), self.top_gap(0.10), np.argmax,
                           lambda r: c.clean(r, "U"))

    def gen_building_tree_height_ratio(self, c):
        def ratio(r):
            b, t = G.rsum(c.S["B"], r), G.rsum(c.S["tree"], r)
            return (G.rsum(c.S["ndB"], r) / b) / (G.rsum(c.S["ndT"], r) / t) if b and t else 0.0

        def ok(r):
            return c.clean(r, "U") and c.mean("B", r) >= 0.10 and c.mean("tree", r) >= 0.10
        return self.choose(c, "building_tree_height_ratio", 4, ratio, self.top_gap(None, ratio=1.25), np.argmax, ok)

    def gen_order_by_svf_minus_slope(self, c):
        def ok(v):
            s = sorted(v, reverse=True)
            return s[0] - s[1] >= 0.05 and s[1] - s[2] >= 0.05
        return self.choose(c, "order_by_svf_minus_slope", 3, lambda r: c.mean("svf", r) - 0.02 * c.mean("slope", r), ok, None,
                           lambda r: c.mean("water", r) <= G.MAX_WATER, order=True, margin=G.SVF_MARGIN)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--tlm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cap", type=int, default=CAP, help="questions per type; 0 = one per type on every tile")
    ap.add_argument("--fr_bridges", action="store_true",
                    help="French tiles: bridge masks from BD TOPO rasters <stem>_bridge.npy, as altibench.fr.generate does")
    args = ap.parse_args()
    cap = args.cap or 10 ** 9
    if args.fr_bridges:
        G.bridge_masks = lambda _tlm, cells: {
            k: np.load(os.path.join(args.root, k[0], f"{k[1]}_{k[2]}_bridge.npy")) for k in cells}
    man = [json.loads(l) for l in open(os.path.join(args.root, "manifest.jsonl")) if l.strip()]
    cells = [(r["area"], *map(int, r["cell"].split("-"))) for r in man if r["kept"]]
    fps = {(r["area"], *map(int, r["cell"].split("-"))): r["footprints"]
           for r in map(json.loads, open(os.path.join(args.root, "tlm_buildings.jsonl")))}
    codes = json.load(open(os.path.join(args.root, "tlm_lc_codes.json")))
    bridges = G.bridge_masks(args.tlm, cells)
    bank = ComposeBank(PH)
    n = collections.Counter()
    for ci, key in enumerate(cells):
        if all(n[t] >= cap for t in PH):
            break
        c = G.Cell(args.root, *key, fps[key], codes, bridges[key])
        for ti, t in enumerate(PH):
            if n[t] >= cap:
                continue
            bank.seed(3000 + ti, ci)
            before = len(bank.items)
            getattr(bank, "gen_" + t.lower())(c)
            n[t] += len(bank.items) > before
    for i, it in enumerate(bank.items):
        it["question_id"] = f"{'fr' if args.fr_bridges else 'ch'}_composite_{i:04d}"
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for it in bank.items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    print("items per type:", dict(n), "total", len(bank.items))
    print("DONE")


if __name__ == "__main__":
    main()
