"""How much the height sensor underestimates mean tree height.

Run in $HEIGHTPROG_OUT after scripts/ablation_type_given.sh:  python -m analysis.tree_height_ratio

For every mean-tree-height question of both AltiBench test sets, the type's template program (the most frequent
development program) on the predicted maps against the reference value. Ratio = predicted / reference, overall and by
reference height band; the prediction is rounded to the type's 1 m step, as answered.
"""
import json
import re
import statistics as st

BANK = {"ch": "altibench_ch/bank.jsonl", "fr": "altibench_fr/bank.jsonl"}


def rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


pairs = []
for c, b in BANK.items():
    bank = {r["question_id"]: r for r in rows(b)}
    for r in rows(f"ablations/type_given/{c}_exec.jsonl"):
        q = bank[r["question_id"]]
        if q["type"] != "mean_tree_height":
            continue
        m = re.search(r"-?\d+(?:\.\d+)?", r.get("pred") or "")
        if m:
            pairs.append((q["value"], float(m.group())))
ratio = [p / v for v, p in pairs]
out = [f"mean tree height, both test sets: n={len(pairs)}  median predicted/reference {st.median(ratio):.3f}  "
       f"quartiles {', '.join(f'{x:.3f}' for x in st.quantiles(ratio, n=4))}"]
for lo, hi in ((0, 10), (10, 15), (15, 20), (20, 100)):
    s = [p / v for v, p in pairs if lo <= v < hi]
    out.append(f"  reference {lo:>2}-{hi:<3} m: n={len(s):3d}  median ratio {st.median(s):.2f}")
text = "\n".join(out)
print(text)
open("ablations/type_given/tree_height_ratio.txt", "w", encoding="utf-8", newline="\n").write(text + "\n")
