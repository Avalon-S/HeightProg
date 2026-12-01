"""Answer normalisation for the baselines on AltiBench, after baselines.vlm.answer_extraction, before the scorer.

    python -m baselines.vlm.option_letters IN.jsonl OUT.jsonl      # rewrites the "pred" field, everything else unchanged

Two rewrites, both unambiguous:
  1. model-specific answer wrappers are removed: special tokens of the form <|...|> (GLM-4.5V puts every final answer
     between <|begin_of_box|> and <|end_of_box|>);
  2. a bare option letter, or a sequence of them, becomes the region name the questions ask for:
     "B" -> "Region B", "C, B, A" / "C > B > A" -> "Region C, Region B, Region A".
"""
import json
import re
import sys

WRAP = re.compile(r"<\|[a-z_]+\|>")
LET = re.compile(r"^[\s*]*([A-D])[\s*.)]*$", re.I)
SEQ = re.compile(r"^[\s*]*([A-D])(?:\s*(?:,|>|->|then)\s*([A-D]))(?:\s*(?:,|>|->|then)\s*([A-D]))?[\s*.]*$", re.I)


def fix(p):
    if not isinstance(p, str):
        return p
    p = WRAP.sub("", p).strip()
    m = LET.match(p)
    if m:
        return "Region " + m.group(1).upper()
    m = SEQ.match(p)
    if m:
        return ", ".join("Region " + g.upper() for g in m.groups() if g)
    return p


if __name__ == "__main__":
    rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    n = 0
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        for r in rows:
            q = fix(r.get("pred"))
            n += q != r.get("pred")
            r["pred"] = q
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} rows, {n} predictions rewritten")
