"""VLMs that read HeightProg's measurements on AltiBench: the measurement text of every question and the VLM run.

    python -m baselines.vlm.altibench_measurements measurements --bank questions.jsonl --tiles TILES --svf_dir S [--height_dir H --seg_dir P] --out measurements.jsonl
    python -m baselines.vlm.altibench_measurements vlm --bank questions.jsonl --measurements measurements.jsonl --svf_dir S --input measurements --tiles TILES --out out.jsonl [local_vlm options]

`measurements` builds the tile layers exactly as the executor does (heightprog.composite_metrics.load_tile and
heightprog.executor.add_layers, OpenEarthMap land cover, surface prior 70 m) and writes, per question, the value of a
fixed set of GeoDSL expressions (heightprog.geodsl), stored under the JSON key "facts" (the measurement file read by
every baseline that reads measurements):
  region  mean SVF, mean object height, building share, tree share, number of buildings (count), tallest building
          (object_max), mean building height, mean tree height, mean ground elevation, mean slope
  point   SVF, object height, on a building / on trees / neither, ground elevation
  pair    clearance(1.6), the sight-line value of the line-of-sight programs (eye height 1.6 m)
The same set is given for every question type. Without --height_dir / --seg_dir the inputs are the reference layers.
With the GLO-30 ground use baselines.vlm.measurements_text. `vlm` puts the stored text before the question;
prompt, decoding and the first answer extraction are those of baselines.vlm.local_vlm.
"""
import argparse
import ast
import json
import os
import sys

from geo3dvqa import data as A
from heightprog.bank_io import bank_rows, pop_flag

REGION = (("mean SVF", "mean(SVF, o)", "{:.3f}"),
          ("mean object height", "mean(OBJECT_HEIGHT, o)", "{:.1f} m"),
          ("building share", "100 * mean(BUILDING, o)", "{:.1f}%"),
          ("tree share", "100 * mean(TREE, o)", "{:.1f}%"),
          ("number of buildings", "count(BUILDING, o)", "{:.0f}"),
          ("tallest building", "object_max(OBJECT_HEIGHT, BUILDING, o)", "{:.1f} m"),
          ("mean building height", "masked_mean(OBJECT_HEIGHT, BUILDING, o)", "{:.1f} m"),
          ("mean tree height", "masked_mean(OBJECT_HEIGHT, TREE, o)", "{:.1f} m"),
          ("mean ground elevation", "mean(GROUND, o)", "{:.1f} m above sea level"),
          ("mean ground slope", "mean(SLOPE, o)", "{:.1f} degrees"))
POINT = (("SVF", "at(SVF, o)", "{:.3f}"),
         ("object height", "at(OBJECT_HEIGHT, o)", "{:.1f} m"),
         ("ground elevation", "at(GROUND, o)", "{:.1f} m above sea level"))
EYE = 1.6
PREDICTED_GROUND = "a constant prior, the predicted maps have no terrain"


def measurements_main(argv):
    from heightprog import geodsl as G
    sys.modules["heightprog.geodsl_base"] = G
    from heightprog import composite_metrics as C
    from heightprog import executor as E
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", required=True)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--svf_dir", required=True)
    ap.add_argument("--height_dir", default="")
    ap.add_argument("--seg_dir", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    args.surface_prior = 70.0
    src = "predicted" if args.height_dir else "reference"
    ground = (PREDICTED_GROUND if args.height_dir
              else "estimated from the reference DSM")

    def ev(expr, t, o, cache):
        return G._eval(ast.parse(expr, mode="eval").body, t, o, cache)

    def measurements(row, t, cache):
        ctx = G.options_of(row["text"])
        parts = []

        def region(lab, o):
            v = {name: ev(e, t, o, cache) for name, e, _ in REGION}
            s = [f"{name} {fmt.format(v[name])}" for name, _, fmt in REGION]
            if v["building share"] == 0:
                s = [x for x in s if not x.startswith(("tallest building", "mean building height"))]
            if v["tree share"] == 0:
                s = [x for x in s if not x.startswith("mean tree height")]
            parts.append(f"{lab}: " + ", ".join(s))

        def point(lab, o):
            s = [f"{name} {fmt.format(ev(e, t, o, cache))}" for name, e, fmt in POINT]
            on = ("on a building" if ev("at(BUILDING, o)", t, o, cache) > 0.5 else
                  "on trees" if ev("at(TREE, o)", t, o, cache) > 0.5 else "neither on a building nor on trees")
            parts.append(f"{lab}: " + ", ".join(s[:2] + [on] + s[2:]))

        if ctx[0] == "regions":
            for k, box in ctx[1]:
                region(f"Region {k}", G.Opt("region", "", box=box))
        elif ctx[0] == "target":
            region("The region", G.Opt("region", "", box=ctx[1], size=ctx[2], mode="center" if ctx[2] else "edges"))
        elif ctx[0] == "points":
            for lab, x, y in ctx[1]:
                point(lab, G.Opt("point", lab, x=x, y=y))
        elif ctx[0] == "tpoint":
            x, y = ctx[1]
            point(f"Point ({x:g}%, {y:g}%)", G.Opt("point", "", x=x, y=y))
        elif ctx[0] == "pair":
            for x, y in ctx[1]:
                point(f"Point ({x:g}%, {y:g}%)", G.Opt("point", "", x=x, y=y))
            c = ev(f"clearance({EYE})", {**t, "_pair": ctx[1]}, None, cache)
            parts.append(f"Sight line between the two points with eyes {EYE} m above the ground: the surface rises "
                         f"at most {c:.1f} m above it (a positive value means the line is blocked)")
        if not parts:
            return ""
        return (f"Measured on {src} height, building, tree and sky view factor maps (ground elevation is {ground}): "
                + "; ".join(parts) + ".")

    rows = sorted(bank_rows(args.bank), key=lambda r: r["image"])
    cur, t, cache = None, None, None
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            if r["image"] != cur:
                cur, t, cache = r["image"], E.add_layers(C.load_tile(r, args), r, args), {}
            f.write(json.dumps({"question_id": r["question_id"], "type": r["type"], "facts": measurements(r, t, cache)},
                               ensure_ascii=False) + "\n")
    print(f"DONE {len(rows)} -> {args.out}")


def vlm_main(argv):
    rows = bank_rows(pop_flag(argv, "--bank"))
    with open(pop_flag(argv, "--measurements"), encoding="utf-8") as f:
        stored = {r["question_id"]: r["facts"] for r in map(json.loads, filter(str.strip, f))}
    assert set(stored) == {r["question_id"] for r in rows}, "measurement file does not match the question file"
    types = ",".join(sorted({r["type"] for r in rows}))
    A.load_rows = lambda split: [dict(r) for r in rows]
    from baselines.vlm import local_vlm as V
    V.S.score_one = lambda row, pred: (False, False)
    V.svf_measurements = lambda row, svf: stored[row["question_id"]]
    sys.argv = ["local_vlm.py", "--split", "test", "--cats", types] + argv
    V.main()


if __name__ == "__main__":
    {"measurements": measurements_main, "vlm": vlm_main}[sys.argv[1]](sys.argv[2:])
