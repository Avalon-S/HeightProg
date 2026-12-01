"""Heights-only measurement text: the text of baselines.vlm.measurements_text reduced to heights in metres.

    python -m baselines.vlm.heights_only --measurements measurements.jsonl --out heights.jsonl

Kept per region: mean object height, tallest building, mean building height, mean tree height and mean ground
elevation; per point: object height and ground elevation. Sky view, shares, counts, slope, the class under a point and
the sight-line clearance are removed, so a reader has to derive them itself.
"""
import argparse
import json
import re

KEEP_REGION = ("mean object height", "tallest building", "mean building height", "mean tree height",
               "mean ground elevation")
KEEP_POINT = ("object height", "ground elevation")
HEAD = re.compile(r"^Measured on (\w+) height, building, tree and sky view factor maps \(ground elevation is ([^)]*)\): ")


def reduce(text):
    m = HEAD.match(text)
    if not m:
        return text
    body = text[m.end():].rstrip(".")
    out = []
    for part in body.split("; "):
        if part.startswith("Sight line"):
            continue
        lab, _, vals = part.partition(": ")
        items = vals.split(", ")
        keep = KEEP_POINT if lab.startswith("Point") else KEEP_REGION
        items = [x for x in items if x.startswith(keep)]
        out.append(f"{lab}: " + ", ".join(items))
    return (f"Heights measured on {m.group(1)} height maps (ground elevation is {m.group(2)}): "
            + "; ".join(out) + ".")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    n = 0
    with open(a.out, "w", encoding="utf-8") as f:
        for l in open(a.measurements, encoding="utf-8"):
            if not l.strip():
                continue
            r = json.loads(l)
            r["facts"] = reduce(r["facts"])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    print(f"{n} rows -> {a.out}")


if __name__ == "__main__":
    main()
