"""Executes SceneDSL programs on the region points of the sensor and scores them.

    python -m street.executor --bench bench.jsonl --programs programs.jsonl --cache DEPTH --out exec.jsonl [--conv frame=camera,...] [--scale_free MEDIAN_DEPTH]

--scale_free MEDIAN_DEPTH multiplies every frame's points by MEDIAN_DEPTH / (the frame's median depth): a sensor that knows the shape of
the scene but not its scale. Scoring follows SpatialRGPT-Bench: distances and sizes are correct within [0.75, 1.25]
times the truth, clock directions within one hour, qualitative answers exact. Prints the accuracy over all questions,
over the qualitative and the quantitative ones and per category; each output row carries its frame as image.
"""
import argparse
import collections
import json
import os
import sys

import numpy as np

from street import scenedsl as D


def correct(cat, typ, gt, pred):
    if pred is None or pred == "":
        return False
    if typ == "quantitative":
        if cat == "direction":
            try:
                d = abs(int(pred) - int(gt)) % 12
            except (TypeError, ValueError):
                return False
            return min(d, 12 - d) <= 1
        try:
            p = float(pred)
        except (TypeError, ValueError):
            return False
        return 0.75 * gt <= p <= 1.25 * gt
    return str(pred) == gt


def summary(rows, key="correct"):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["category"]].append(r[key])
    qual = [r[key] for r in rows if r["qtype"] == "qualitative"]
    quan = [r[key] for r in rows if r["qtype"] == "quantitative"]
    out = {"all": 100 * np.mean([r[key] for r in rows]), "qualitative": 100 * np.mean(qual) if qual else float("nan"),
           "quantitative": 100 * np.mean(quan) if quan else float("nan")}
    out.update({c: 100 * np.mean(v) for c, v in sorted(by.items())})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--programs", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--conv", default="")
    ap.add_argument("--scale_free", type=float, default=0.0)
    args = ap.parse_args()
    for kv in filter(None, args.conv.split(",")):
        k, v = kv.split("=")
        assert v in D.CONV_CHOICES[k], kv
        D.CONV[k] = v
    progs = {x["question_id"]: x for x in map(json.loads, filter(str.strip, open(args.programs, encoding="utf-8")))}
    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8") if l.strip()]
    rows = [r for r in rows if r["question_id"] in progs]
    out = []
    for r in rows:
        p = progs[r["question_id"]]
        pred, err = None, p.get("error", "")
        if not err:
            z = np.load(os.path.join(args.cache, r["question_id"] + ".npz"))
            up = z["up"] if np.all(np.isfinite(z["up"])) else None
            k = args.scale_free / float(z["med_depth"]) if args.scale_free else 1.0
            try:
                regs = [D.Region(D.to_frame(z[f"r{i}"] * k, up)) for i in range(len(r["rle"]))]
                pred = D.execute(p["program"], regs)
            except D.ProgramError as e:
                err = str(e)
        ok = correct(r["category"], r["type"], r["gt"], pred)
        rel = abs(float(pred) - r["gt"]) / r["gt"] if (ok is not None and r["type"] == "quantitative"
                                                       and r["category"] != "direction" and isinstance(pred, float)) else None
        out.append({"question_id": r["question_id"], "image": r["frame"], "type": r["category"], "category": r["category"],
                    "qtype": r["type"], "dataset": r["dataset"], "split": r["split"], "gt": r["gt"], "pred": pred,
                    "correct": bool(ok), "abs_rel": rel, "scale_check": p.get("scale_check", ""), "error": err})
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for x in out:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    s = summary(out)
    ar = [x["abs_rel"] for x in out if x["abs_rel"] is not None]
    print(f"conv={D.CONV} scale_free={args.scale_free} n={len(out)} errors={sum(bool(x['error']) for x in out)}")
    print("  " + "  ".join(f"{k} {v:.1f}" for k, v in s.items()))
    print(f"  AbsRel {np.mean(ar):.3f} (n={len(ar)})")
    print("DONE")


if __name__ == "__main__":
    main()
