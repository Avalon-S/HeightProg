"""Street-level program writer: a text LLM (vLLM) writes one SceneDSL program per question, with up to two repairs.

    python -m street.writer --bench bench.jsonl --split test --out programs.jsonl [--model Qwen/Qwen3-4B-Instruct-2507]

Prompt: grammar, functions and word meanings (street.scenedsl.system_prompt); each program is checked and dry-run here
and failures go back to the model. Only the question text and the number of regions are shown.
"""
import argparse
import collections
import json
import os
import re
import sys

from street import scenedsl as D

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
PROG = re.compile(r"<program>(.*?)</program>", re.S)
CALL = re.compile(r"\b(" + "|".join(D.ANSWERS) + r")\s*\(")


def extract(raw):
    m = PROG.findall(raw)
    text = m[-1] if m else raw
    starts = [x.start() for x in CALL.finditer(text)]
    if not starts:
        return text.strip()
    s, depth = starts[-1], 0
    for i in range(s, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[s:i + 1]
    return text[s:].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--split", required=True, choices=("dev", "test", "all"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL)
    args = ap.parse_args()
    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8") if l.strip()]
    rows = [r for r in rows if args.split == "all" or r["split"] == args.split]

    from vllm import LLM, SamplingParams
    llm = LLM(model=args.model, max_model_len=4096, gpu_memory_utilization=0.85, seed=0)
    sp = SamplingParams(temperature=0.0, max_tokens=256)
    sysmsg = D.system_prompt(dictionary=True)
    convs = [[{"role": "system", "content": sysmsg},
              {"role": "user", "content": f"Question: {r['text']}\nRegions: {', '.join(f'R{i}' for i in range(len(r['rle'])))}"}]
             for r in rows]
    state = [{"program": "", "error": "not generated", "rounds": 0, "scale_check": "", "raw": []} for _ in rows]
    todo = list(range(len(rows)))
    for rnd in range(3):
        outs = llm.chat([convs[i] for i in todo], sp, use_tqdm=False)
        nxt = []
        for i, o in zip(todo, outs):
            raw = o.outputs[0].text
            src = extract(raw)
            st = state[i]
            st["raw"].append(raw)
            st["program"], st["rounds"] = src, rnd
            try:
                _, st["scale_check"] = D.check(src, len(rows[i]["rle"]))
                D.dry_run(src, len(rows[i]["rle"]))
                st["error"] = ""
            except D.ProgramError as e:
                st["error"] = str(e)
                convs[i] = convs[i] + [{"role": "assistant", "content": raw},
                                       {"role": "user", "content": f"The program failed: {e}\nReturn a corrected "
                                                                   "program inside <program></program>."}]
                nxt.append(i)
        print(f"round {rnd}: generated {len(todo)}, failing {len(nxt)}", flush=True)
        todo = nxt
        if not todo:
            break
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    agg = collections.defaultdict(lambda: [0, 0])
    with open(args.out, "w", encoding="utf-8") as f:
        for r, st in zip(rows, state):
            agg[r["category"]][0] += st["error"] == ""
            agg[r["category"]][1] += 1
            f.write(json.dumps({"question_id": r["question_id"], "category": r["category"], **st}, ensure_ascii=False) + "\n")
    for c, (k, n) in sorted(agg.items()):
        print(f"  {c:26s} valid {k:4d}/{n:4d}")
    print("DONE")


if __name__ == "__main__":
    main()
