"""Paired, tile-clustered bootstrap of an accuracy difference (10,000 resamples, seed 0).

    python -m analysis.paired_bootstrap A.jsonl B.jsonl [--types t1,t2]

Both files are altibench.score outputs (question_id, type, tile, correct); questions are resampled by tile. Executor
outputs of Geo3DVQA and of the street level (category, image) work as well, resampled by image. Prints the accuracies
of A and B and A - B with its 95% interval.
"""
import argparse
import collections
import json

import numpy as np


def load(path):
    with open(path, encoding="utf-8") as f:
        return {r["question_id"]: r for r in map(json.loads, filter(str.strip, f))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--types", default="")
    ap.add_argument("--n", type=int, default=10000)
    args = ap.parse_args()
    A, B = load(args.a), load(args.b)
    ids = sorted(set(A) & set(B))
    if args.types:
        keep = set(args.types.split(","))
        ids = [q for q in ids if (A[q].get("type") or A[q].get("category")) in keep]
    groups = collections.defaultdict(list)
    for q in ids:
        groups[A[q].get("tile") or A[q]["image"]].append(q)
    keys = sorted(groups)
    da = np.array([sum(A[q]["correct"] for q in groups[k]) for k in keys], float)
    db = np.array([sum(B[q]["correct"] for q in groups[k]) for k in keys], float)
    nq = np.array([len(groups[k]) for k in keys], float)
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(keys), size=(args.n, len(keys)))
    diff = (da[idx].sum(1) - db[idx].sum(1)) / nq[idx].sum(1) * 100
    acc_a, acc_b = da.sum() / nq.sum() * 100, db.sum() / nq.sum() * 100
    lo, hi = np.percentile(diff, [2.5, 97.5])
    print(f"n_q={int(nq.sum())} n_tile={len(keys)}  A={acc_a:.2f}  B={acc_b:.2f}  "
          f"A-B={acc_a - acc_b:+.2f} [{lo:+.2f}, {hi:+.2f}]")


if __name__ == "__main__":
    main()
