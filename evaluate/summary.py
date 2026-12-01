"""AltiBench summary of one system: accuracy per country and pooled with a 95% bootstrap interval over tiles, accuracy
per question type, and the paired difference to a second system.

    python -m evaluate.summary --bank ch test_ch.jsonl --bank fr test_fr.jsonl --pred ch exec_ch.jsonl --pred fr exec_fr.jsonl [--against ch other_ch.jsonl --against fr other_fr.jsonl]

--pred and --against take prediction files with question_id and the answer in --field (default "pred"), or "const"
for the constant answers of altibench.score --const. Answers are read and judged by altibench.score. The bootstrap
resamples tiles (10,000 resamples, seed 0); pooled results resample the tiles of both countries together.
"""
import argparse
import collections
import json

import numpy as np

from altibench.score import correct, parse


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def constant(items):
    med = {t: float(np.median([it["value"] for it in items if it["type"] == t and it["answer_form"] == "number"]))
           for t in {it["type"] for it in items if it["answer_form"] == "number"}}
    return {it["question_id"]: (str(med[it["type"]]) if it["answer_form"] == "number" else it["choices"][0])
            for it in items}


def predictions(path, items, field):
    if path == "const":
        return constant(items)
    return {r["question_id"]: r.get(field) for r in rows(path)}


def judged(items, preds, country):
    """{(country:question_id, country:tile): 1.0 or 0.0}, {question type: [correct]}, number of format errors."""
    res, by_type, fe = {}, collections.defaultdict(list), 0
    for it in items:
        p = parse(it, preds.get(it["question_id"]))
        ok = float(correct(it, p))
        fe += p is None
        res[(f"{country}:{it['question_id']}", f"{country}:{it['tile']}")] = ok
        by_type[it["type"]].append(ok)
    return res, by_type, fe


def boot(values, n=10000, seed=0):
    """Mean of values (keyed by (question, tile)) in percent with a 95% interval from a bootstrap over tiles."""
    keys = sorted(values)
    tiles = sorted({t for _, t in keys})
    ix = {t: i for i, t in enumerate(tiles)}
    s, m = np.zeros(len(tiles)), np.zeros(len(tiles))
    for k in keys:
        s[ix[k[1]]] += values[k]
        m[ix[k[1]]] += 1
    idx = np.random.default_rng(seed).integers(0, len(tiles), (n, len(tiles)))
    bs = s[idx].sum(1) / m[idx].sum(1) * 100
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return 100 * s.sum() / m.sum(), lo, hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", nargs=2, action="append", required=True, metavar=("COUNTRY", "FILE"))
    ap.add_argument("--pred", nargs=2, action="append", required=True, metavar=("COUNTRY", "FILE"))
    ap.add_argument("--against", nargs=2, action="append", default=[], metavar=("COUNTRY", "FILE"))
    ap.add_argument("--field", default="pred")
    ap.add_argument("--no_types", action="store_true", help="skip the accuracy per question type")
    args = ap.parse_args()
    banks = {c.upper(): rows(p) for c, p in args.bank}
    preds = {c.upper(): p for c, p in args.pred}
    against = {c.upper(): p for c, p in args.against}
    countries = [c for c in banks if c in preds]
    res, types, fe, ref = {}, {}, {}, {}
    for c in countries:
        res[c], types[c], fe[c] = judged(banks[c], predictions(preds[c], banks[c], args.field), c)
        if c in against:
            ref[c] = judged(banks[c], predictions(against[c], banks[c], args.field), c)[0]
    groups = [(c, [c]) for c in countries] + ([("pooled", countries)] if len(countries) > 1 else [])
    print("system: " + ", ".join(f"{c} {preds[c]}" for c in countries))
    print(f"{'':8s} {'n':>5s}  {'accuracy':>8s}  95% interval      format errors")
    for name, cs in groups:
        v = {k: x for c in cs for k, x in res[c].items()}
        a, lo, hi = boot(v)
        print(f"{name:8s} {len(v):5d}  {a:8.2f}  [{lo:.2f}, {hi:.2f}]  {sum(fe[c] for c in cs)}")
    if not args.no_types:
        order = list(dict.fromkeys(t for c in countries for t in types[c]))
        print("accuracy per type: " + " / ".join(c for c, _ in groups))
        for t in order:
            cols = []
            for _, cs in groups:
                v = [x for c in cs for x in types[c].get(t, [])]
                cols.append(f"{100 * np.mean(v):6.2f}" if v else f"{'-':>6s}")
            print(f"  {t:28s} " + "  ".join(cols))
    if ref:
        print("paired difference, this system minus " + ", ".join(f"{c} {against[c]}" for c in ref))
        for name, cs in groups:
            if not all(c in ref for c in cs):
                continue
            d = {k: res[c][k] - ref[c][k] for c in cs for k in res[c]}
            a, lo, hi = boot(d)
            print(f"  {name:8s} {a:+.2f} [{lo:+.2f}, {hi:+.2f}]")


if __name__ == "__main__":
    main()
