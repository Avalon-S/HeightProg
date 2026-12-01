"""Checks of the HeightProg programs and of the agreement proxy for choosing a height estimator.

Run in $HEIGHTPROG_OUT:  python -m analysis.program_checks

  1. Largest building volume: do the regions of each question have the same size?
  2. Program variety: per type, the number of distinct programs on the test sets and the share of the most frequent.
  3. Types where the reference maps do not help (mean tree height, tallest building, line of sight): the programs used
     and their accuracy.
  4. Choosing a height estimator from k tiles with reference maps: probability that the agreement with the
     reference-map answers on k random test tiles picks the estimator with the best accuracy (10,000 draws, seed 0).
"""
import collections
import json
import random

BANK = {"CH": "altibench_ch/bank.jsonl", "FR": "altibench_fr/bank.jsonl"}
DEV_BANK = {"CH": None, "FR": "altibench_fr/dev_bank.jsonl"}
EXEC = {"CH": "altibench_ch/exec.jsonl", "FR": "altibench_fr/exec.jsonl"}
REF = {"CH": "altibench_ch/exec_reference.jsonl", "FR": "altibench_fr/exec_reference.jsonl"}
SCORE = {"CH": "altibench_ch/score.jsonl", "FR": "altibench_fr/score.jsonl"}
SENS = {"CH": "estimators/ch", "FR": "estimators/fr"}
EST = ["altimap_v2_x4", "altimap_v2_x3", "altimap_v1_x3", "rs3dada", "hrch_x2"]


def rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


bank = {c: {r["question_id"]: r for r in rows(p)} for c, p in BANK.items()}

print("== 1. Largest building volume: region sizes within a question")
for c in BANK:
    qs = [r for r in bank[c].values() if r["type"] == "largest_building_volume"]
    same = sum(len({v[2] for v in r["meta"]["regions_px"].values()}) == 1 for r in qs)
    print(f"  {c}: {same} / {len(qs)} questions have regions of one size")

print("\n== 2. Program variety per type (test sets)")
ex = {c: rows(EXEC[c]) for c in BANK}
for t in sorted({r["category"] for c in ex for r in ex[c]}, key=lambda s: (len(s), s)):
    progs = collections.Counter(r["program"] for c in ex for r in ex[c] if r["category"] == t)
    n = sum(progs.values())
    top, k = progs.most_common(1)[0]
    print(f"  {t:4s} n={n:4d} distinct={len(progs):3d} modal share={100 * k / n:5.1f}%  modal: {top[:90]}")

print("\n== 3. Types where reference maps do not help: programs and accuracy split")
ref = {c: {r["question_id"]: r for r in rows(REF[c])} for c in BANK}
sc = {c: {r["question_id"]: bool(r["correct"]) for r in rows(SCORE[c])} for c in BANK}
for t in ("mean_tree_height", "tallest_building", "line_of_sight"):
    by = collections.defaultdict(lambda: [0, 0, 0])
    for c in BANK:
        for r in ex[c]:
            if r["category"] != t:
                continue
            g = ref[c].get(r["question_id"], {})
            b = by[r["program"]]
            b[0] += 1
            b[1] += sc[c][r["question_id"]]
            b[2] += str(g.get("pred")) == str(bank[c][r["question_id"]]["answer"]) or bool(g.get("correct"))
    print(f"  {t}:")
    for prog, (n, okp, okg) in sorted(by.items(), key=lambda x: -x[1][0])[:4]:
        print(f"    n={n:4d} pred-maps correct {okp:4d}  |  {prog[:110]}")

print("\n== 4. Picking the best height estimator from k tiles (agreement with reference-map answers)")
rng = random.Random(0)
for c in BANK:
    refx = {r["question_id"]: str(r.get("pred")) for r in rows(REF[c])}
    agree = {}
    acc = {}
    for e in EST:
        E = rows(f"{SENS[c]}/exec_{e}.jsonl")
        S = {r["question_id"]: bool(r["correct"]) for r in rows(f"{SENS[c]}/score_{e}.jsonl")}
        acc[e] = sum(S.values()) / len(S)
        for r in E:
            if r["question_id"] in refx:
                tile = bank[c][r["question_id"]]["tile"]
                agree.setdefault(e, collections.defaultdict(lambda: [0, 0]))
                a = agree[e][tile]
                a[0] += str(r.get("pred")) == refx[r["question_id"]]
                a[1] += 1
    best = max(acc, key=acc.get)
    tiles = sorted(agree[best])
    line = []
    for k in (1, 3, 5, 10, 20):
        hit = 0
        for _ in range(10000):
            pick = rng.sample(tiles, k)
            score = {e: sum(agree[e][t][0] for t in pick) / max(1, sum(agree[e][t][1] for t in pick)) for e in EST}
            hit += max(score, key=score.get) == best
        line.append(f"k={k}: {100 * hit / 10000:.1f}%")
    print(f"  {c} (best by accuracy: {best}): " + ", ".join(line))
print("DONE")
