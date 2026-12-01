"""HeightProg on all 12 Geo3DVQA categories: GeoDSL execution for 10 categories and the training-split constants of
geo3dvqa.constant_baseline for land_use and landcover_type.

    python -m geo3dvqa.assemble exec.jsonl [--name HeightProg] [--out assembled.jsonl]

Prints the accuracy with a 95% bootstrap interval over images (10,000 resamples, seed 0), the paired difference to the
constant baseline and the accuracy per category.
"""
import argparse
import collections
import json
import os
import sys

import numpy as np

from geo3dvqa import official_scorer as S

R = os.path.join(S.OUT, "geo3dvqa")
CONST_CATS = ("land_use", "landcover_type")


def load(p):
    with open(p, encoding="utf-8") as f:
        return {json.loads(l)["question_id"]: json.loads(l) for l in f if l.strip()}


def boot(a, b, img, ids, n=10000):
    g = collections.defaultdict(list)
    for q in ids:
        g[img[q]].append(q)
    keys = sorted(g)
    da = np.array([sum(bool(a[q]["correct"]) for q in g[k]) for k in keys], float)
    db = np.array([sum(bool(b[q]["correct"]) for q in g[k]) for k in keys], float)
    nq = np.array([len(g[k]) for k in keys], float)
    idx = np.random.default_rng(0).integers(0, len(keys), size=(n, len(keys)))
    d = (da[idx].sum(1) - db[idx].sum(1)) / nq[idx].sum(1) * 100
    acc = da[idx].sum(1) / nq[idx].sum(1) * 100
    return ((da.sum() - db.sum()) / nq.sum() * 100, np.percentile(d, 2.5), np.percentile(d, 97.5),
            np.percentile(acc, 2.5), np.percentile(acc, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exec")
    ap.add_argument("--name", default="system")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    test = S.load_test()
    img = {r["question_id"]: r["image"] for r in test}
    const = load(os.path.join(R, "constant_baseline_perq.jsonl"))
    ex = load(args.exec)
    sysm = {}
    for r in test:
        q = r["question_id"]
        src = const if r["category"] in CONST_CATS else ex
        if q not in src:
            raise SystemExit(f"missing {q} ({r['category']}) in {'constant' if src is const else args.exec}")
        sysm[q] = {"question_id": q, "category": r["category"], "image": r["image"], "pred": src[q]["pred"],
                   "correct": bool(src[q]["correct"]), "source": "constant" if src is const else "program"}
    for subset, ids in (("all 333", sorted(sysm)),):
        acc = 100 * np.mean([sysm[q]["correct"] for q in ids])
        _, _, _, lo, hi = boot(sysm, const, img, ids)
        dc = boot(sysm, const, img, ids)
        print(f"[{subset}] {args.name}: overall {acc:.2f} [{lo:.2f}, {hi:.2f}]  n_q={len(ids)}  "
              f"vs constant {dc[0]:+.2f} [{dc[1]:+.2f}, {dc[2]:+.2f}]")
        per = collections.defaultdict(list)
        for q in ids:
            per[sysm[q]["category"]].append(sysm[q]["correct"])
        print("   " + "  ".join(f"{c}={100 * np.mean(v):.2f}" for c, v in sorted(per.items())))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for q in sorted(sysm):
                f.write(json.dumps(sysm[q], ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
