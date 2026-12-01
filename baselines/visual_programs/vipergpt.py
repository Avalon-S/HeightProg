"""ViperGPT-style baseline: the writer composes HeightProg's functions in free Python and forms the answer string itself.

    python -m baselines.visual_programs.vipergpt gen  --bench altibench|geo3dvqa [--bank questions.jsonl] --split test --out programs.jsonl
    python -m baselines.visual_programs.run_with_ground exec --bench altibench|geo3dvqa [--bank questions.jsonl] --split test --programs programs.jsonl --tiles TILES --svf_dir D --height_dir D --seg_dir D --dem_dir GLO30 --dem_beta 1 --out exec.jsonl

The same writer (Qwen3-4B, greedy), question text, metric notes and layers as GeoDSL (heightprog.writer), but the code
defines solve(L, opts): L maps each layer name to its 1000 x 1000 array, opts holds the options with .label and either
.mask (regions) or .rc (points). Every GeoDSL function except the arithmetic helpers is a Python function with the same
signature, taking layer names as strings (e.g. mean("SVF", o)), evaluated by the GeoDSL executor's own code. Code that
fails on a random dummy tile goes back to the writer with the error, for up to two corrections. Execution uses a
reduced set of builtins (math and numpy can be imported) and a 20 s limit (SIGALRM, so Linux or macOS); there is no
type checker, and the answer string is scored by altibench.score or the official Geo3DVQA judge.
"""
import argparse
import ast
import builtins
import collections
import json
import math
import os
import re
import signal
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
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


def setup(bench):
    global G, A, R
    if bench == "altibench":
        from heightprog import geodsl
        sys.modules["heightprog.geodsl_base"] = geodsl
    from heightprog import geodsl_base as G_
    from geo3dvqa import data as A_
    from heightprog import regions as R_
    G, A, R = G_, A_, R_


def rows_of(bench, split, bank):
    if bench == "altibench":
        from heightprog.bank_io import bank_rows
        return bank_rows(bank)
    from heightprog import writer as P
    cats = set(P.CATS)
    return [r for r in A.load_rows(split) if r["category"] in cats]


class PyOpt:
    def __init__(self, label, opt):
        self.label, self.opt = label, opt
        if opt is not None and opt.kind == "region":
            r0, r1, c0, c1 = R.box_px(opt.box, opt.size, opt.mode)
            self.mask = np.zeros((R.H, R.W), bool)
            self.mask[r0:r1, c0:c1] = True
            self.rc = None
        elif opt is not None:
            self.rc, self.mask = G._px(opt.x, opt.y), None


def py_options(ctx):
    if ctx[0] == "regions":
        return [PyOpt("Region " + k, G.Opt("region", "Region " + k, box=b)) for k, b in ctx[1]]
    if ctx[0] == "points":
        return [PyOpt(lab, G.Opt("point", lab, x=x, y=y)) for lab, x, y in ctx[1]]
    if ctx[0] == "target":
        return [PyOpt("", G.Opt("region", "", box=ctx[1], size=ctx[2], mode="center" if ctx[2] else "edges"))]
    if ctx[0] == "tpoint":
        return [PyOpt("", G.Opt("point", "", x=ctx[1][0], y=ctx[1][1]))]
    if ctx[0] == "pair":
        return [PyOpt(f"Point ({x:g}%, {y:g}%)", G.Opt("point", "", x=x, y=y)) for x, y in ctx[1]]
    return []


def helpers(t, ctx):
    cache = {}
    tt = {**t, "_pair": ctx[1]} if ctx[0] == "pair" else t

    def make(fname):
        def f(*args, **kw):
            o, nodes = None, []
            for a in args:
                if isinstance(a, PyOpt):
                    o = a.opt
                    nodes.append(ast.Name("o"))
                elif isinstance(a, str):
                    nodes.append(ast.Name(a))
                else:
                    nodes.append(ast.Constant(float(a)))
            call = ast.Call(func=ast.Name(fname), args=nodes,
                            keywords=[ast.keyword(k, ast.Constant(float(v))) for k, v in kw.items()])
            return float(G._eval(call, tt, o, cache))
        return f
    fns = {k: make(k) for k in G.FUNCS if k not in ("exp", "abs", "min", "max", "ifelse")}
    layers = {k: G._layer(t, k) for k in G.LAYERS}
    return fns, layers


def run(code, t, ctx, limit=20):
    """Answer string of solve(L, opts), or raises."""
    fns, layers = helpers(t, ctx)
    g = {"__builtins__": sandbox_builtins(), "np": np, "math": math, **fns}
    exec(compile(code, "<solve>", "exec"), g)
    if "solve" not in g:
        raise ValueError("no function solve(L, opts) defined")

    def alarm(*_):
        raise TimeoutError(f"solve took longer than {limit} s")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(limit)
    try:
        ans = g["solve"](layers, py_options(ctx))
    finally:
        signal.alarm(0)
    if isinstance(ans, (int, float, np.floating, np.integer)):
        ans = f"{float(ans):g}"
    if not isinstance(ans, str) or not ans.strip():
        raise ValueError(f"solve returned {type(ans).__name__}, expected a non-empty string or number")
    return ans.strip()


def system_prompt():
    from heightprog import writer as P
    layers = "\n".join(f"  {k:14s} {v}" for k, v in G.LAYERS.items())
    funcs = []
    for k, (kinds, kw, need, doc) in G.FUNCS.items():
        if k in ("exp", "abs", "min", "max", "ifelse"):
            continue
        sig = ", ".join({"layer": "LAYER", "opt": "o", "num": "x" if k not in ("window_mean", "window_std") else "r",
                         "bool": "cond"}[t] for t in kinds)
        if k == "masked_mean":
            sig = "LAYER, MASK, o"
        sig += "".join(f", {a}={d}" for a, d in kw.items())
        funcs.append(f"  {k}({sig})  -- {doc}" + (f" [o must be a {need}]" if need else ""))
    return f"""You write Python code that answers a question about one aerial image tile of 1000 x 1000 pixels (1 m per pixel).
The regions or candidate points named in the question are already parsed for you. Write a function

def solve(L, opts):
    ...
    return answer

L is a dict of 2-D numpy float arrays of shape (1000, 1000), indexed [row, col] with row 0 at the top:
{layers}
opts is the list of options of the question. Each option has .label (e.g. "Region A" or "Point A") and either
.mask (bool array, True inside the region) or .rc = (row, col) of a point. For a question about one target region
or point, opts holds that single entry (label ""); for a question about two points, opts holds both.
These functions are available; LAYER and MASK are layer names given as strings, o is an option:
{chr(10).join(funcs)}
You may also compute directly on the arrays with numpy (np) and math.
Return the answer as a string: the label of one option (e.g. "Region A"); all labels joined by ", " in order when
the question asks to order the options; a number, with a unit if the question names one (e.g. "12.5 m"); or
"Yes" / "No".

Example
Question: Which region has the tallest buildings on average?
A: [xmin=10%, ymin=10%, xmax=30%, ymax=30%]
B: [xmin=60%, ymin=20%, xmax=80%, ymax=40%]
Context: OPTIONS = 2 rectangular regions (A, B); o is a region
```python
def solve(L, opts):
    scores = [masked_mean("OBJECT_HEIGHT", "BUILDING", o) for o in opts]
    return opts[int(np.argmax(scores))].label
```
{P.DICTIONARY}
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
    ap.add_argument("--bench", choices=("geo3dvqa", "altibench"), required=True)
    ap.add_argument("--bank", default="")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--out", required=True)
    ap.add_argument("--programs", default="")
    ap.add_argument("--tiles", default="")
    ap.add_argument("--svf_dir", default="")
    ap.add_argument("--height_dir", default="")
    ap.add_argument("--seg_dir", default="")
    ap.add_argument("--surface_prior", type=float, default=70.0)
    args = ap.parse_args(sys.argv[2:])
    setup(args.bench)
    rows = rows_of(args.bench, args.split, args.bank)
    if mode == "gen":
        from heightprog import writer as P
        from vllm import LLM, SamplingParams
        llm = LLM(model=MODEL, max_model_len=8192, gpu_memory_utilization=0.85, seed=0)
        sp = SamplingParams(temperature=0.0, max_tokens=1024)
        sysmsg = system_prompt()
        dummy = G.dummy_tile()
        convs, ctxs = [], []
        for r in rows:
            ctx = G.options_of(r["text"])
            ctxs.append(ctx)
            convs.append([{"role": "system", "content": sysmsg},
                          {"role": "user", "content": f"Question: {P.question_text(r)}\n"
                                                      f"Context: {G.describe_context(ctx)}"}])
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
                    run(st["program"], dummy, ctxs[i], limit=20)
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
    from heightprog import composite_metrics as C
    from heightprog import executor as E
    with open(args.programs, encoding="utf-8") as f:
        progs = {r["question_id"]: r for r in map(json.loads, filter(str.strip, f))}
    if args.bench == "geo3dvqa":
        from geo3dvqa import official_scorer as S
        score = lambda row, ans: bool(S.score_one(row, ans)[0])
    else:
        from altibench import score as CS
        score = lambda row, ans: bool(CS.correct(row, CS.parse(row, ans)))
    rows = sorted((r for r in rows if r["question_id"] in progs), key=lambda r: r["image"])
    agg = collections.defaultdict(lambda: [0, 0, 0])
    cur, t = None, None
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            if r["image"] != cur:
                cur, t = r["image"], E.add_layers(C.load_tile(r, args), r, args)
            ctx = G.options_of(r["text"])
            try:
                pred, err = run(progs[r["question_id"]]["program"], t, ctx), ""
            except Exception as e:
                pred, err = "", f"{type(e).__name__}: {e}"[:200]
            ok = score(r, pred) if pred else False
            typ = r.get("type") or r["category"]
            agg[typ][0] += ok
            agg[typ][1] += 1
            agg[typ][2] += bool(err)
            out = {"question_id": r["question_id"], "category": typ, "image": r["image"], "pred": pred,
                   "correct": ok, "error": err}
            if "tile" in r:
                out["tile"] = r["tile"]
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
    for c, (k, n, e) in sorted(agg.items()):
        print(f"  {c:26s} {k:4d}/{n:4d} = {100 * k / n:6.2f}  errors={e}")
    k, n = sum(v[0] for v in agg.values()), sum(v[1] for v in agg.values())
    print(f"DONE {k}/{n} = {100 * k / n:.2f}")


if __name__ == "__main__":
    main()
