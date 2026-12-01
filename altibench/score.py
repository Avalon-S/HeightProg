"""AltiBench scorer: answers of any system against the exact values of a question file.

    python -m altibench.score --bank questions.jsonl --pred exec.jsonl [--field pred] [--out score.jsonl]
    python -m altibench.score --bank questions.jsonl --const            (constant answers, see below)

Per answer form:
  number    first number in the prediction; correct if |p - v| <= max(abs, rel * |v|) (the question's tolerance)
  choose    "Region X" / "Point (x%, y%)" read from the start of the prediction (a copied option line such as
            "Region A: [xmin=...]" counts as "Region A"), then exact
  ordering  the sequence of "Region X" names, compared as a whole
  yes_no    the first word (yes / no)
Missing or unreadable predictions are wrong and counted as format errors. Prints the accuracy over all questions with a
95% bootstrap interval over tiles (10,000 resamples, seed 0), the mean over types and the accuracy per type.
--const: choices, orderings and yes / no take the first listed option (positions are balanced, so this is the chance
level); numbers take the per-type median of the file's own answers.
"""
import argparse
import collections
import json
import re

import numpy as np

NUM = re.compile(r"-?\d+(?:\.\d+)?")
REGION = re.compile(r"^\s*(Region\s+[A-D])(?=$|[\s:\[])", re.I)
POINT = re.compile(r"^\s*(?:Point\s*)?\(\s*(-?[\d.]+)%?\s*,\s*(-?[\d.]+)%?\s*\)", re.I)


def parse(it, pred):
    """Normalised prediction, or None when it cannot be read."""
    pred = "" if pred is None else str(pred).strip()
    if not pred:
        return None
    f = it["answer_form"]
    if f == "number":
        m = NUM.search(pred.replace(",", ""))
        return float(m.group()) if m else None
    if f == "choose":
        m = REGION.match(pred)
        if m:
            return " ".join(m.group(1).split()).title()
        m = POINT.match(pred)
        if m:
            return f"Point ({float(m.group(1)):.1f}%, {float(m.group(2)):.1f}%)"
        return None
    if f == "ordering":
        seq = re.findall(r"Region\s+([A-C])\b", pred, re.I)
        return ", ".join(f"Region {s.upper()}" for s in seq) if seq else None
    w = pred.split()[0].strip(".,:;!").lower()
    return {"yes": "Yes", "no": "No"}.get(w)


def correct(it, p):
    if p is None:
        return False
    if it["answer_form"] == "number":
        tol = it["tolerance"] or {}
        return abs(p - it["value"]) <= max(tol.get("abs", 0.0), tol.get("rel", 0.0) * abs(it["value"]))
    return p == it["answer"]


def boot(items, ok, n=10000, seed=0):
    cells = sorted({it["tile"] for it in items})
    idx = {c: [i for i, it in enumerate(items) if it["tile"] == c] for c in cells}
    k = np.array([sum(ok[i] for i in idx[c]) for c in cells], float)
    m = np.array([len(idx[c]) for c in cells], float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(cells), (n, len(cells)))
    acc = k[pick].sum(1) / m[pick].sum(1)
    return 100 * np.percentile(acc, 2.5), 100 * np.percentile(acc, 97.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", required=True)
    ap.add_argument("--pred", default="")
    ap.add_argument("--field", default="pred")
    ap.add_argument("--const", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    items = [json.loads(l) for l in open(args.bank, encoding="utf-8") if l.strip()]
    if args.const:
        med = {t: float(np.median([it["value"] for it in items if it["type"] == t and it["answer_form"] == "number"]))
               for t in {it["type"] for it in items if it["answer_form"] == "number"}}
        preds = {it["question_id"]: (str(med[it["type"]]) if it["answer_form"] == "number" else it["choices"][0])
                 for it in items}
    else:
        preds = {}
        for l in open(args.pred, encoding="utf-8"):
            if l.strip():
                x = json.loads(l)
                preds[x["question_id"]] = x.get(args.field)
    ok, fe, rows = [], [], []
    for it in items:
        p = parse(it, preds.get(it["question_id"]))
        ok.append(correct(it, p))
        fe.append(p is None)
        rows.append({"question_id": it["question_id"], "type": it["type"], "tile": it["tile"],
                     "parsed": p, "correct": ok[-1], "format_error": fe[-1]})
    by = collections.defaultdict(list)
    for it, o, e in zip(items, ok, fe):
        by[it["type"]].append((o, e))
    lo, hi = boot(items, ok)
    print(f"n={len(items)} acc={100 * np.mean(ok):.2f} [{lo:.2f}, {hi:.2f}] format_err={sum(fe)} "
          f"type_mean={np.mean([100 * np.mean([o for o, _ in v]) for v in by.values()]):.2f}")
    for t in sorted(by, key=lambda s: (len(s), s)):
        v = by[t]
        print(f"  {t:4s} {sum(o for o, _ in v):4d}/{len(v):4d} = {100 * np.mean([o for o, _ in v]):6.2f}  "
              f"format_err={sum(e for _, e in v)}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
