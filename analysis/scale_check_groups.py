"""Splits the scale-invariant answers by what their programs read.

Run in $HEIGHTPROG_OUT:  python -m analysis.scale_check_groups

  no_height      score of degree 0 on a type whose defined quantity has no height (cover, built-up, count)
  reads_height   score of degree >= 1: reads heights relative to each other within the tile
  wrong_program  score of degree 0 on a type whose defined quantity needs heights: the program skips that height
For every group: size, distinct programs and accuracy under the five height estimators and on the reference maps.
Writes scale_check/groups.txt.
"""
import ast
import json
import os
import re
import sys
from collections import Counter, defaultdict

from heightprog.scale_check import _deg, scale_check

NO_HEIGHT_TYPES = {"tree_cover", "building_cover", "most_built_up_region", "building_count"}
SENS = ["altimap_v2_x4", "altimap_v2_x3", "altimap_v1_x3", "rs3dada", "hrch_x2"]
RUNS = {
    "CH": {"exec": {s: f"estimators/ch/exec_{s}.jsonl" for s in SENS},
           "score": {s: f"estimators/ch/score_{s}.jsonl" for s in SENS},
           "ref": "altibench_ch/score_reference.jsonl"},
    "FR": {"exec": {s: f"estimators/fr/exec_{s}.jsonl" for s in SENS},
           "score": {s: f"estimators/fr/score_{s}.jsonl" for s in SENS},
           "ref": "altibench_fr/score_reference.jsonl"},
}


def rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def degree(src):
    top = ast.parse(src.strip(), mode="eval").body
    if top.func.id in ("top_classes", "classes_present"):
        return 0
    d = _deg(top.args[0])
    return 0 if d == "cmp" else d


def norm(src):
    """Program text with option names and literal numbers replaced, to count distinct forms."""
    return re.sub(r"\d+(\.\d+)?", "N", src)


out = []
for country, cfg in RUNS.items():
    base = rows(cfg["exec"]["altimap_v2_x4"])
    prog = {r["question_id"]: r["program"] or "" for r in base}
    typ = {r["question_id"]: r["category"] for r in base}
    group = {}
    for q, p in prog.items():
        if scale_check(p) != "INV":
            group[q] = "NOT"
            continue
        k = degree(p)
        group[q] = "reads_height" if k and k >= 1 else ("no_height" if typ[q] in NO_HEIGHT_TYPES else "wrong_program")
    for s in SENS[1:]:
        assert all(prog[r["question_id"]] == (r["program"] or "") for r in rows(cfg["exec"][s])), s
    ok = {s: {r["question_id"]: bool(r["correct"]) for r in rows(cfg["score"][s])} for s in SENS}
    ok["reference"] = {r["question_id"]: bool(r["correct"]) for r in rows(cfg["ref"])} if os.path.exists(cfg["ref"]) else {}
    n = len(prog)
    out.append(f"== AltiBench-{country}: {n} questions ==")
    for g in ("no_height", "reads_height", "wrong_program", "NOT"):
        qs = [q for q in prog if group[q] == g]
        types = Counter(typ[q] for q in qs)
        accs = {s: 100 * sum(ok[s][q] for q in qs) / len(qs) for s in SENS if qs}
        line = "  ".join(f"{s} {a:5.1f}" for s, a in accs.items())
        rng = max(accs.values()) - min(accs.values()) if accs else float("nan")
        ref = 100 * sum(ok["reference"].get(q, False) for q in qs) / len(qs) if qs and ok["reference"] else float("nan")
        out.append(f"{g}: {len(qs)} ({100 * len(qs) / n:.1f}%)  types {dict(sorted(types.items()))}")
        out.append(f"    {line}  | range {rng:.1f} | reference maps {ref:.1f}")
        moved = sum(len({ok[s][q] for s in SENS}) > 1 for q in qs)
        out.append(f"    questions whose correctness changes across estimators: {moved}")
        if g != "NOT":
            forms = Counter((typ[q], norm(prog[q])) for q in qs)
            for (t, f), c in sorted(forms.items(), key=lambda x: (x[0][0], -x[1])):
                out.append(f"      {t:4s} {c:4d}  {f}")
    out.append("")

from street.scenedsl import DEGREE

gl = rows("street/programs.jsonl")
inv = [r for r in gl if r["scale_check"] == "INV"]
reads_depth = sum(bool(re.search(r"\b(%s|clock)\(" % "|".join(DEGREE), r.get("program") or "")) for r in inv)
out.append(f"SpatialRGPT-Bench INV {len(inv)}: programs reading a depth-derived quantity {reads_depth}")
forms = Counter(re.sub(r"R\d", "R", r.get("program") or "") for r in inv)
for f, c in forms.most_common(12):
    out.append(f"  {c:4d}  {f[:160]}")

text = "\n".join(out)
print(text)
open("scale_check/groups.txt", "w", encoding="utf-8", newline="\n").write(text + "\n")
