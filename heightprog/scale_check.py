"""Scale check: a static degree analysis of GeoDSL programs.

    from heightprog.scale_check import scale_check
    scale_check(program)  ->  "INV" | "NOT"

INV means that the program's answer is unchanged by any per-tile positive rescaling of the height sensor,
OBJECT_HEIGHT -> a * OBJECT_HEIGHT with a > 0, with the other sensors held fixed (masks, image, ground model).
street.scenedsl applies the same principle to the depth of a street-level image.

Every number gets a degree k (it scales by a**k) or None (no fixed degree):
  OBJECT_HEIGHT under mean / at / window_mean / masked_mean / object_max / std / window_std: 1; under var: 2
  numbers and every function of masks and image layers (count included): 0
  SVF, HEIGHT (ground plus objects), GROUND and SLOPE (the ground sensor subtracts beta times the predicted objects,
  so it moves with the height sensor), viewshed, clearance: None
  a + b, a - b: equal degrees; a * b: sum; a / b: difference; a ** c (c a constant): k * c;
  abs, min, max, ifelse(cond, x, y): keep the degree (the condition must compare equal degrees); exp: degree 0 only
Answers: pick_* and rank_* are INV when the score has a degree (a**k > 0 keeps the order); value when the degree is 0;
yes_no when both sides have the same degree; top_classes and classes_present (segmentation only) always.
"""
import ast

HEIGHT_SENSOR = "OBJECT_HEIGHT"
NO_DEGREE = {"SVF", "HEIGHT", "GROUND", "SLOPE"}
DEG1 = {"mean", "at", "window_mean", "masked_mean", "object_max", "std", "window_std"}


def _layer_deg(n):
    name = n.id if isinstance(n, ast.Name) else None
    if name in NO_DEGREE:
        return None
    return 1 if name == HEIGHT_SENSOR else 0


def _deg(n):
    if isinstance(n, ast.Constant):
        return 0
    if isinstance(n, ast.Name):
        return 0
    if isinstance(n, ast.UnaryOp):
        return _deg(n.operand)
    if isinstance(n, ast.BinOp):
        a, b = (0 if d == "cmp" else d for d in (_deg(n.left), _deg(n.right)))
        if a is None or b is None:
            return None
        if isinstance(n.op, (ast.Add, ast.Sub)):
            return a if a == b else None
        if isinstance(n.op, ast.Mult):
            return a + b
        if isinstance(n.op, ast.Div):
            return a - b
        if isinstance(n.op, ast.Pow):
            return a * n.right.value if b == 0 and isinstance(n.right, ast.Constant) else (0 if a == 0 and b == 0 else None)
        return None
    if isinstance(n, ast.Compare):
        a, b = _deg(n.left), _deg(n.comparators[0])
        return "cmp" if a is not None and a == b else None
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        f, args = n.func.id, n.args
        if f in ("viewshed", "clearance"):
            return None
        if f in DEG1 or f == "var" or f == "count":
            extra = [a for a in args if not isinstance(a, ast.Name)] + [k.value for k in n.keywords]
            if any(_deg(a) != 0 for a in extra):
                return None
            layers = [a for a in args if isinstance(a, ast.Name) and a.id != "o"]
            first = _layer_deg(layers[0]) if layers else 0
            if first is None or any(_layer_deg(x) is None for x in layers[1:]):
                return None
            if any(_layer_deg(x) == 1 for x in layers[1:]):
                return None
            if f == "count":
                return 0 if first == 0 else None
            return 2 * first if f == "var" else first
        if f == "exp":
            return 0 if _deg(args[0]) == 0 else None
        if f == "abs":
            return _deg(args[0])
        if f in ("min", "max"):
            a, b = _deg(args[0]), _deg(args[1])
            return a if a is not None and a == b else None
        if f == "ifelse":
            c, a, b = _deg(args[0]), _deg(args[1]), _deg(args[2])
            return a if c == "cmp" and a is not None and a == b else None
        return None
    return None


def scale_check(src):
    try:
        top = ast.parse(src.strip(), mode="eval").body
        name = top.func.id
    except (SyntaxError, AttributeError, ValueError):
        return "NOT"
    if name in ("top_classes", "classes_present"):
        return "INV"
    try:
        arg = top.args[0]
        if name == "yes_no":
            return "INV" if _deg(arg) == "cmp" else "NOT"
        k = _deg(arg)
    except Exception:
        return "NOT"
    if name == "value":
        return "INV" if k == 0 else "NOT"
    return "INV" if isinstance(k, int) else "NOT"
