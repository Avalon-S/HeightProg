"""Scale check on the test sets: share and accuracy of the answers marked INV and of the others.

Run in $HEIGHTPROG_OUT:  python -m analysis.scale_check_test

Aerial programs get heightprog.scale_check.scale_check (answer unchanged by any per-tile rescaling of the height
sensor); street-level programs carry the check of street.scenedsl (per-image rescaling of the depth, row key
scale_check). For the five height estimators of the testbed the same split shows which answers move with the sensor.
Writes scale_check/test_summary.txt.
"""
import json
import os
import sys

from heightprog.scale_check import scale_check


def rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def split(items):
    """items: [(scale check, correct)] -> line of coverage and accuracies."""
    inv = [c for k, c in items if k == "INV"]
    rest = [c for k, c in items if k != "INV"]
    acc = lambda v: 100 * sum(v) / len(v) if v else float("nan")
    return (f"n={len(items)}  INV {len(inv)} ({100 * len(inv) / len(items):.1f}%) acc {acc(inv):.1f}  |  "
            f"NOT {len(rest)} acc {acc(rest):.1f}  |  all {acc([c for _, c in items]):.1f}")


def aerial(exec_path, score_path=None):
    ex = rows(exec_path)
    ok = {r["question_id"]: bool(r["correct"]) for r in rows(score_path)} if score_path else \
        {r["question_id"]: bool(r["correct"]) for r in ex}
    return [(scale_check(r.get("program") or ""), ok[r["question_id"]]) for r in ex if r["question_id"] in ok]


out = []
for name, ex, sc in [("AltiBench-CH", "altibench_ch/exec.jsonl", "altibench_ch/score.jsonl"),
                     ("AltiBench-FR", "altibench_fr/exec.jsonl", "altibench_fr/score.jsonl"),
                     ("Geo3DVQA (10 program categories)", "geo3dvqa/exec.jsonl", None)]:
    if os.path.exists(ex) and (sc is None or os.path.exists(sc)):
        out.append(f"{name}: " + split(aerial(ex, sc)))
gl = rows("street/exec.jsonl")
out.append("SpatialRGPT-Bench: " + split([(r["scale_check"], bool(r["correct"])) for r in gl]))
out.append("AltiBench-CH, the same programs with five height estimators:")
for s in ("altimap_v2_x4", "altimap_v2_x3", "altimap_v1_x3", "rs3dada", "hrch_x2"):
    ex, sc = f"estimators/ch/exec_{s}.jsonl", f"estimators/ch/score_{s}.jsonl"
    if os.path.exists(ex):
        out.append(f"  {s:14s} " + split(aerial(ex, sc)))
print("\n".join(out))
os.makedirs("scale_check", exist_ok=True)
open("scale_check/test_summary.txt", "w").write("\n".join(out) + "\n")
print("DONE")
