"""Program writer: a text LLM (vLLM) writes one GeoDSL program per question.

    python -m heightprog.writer --split test --out programs.jsonl [--prompt full] [--model Qwen/Qwen3-4B-Instruct-2507]

On its own the writer reads the Geo3DVQA questions (geo3dvqa.data); heightprog.run feeds an AltiBench question file
through the same code. Prompt parts (--prompt):
  grammar  answer forms, layers and function signatures of GeoDSL, one example unrelated to the benchmark categories
  notes    grammar plus the metric notes (the metric definitions of the benchmark)
  full     notes plus execution feedback: check and dry-run errors go back to the model, up to two repairs
Only the question text is shown to the model. Each program is checked and dry-run here and executed later by
heightprog.executor. Output: one row per question with the program, the error of its last attempt (empty if none),
the number of repair rounds and the raw replies.
"""
import argparse
import collections
import json
import os
import re
import sys

from geo3dvqa import data as A
from heightprog import geodsl_base as G

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
CATS = ("hard_pixel", "sun_exposure", "hard_ranking", "regional_svf_variability",
        "openness_assessment", "sky_visibility", "urban_density", "visibility_range",
        "height_average", "highest_region")
FT_SUFFIX = ("\nPlease first state the category in the format <category> </category> and then provide only "
             "the short answer to the question, without explanation.")
PROG = re.compile(r"<program>(.*?)</program>", re.S)

GRAMMAR = """You write programs in GeoDSL that answer questions about one aerial image tile of 1000 x 1000 pixels (1 m per pixel).
The regions or candidate points named in the question are already parsed for you. The variable `o` stands for one option
(or for the single target region). Your program says how to score `o`; an executor evaluates it on the tile's data layers
and turns the scores into the answer.

A program is exactly one call:
{answers}

`score` is an arithmetic expression (+ - * / **, numbers, parentheses) built from layers and functions.
Layers:
{layers}
Functions:
{funcs}
Comparisons (<, >, <=, >=) are only allowed as the first argument of ifelse.
Use only these names. No Python statements, variables, lambdas or comments.

Example
Question: Which region has the tallest buildings on average?
A: [xmin=10%, ymin=10%, xmax=30%, ymax=30%]
B: [xmin=60%, ymin=20%, xmax=80%, ymax=40%]
Context: OPTIONS = 2 rectangular regions (A, B); o is a region
<program>pick_max(masked_mean(OBJECT_HEIGHT, BUILDING, o))</program>
"""

DICTIONARY = """
Metric dictionary (the definitions this benchmark uses; apply them when a question names a metric):
- Sky View Factor (SVF) of a region: mean(SVF, o); of a point: at(SVF, o)
- SVF variability of a region (standard deviation): std(SVF, o); "most consistent" means the lowest std
- spatial openness index: (mean(SVF, o) + 0.5 * std(SVF, o)) / 1.25
- low building density: 1 - mean(BUILDING, o)
- terrain flatness: exp(-std(HEIGHT, o) / 5)
- visual simplicity: exp(-var(GRADIENT, o) / 500)
- penalty for nearby buildings (around a point): window_mean(BUILDING, o, 4)
- Building Coverage Ratio (share of the region covered by buildings): mean(BUILDING, o)  (not masked_mean)
- Floor Area Ratio: mean(BUILDING, o) * min(20, masked_mean(OBJECT_HEIGHT, BUILDING, o) / 3.5) / 5
- Sky View Factor penalty (urban density): ifelse(mean(NATURE, o) > 0.5, 0, 1 - mean(SVF, o))
- Edge Density: mean(EDGES, o)
- Brightness analysis (urban density; darker means denser): 1 - mean(BRIGHTNESS, o)
- viewshed distance: viewshed(o, eye=2.0, max_dist=100)
- terrain roughness variation: exp(-(window_std(HEIGHT, o, 5) - 10) ** 2 / 200)
- the "height" or "elevation" of an area or region: mean(HEIGHT, o) (absolute, above sea level);
  OBJECT_HEIGHT is only for the height of buildings or trees above the ground
- A score "X (50%), Y (25%), ..." is 0.5 * X + 0.25 * Y + ...; a penalty with weight w is subtracted (- w * penalty).
"""

TAIL = ("\nIf the question asks for one option, use pick_max or pick_min; use rank_desc / rank_asc only when it asks "
        "to order all options.\nReply with the program only, inside <program></program>.")


def system_prompt(prompt):
    answers = "\n".join(f"  {k}(score{', step=..., unit=...' if k == 'value' else ''})  -- {v}"
                        for k, v in G.ANSWERS.items())
    layers = "\n".join(f"  {k:10s} {v}" for k, v in G.LAYERS.items())
    funcs = []
    for k, (kinds, kw, need, doc) in G.FUNCS.items():
        sig = ", ".join({"layer": "LAYER", "opt": "o", "num": "x" if k not in ("window_mean", "window_std") else "r",
                         "bool": "cond"}[t] for t in kinds)
        if k == "masked_mean":
            sig = "LAYER, MASK, o"
        if k in ("min", "max"):
            sig = "a, b"
        if k == "ifelse":
            sig = "cond, a, b"
        sig += "".join(f", {a}={d}" for a, d in kw.items())
        funcs.append(f"  {k}({sig})  -- {doc}" + (f" [o must be a {need}]" if need else ""))
    s = GRAMMAR.format(answers=answers, layers=layers, funcs="\n".join(funcs))
    if prompt in ("notes", "full"):
        s += DICTIONARY
    return s + TAIL


def question_text(r):
    t = r["text"].replace(FT_SUFFIX, "")
    return t


CALL = re.compile(r"\b(" + "|".join(G.ANSWERS) + r")\s*\(")


def extract(raw):
    """The last answer call in the reply (inside <program> tags if present), cut at its balanced ')'.

    Small models often wrap the call in stray tags such as <pick_max(...)</pick_max>; only the call is kept.
    """
    m = PROG.findall(raw)
    text = m[-1] if m else raw
    starts = [x.start() for x in CALL.finditer(text)]
    if not starts:
        return text.strip()
    s = starts[-1]
    depth = 0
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
    ap.add_argument("--split", default="dev", choices=("dev", "test"))
    ap.add_argument("--prompt", default="full", choices=("grammar", "notes", "full"))
    ap.add_argument("--cats", default=",".join(CATS))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--no_think", action="store_true", help="enable_thinking=False (Qwen3 hybrid-thinking models)")
    args = ap.parse_args()
    cats = set(args.cats.split(","))
    rows = [r for r in A.load_rows(args.split) if r["category"] in cats]
    rows.sort(key=lambda r: r["question_id"] if args.split == "test" else int(r["question_id"][5:]))
    if args.limit:
        rows = rows[:args.limit]

    from vllm import LLM, SamplingParams
    llm = LLM(model=args.model, max_model_len=8192, gpu_memory_utilization=0.85, seed=0)
    sp = SamplingParams(temperature=0.0, max_tokens=512)
    chat_kw = {"chat_template_kwargs": {"enable_thinking": False}} if args.no_think else {}
    sysmsg = system_prompt(args.prompt)
    convs, ctxs = [], []
    for r in rows:
        ctx = G.options_of(r["text"])
        ctxs.append(ctx)
        convs.append([{"role": "system", "content": sysmsg},
                      {"role": "user", "content": f"Question: {question_text(r)}\n"
                                                  f"Context: {G.describe_context(ctx)}"}])
    state = [{"program": "", "error": "not generated", "rounds": 0, "raw": []} for _ in rows]
    todo = list(range(len(rows)))
    for rnd in range(3 if args.prompt == "full" else 1):
        outs = llm.chat([convs[i] for i in todo], sp, use_tqdm=False, **chat_kw)
        nxt = []
        for i, o in zip(todo, outs):
            raw = o.outputs[0].text
            src = extract(raw)
            st = state[i]
            st["raw"].append(raw)
            st["program"], st["rounds"] = src, rnd
            try:
                G.run_checked(src, ctxs[i])
                st["error"] = ""
            except G.ProgramError as e:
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
            f.write(json.dumps({"question_id": r["question_id"], "category": r["category"], **st},
                               ensure_ascii=False) + "\n")
    print(f"model={os.path.basename(args.model)} prompt={args.prompt} n={len(rows)}")
    for c, (k, n) in sorted(agg.items()):
        print(f"  {c:26s} valid {k:4d}/{n:4d}")
    print("DONE")


if __name__ == "__main__":
    main()
