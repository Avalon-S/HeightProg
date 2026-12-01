"""The image-only AltiBench prompt of baselines.vlm.local_vlm for every question, written to a file so that the
remote sensing and spatial VLMs run in their own environments without this repository.

    python -m baselines.vlm.rs_vlms.prompts --bank questions.jsonl --out prompts.jsonl     ->  {question_id, image, text} per line
"""
import argparse
import json
import os
import sys

from baselines.vlm import local_vlm as V
from heightprog.bank_io import bank_rows

ap = argparse.ArgumentParser()
ap.add_argument("--bank", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()
with open(args.out, "w", encoding="utf-8") as f:
    for r in bank_rows(args.bank):
        q = r["text"].replace(V.FT_SUFFIX, "")
        f.write(json.dumps({"question_id": r["question_id"], "image": r["image"],
                            "text": f"{V.DESC}\n\n**Question:** {q}\n\n{V.TAIL}"}, ensure_ascii=False) + "\n")
print("DONE")
