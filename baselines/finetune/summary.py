"""Accuracy of baseline outputs, with the answer normalisation that every baseline of the paper goes through.

    python -m baselines.finetune.summary altibench --bank ch test_ch.jsonl --bank fr test_fr.jsonl --pred ch out_ch.jsonl --pred fr out_fr.jsonl [--heightprog ch exec_ch.jsonl --heightprog fr exec_fr.jsonl] [--types]
    python -m baselines.finetune.summary geo3dvqa out.jsonl [more.jsonl ...]

AltiBench: every reply is normalised by baselines.finetune.answer_extraction (answer span, markup, a single option letter)
and baselines.finetune.option_letters (special tokens, bare option letters), then judged by altibench.score. Prints the
accuracy per country and pooled with a 95% bootstrap interval over tiles (10,000 resamples, seed 0) and the format
errors; --types adds the accuracy per question type; --heightprog adds HeightProg minus the baseline, paired over the
same questions (HeightProg's answers are judged as they are).
Geo3DVQA: the answer span of every stored reply is read again by baselines.finetune.answer_extraction and judged by the
official scorer; prints the accuracy over all test questions and per category, and the accuracy of the first
extraction stored by the run.
"""
import argparse
import collections
import json

import numpy as np

from baselines.finetune.answer_extraction import fixer, repair
from evaluate.summary import boot, judged, rows


def altibench(args):
    banks = {c.upper(): p for c, p in args.bank}
    preds = {c.upper(): p for c, p in args.pred}
    ours = {c.upper(): p for c, p in args.heightprog}
    countries = [c for c in banks if c in preds]
    res, types, fe, ref = {}, {}, {}, {}
    for c in countries:
        items = rows(banks[c])
        fix = fixer(banks[c])
        res[c], types[c], fe[c] = judged(items, {r["question_id"]: fix(r) for r in rows(preds[c])}, c)
        if c in ours:
            ref[c] = judged(items, {r["question_id"]: r.get("pred") for r in rows(ours[c])}, c)[0]
    groups = [(c, [c]) for c in countries] + ([("pooled", countries)] if len(countries) > 1 else [])
    print("baseline: " + ", ".join(f"{c} {preds[c]}" for c in countries))
    print(f"{'':8s} {'n':>5s}  {'accuracy':>8s}  95% interval      format errors")
    for name, cs in groups:
        v = {k: x for c in cs for k, x in res[c].items()}
        a, lo, hi = boot(v)
        print(f"{name:8s} {len(v):5d}  {a:8.2f}  [{lo:.2f}, {hi:.2f}]  {sum(fe[c] for c in cs)}")
    if args.types:
        order = list(dict.fromkeys(t for c in countries for t in types[c]))
        print("accuracy per type: " + " / ".join(c for c, _ in groups))
        for t in order:
            cols = []
            for _, cs in groups:
                v = [x for c in cs for x in types[c].get(t, [])]
                cols.append(f"{100 * np.mean(v):6.2f}" if v else f"{'-':>6s}")
            print(f"  {t:28s} " + "  ".join(cols))
    if ref:
        print("HeightProg minus the baseline (paired, bootstrap over tiles)")
        for name, cs in groups:
            if not all(c in ref for c in cs):
                continue
            d = {k: ref[c][k] - res[c][k] for c in cs for k in res[c]}
            a, lo, hi = boot(d)
            print(f"  {name:8s} {a:+.2f} [{lo:+.2f}, {hi:+.2f}]")


def geo3dvqa(args):
    from geo3dvqa import official_scorer as S
    gt = {r["question_id"]: r for r in S.load_test()}
    for path in args.files:
        got = {r["question_id"]: r for r in rows(path)}
        missing = [q for q in gt if q not in got]
        if missing:
            raise SystemExit(f"{path}: {len(missing)} test questions missing")
        ok = {q: bool(S.score_one(gt[q], repair(got[q]))[0]) for q in gt}
        first = 100 * np.mean([str(got[q].get("correct")) == "True" for q in gt])
        print(f"{path}: n={len(gt)} accuracy {100 * np.mean(list(ok.values())):.2f} "
              f"(first extraction {first:.2f})")
        by = collections.defaultdict(list)
        for q, v in ok.items():
            by[gt[q]["category"]].append(v)
        for c in sorted(by):
            print(f"  {c:26s} n={len(by[c]):5d} {100 * np.mean(by[c]):6.2f}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="bench", required=True)
    a = sub.add_parser("altibench")
    a.add_argument("--bank", nargs=2, action="append", required=True, metavar=("COUNTRY", "FILE"))
    a.add_argument("--pred", nargs=2, action="append", required=True, metavar=("COUNTRY", "FILE"))
    a.add_argument("--heightprog", nargs=2, action="append", default=[], metavar=("COUNTRY", "FILE"))
    a.add_argument("--types", action="store_true", help="also the accuracy per question type")
    sub.add_parser("geo3dvqa").add_argument("files", nargs="+")
    args = ap.parse_args()
    {"altibench": altibench, "geo3dvqa": geo3dvqa}[args.bench](args)


if __name__ == "__main__":
    main()
