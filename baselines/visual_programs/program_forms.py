"""Do the program forms compute the defined quantity? For every AltiBench test question the reference is the type's most
frequent development program (scripts/ablation_type_given.sh) executed on the same predicted maps. Per system: runs (an
answer and no error), same answer as the reference (same option, ordering, yes / no, or a number within one rounding
step of the type), correct; and the accuracy of the answers that equal or differ from the reference.

Run in $HEIGHTPROG_OUT:  python -m baselines.visual_programs.program_forms     (writes visual_programs/program_forms.txt)
"""
import json
import re

STEP = {"mean_building_height": 1, "tallest_building": 1, "mean_tree_height": 1, "tree_cover": 10, "building_cover": 10, "building_count": 1, "svf_at_point": 0.1, "ground_elevation": 10}
SYSTEMS = [
    ("GeoDSL, Qwen3-4B", "altibench_ch/exec.jsonl", "altibench_fr/exec.jsonl",
     "altibench_ch/score.jsonl", "altibench_fr/score.jsonl"),
    ("VisProg-style, Qwen3-4B", "visual_programs/altibench_ch/visprog_qwen3-4b_exec.jsonl",
     "visual_programs/altibench_fr/visprog_qwen3-4b_exec.jsonl", None, None),
    ("ViperGPT-style, Qwen3-4B", "visual_programs/altibench_ch/vipergpt_qwen3-4b_exec.jsonl",
     "visual_programs/altibench_fr/vipergpt_qwen3-4b_exec.jsonl", None, None),
    ("GeoDSL, DeepSeek-V4.1-Flash", "ablations/writers/ch_exec_deepseek-v4.1-flash.jsonl",
     "ablations/writers/fr_exec_deepseek-v4.1-flash.jsonl", "ablations/writers/ch_score_deepseek-v4.1-flash.jsonl",
     "ablations/writers/fr_score_deepseek-v4.1-flash.jsonl"),
    ("VisProg-style, DeepSeek-V4.1-Flash", "visual_programs/altibench_ch/visprog_deepseek-v4.1-flash_exec.jsonl",
     "visual_programs/altibench_fr/visprog_deepseek-v4.1-flash_exec.jsonl", None, None),
    ("ViperGPT-style, DeepSeek-V4.1-Flash", "visual_programs/altibench_ch/vipergpt_deepseek-v4.1-flash_exec.jsonl",
     "visual_programs/altibench_fr/vipergpt_deepseek-v4.1-flash_exec.jsonl", None, None),
]


def rows(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s or "")
    return float(m.group()) if m else None


def norm(s):
    return re.sub(r"[\s.]", "", (s or "").lower())


def same(t, a, ref):
    if not a:
        return False
    if t in STEP:
        x, y = num(a), num(ref)
        return x is not None and y is not None and abs(x - y) <= STEP[t] + 1e-9
    return norm(a) == norm(ref)


ref, typ = {}, {}
for c in ("ch", "fr"):
    for r in rows(f"ablations/type_given/{c}_exec.jsonl"):
        ref[(c, r["question_id"])] = r["pred"]
        typ[(c, r["question_id"])] = r["category"]

out = [f"{'system':38s} {'runs':>6s} {'same as ref':>11s} {'correct':>8s} | acc if same | acc if different (runs)"]
for name, ech, efr, sch, sfr in SYSTEMS:
    res = {}
    for c, e, s in (("ch", ech, sch), ("fr", efr, sfr)):
        ok = {r["question_id"]: bool(r["correct"]) for r in rows(s)} if s else None
        for r in rows(e):
            q = (c, r["question_id"])
            runs = bool(r.get("pred")) and not r.get("error")
            res[q] = (runs, runs and same(typ[q], r["pred"], ref[q]), ok[r["question_id"]] if ok else bool(r["correct"]))
    n = len(res)
    assert n == 2889, (name, n)
    run = sum(v[0] for v in res.values())
    sm = [v for v in res.values() if v[1]]
    df = [v for v in res.values() if v[0] and not v[1]]
    cor = sum(v[2] for v in res.values())
    pct = lambda k: 100 * k / n
    out.append(f"{name:38s} {pct(run):6.1f} {pct(len(sm)):11.1f} {pct(cor):8.1f} | "
               f"{100 * sum(v[2] for v in sm) / max(len(sm), 1):11.1f} | {100 * sum(v[2] for v in df) / max(len(df), 1):5.1f} "
               f"(n={len(df)})")
text = "\n".join(out)
print(text)
open("visual_programs/program_forms.txt", "w", encoding="utf-8", newline="\n").write(text + "\n")
