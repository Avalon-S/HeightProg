"""Pooled (AltiBench-CH + FR) paired differences between GeoDSL and the free program forms written by DeepSeek-V4.1-Flash,
and the programs that still fail after two repairs. Bootstrap over tiles (10,000 resamples, seed 0) as
analysis.paired_bootstrap; ids and tiles are prefixed with the country before pooling.

Run in $HEIGHTPROG_OUT:  python -m baselines.visual_programs.program_forms_pooled     (writes visual_programs/program_forms_pooled.txt)
"""
import collections
import json

import numpy as np


def load(path, tag):
    out = {}
    for line in open(path, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[f"{tag}:{r['question_id']}"] = (f"{tag}:{r.get('tile') or r['image']}", bool(r["correct"]))
    return out


def paired(A, B, n=10000):
    ids = sorted(set(A) & set(B))
    groups = collections.defaultdict(list)
    for q in ids:
        groups[A[q][0]].append(q)
    keys = sorted(groups)
    da = np.array([sum(A[q][1] for q in groups[k]) for k in keys], float)
    db = np.array([sum(B[q][1] for q in groups[k]) for k in keys], float)
    nq = np.array([len(groups[k]) for k in keys], float)
    idx = np.random.default_rng(0).integers(0, len(keys), size=(n, len(keys)))
    diff = (da[idx].sum(1) - db[idx].sum(1)) / nq[idx].sum(1) * 100
    a, b = da.sum() / nq.sum() * 100, db.sum() / nq.sum() * 100
    lo, hi = np.percentile(diff, [2.5, 97.5])
    return f"n_q={int(nq.sum())} n_tile={len(keys)}  A={a:.2f}  B={b:.2f}  A-B={a - b:+.2f} [{lo:+.2f}, {hi:+.2f}]"


REF = {"HeightProg (GeoDSL, Qwen3-4B)": {"ch": "altibench_ch/score.jsonl", "fr": "altibench_fr/score.jsonl"},
       "GeoDSL, DeepSeek-V4.1-Flash": {"ch": "ablations/writers/ch_score_deepseek-v4.1-flash.jsonl",
                                       "fr": "ablations/writers/fr_score_deepseek-v4.1-flash.jsonl"}}
lines = []
for form, name in (("vipergpt", "ViperGPT-style"), ("visprog", "VisProg-style")):
    B = {}
    for c in ("ch", "fr"):
        B.update(load(f"visual_programs/altibench_{c}/{form}_deepseek-v4.1-flash_exec.jsonl", c))
        prog = [json.loads(l) for l in open(f"visual_programs/altibench_{c}/{form}_deepseek-v4.1-flash_programs.jsonl", encoding="utf-8") if l.strip()]
        lines.append(f"{name} {c}: programs still failing after two repairs {sum(1 for p in prog if p.get('error'))} / {len(prog)}")
    for ref, paths in REF.items():
        A = {}
        for c in ("ch", "fr"):
            A.update(load(paths[c], c))
        lines.append(f"pooled: {ref} minus {name}, DeepSeek-V4.1-Flash: {paired(A, B)}")
text = "\n".join(lines)
print(text)
open("visual_programs/program_forms_pooled.txt", "w", encoding="utf-8", newline="\n").write(text + "\n")
