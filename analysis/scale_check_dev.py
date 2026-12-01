"""Property test of the scale check on the AltiBench-CH development split: every answer that the check marks INV must stay
the same when the predicted object heights of each tile are multiplied by a random factor in [0.5, 2] (seed 0).

    python -m analysis.scale_check_dev --scale_dir HEIGHTS --out_dir SCALED      (writes the rescaled height maps)
    python -m analysis.scale_check_dev --programs programs.jsonl --original exec_original.jsonl --scaled exec_scaled.jsonl

exec_original and exec_scaled are heightprog.ground_sensor outputs on the original and on the rescaled heights.
"""
import argparse
import glob
import json
import os
import random
import sys

import numpy as np

from heightprog.scale_check import scale_check

ap = argparse.ArgumentParser()
ap.add_argument("--scale_dir", default="")
ap.add_argument("--out_dir", default="")
ap.add_argument("--programs", default="")
ap.add_argument("--original", default="")
ap.add_argument("--scaled", default="")
a = ap.parse_args()

if a.scale_dir:
    rng = random.Random(0)
    files = sorted(glob.glob(os.path.join(a.scale_dir, "*", "*_height.npy")))
    for f in files:
        k = rng.uniform(0.5, 2.0)
        dst = os.path.join(a.out_dir, os.path.relpath(f, a.scale_dir))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        np.save(dst, np.load(f) * k)
    print(f"rescaled {len(files)} height maps into {a.out_dir}")
    sys.exit()

progs = {json.loads(l)["question_id"]: json.loads(l)["program"] for l in open(a.programs, encoding="utf-8")}
o = {json.loads(l)["question_id"]: json.loads(l) for l in open(a.original, encoding="utf-8")}
s = {json.loads(l)["question_id"]: json.loads(l) for l in open(a.scaled, encoding="utf-8")}
key = "pred" if "pred" in next(iter(o.values())) else "answer"
inv = [q for q in o if scale_check(progs.get(q) or "") == "INV"]
changed_inv = [q for q in inv if o[q][key] != s[q][key]]
notq = [q for q in o if q not in set(inv)]
changed_not = [q for q in notq if o[q][key] != s[q][key]]
print(f"INV {len(inv)}: answers changed {len(changed_inv)}; NOT {len(notq)}: answers changed {len(changed_not)}")
for q in changed_inv[:10]:
    print("  INV changed:", q, progs[q], "|", o[q][key], "->", s[q][key])
print("PASS" if not changed_inv else "FAIL")
