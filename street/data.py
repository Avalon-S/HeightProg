"""SpatialRGPT-Bench to bench.jsonl, with a frame-level development / test split and parsed ground truth.

    python -m street.data --json SpatialRGPT-Bench_v1.json --out bench.jsonl [--parquet_dir PARQUET --img_dir IMAGES]

Split: frames (image_info.file_path) sorted and shuffled with random.Random(0); the first 172 frames form the
development split. Ground truth:
  quantitative distances / sizes -> metres (the one number and unit in the answer)
  direction                      -> clock hour 1..12
  qualitative *_predicate        -> "Yes" / "No" from the answer's opening words
  qualitative *_choice           -> "Region [k]", the region the answer names
With --parquet_dir the images are written to --img_dir.
"""
import argparse
import collections
import io
import json
import os
import random
import re

N_DEV_FRAMES = 172
UNIT = {"meters": 1.0, "meter": 1.0, "centimeters": 0.01, "inches": 0.0254, "inch": 0.0254, "feet": 0.3048,
        "foot": 0.3048}
NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(meters|meter|centimeters|inches|inch|feet|foot)\b")
CLOCK = re.compile(r"(\d{1,2})\s*o['’]?\s*clock", re.I)
YES = ("yes", "correct", "indeed", "that is true", "true", "right", "affirmative", "sure", "certainly")
NO = ("no", "incorrect", "actually", "in fact", "that is false", "false", "not ", "wrong", "nope")
REG = re.compile(r"Region \[(\d)\]")


def parse_gt(cat, typ, ans):
    if typ == "quantitative":
        if cat == "direction":
            m = CLOCK.findall(ans)
            return int(m[0]) if len(set(m)) == 1 else None
        m = NUM.findall(ans)
        return float(m[0][0]) * UNIT[m[0][1]] if len(m) == 1 else None
    a = ans.strip().lower()
    if cat.endswith("_predicate"):
        y, n = a.startswith(YES), a.startswith(NO)
        return ("Yes" if y else "No") if y != n else None
    regs = REG.findall(ans)
    return f"Region [{regs[0]}]" if len(set(regs)) == 1 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--parquet_dir", default="")
    ap.add_argument("--img_dir", default="")
    args = ap.parse_args()
    d = json.load(open(args.json, encoding="utf-8"))
    frames = sorted({r["image_info"]["file_path"] for r in d})
    random.Random(0).shuffle(frames)
    dev = set(frames[:N_DEV_FRAMES])
    rows, bad = [], []
    for r in d:
        qi, ii = r["qa_info"], r["image_info"]
        ans = r["conversations"][1]["value"]
        gt = parse_gt(qi["category"], qi["type"], ans)
        if gt is None:
            bad.append((r["id"], qi["category"], ans))
        rows.append({"question_id": r["id"], "frame": ii["file_path"], "dataset": ii["dataset"],
                     "split": "dev" if ii["file_path"] in dev else "test", "type": qi["type"],
                     "category": qi["category"], "classes": qi.get("class"), "text": r["text_q"], "answer": ans,
                     "gt": gt, "bbox": r["bbox"], "rle": r["rle"], "hw": [ii["height"], ii["width"]]})
    with open(args.out, "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    c = collections.Counter((x["split"], x["type"]) for x in rows)
    print("questions", len(rows), dict(c), "frames", len(frames), "dev frames", len(dev))
    print("unparsed ground truth:", len(bad))
    for b in bad[:20]:
        print("  ", b)
    if args.parquet_dir:
        import hashlib
        import pyarrow.parquet as pq
        os.makedirs(args.img_dir, exist_ok=True)
        frame_of = {x["question_id"]: x["frame"] for x in rows}
        md5 = collections.defaultdict(set)
        n = 0
        for fn in sorted(os.listdir(args.parquet_dir)):
            t = pq.read_table(os.path.join(args.parquet_dir, fn), columns=["id", "image"]).to_pylist()
            for x in t:
                b = x["image"]["bytes"]
                with open(os.path.join(args.img_dir, x["id"] + ".png"), "wb") as f:
                    f.write(b)
                md5[frame_of[x["id"]]].add(hashlib.md5(b).hexdigest())
                n += 1
        print("images written", n, "frames with >1 distinct image:", sum(len(v) > 1 for v in md5.values()))
    print("DONE")


if __name__ == "__main__":
    main()
