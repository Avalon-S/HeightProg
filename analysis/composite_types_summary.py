"""The four composite types, which no prompt shows: questions, accuracy on predicted and on reference maps, and how many
written programs compute the defined quantity.

A program counts as the defined one when it equals the type's definition up to the order of the operands of + and *,
the sign convention of -, a guard factor ifelse(condition, 1, 0) that only sets the score to 0 when the condition
fails, and a constant below 0.001 added to keep a denominator away from zero (both are parsed as expressions and
brought to a canonical form).

    python -m analysis.composite_types_summary [results_dir]      (default: the current directory)
"""
import ast
import collections
import json
import os
import sys

R = sys.argv[1] if len(sys.argv) > 1 else "."
DEFINED = {
    "largest_tree_volume": "pick_max(mean(TREE, o) * masked_mean(OBJECT_HEIGHT, TREE, o))",
    "building_minus_tree_cover": "pick_max(mean(BUILDING, o) - mean(TREE, o))",
    "building_tree_height_ratio": "pick_max(masked_mean(OBJECT_HEIGHT, BUILDING, o) / masked_mean(OBJECT_HEIGHT, TREE, o))",
    "order_by_svf_minus_slope": "rank_desc(mean(SVF, o) - 0.02 * mean(SLOPE, o))",
}


def is_guard(n):
    return (isinstance(n, ast.Call) and getattr(n.func, "id", "") == "ifelse" and len(n.args) == 3
            and all(isinstance(a, ast.Constant) for a in n.args[1:])
            and [float(a.value) for a in n.args[1:]] == [1.0, 0.0])


def canon(node):
    """Canonical string of an expression: sums and products flattened and sorted, a - b read as a + (-1) * b."""
    if isinstance(node, ast.Expression):
        return canon(node.body)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
        kind = "*" if isinstance(node.op, ast.Mult) else "+"
        terms = []

        def collect(n, sign):
            if isinstance(n, ast.BinOp) and kind == "+" and isinstance(n.op, (ast.Add, ast.Sub)):
                collect(n.left, sign)
                collect(n.right, -sign if isinstance(n.op, ast.Sub) else sign)
            elif isinstance(n, ast.BinOp) and kind == "*" and isinstance(n.op, ast.Mult):
                collect(n.left, sign)
                collect(n.right, sign)
            elif kind == "*" and is_guard(n):
                return
            elif kind == "+" and isinstance(n, ast.Constant) and abs(float(n.value)) < 1e-3:
                return
            else:
                c = canon(n)
                terms.append(c if sign > 0 else f"neg({c})")
        collect(node, 1)
        if len(terms) == 1:
            return terms[0]
        return f"{kind}({','.join(sorted(terms))})"
    if isinstance(node, ast.BinOp):
        return f"{type(node.op).__name__}({canon(node.left)},{canon(node.right)})"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return f"neg({canon(node.operand)})"
    if isinstance(node, ast.Call):
        return f"{canon(node.func)}({','.join(canon(a) for a in node.args)})"
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant):
        return repr(float(node.value)) if isinstance(node.value, (int, float)) else repr(node.value)
    return ast.dump(node)


def same(program, definition):
    try:
        return canon(ast.parse(program.strip(), mode="eval")) == canon(ast.parse(definition, mode="eval"))
    except SyntaxError:
        return False


def rows(path):
    return {r["question_id"]: r for r in map(json.loads, filter(str.strip, open(path, encoding="utf-8")))}


def main():
    n, pred, ref, dfn = (collections.Counter() for _ in range(4))
    other_n, other_ref, country = collections.Counter(), collections.Counter(), collections.Counter()
    for c in ("ch", "fr"):
        bank = rows(os.path.join(R, "composite_types", f"{c}_bank.jsonl"))
        prog = rows(os.path.join(R, "composite_types", f"{c}_programs.jsonl"))
        sp = rows(os.path.join(R, "composite_types", f"{c}_score.jsonl"))
        sr = rows(os.path.join(R, "composite_types", f"{c}_score_reference.jsonl"))
        for q, b in bank.items():
            t = b["type"]
            n[t] += 1
            pred[t] += str(sp[q]["correct"]) == "True"
            ref[t] += str(sr[q]["correct"]) == "True"
            ok = same(prog[q]["program"], DEFINED[t])
            dfn[t] += ok
            country[c, "n"] += 1
            country[c, "pred"] += str(sp[q]["correct"]) == "True"
            if not ok:
                other_n[t] += 1
                other_ref[t] += str(sr[q]["correct"]) == "True"
    for c in ("ch", "fr"):
        print(f"{c}: predicted {100 * country[c, 'pred'] / country[c, 'n']:.1f} (n = {country[c, 'n']})")
    for t in sorted(other_n):
        print(f"{t}: programs other than the defined one pick the right answer on "
              f"{100 * other_ref[t] / other_n[t]:.1f}% of the reference maps (n = {other_n[t]})")
    for t in sorted(n) + ["all"]:
        k = list(n) if t == "all" else [t]
        N = sum(n[x] for x in k)
        print(f"{t:4s} n={N:3d}  predicted {100 * sum(pred[x] for x in k) / N:5.1f}  reference "
              f"{100 * sum(ref[x] for x in k) / N:5.1f}  defined program {sum(dfn[x] for x in k)} / {N}")


if __name__ == "__main__":
    main()
