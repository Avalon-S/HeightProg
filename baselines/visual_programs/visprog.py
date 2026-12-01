"""VisProg-style baseline: one module call per line, VAR=MODULE(arg=value, ...), comparisons and arithmetic in
EVAL(expr="..."), the answer in FINAL_RESULT=RESULT(var=X); no loops and no type checker.

    python -m baselines.visual_programs.visprog gen --bench altibench|geo3dvqa [--bank questions.jsonl] [--split test] --out programs.jsonl

The same writer (Qwen3-4B, greedy), question text, metric notes, functions and sensors as GeoDSL and
baselines.visual_programs.vipergpt; only the program form differs. Every step list is compiled line by line into the
solve(L, opts) function of baselines.visual_programs.vipergpt, so execution and scoring are shared (run it with
baselines.visual_programs.run_with_ground exec). A program that fails on a random dummy tile goes back to the writer
with the error, for up to two corrections.
"""
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from baselines.visual_programs import vipergpt as PY

LINE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*([A-Z_]+)\s*\((.*)\)\s*$")
BLOCK = re.compile(r"```(?:visprog|text)?\s*\n(.*?)```", re.S)
MODULES = {
    "MEAN": ("mean", ("layer", "option")), "STD": ("std", ("layer", "option")), "VAR": ("var", ("layer", "option")),
    "AT": ("at", ("layer", "option")), "WINDOW_MEAN": ("window_mean", ("layer", "option", "radius")),
    "WINDOW_STD": ("window_std", ("layer", "option", "radius")),
    "MASKED_MEAN": ("masked_mean", ("layer", "mask", "option")), "COUNT": ("count", ("mask", "option")),
    "OBJECT_MAX": ("object_max", ("layer", "mask", "option")), "VIEWSHED": ("viewshed", ("option",)),
    "CLEARANCE": ("clearance", ("eye",)),
}


class VisProgError(Exception):
    pass


def modules():
    """the modules whose GeoDSL function exists in the benchmark's DSL (Geo3DVQA's has no count / viewshed / clearance)"""
    return {m: v for m, v in MODULES.items() if v[0] in PY.G.FUNCS}


def compile_program(src):
    """VisProg lines -> Python source of solve(L, opts) (the interface of vipergpt)."""
    lines = [l for l in (x.strip() for x in src.strip().splitlines()) if l and not l.startswith("#")]
    if not lines:
        raise VisProgError("empty program")
    body, names, result = [], set(), None
    for i, line in enumerate(lines, 1):
        m = LINE.match(line)
        if not m:
            raise VisProgError(f"line {i} is not of the form VAR=MODULE(arg=value, ...): {line[:80]}")
        var, mod, args = m.groups()
        try:
            call = ast.parse(f"f({args})", mode="eval").body
        except SyntaxError as e:
            raise VisProgError(f"line {i}: cannot read the arguments ({e.msg})")
        if call.args:
            raise VisProgError(f"line {i}: write every argument as name=value")
        kw = {k.arg: k.value for k in call.keywords}
        if mod == "RESULT":
            if "var" not in kw or not isinstance(kw["var"], ast.Name) or kw["var"].id not in names:
                raise VisProgError(f"line {i}: RESULT(var=X) needs a variable defined above")
            result = kw["var"].id
            break
        if mod == "EVAL":
            if "expr" not in kw or not (isinstance(kw["expr"], ast.Constant) and isinstance(kw["expr"].value, str)):
                raise VisProgError(f"line {i}: EVAL(expr=\"...\") takes one quoted expression")
            expr = re.sub(r"\{(\w+)\}", r"\1", kw["expr"].value)
            try:
                ast.parse(expr, mode="eval")
            except SyntaxError as e:
                raise VisProgError(f"line {i}: the EVAL expression is not valid Python ({e.msg})")
            body.append(f"    {var} = ({expr})")
        elif mod in modules():
            fn, order = modules()[mod]
            out = []
            for a in order:
                if a not in kw:
                    if mod == "VIEWSHED" or (mod == "CLEARANCE" and a == "eye"):
                        continue
                    raise VisProgError(f"line {i}: {mod} needs {a}=...")
                v = kw[a]
                if a == "option":
                    if not (isinstance(v, ast.Constant) and isinstance(v.value, str)):
                        raise VisProgError(f"line {i}: option='...' must be a quoted option name")
                    out.append(f"_o({v.value!r})")
                elif a in ("layer", "mask"):
                    if not (isinstance(v, ast.Constant) and isinstance(v.value, str)):
                        raise VisProgError(f"line {i}: {a}='...' must be a quoted layer name")
                    out.append(repr(v.value))
                else:
                    out.append(ast.unparse(v))
            extra = [f"{k}={ast.unparse(v)}" for k, v in kw.items() if k not in order]
            if mod == "CLEARANCE" and "eye" in kw:
                out = [ast.unparse(kw["eye"])]
                extra = []
            body.append(f"    {var} = {fn}({', '.join(out + extra)})")
        else:
            raise VisProgError(f"line {i}: unknown module {mod} (modules: {', '.join(modules())}, EVAL, RESULT)")
        names.add(var)
    if result is None:
        raise VisProgError("the program must end with FINAL_RESULT=RESULT(var=X)")
    head = ["def solve(L, opts):",
            "    O = {o.label.replace(' ', '').lower(): o for o in opts}",
            "    if len(opts) == 1:",
            "        O['target'] = opts[0]",
            "    def _o(name):  # option names as written, spaces and case ignored",
            "        k = name.replace(' ', '').lower()",
            "        if k not in O:",
            "            raise ValueError(f'unknown option {name!r}; the options are {[o.label or \"TARGET\" for o in opts]}')",
            "        return O[k]"]
    return "\n".join(head + body + [f"    return {result}"]) + "\n"


def system_prompt():
    from heightprog import writer as P
    layers = "\n".join(f"  {k:14s} {v}" for k, v in PY.G.LAYERS.items())
    mods = []
    for mod, (fn, order) in modules().items():
        doc = PY.G.FUNCS[fn][3]
        mods.append(f"  {mod}({', '.join(a + '=' + {'layer': 'LAYER', 'mask': 'MASK', 'option': 'OPTION', 'radius': 'r', 'eye': 'x'}[a] for a in order)})  -- {doc}")
    return f"""You write a visual program, in the style of VisProg, that answers a question about one aerial image tile of
1000 x 1000 pixels (1 m per pixel). Write one step per line, VAR=MODULE(arg=value, ...), and end with
FINAL_RESULT=RESULT(var=VAR). There are no loops: write one line per option when you need a value for each option.

Layers (LAYER, MASK are layer names in quotes):
{layers}
OPTION is the name of an option in quotes, e.g. 'Region A' or 'Point B'; for a question about one target region or
point use 'TARGET'.
Modules:
{chr(10).join(mods)}
  EVAL(expr="...")  -- a Python expression over the variables above, e.g. EVAL(expr="{{A}} - {{B}}") or a choice
                      such as EVAL(expr="'Region A' if {{A}} > {{B}} else 'Region B'"); the result is a number or text
  RESULT(var=X)     -- the final answer
The final answer is text: the name of one option (e.g. "Region A"); all names joined by ", " in order when the question
asks to order the options; a number, with a unit if the question names one (e.g. "12 m"); or "Yes" / "No".

Example 1
Question: Which region has the tallest buildings on average?
Context: OPTIONS = 2 rectangular regions (A, B); o is a region
```visprog
HA=MASKED_MEAN(layer='OBJECT_HEIGHT', mask='BUILDING', option='Region A')
HB=MASKED_MEAN(layer='OBJECT_HEIGHT', mask='BUILDING', option='Region B')
ANSWER=EVAL(expr="'Region A' if {{HA}} >= {{HB}} else 'Region B'")
FINAL_RESULT=RESULT(var=ANSWER)
```
Example 2
Question: What share of the outlined region is covered by trees, in percent?
Context: TARGET = one region
```visprog
S=MEAN(layer='TREE', option='TARGET')
ANSWER=EVAL(expr="str(round(100 * {{S}})) + '%'")
FINAL_RESULT=RESULT(var=ANSWER)
```
Example 3
Question: Order the three regions from the brightest to the darkest.
Context: OPTIONS = 3 rectangular regions (A, B, C); o is a region
```visprog
A=MEAN(layer='BRIGHTNESS', option='Region A')
B=MEAN(layer='BRIGHTNESS', option='Region B')
C=MEAN(layer='BRIGHTNESS', option='Region C')
ANSWER=EVAL(expr="', '.join(n for _, n in sorted([({{A}}, 'Region A'), ({{B}}, 'Region B'), ({{C}}, 'Region C')], reverse=True))")
FINAL_RESULT=RESULT(var=ANSWER)
```
{P.DICTIONARY}
Reply with the program only, inside ```visprog ```."""


def context(ctx):
    """describe_context plus the option names that a VisProg program has to write out (it has no loop over options)."""
    names = [o.label for o in PY.py_options(ctx)] if ctx[0] in ("regions", "points") else []
    tail = f"; option names: {', '.join(repr(n) for n in names)}" if names else \
        "; use option='TARGET'" if ctx[0] in ("target", "tpoint") else ""
    return PY.G.describe_context(ctx) + tail


def extract(raw):
    m = BLOCK.findall(raw)
    if m:
        return m[-1].strip()
    u = PY._unclosed(raw)
    return (u if u is not None else raw).strip()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("gen",))
    ap.add_argument("--bench", choices=("geo3dvqa", "altibench"), required=True)
    ap.add_argument("--bank", default="")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    PY.setup(args.bench)
    rows = PY.rows_of(args.bench, args.split, args.bank)
    from heightprog import writer as P
    from vllm import LLM, SamplingParams
    llm = LLM(model=PY.MODEL, max_model_len=8192, gpu_memory_utilization=0.85, seed=0)
    sp = SamplingParams(temperature=0.0, max_tokens=1024)
    sysmsg, dummy = system_prompt(), PY.G.dummy_tile()
    convs, ctxs = [], []
    for r in rows:
        ctx = PY.G.options_of(r["text"])
        ctxs.append(ctx)
        convs.append([{"role": "system", "content": sysmsg},
                      {"role": "user", "content": f"Question: {P.question_text(r)}\nContext: {context(ctx)}"}])
    state = [{"program": "", "visprog": "", "error": "not generated", "rounds": 0, "raw": []} for _ in rows]
    todo = list(range(len(rows)))
    for rnd in range(3):
        outs = llm.chat([convs[i] for i in todo], sp, use_tqdm=False)
        nxt = []
        for i, o in zip(todo, outs):
            raw = o.outputs[0].text
            st = state[i]
            st["raw"].append(raw)
            st["visprog"], st["rounds"], st["program"] = extract(raw), rnd, ""
            try:
                st["program"] = compile_program(st["visprog"])
                PY.run(st["program"], dummy, ctxs[i], limit=20)
                st["error"] = ""
            except Exception as e:
                st["error"] = f"{type(e).__name__}: {e}"[:300]
                convs[i] = convs[i] + [{"role": "assistant", "content": raw},
                                       {"role": "user", "content": f"The program failed: {st['error']}\nReturn the "
                                                                   "corrected program inside ```visprog ```."}]
                nxt.append(i)
        print(f"round {rnd}: generated {len(todo)}, failing {len(nxt)}", flush=True)
        todo = nxt
        if not todo:
            break
    with open(args.out, "w", encoding="utf-8") as f:
        for r, st in zip(rows, state):
            f.write(json.dumps({"question_id": r["question_id"], "category": r["category"], **st}, ensure_ascii=False) + "\n")
    print("DONE")


if __name__ == "__main__":
    main()
