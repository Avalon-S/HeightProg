"""Scores the replies of the remote sensing and spatial VLMs: baselines.vlm.local_vlm.extract on each reply, then
baselines.vlm.option_letters.fix and altibench.score.

    python -m baselines.vlm.rs_vlms.score --bank questions.jsonl --raw replies.jsonl --out score.jsonl

Writes the predictions next to --out (<out>_pred.jsonl, with the replies; baselines.vlm.summary reads this file)
and prints the scorer's summary line.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from baselines.vlm import local_vlm as V
from baselines.vlm.option_letters import fix

ap = argparse.ArgumentParser()
ap.add_argument("--bank", required=True)
ap.add_argument("--raw", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()
raw = {x["question_id"]: x["raw"] for x in map(json.loads, open(args.raw, encoding="utf-8"))}
pred_path = args.out.replace(".jsonl", "_pred.jsonl")
with open(pred_path, "w", encoding="utf-8") as f:
    for r in map(json.loads, open(args.bank, encoding="utf-8")):
        q = r["question_id"]
        f.write(json.dumps({"question_id": q, "raw": raw.get(q, ""), "pred": fix(V.extract(raw.get(q, "")))},
                           ensure_ascii=False) + "\n")
out = subprocess.run([sys.executable, "-m", "altibench.score", "--bank", args.bank, "--pred", pred_path,
                      "--out", args.out], capture_output=True, text=True).stdout
print(next((l for l in out.splitlines() if l.startswith("n=")), out[-300:]), f"| replies {len(raw)}")
