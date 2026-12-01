"""Geo3DVQA scores of stored VLM outputs with the official judge and with a lenient reading of region and point choices.

    python -m baselines.vlm.geo3dvqa_rescore out.jsonl [more.jsonl ...]

Before the official judge, a prediction that starts with "Region X" followed by ':', '[', a space or nothing is cut to
"Region X" (an ordering "Region B, Region A, ..." is left alone), and one that starts with "Point (x%, y%)" is cut to
that point; nothing else changes. Prints, per file, the official and the lenient accuracy over all its questions and
per category, with format errors.
"""
import collections
import json
import os
import re
import sys

from geo3dvqa import data as A
from geo3dvqa import official_scorer as S

REGION = re.compile(r"^\s*(Region\s+[A-D])(?=$|[\s:\[])", re.I)
POINT = re.compile(r"^\s*(Point\s*\(\s*-?[\d.]+%\s*,\s*-?[\d.]+%\s*\))", re.I)


def lenient(pred):
    m = REGION.match(pred or "")
    if m:
        return " ".join(m.group(1).split()).title()
    m = POINT.match(pred or "")
    return m.group(1) if m else pred


def main():
    rows = {r["question_id"]: r for r in A.load_rows("test")}
    for path in sys.argv[1:]:
        agg = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
        for l in open(path, encoding="utf-8"):
            x = json.loads(l)
            r = rows[x["question_id"]]
            ok, fe = S.score_one(r, x["pred"])
            ok2, fe2 = S.score_one(r, lenient(x["pred"]))
            a = agg[r["category"]]
            a[0] += 1
            a[1] += ok
            a[2] += fe
            a[3] += ok2
            a[4] += fe2
        tot = [sum(v[i] for v in agg.values()) for i in range(5)]
        print(f"{path}: n={tot[0]} official {100 * tot[1] / tot[0]:.2f} (format_err {tot[2]})  "
              f"lenient {100 * tot[3] / tot[0]:.2f} (format_err {tot[4]})")
        for c, (n, k, fe, k2, fe2) in sorted(agg.items()):
            print(f"  {c:26s} n={n:5d} official {100 * k / n:6.2f} fe={fe:4d}  lenient {100 * k2 / n:6.2f} fe={fe2:4d}")


if __name__ == "__main__":
    main()
