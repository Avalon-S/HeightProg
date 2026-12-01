"""Runs the writer and the executor on an AltiBench question file instead of the Geo3DVQA questions.

    python -m heightprog.bank_io gen  --bank questions.jsonl --out programs.jsonl [writer options]
    python -m heightprog.bank_io exec --bank questions.jsonl --programs programs.jsonl --tiles TILES --out exec.jsonl [executor options]

Only the input and output hooks change: the questions come from the file, the category filter is its question types,
and the Geo3DVQA scorer is switched off (AltiBench answers are scored by altibench.score). For exec, --tiles is the
tile folder (<area>/<x>_<y>_{rgb.jp2,dem.tif}). heightprog.run calls this module with the AltiBench GeoDSL.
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
    mode, argv = sys.argv[1], sys.argv[2:]
    rows = bank_rows(pop_flag(argv, "--bank"))
    types = ",".join(sorted({r["type"] for r in rows}))
    A.load_rows = lambda split: [dict(r) for r in rows]
    if mode == "gen":
        from heightprog import writer as P
        sys.argv = ["writer.py", "--split", "test", "--cats", types] + argv
        P.main()
    elif mode == "exec":
        from heightprog import executor as E
        E.S.score_one = lambda row, pred: (False, False)
        sys.argv = ["executor.py", "test", "--cats", types] + argv
        E.main()
    else:
        raise SystemExit(f"unknown mode {mode}")


if __name__ == "__main__":
    main()
