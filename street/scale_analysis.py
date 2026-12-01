"""Scale analysis of street-level executor outputs (street.executor).

    python -m street.scale_analysis --main exec.jsonl [--scale_free exec_scale_free.jsonl]

(i)   share of the per-frame component in the variance of log(pred / truth) of the distance and size questions:
      one-way random-effects ANOVA (method of moments) over frames, on the raw log ratio and after removing the
      per-category mean;
(ii)  scale-free sensor: per category and per scale-check class, accuracy of --main against --scale_free;
(iii) leave-one-out per-frame scale oracle: in frames with >= 2 distance or size questions, each prediction is
      multiplied by exp(mean over the frame's other such questions of log(truth / pred)); success before and after,
      paired bootstrap over frames (10,000 resamples, seed 0).
"""
import argparse
import collections
import json

import numpy as np

QUANT = ("distance_data", "horizontal_distance_data", "vertical_distance_data", "width_data", "height_data")


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def anova_share(groups):
    """groups: list of arrays. Returns (sigma_b^2, sigma_w^2, share)."""
    groups = [np.asarray(g, float) for g in groups if len(g)]
    k, N = len(groups), sum(len(g) for g in groups)
    grand = np.concatenate(groups).mean()
    ssb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups)
    ssw = sum(((g - g.mean()) ** 2).sum() for g in groups)
    msb, msw = ssb / (k - 1), ssw / (N - k)
    n0 = (N - sum(len(g) ** 2 for g in groups) / N) / (k - 1)
    sb = max(0.0, (msb - msw) / n0)
    return sb, msw, sb / (sb + msw)


def boot_diff(frames, before, after, n=10000):
    keys = sorted(frames)
    a = np.array([sum(after[q] for q in frames[k]) for k in keys], float)
    b = np.array([sum(before[q] for q in frames[k]) for k in keys], float)
    m = np.array([len(frames[k]) for k in keys], float)
    idx = np.random.default_rng(0).integers(0, len(keys), size=(n, len(keys)))
    d = (a[idx].sum(1) - b[idx].sum(1)) / m[idx].sum(1) * 100
    return 100 * (a.sum() - b.sum()) / m.sum(), np.percentile(d, [2.5, 97.5])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True)
    ap.add_argument("--scale_free", default="")
    args = ap.parse_args()
    rows = load(args.main)
    q = [r for r in rows if r["category"] in QUANT and isinstance(r["pred"], (int, float)) and r["pred"] > 0]
    for r in q:
        r["lr"] = float(np.log(r["pred"] / r["gt"]))
    print(f"(i) distance / size questions with a positive prediction: {len(q)} "
          f"(of {sum(r['category'] in QUANT for r in rows)})")
    byf = collections.defaultdict(list)
    for r in q:
        byf[r["image"]].append(r)
    sb, sw, share = anova_share([[r["lr"] for r in g] for g in byf.values()])
    print(f"    raw log ratio: mean {np.mean([r['lr'] for r in q]):+.3f}, frame share {share:.2f} "
          f"(sd between {np.sqrt(sb):.3f}, within {np.sqrt(sw):.3f}, frames {len(byf)})")
    mu = {c: np.mean([r["lr"] for r in q if r["category"] == c]) for c in QUANT}
    sb, sw, share = anova_share([[r["lr"] - mu[r["category"]] for r in g] for g in byf.values()])
    print("    category means " + ", ".join(f"{c.replace('_data', '')} {mu[c]:+.2f}" for c in QUANT))
    print(f"    after removing category means: frame share {share:.2f} (sd between {np.sqrt(sb):.3f}, within {np.sqrt(sw):.3f})")
    multi = {k: g for k, g in byf.items() if len(g) >= 2}
    sb, sw, share = anova_share([[r["lr"] - mu[r["category"]] for r in g] for g in multi.values()])
    print(f"    frames with >= 2 questions only ({len(multi)} frames, {sum(map(len, multi.values()))} q): share {share:.2f}")

    if args.scale_free:
        sf = {r["question_id"]: r for r in load(args.scale_free)}
        print("(ii) scale-free sensor (accuracy main -> scale-free)")
        for check in ("INV", "NOT"):
            ids = [r["question_id"] for r in rows if r["scale_check"] == check and r["question_id"] in sf]
            same = sum(sf[i]["pred"] == r["pred"] for r in rows for i in [r["question_id"]] if i in ids)
            a = 100 * np.mean([r["correct"] for r in rows if r["question_id"] in ids]) if ids else float("nan")
            b = 100 * np.mean([sf[i]["correct"] for i in ids]) if ids else float("nan")
            print(f"    scale check {check}: n {len(ids)}, accuracy {a:.1f} -> {b:.1f}, identical answers {same}/{len(ids)}")
        for c in sorted({r["category"] for r in rows}):
            ids = [r["question_id"] for r in rows if r["category"] == c]
            a = 100 * np.mean([r["correct"] for r in rows if r["category"] == c])
            b = 100 * np.mean([sf[i]["correct"] for i in ids])
            print(f"      {c:26s} {a:5.1f} -> {b:5.1f}")

    print("(iii) leave-one-out per-frame scale oracle")
    before, after, frames = {}, {}, collections.defaultdict(list)
    for k, g in multi.items():
        for r in g:
            others = [o["lr"] for o in g if o is not r]
            p = r["pred"] * np.exp(-np.mean(others))
            before[r["question_id"]] = bool(r["correct"])
            after[r["question_id"]] = bool(0.75 * r["gt"] <= p <= 1.25 * r["gt"])
            frames[k].append(r["question_id"])
    d, ci = boot_diff(frames, before, after)
    print(f"    {len(before)} questions in {len(frames)} frames: success {100 * np.mean(list(before.values())):.1f} -> "
          f"{100 * np.mean(list(after.values())):.1f}, diff {d:+.2f} [{ci[0]:+.2f}, {ci[1]:+.2f}]")
    for c in QUANT:
        ids = [i for i in before if any(r["question_id"] == i and r["category"] == c for r in q)]
        if ids:
            print(f"      {c:26s} n {len(ids):3d}  {100 * np.mean([before[i] for i in ids]):5.1f} -> "
                  f"{100 * np.mean([after[i] for i in ids]):5.1f}")
    print("DONE")


if __name__ == "__main__":
    main()
