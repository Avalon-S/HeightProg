"""ViperGPT-style baseline on SpatialRGPT-Bench: the writer composes the SceneDSL functions in free Python and forms the
answer itself.

    python -m baselines.visual_programs.vipergpt_street gen  --bench bench.jsonl --split test --out programs.jsonl
    python -m baselines.visual_programs.vipergpt_street exec --bench bench.jsonl --split test --programs programs.jsonl --cache DEPTH --out exec.jsonl

The same writer (Qwen3-4B, greedy), question text and word meanings as street.writer. solve(R) gets the list of
regions (R[0] is Region [0]); each has .points, an (N, 3) array in metres (x to the viewer's right, y up, z away from
the viewer), and every SceneDSL function is a Python function of regions, evaluated by street.scenedsl. Code that fails
on random dummy regions goes back to the writer with the error, up to two corrections; execution uses reduced builtins
and a 20 s limit (SIGALRM). The returned string is read with the extraction of the street-level VLM baselines
(baselines.visual_programs.street_vlm.extract) and judged by street.executor.correct.
"""
import argparse
import builtins
import json
import math
import os
import re
import signal
import sys

import numpy as np

from street import scenedsl as D
from street.executor import correct, summary

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
CODE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.S)
SAFE = ("abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "isinstance", "len", "list", "max", "min",
        "range", "round", "sorted", "str", "sum", "tuple", "zip", "reversed", "map", "filter", "ValueError",
        "ZeroDivisionError", "Exception")


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    """The prompt offers np and math, so `import math` / `import numpy as np` work, and numpy's array methods
    import numpy submodules lazily from inside the sandbox; any other module stays blocked."""
    if level == 0 and (name in ("math", "numpy") or name.startswith("numpy.")):
        return builtins.__import__(name, globals, locals, fromlist, level)
    raise ImportError(f"only math and numpy can be imported, not {name}")


SAFE_EXTRA = ("set", "frozenset", "hasattr", "getattr", "slice", "divmod", "pow", "iter", "next", "type", "callable",
              "chr", "ord", "repr", "format", "hash", "complex", "KeyError", "IndexError", "TypeError", "AttributeError",
              "ArithmeticError", "OverflowError", "StopIteration", "NotImplementedError", "RuntimeError",
              "AssertionError")


def sandbox_builtins():
    b = {k: getattr(builtins, k) for k in SAFE + SAFE_EXTRA}
    b["__import__"] = _safe_import
    b["print"] = lambda *a, **k: None
    return b


def _unclosed(raw):
    """Text after the last opening code fence when the reply never closes it."""
    i = raw.rfind("```")
    if i < 0:
        return None
    nl = raw.find("\n", i)
    return raw[nl + 1:] if nl >= 0 else ""


class PyRegion:
    def __init__(self, reg):
        self.points, self._r = reg.p, reg


def functions():
    fns = {k: (lambda k: lambda a: D.f_unary(k, a._r))(k) for k in D.UNARY}
    fns.update({k: (lambda k: lambda a, b: D.f_binary(k, a._r, b._r))(k) for k in D.BINARY})
    fns["clock"] = lambda a, b: D.clock_of(a._r, b._r)
    return fns


def run(code, regs, limit=20):
    g = {"__builtins__": sandbox_builtins(), "np": np, "math": math, **functions()}
    exec(compile(code, "<solve>", "exec"), g)
    if "solve" not in g:
        raise ValueError("no function solve(R) defined")

    def alarm(*_):
        raise TimeoutError(f"solve took longer than {limit} s")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(limit)
    try:
        ans = g["solve"]([PyRegion(r) for r in regs])
    finally:
        signal.alarm(0)
    if isinstance(ans, (int, float, np.floating, np.integer)):
        ans = f"{float(ans):g}"
    if not isinstance(ans, str) or not ans.strip():
        raise ValueError(f"solve returned {type(ans).__name__}, expected a non-empty string or number")
    return ans.strip()


def system_prompt():
    funcs = "\n".join([f"  {k}(r)  -- {v}" for k, v in D.UNARY.items()] +
                      [f"  {k}(a, b)  -- {v}" for k, v in D.BINARY.items()] +
                      [f"  clock(a, b)  -- {D.ANSWERS['clock'].split(': ', 1)[1]}"])
    return f"""You write Python code that answers a question about objects in one photograph.
The objects are given as regions: R[0] is Region [0], R[1] is Region [1]. A depth sensor gives every region's 3D
points, measured from the viewer (the camera), in metres. Write a function

def solve(R):
    ...
    return answer

Each region r has r.points, an (N, 3) numpy array: x points to the viewer's right, y points up, z points away from
the viewer. These functions of regions are available:
{funcs}
You may also compute directly on the points with numpy (np) and math.
Return the answer as a string: "Yes" or "No"; the region ("Region [0]" or "Region [1]"); a distance or size in
metres (e.g. "1.25 m"); or a clock direction (e.g. "3 o'clock").

Example
Question: How deep is Region [0] along the viewing direction?
Regions: R[0]
```python
def solve(R):
    return f"{{depth(R[0]):.2f}} m"
```
{D.DICTIONARY}
Reply with the code only, inside ```python ```."""


def extract(raw):
    m = CODE.findall(raw)
    if m:
        return m[-1].strip()
    u = _unclosed(raw)
    return (u if u is not None else raw).strip()


def main():
    mode = sys.argv[1]
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--split", default="dev", choices=("dev", "test"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--programs", default="")
    ap.add_argument("--cache", default="")
    args = ap.parse_args(sys.argv[2:])
    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8") if l.strip()]
    rows = [r for r in rows if r["split"] == args.split]
    if mode == "gen":
        from vllm import LLM, SamplingParams
        llm = LLM(model=MODEL, max_model_len=4096, gpu_memory_utilization=0.85, seed=0)
        sp = SamplingParams(temperature=0.0, max_tokens=1024)
        sysmsg = system_prompt()
        rs = np.random.RandomState(1)
        convs = [[{"role": "system", "content": sysmsg},
                  {"role": "user", "content": f"Question: {r['text']}\nRegions: "
                                              f"{', '.join(f'R[{i}]' for i in range(len(r['rle'])))}"}] for r in rows]
        state = [{"program": "", "error": "not generated", "rounds": 0, "raw": []} for _ in rows]
        todo = list(range(len(rows)))
        for rnd in range(3):
            outs = llm.chat([convs[i] for i in todo], sp, use_tqdm=False)
            nxt = []
            for i, o in zip(todo, outs):
                raw = o.outputs[0].text
                st = state[i]
                st["raw"].append(raw)
                st["program"], st["rounds"] = extract(raw), rnd
                try:
                    run(st["program"], [D.Region(rs.rand(50, 3) + k) for k in range(len(rows[i]["rle"]))])
                    st["error"] = ""
                except Exception as e:
                    st["error"] = f"{type(e).__name__}: {e}"[:300]
                    convs[i] = convs[i] + [{"role": "assistant", "content": raw},
                                           {"role": "user", "content": f"The code failed: {st['error']}\nReturn "
                                                                       "corrected code inside ```python ```."}]
                    nxt.append(i)
            print(f"round {rnd}: generated {len(todo)}, failing {len(nxt)}", flush=True)
            todo = nxt
            if not todo:
                break
        with open(args.out, "w", encoding="utf-8") as f:
            for r, st in zip(rows, state):
                f.write(json.dumps({"question_id": r["question_id"], "category": r["category"], **st},
                                   ensure_ascii=False) + "\n")
        print("DONE")
        return
    from baselines.visual_programs.street_vlm import extract as read_answer
    progs = {x["question_id"]: x for x in map(json.loads, filter(str.strip, open(args.programs, encoding="utf-8")))}
    out = []
    for r in rows:
        if r["question_id"] not in progs:
            continue
        z = np.load(os.path.join(args.cache, r["question_id"] + ".npz"))
        up = z["up"] if np.all(np.isfinite(z["up"])) else None
        raw, err = "", ""
        try:
            regs = [D.Region(D.to_frame(z[f"r{i}"], up)) for i in range(len(r["rle"]))]
            raw = run(progs[r["question_id"]]["program"], regs)
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:200]
        pred = read_answer(r, raw) if raw else None
        ok = correct(r["category"], r["type"], r["gt"], pred)
        rel = (abs(pred - r["gt"]) / r["gt"] if isinstance(pred, float) and r["type"] == "quantitative"
               and r["category"] != "direction" else None)
        out.append({"question_id": r["question_id"], "image": r["frame"], "type": r["category"], "category": r["category"],
                    "qtype": r["type"], "dataset": r["dataset"], "split": r["split"], "gt": r["gt"], "pred": pred,
                    "correct": bool(ok), "abs_rel": rel, "raw": raw, "error": err})
    with open(args.out, "w", encoding="utf-8") as f:
        for x in out:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    s = summary(out)
    print(f"n={len(out)} errors={sum(bool(x['error']) for x in out)} unparsed={sum(x['pred'] is None for x in out)}")
    print("  " + "  ".join(f"{k} {v:.1f}" for k, v in s.items()))
    print("DONE")


if __name__ == "__main__":
    main()
