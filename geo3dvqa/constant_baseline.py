"""Constant answer per category on the Geo3DVQA test set, chosen on the training split.

The constants are chosen on the labelled part of the training file only (items whose assistant turn carries
<category>...</category>) and scored on the test set with the official judge:
  region-letter choices                             most frequent letter on train
  hard_ranking                                      most frequent permutation on train
  point choices (sky_visibility, visibility_range)  most frequent option position on train
  height_average                                    the 10 m value with the best train accuracy under the official judge
  hard_pixel                                        the 0.1-step value with the best train accuracy under the official judge
  land_use / landcover_type                         the train answer set with the best train accuracy under the official judge
Writes the per-question results and the constants to $HEIGHTPROG_OUT/geo3dvqa/ (read by geo3dvqa.assemble).

    python -m geo3dvqa.constant_baseline
"""
import collections
import json
import os
import re
import sys

from geo3dvqa import official_scorer as S

TRAIN_FILE = os.path.join(S.DATA, "qas", "svf_large_answers_train_ft_factory.json")
OUT_DIR = os.path.join(S.OUT, "geo3dvqa")

LETTER_CATS = ("sun_exposure", "highest_region", "regional_svf_variability",
               "urban_density", "openness_assessment")
POINT_CATS = ("sky_visibility", "visibility_range")
POINT_RE = re.compile(r"^(Point )?\(\d+(?:\.\d+)?%, \d+(?:\.\d+)?%\)$")


def point_options(text):
    return [l.strip() for l in text.split("\n") if POINT_RE.match(l.strip())]


def load_train_labelled():
    with open(TRAIN_FILE, encoding="utf-8") as f:
        tr = json.load(f)
    out = []
    for x in tr:
        a = x["messages"][1]["content"]
        m = re.match(r"\s*<category>\s*(.*?)\s*</category>\s*(.*)$", a, re.S)
        if not m:
            continue
        q = x["messages"][0]["content"].replace("<image>\n", "")
        out.append({"category": m.group(1), "answer": m.group(2).strip(), "text": q})
    return out


def letter(ans):
    m = re.match(r"Region ([A-Z])", ans)
    return m.group(1) if m else None


def pick_by_judge(cands, rows):
    best, best_acc = None, -1.0
    for c in cands:
        acc = sum(S.score_one(r, c)[0] for r in rows) / len(rows)
        if acc > best_acc:
            best, best_acc = c, acc
    return best, best_acc


def choose_constants(train):
    by = collections.defaultdict(list)
    for r in train:
        by[r["category"]].append(r)
    const = {}
    for cat, rows in by.items():
        if cat in LETTER_CATS:
            cnt = collections.Counter(letter(r["answer"]) for r in rows)
            L, _ = cnt.most_common(1)[0]
            const[cat] = {"rule": "letter", "value": f"Region {L}", "train_counts": dict(cnt)}
        elif cat == "hard_ranking":
            cnt = collections.Counter(r["answer"] for r in rows)
            const[cat] = {"rule": "permutation", "value": cnt.most_common(1)[0][0]}
        elif cat in POINT_CATS:
            cnt = collections.Counter()
            for r in rows:
                opts = point_options(r["text"])
                if r["answer"] in opts:
                    cnt[opts.index(r["answer"])] += 1
            k, _ = cnt.most_common(1)[0]
            const[cat] = {"rule": "position", "value": k, "train_counts": dict(cnt),
                          "train_parsed": sum(cnt.values()), "train_n": len(rows)}
        elif cat == "height_average":
            c, acc = pick_by_judge([f"{v} m" for v in range(0, 410, 10)], rows)
            const[cat] = {"rule": "judge-opt", "value": c, "train_acc": acc}
        elif cat == "hard_pixel":
            c, acc = pick_by_judge([f"{v/10:.1f}" for v in range(0, 11)], rows)
            const[cat] = {"rule": "judge-opt", "value": c, "train_acc": acc}
        elif cat in ("land_use", "landcover_type"):
            cands = [a for a, _ in collections.Counter(r["answer"] for r in rows).most_common(60)]
            c, acc = pick_by_judge(cands, rows)
            const[cat] = {"rule": "judge-opt", "value": c, "train_acc": acc}
        const[cat]["train_labelled_n"] = len(rows)
    return const


def predict(row, const):
    c = const[row["category"]]
    if c["rule"] == "position":
        opts = point_options(row["text"])
        return opts[c["value"]] if len(opts) > c["value"] else ""
    return c["value"]


def main():
    test = S.load_test()
    gt_ok = sum(S.score_one(r, r["answer"])[0] for r in test)
    train = load_train_labelled()
    const = choose_constants(train)
    per_q = []
    for r in test:
        p = predict(r, const)
        ok, fe = S.score_one(r, p)
        per_q.append({"question_id": r["question_id"], "category": r["category"],
                      "pred": p, "correct": ok, "format_error": fe})
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "constant_baseline_perq.jsonl"), "w", encoding="utf-8") as f:
        for x in per_q:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT_DIR, "constant_baseline_constants.json"), "w", encoding="utf-8") as f:
        json.dump(const, f, ensure_ascii=False, indent=1)
    agg = collections.defaultdict(lambda: [0, 0])
    for x in per_q:
        agg[x["category"]][0] += x["correct"]
        agg[x["category"]][1] += 1
        agg["__major__" + S.major_category(x["category"])][0] += x["correct"]
        agg["__major__" + S.major_category(x["category"])][1] += 1
    print(f"GT-as-prediction sanity: {gt_ok}/{len(test)}")
    print(f"train labelled items: {len(train)}")
    for k in sorted(agg):
        c, n = agg[k]
        v = const.get(k, {}).get("value", "")
        print(f"{k:42s} {c:5d}/{n:5d} = {100*c/n:6.2f}   const={v}")
    tot = sum(x["correct"] for x in per_q)
    print(f"{'OVERALL':42s} {tot:5d}/{len(per_q):5d} = {100*tot/len(per_q):6.2f}")


if __name__ == "__main__":
    main()
