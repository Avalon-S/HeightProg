"""GeoDSL as used on AltiBench: heightprog.geodsl_base plus layers, functions and answer forms for 3D scene questions.

  layers   TREE (tree mask), GROUND (HEIGHT - OBJECT_HEIGHT, the bare ground), SLOPE (ground slope, degrees)
  funcs    count (separate objects of a mask), object_max (largest per-object median), clearance (sight line
           between two points)
  answers  value(...) also for a single target point; yes_no(condition)
  context  points written inside the question sentence: one point is a target point, two points are a pair

Everything else is heightprog.geodsl_base. heightprog.run registers this module under the name of
heightprog.geodsl_base, so the writer and the executor use it without change.
"""
import ast
import re
import math
import os
import sys

import numpy as np

from heightprog import regions as R

LAYERS = {
    "SVF": "sky view factor, 0..1",
    "OBJECT_HEIGHT": "height of objects (buildings, trees) above the ground (nDSM), metres",
    "HEIGHT": ("absolute height of the surface above sea level (DSM), metres: what the questions call the height "
               "or elevation of an area; also used for lines of sight"),
    "BUILDING": "building mask, 1 on building pixels else 0",
    "NATURE": "natural cover mask (forest, water, agriculture, grass), 1 / 0",
    "EDGES": "binary edge map of the RGB image (Canny), 1 / 0",
    "GRADIENT": "RGB gradient magnitude (Sobel), 0..~1000",
    "BRIGHTNESS": "RGB grey level, 0..1",
    "TREE": "tree mask, 1 on tree pixels else 0",
    "GROUND": "height of the bare ground above sea level (HEIGHT minus OBJECT_HEIGHT), metres",
    "SLOPE": "slope of the bare ground (GROUND smoothed over 5 x 5 m), degrees",
}
FUNCS = {
    "mean": (("layer", "opt"), {}, None, "mean of a layer over region o (value at the pixel if o is a point)"),
    "std": (("layer", "opt"), {}, "region", "standard deviation of a layer over region o"),
    "var": (("layer", "opt"), {}, "region", "variance of a layer over region o"),
    "at": (("layer", "opt"), {}, "point", "value of a layer at point o"),
    "window_mean": (("layer", "opt", "num"), {}, "point", "mean of a layer in the (2r+1)^2 window around point o"),
    "window_std": (("layer", "opt", "num"), {}, "point", "std of a layer in the (2r+1)^2 window around point o"),
    "masked_mean": (("layer", "layer", "opt"), {}, "region",
                    "mean of the first layer over pixels of region o where the mask layer is 1 (0 if none)"),
    "viewshed": (("opt",), {"eye": 2.0, "max_dist": 100.0}, "point",
                 "mean free line-of-sight length over 8 directions from point o, as a fraction of max_dist px"),
    "exp": (("num",), {}, None, "e**x"),
    "abs": (("num",), {}, None, "|x|"),
    "min": (("num", "num"), {}, None, "smaller of two numbers"),
    "max": (("num", "num"), {}, None, "larger of two numbers"),
    "ifelse": (("bool", "num", "num"), {}, None, "a if cond else b"),
    "count": (("layer", "opt"), {}, "region",
              "number of separate objects of a mask layer (connected blobs of at least 20 m^2) lying at least "
              "half inside region o"),
    "object_max": (("layer", "layer", "opt"), {}, "region",
                   "over the objects of the mask (second layer; blobs of at least 50 m^2, at least half inside region o), "
                   "the largest per-object median of the first layer; 0 if there is none"),
    "clearance": (("num",), {}, "pair",
                  "how far (m) anything rises above the straight sight line between the two points of the question, "
                  "with eyes x m above the ground at both ends; above 0 means the view is blocked"),
}
ANSWERS = {
    "pick_max": "the option with the largest score",
    "pick_min": "the option with the smallest score",
    "rank_desc": "all options ordered from largest to smallest score",
    "rank_asc": "all options ordered from smallest to largest score",
    "value": ("the score of the target region or target point rounded to a multiple of `step`: step=0.1 gives one "
              "decimal place (0.7), step=10 gives tens (70); keyword `unit` is appended, e.g. unit=\"m\""),
    "yes_no": "Yes if the condition holds, else No, e.g. yes_no(x < 0)",
    "top_classes": "the k land-cover classes with the largest area in the whole tile, e.g. top_classes(k=3)",
    "classes_present": "every land-cover class covering more than min_share of the whole tile, e.g. classes_present(min_share=0)",
}
CLASS_NAMES = {0: "others", 1: "forest", 2: "water", 3: "agricultural", 4: "residential", 5: "grassland",
               6: "railways", 7: "roads", 8: "commercial", 9: "bare_soil", 10: "buildings"}
SET_ANSWERS = {"top_classes": {"k": 3.0}, "classes_present": {"min_share": 0.0}}


class ProgramError(Exception):
    pass


def options_of(text):
    """('regions', [(label, box)], one) | ('points', [(label, x, y)], one) | ('target', box, size).

    one is True when the question asks to choose a single option ("Please choose from"), so the
    answer must come from pick_max / pick_min rather than an ordering.
    """
    one = "Please choose from" in text
    boxes = R.labelled_boxes(text)
    if boxes:
        return ("regions", list(boxes.items()), one)
    pts = R.point_options(text)
    if pts:
        return ("points", pts, one)
    b = R.single_box(text)
    if b:
        return ("target", b, R.region_size(text))
    inline = [(float(x), float(y)) for x, y in _INLINE_POINT.findall(text)]
    if len(inline) == 1:
        return ("tpoint", inline[0])
    if len(inline) == 2:
        return ("pair", inline)
    return ("none",)


_INLINE_POINT = re.compile(r"\((\d+(?:\.\d+)?)%,\s*(\d+(?:\.\d+)?)%\)")


def describe_context(ctx):
    if ctx[0] == "tpoint":
        return "TARGET = one point; o is that point"
    if ctx[0] == "pair":
        return "PAIR = the two points named in the question (o is not used)"
    ask = "; the answer is ONE option" if ctx[0] in ("regions", "points") and ctx[2] else         "; the answer orders all options" if ctx[0] == "regions" else ""
    if ctx[0] == "regions":
        return f"OPTIONS = {len(ctx[1])} rectangular regions ({', '.join(k for k, _ in ctx[1])}); o is a region{ask}"
    if ctx[0] == "points":
        return f"OPTIONS = {len(ctx[1])} candidate points; o is a point{ask}"
    if ctx[0] == "target":
        return "TARGET = one rectangular region; o is that region"
    return "no regions or points found in the question"


def _kind(ctx):
    return {"regions": "region", "points": "point", "target": "region", "tpoint": "point", "pair": "pair"}.get(ctx[0])


def check(src, ctx):
    """Parse and type-check; returns the AST. Raises ProgramError with a readable message."""
    try:
        tree = ast.parse(src.strip(), mode="eval")
    except SyntaxError as e:
        raise ProgramError(f"syntax error: {e.msg}")
    top = tree.body
    if not (isinstance(top, ast.Call) and isinstance(top.func, ast.Name) and top.func.id in ANSWERS):
        raise ProgramError(f"the program must be one call to {', '.join(ANSWERS)}")
    name = top.func.id
    if name in SET_ANSWERS:
        if top.args:
            raise ProgramError(f"{name}() takes only the keyword {', '.join(SET_ANSWERS[name])}")
        for kw in top.keywords:
            if kw.arg not in SET_ANSWERS[name]:
                raise ProgramError(f"{name}() has no keyword '{kw.arg}'")
            if _type(kw.value, ctx) != "num":
                raise ProgramError(f"{name}({kw.arg}=...) must be a number")
        return tree
    if name == "yes_no":
        if top.keywords or len(top.args) != 1:
            raise ProgramError("yes_no() takes exactly one condition, e.g. yes_no(x < 0)")
        if ctx[0] in ("regions", "points"):
            raise ProgramError("yes_no(...) is for questions without answer options")
        if _type(top.args[0], ctx) != "bool":
            raise ProgramError("yes_no() needs a comparison such as x < 0")
        return tree
    if name == "value":
        if ctx[0] not in ("target", "tpoint"):
            raise ProgramError("value(...) needs a single TARGET region or point; "
                               + ("this question has OPTIONS" if ctx[0] in ("regions", "points") else
                                  "this question has a PAIR of points" if ctx[0] == "pair" else
                                  "no regions or points were found in this question"))
        for kw in top.keywords:
            if kw.arg not in ("step", "unit"):
                raise ProgramError(f"value() has no keyword '{kw.arg}'")
    else:
        if ctx[0] not in ("regions", "points"):
            raise ProgramError(f"{name}(...) needs OPTIONS; this question has "
                               + {"target": "a single TARGET region", "tpoint": "a single TARGET point",
                                  "pair": "a PAIR of points"}.get(ctx[0], "no options"))
        if name.startswith("rank") and ctx[0] != "regions":
            raise ProgramError("rank_desc / rank_asc are for region options")
        if name.startswith("rank") and ctx[2]:
            raise ProgramError("the question asks for one option; use pick_max or pick_min")
        if name.startswith("pick") and not ctx[2]:
            raise ProgramError("the question asks to order all options; use rank_desc or rank_asc")
        if top.keywords:
            raise ProgramError(f"{name}() takes no keywords")
    if len(top.args) != 1:
        raise ProgramError(f"{name}() takes exactly one score expression")
    if _type(top.args[0], ctx) != "num":
        raise ProgramError(f"the score given to {name}() must be a number")
    return tree


def _type(n, ctx):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return "num"
    if isinstance(n, ast.Name):
        if n.id == "o":
            if ctx[0] == "pair":
                raise ProgramError("o is not defined when the question names a PAIR of points")
            return "opt"
        if n.id in LAYERS:
            return "layer"
        raise ProgramError(f"unknown name '{n.id}' (layers: {', '.join(LAYERS)}; option variable: o)")
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        if _type(n.operand, ctx) != "num":
            raise ProgramError("unary minus needs a number")
        return "num"
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
        if _type(n.left, ctx) != "num" or _type(n.right, ctx) != "num":
            raise ProgramError("arithmetic is only defined on numbers (wrap layers in mean/at/...)")
        return "num"
    if isinstance(n, ast.Compare):
        if len(n.ops) != 1 or not isinstance(n.ops[0], (ast.Lt, ast.Gt, ast.LtE, ast.GtE)):
            raise ProgramError("only single comparisons <, >, <=, >= are allowed")
        if _type(n.left, ctx) != "num" or _type(n.comparators[0], ctx) != "num":
            raise ProgramError("comparisons are only defined on numbers")
        return "bool"
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        f = n.func.id
        if f in ANSWERS:
            raise ProgramError(f"{f}() may only appear once, at the top")
        if f not in FUNCS:
            raise ProgramError(f"unknown function '{f}' (available: {', '.join(FUNCS)})")
        kinds, kw_def, need, _ = FUNCS[f]
        if len(n.args) != len(kinds):
            raise ProgramError(f"{f}() takes {len(kinds)} positional arguments ({', '.join(kinds)})")
        for a, k in zip(n.args, kinds):
            t = _type(a, ctx)
            if t != k:
                raise ProgramError(f"{f}(): expected {k}, got {t}")
        for kw in n.keywords:
            if kw.arg not in kw_def:
                raise ProgramError(f"{f}() has no keyword '{kw.arg}'")
            if _type(kw.value, ctx) != "num":
                raise ProgramError(f"{f}({kw.arg}=...) must be a number")
        if need and need != _kind(ctx):
            raise ProgramError(f"{f}() needs o to be a {need}, but o is a {_kind(ctx)} in this question")
        return "num"
    raise ProgramError(f"unsupported expression: {ast.dump(n)[:60]}")


class Opt:
    def __init__(self, kind, label, box=None, size=None, mode="edges", x=None, y=None):
        self.kind, self.label, self.box, self.size, self.mode, self.x, self.y = kind, label, box, size, mode, x, y


def _layer(t, name):
    if name == "SVF":
        return t["svf"]
    if name == "OBJECT_HEIGHT":
        return t["nd"]
    if name == "HEIGHT":
        return t["vh"]
    if name == "BUILDING":
        return (t["seg"] == 10).astype(np.float64)
    if name == "NATURE":
        return np.isin(t["seg"], (1, 2, 3, 5)).astype(np.float64)
    if name == "EDGES":
        return t["canny"]
    if name == "GRADIENT":
        return t["edge"]
    if name == "BRIGHTNESS":
        return t["gray"] / 255
    if name == "TREE":
        return (t["seg"] == 1).astype(np.float64)
    if name == "GROUND":
        return t["vh"] - t["nd"]
    if name == "SLOPE":
        import cv2
        g = cv2.blur(np.asarray(t["vh"] - t["nd"], np.float64), (5, 5), borderType=cv2.BORDER_REFLECT)
        gy, gx = np.gradient(g)
        return np.degrees(np.arctan(np.hypot(gx, gy)))
    raise ProgramError(name)


def _objects(cache, name, mask):
    """4-connected blobs of a mask layer: (label image, areas), cached per layer name."""
    key = ("objects", name)
    if key not in cache:
        import cv2
        n, lab, st, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), connectivity=4)
        cache[key] = (lab, st[:, cv2.CC_STAT_AREA].astype(np.int64))
    return cache[key]


def _inside(lab, areas, o, min_area):
    """Labels of blobs with at least min_area px, at least half of them inside region o."""
    r0, r1, c0, c1 = R.box_px(o.box, o.size, o.mode)
    k = np.bincount(lab[r0:r1, c0:c1].ravel(), minlength=len(areas))
    ok = (areas >= min_area) & (k >= 0.5 * areas)
    ok[0] = False
    return np.flatnonzero(ok)


def _clearance(h, gnd, a, b, eye):
    """Largest height (m) of the surface above the sight line between points a and b ((x%, y%) each)."""
    (ra, ca), (rb, cb) = _px(*a), _px(*b)
    L = float(np.hypot(rb - ra, cb - ca))
    ts = np.arange(2.0, L - 2.0 + 1e-9, 0.5)
    if not len(ts):
        return -1.0
    r = np.clip(np.round(ra + (rb - ra) * ts / L).astype(int), 0, R.H - 1)
    c = np.clip(np.round(ca + (cb - ca) * ts / L).astype(int), 0, R.W - 1)
    za, zb = gnd[ra, ca] + eye, gnd[rb, cb] + eye
    return float(np.max(h[r, c] - (za + (zb - za) * ts / L)))


def _px(x, y):
    return min(int(round(y / 100 * R.H)), R.H - 1), min(int(round(x / 100 * R.W)), R.W - 1)


def _win(a, r, c, w):
    w = int(round(w))
    return a[max(r - w, 0):r + w + 1, max(c - w, 0):c + w + 1]


def _crop(a, o):
    r0, r1, c0, c1 = R.box_px(o.box, o.size, o.mode)
    return a[r0:r1, c0:c1]


def _viewshed(h, r, c, eye, max_dist):
    from heightprog import composite_metrics as C
    return C.viewshed(h, r, c, eye, int(round(max_dist)))


def _eval(n, t, o, cache):
    if isinstance(n, ast.Constant):
        return float(n.value)
    if isinstance(n, ast.Name):
        return o if n.id == "o" else n.id
    if isinstance(n, ast.UnaryOp):
        v = _eval(n.operand, t, o, cache)
        return -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.BinOp):
        a, b = _eval(n.left, t, o, cache), _eval(n.right, t, o, cache)
        if isinstance(n.op, ast.Add):
            return a + b
        if isinstance(n.op, ast.Sub):
            return a - b
        if isinstance(n.op, ast.Mult):
            return a * b
        if isinstance(n.op, ast.Div):
            return a / b if b != 0 else 0.
        return a ** b if a >= 0 or float(b).is_integer() else 0.
    if isinstance(n, ast.Compare):
        a, b = _eval(n.left, t, o, cache), _eval(n.comparators[0], t, o, cache)
        op = n.ops[0]
        return (a < b) if isinstance(op, ast.Lt) else (a > b) if isinstance(op, ast.Gt) else \
            (a <= b) if isinstance(op, ast.LtE) else (a >= b)
    f = n.func.id
    args = [_eval(a, t, o, cache) for a in n.args]
    kw = dict(FUNCS[f][1])
    kw.update({k.arg: _eval(k.value, t, o, cache) for k in n.keywords})
    if f == "exp":
        return math.exp(min(args[0], 700.))
    if f == "abs":
        return abs(args[0])
    if f == "min":
        return min(args)
    if f == "max":
        return max(args)
    if f == "ifelse":
        return args[1] if args[0] else args[2]
    if f == "viewshed":
        r, c = _px(o.x, o.y)
        return _viewshed(t["vh"], r, c, kw["eye"], kw["max_dist"])
    if f == "clearance":
        return _clearance(t["vh"], t["vh"] - t["nd"], t["_pair"][0], t["_pair"][1], args[0])
    lay = cache.setdefault(args[0], _layer(t, args[0]))
    if f == "count":
        lab, areas = _objects(cache, args[0], lay)
        return float(len(_inside(lab, areas, o, 20)))
    if f == "object_max":
        m = cache.setdefault(args[1], _layer(t, args[1]))
        lab, areas = _objects(cache, args[1], m)
        ids = _inside(lab, areas, o, 50)
        if not len(ids):
            return 0.
        flat, labs = lay.ravel(), lab.ravel()
        return float(max(np.median(flat[labs == i]) for i in ids))
    if f == "masked_mean":
        m = cache.setdefault(args[1], _layer(t, args[1]))
        a, mm = _crop(lay, o), _crop(m, o)
        return float(a[mm > 0].mean()) if (mm > 0).any() else 0.
    if o.kind == "point":
        r, c = _px(o.x, o.y)
        if f in ("mean", "at"):
            return float(lay[r, c])
        w = _win(lay, r, c, args[2])
        return float(w.mean() if f == "window_mean" else w.std())
    s = _crop(lay, o)
    return float(s.mean() if f == "mean" else s.std() if f == "std" else s.var())


def _fmt_value(v, step, unit):
    dec = max(0, -int(math.floor(math.log10(step)))) if step < 1 else 0
    s = f"{round(round(v / step) * step, dec):.{dec}f}"
    return f"{s} {unit}" if unit else s


def execute(tree, ctx, t):
    """Deterministic answer string for a checked program on tile data t (dict of arrays)."""
    top = tree.body
    name = top.func.id
    if name in SET_ANSWERS:
        kw = dict(SET_ANSWERS[name])
        kw.update({k.arg: float(_eval(k.value, t, None, {})) for k in top.keywords})
        lc = t["lc"]
        share = {c: float((lc == c).mean()) for c in CLASS_NAMES}
        if name == "top_classes":
            pick = sorted((c for c in share if share[c] > 0), key=lambda c: -share[c])[:int(round(kw["k"]))]
        else:
            pick = [c for c in CLASS_NAMES if share[c] > kw["min_share"]]
        names = [CLASS_NAMES[c] for c in pick]
        names += [n for n in t.get("lc_extra", ()) if name == "classes_present" and n not in names]
        return ", ".join(names)
    expr = top.args[0]
    cache = {}
    if ctx[0] == "pair":
        t = {**t, "_pair": ctx[1]}
    if ctx[0] in ("target", "tpoint", "pair"):
        o = (Opt("region", "", box=ctx[1], size=ctx[2], mode="center" if ctx[2] else "edges") if ctx[0] == "target"
             else Opt("point", "", x=ctx[1][0], y=ctx[1][1]) if ctx[0] == "tpoint" else None)
        if name == "yes_no":
            return "Yes" if _eval(expr, t, o, cache) else "No"
        kw = {k.arg: k.value.value for k in top.keywords}
        return _fmt_value(_eval(expr, t, o, cache), float(kw.get("step", 0.1)), kw.get("unit", ""))
    if ctx[0] == "regions":
        opts = [Opt("region", "Region " + k, box=b) for k, b in ctx[1]]
    else:
        opts = [Opt("point", lab, x=x, y=y) for lab, x, y in ctx[1]]
    sc = [_eval(expr, t, o, cache) for o in opts]
    if name in ("pick_max", "pick_min"):
        i = int(np.argmax(sc) if name == "pick_max" else np.argmin(sc))
        return opts[i].label
    order = sorted(range(len(opts)), key=lambda i: sc[i], reverse=(name == "rank_desc"))
    return ", ".join(opts[i].label for i in order)


def option_scores(tree, ctx, t):
    """(answer kind, [(label, score)]) of a checked score-based program, before the answer is formed.

    kind is the answer call (pick_max, pick_min, rank_desc, rank_asc, value); for value the list has the
    single unrounded target score.
    """
    top = tree.body
    name, expr = top.func.id, top.args[0]
    cache = {}
    if name == "value":
        o = Opt("region", "", box=ctx[1], size=ctx[2], mode="center" if ctx[2] else "edges")
        return name, [("", _eval(expr, t, o, cache))]
    if ctx[0] == "regions":
        opts = [Opt("region", "Region " + k, box=b) for k, b in ctx[1]]
    else:
        opts = [Opt("point", lab, x=x, y=y) for lab, x, y in ctx[1]]
    return name, [(o.label, _eval(expr, t, o, cache)) for o in opts]


def dummy_tile(seed=0):
    """Random arrays with the real layer names and value ranges, for dry runs."""
    g = np.random.default_rng(seed)
    return {"svf": g.random((R.H, R.W)), "nd": g.random((R.H, R.W)) * 20, "vh": g.random((R.H, R.W)) * 20,
            "h": g.random((R.H, R.W)) * 20, "seg": g.integers(1, 11, (R.H, R.W)), "lc": g.integers(0, 11, (R.H, R.W)),
            "canny": (g.random((R.H, R.W)) > .9).astype(np.float64), "edge": g.random((R.H, R.W)) * 500,
            "gray": g.random((R.H, R.W)) * 255}


def run_checked(src, ctx, t=None):
    """check + execute; with t=None it is a dry run on a random tile."""
    tree = check(src, ctx)
    try:
        return execute(tree, ctx, t if t is not None else dummy_tile())
    except ProgramError:
        raise
    except Exception as e:
        raise ProgramError(f"runtime error: {type(e).__name__}: {e}")


def reference_programs():
    """The scoring formulas of the Geo3DVQA categories written in GeoDSL, for the self-test."""
    return {
        "hard_pixel": "value(mean(SVF, o), step=0.1)",
        "sun_exposure": "pick_max(mean(SVF, o))",
        "hard_ranking": "rank_desc(mean(SVF, o))",
        "regional_svf_variability": None,
        "sky_visibility": "pick_max(0.7 * at(SVF, o) - 0.3 * window_mean(BUILDING, o, 4))",
        "openness_assessment": ("pick_max(0.5 * (mean(SVF, o) + 0.5 * std(SVF, o)) / 1.25 + 0.25 * mean(SVF, o)"
                                " + 0.15 * (1 - mean(BUILDING, o)) + 0.05 * exp(-std(HEIGHT, o) / 5)"
                                " + 0.05 * exp(-var(GRADIENT, o) / 500))"),
        "urban_density": ("pick_max(0.4 * mean(BUILDING, o) + 0.3 * mean(BUILDING, o) * min(20, masked_mean(OBJECT_HEIGHT, "
                          "BUILDING, o) / 3.5) / 5 + 0.15 * ifelse(mean(NATURE, o) > 0.5, 0, 1 - mean(SVF, o))"
                          " + 0.1 * mean(EDGES, o) + 0.05 * (1 - mean(BRIGHTNESS, o)))"),
        "visibility_range": ("pick_max(0.6 * viewshed(o, eye=2.0, max_dist=100) + 0.25 * at(SVF, o)"
                             " + 0.15 * exp(-(window_std(HEIGHT, o, 5) - 10) ** 2 / 200))"),
        "highest_region": "pick_max(mean(HEIGHT, o))",
        "height_average": "value(mean(HEIGHT, o), step=10, unit=\"m\")",
        "land_use": "top_classes(k=3)",
        "landcover_type": "classes_present(min_share=0)",
    }
