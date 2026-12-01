"""Image-only VLMs with vLLM on an AltiBench question file: baselines.finetune.local_vlm with the questions of the file.

    python -m baselines.finetune.altibench_image --bank questions.jsonl --input image --tiles TILES --out out.jsonl [local_vlm options]

Only the input and output hooks change: the questions come from the file, the category filter is its question types,
and the Geo3DVQA judge is switched off (AltiBench answers are scored by baselines.finetune.summary). --tiles is the
tile folder (<area>/<x>_<y>_rgb.jp2). Prompt, decoding and the first answer extraction are those of
baselines.finetune.local_vlm.
"""
import json
import os
import sys

from geo3dvqa import data as A


def bank_rows(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    for r in rows:
        r["category"] = r["type"]
    return rows


def pop_flag(argv, name):
    i = argv.index(name)
    val = argv[i + 1]
    del argv[i:i + 2]
    return val


def main():
    argv = sys.argv[1:]
    rows = bank_rows(pop_flag(argv, "--bank"))
    types = ",".join(sorted({r["type"] for r in rows}))
    A.load_rows = lambda split: [dict(r) for r in rows]
    from baselines.finetune import local_vlm as V
    V.S.score_one = lambda row, pred: (False, False)
    sys.argv = ["local_vlm.py", "--split", "test", "--cats", types] + argv
    V.main()


if __name__ == "__main__":
    main()
