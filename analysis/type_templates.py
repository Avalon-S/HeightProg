"""Type-given reference of the writer ablation: for each question type, the program that the writer wrote most often on
the AltiBench-CH development set.

    python -m analysis.type_templates --dev_bank dev_ch.jsonl --dev_programs dev_programs.jsonl --out templates.json [--bank test_ch.jsonl --programs_out programs.jsonl] [--test]

--bank writes one program row per question of that file (the template of its type) for the executor. --test prints the
accuracy of the template runs from ablations/type_given/{ch,fr}_score.jsonl (run in $HEIGHTPROG_OUT).
"""
import argparse
import collections
import json
import os

R = "."


def rows(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev_bank", required=True)
    ap.add_argument("--dev_programs", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--check", default="")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--bank", default="", help="question file: write one template program per question")
    ap.add_argument("--programs_out", default="")
    args = ap.parse_args()
    qtype = {r["question_id"]: r["type"] for r in rows(args.dev_bank)}
    count = collections.defaultdict(collections.Counter)
    for r in rows(args.dev_programs):
        count[qtype[r["question_id"]]][r["program"].strip()] += 1
    templates = {t: c.most_common(1)[0][0] for t, c in sorted(count.items(), key=lambda kv: (len(kv[0]), kv[0]))}
    if args.out:
        json.dump(templates, open(args.out, "w", encoding="utf-8"), indent=1)
    if args.check:
        ref = json.load(open(args.check, encoding="utf-8"))
        diff = {t: (templates.get(t), ref.get(t)) for t in set(ref) | set(templates) if templates.get(t) != ref.get(t)}
        print(f"{len(templates)} types; identical to {os.path.basename(args.check)}: {not diff}")
        for t, (a, b) in sorted(diff.items()):
            print(f"  {t}: rebuilt {a!r} | stored {b!r}")
    if args.bank:
        with open(args.programs_out, "w", encoding="utf-8") as f:
            for r in rows(args.bank):
                f.write(json.dumps({"question_id": r["question_id"], "category": r["type"],
                                    "program": templates[r["type"]], "error": "", "rounds": 0, "raw": []},
                                   ensure_ascii=False) + "\n")
    if args.test:
        for c in ("ch", "fr"):
            s = rows(os.path.join(R, "ablations", "type_given", f"{c}_score.jsonl"))
            print(f"{c}: template accuracy {100 * sum(str(r['correct']) == 'True' for r in s) / len(s):.2f} (n = {len(s)})")


if __name__ == "__main__":
    main()
