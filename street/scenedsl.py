"""SceneDSL: typed programs for region questions on street-level images, with checker, executor and scale check.

A program is one expression over the question's regions R0, R1 (Region [0], Region [1]) or, inside pick_max /
pick_min, the option variable `o`:

    yes_no(height(R0) > height(R1))
    pick_min(distance_from_viewer(o))
    value(horizontal_distance(R0, R1))
    clock(R0, R1)

Each region is the set of 3D points the depth sensor gives inside the region's mask (camera at the origin).
Frame: x to the viewer's right, y up, z away from the viewer. Units: metres. Conventions that the benchmark does not
fix are module settings (CONV), chosen on the development split and set with --conv of street.executor.
"""
import ast
import math

import numpy as np

CONV_CHOICES = {
    "frame": ("camera", "gravity"),
    "hdist": ("x", "xz"),
    "vdist": ("centre", "gap"),
    "dist": ("centre", "closest"),
    "front": ("centre", "nearest"),
}
CONV = {k: v[0] for k, v in CONV_CHOICES.items()}

UNARY = {
    "width": "horizontal extent of the object across the view (m)",
    "height": "vertical extent of the object (m)",
    "depth": "extent of the object along the viewing direction (m)",
    "size": "volume of the object's 3D box, width * height * depth (m^3)",
    "left_right": "horizontal position of the object's centre; larger = further to the viewer's right (m)",
    "elevation": "vertical position of the object's centre; larger = higher up (m)",
    "distance_from_viewer": "how far the object is from the viewer along the viewing direction (m)",
}
BINARY = {
    "distance": "straight-line 3D distance between two objects (m)",
    "horizontal_distance": "horizontal distance between two objects (m)",
    "vertical_distance": "vertical distance between two objects (m)",
}
ANSWERS = {
    "yes_no": "Yes if the comparison holds, else No, e.g. yes_no(width(R0) > width(R1))",
    "pick_max": "the region (R0 or R1) whose score, written with o, is the largest, e.g. pick_max(width(o))",
    "pick_min": "the region (R0 or R1) whose score, written with o, is the smallest",
    "value": "a number in metres, e.g. value(width(R0))",
    "clock": ("clock(A, B): standing at region A and facing the same way as the camera (12 o'clock = straight ahead, "
              "away from the viewer; 3 o'clock = to the right), the clock direction (1..12) in which region B lies"),
}
DEGREE = {"width": 1, "height": 1, "depth": 1, "size": 3, "left_right": 1, "elevation": 1,
          "distance_from_viewer": 1, "distance": 1, "horizontal_distance": 1, "vertical_distance": 1}


class ProgramError(Exception):
    pass


def rle_decode(rle):
    """COCO compressed RLE (dict with size [h, w] and counts str) -> bool mask (h, w)."""
    h, w = rle["size"]
    s = rle["counts"].encode() if isinstance(rle["counts"], str) else rle["counts"]
    if isinstance(s, list):
        cnts = s
    else:
        cnts, p = [], 0
        while p < len(s):
            x, k, more = 0, 0, 1
            while more:
                c = s[p] - 48
                x |= (c & 0x1F) << (5 * k)
                more = c & 0x20
                p += 1
                k += 1
                if not more and (c & 0x10):
                    x |= -1 << (5 * k)
            if len(cnts) > 2:
                x += cnts[-2]
            cnts.append(x)
    flat = np.zeros(h * w, bool)
    pos, val = 0, False
    for c in cnts:
        if val:
            flat[pos:pos + c] = True
        pos += c
        val = not val
    return flat.reshape(w, h).T


class Region:
    """Sensor points of one region in the working frame (x right, y up, z away), trimmed box per axis."""

    def __init__(self, pts):
        if len(pts) < 3:
            raise ProgramError("region has no depth points")
        self.p = pts
        self.lo = np.percentile(pts, 2, axis=0)
        self.hi = np.percentile(pts, 98, axis=0)
        self.c = np.median(pts, axis=0)
        inside = np.all((pts >= self.lo) & (pts <= self.hi), axis=1)
        self.core = pts[inside] if inside.sum() >= 3 else pts


def to_frame(cam_pts, up):
    """Camera points (x right, y down, z forward) -> working frame (x right, y up, z away).

    frame 'camera': flip y. frame 'gravity': rotate so that the estimated up vector `up` (camera coords) is +y,
    keeping the viewing direction's horizontal part as +z.
    """
    p = np.asarray(cam_pts, np.float64)
    if CONV["frame"] == "gravity" and up is not None:
        u = np.asarray(up, np.float64)
        u = u / np.linalg.norm(u)
        f = np.array([0.0, 0.0, 1.0]) - u * u[2]
        f /= np.linalg.norm(f)
        r = np.cross(f, u)
        return np.stack([p @ r, p @ u, p @ f], axis=1)
    return np.stack([p[:, 0], -p[:, 1], p[:, 2]], axis=1)


def _closest(a, b, cap=1500):
    rs = np.random.RandomState(0)
    a = a.core[rs.choice(len(a.core), min(cap, len(a.core)), replace=False)]
    b = b.core[rs.choice(len(b.core), min(cap, len(b.core)), replace=False)]
    best = np.inf
    for i in range(0, len(a), 256):
        d = ((a[i:i + 256, None, :] - b[None, :, :]) ** 2).sum(-1)
        best = min(best, float(d.min()))
    return math.sqrt(best)


def f_unary(name, a):
    w, h, d = a.hi - a.lo
    if name == "width":
        return float(w)
    if name == "height":
        return float(h)
    if name == "depth":
        return float(d)
    if name == "size":
        return float(w * h * d)
    if name == "left_right":
        return float(a.c[0])
    if name == "elevation":
        return float(a.c[1])
    if name == "distance_from_viewer":
        return float(a.c[2] if CONV["front"] == "centre" else a.lo[2])
    raise ProgramError(f"unknown function {name}")


def f_binary(name, a, b):
    if name == "distance":
        return float(np.linalg.norm(a.c - b.c)) if CONV["dist"] == "centre" else _closest(a, b)
    if name == "horizontal_distance":
        if CONV["hdist"] == "x":
            return float(abs(a.c[0] - b.c[0]))
        return float(math.hypot(a.c[0] - b.c[0], a.c[2] - b.c[2]))
    if name == "vertical_distance":
        if CONV["vdist"] == "centre":
            return float(abs(a.c[1] - b.c[1]))
        return float(max(0.0, max(a.lo[1], b.lo[1]) - min(a.hi[1], b.hi[1])))
    raise ProgramError(f"unknown function {name}")


def clock_of(a, b):
    """Benchmark generator convention: theta = atan2(dx_left, dz) in [0, 360), hour = 12 - floor(theta / 30)."""
    dx_left = -(b.c[0] - a.c[0])
    dz = b.c[2] - a.c[2]
    th = (math.degrees(math.atan2(dx_left, dz)) + 360.0) % 360.0
    return int(12 - th // 30)


def _names(n):
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _num(n, regions, opt):
    """Type-check a numeric expression; returns its scaling degree (None if not homogeneous)."""
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return 0
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        return _num(n.operand, regions, opt)
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        a, b = _num(n.left, regions, opt), _num(n.right, regions, opt)
        if a is None or b is None:
            return None
        if isinstance(n.op, (ast.Add, ast.Sub)):
            if a == b:
                return a
            return None
        return a + b if isinstance(n.op, ast.Mult) else a - b
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        f = n.func.id
        if n.keywords:
            raise ProgramError(f"{f}() takes no keywords")
        if f in UNARY:
            if len(n.args) != 1:
                raise ProgramError(f"{f}() takes one region")
            _region(n.args[0], regions, opt)
            return DEGREE[f]
        if f in BINARY:
            if len(n.args) != 2:
                raise ProgramError(f"{f}() takes two regions")
            for x in n.args:
                _region(x, regions, opt)
            return DEGREE[f]
        if f in ANSWERS:
            raise ProgramError(f"{f}() can only be the outermost call")
        raise ProgramError(f"unknown function '{f}'; use only {', '.join(list(UNARY) + list(BINARY))}")
    if isinstance(n, ast.Name):
        raise ProgramError(f"'{n.id}' is a region; pass it to a function such as width({n.id})")
    raise ProgramError(f"unsupported expression: {ast.dump(n)[:60]}")


def _region(n, regions, opt):
    if not isinstance(n, ast.Name):
        raise ProgramError("functions take regions (R0, R1 or o), not expressions")
    if n.id == "o":
        if not opt:
            raise ProgramError("o is only allowed inside pick_max / pick_min")
        return
    if n.id not in regions:
        raise ProgramError(f"unknown region '{n.id}'; this question has {', '.join(regions)}")


def check(src, n_regions):
    """Parse and type-check; returns (tree, scale check) with scale check 'INV' (answer unchanged by any
    per-image rescaling of the depth) or 'NOT'."""
    regions = [f"R{i}" for i in range(n_regions)]
    try:
        tree = ast.parse(src.strip(), mode="eval")
    except SyntaxError as e:
        raise ProgramError(f"syntax error: {e.msg}")
    top = tree.body
    if not (isinstance(top, ast.Call) and isinstance(top.func, ast.Name) and top.func.id in ANSWERS):
        raise ProgramError(f"the program must be one call to {', '.join(ANSWERS)}")
    name = top.func.id
    if top.keywords:
        raise ProgramError(f"{name}() takes no keywords")
    if name == "clock":
        if len(top.args) != 2:
            raise ProgramError("clock() takes two regions: clock(A, B)")
        for x in top.args:
            _region(x, regions, False)
        return tree, "INV"
    if len(top.args) != 1:
        if name in ("pick_max", "pick_min"):
            raise ProgramError(f"{name}() takes one score written with o, e.g. {name}(width(o)); o stands for "
                               "each region in turn")
        raise ProgramError(f"{name}() takes exactly one argument")
    arg = top.args[0]
    if name == "yes_no":
        if not (isinstance(arg, ast.Compare) and len(arg.ops) == 1 and isinstance(arg.ops[0], (ast.Gt, ast.Lt, ast.GtE, ast.LtE))):
            raise ProgramError("yes_no() needs one comparison such as a > b")
        a, b = _num(arg.left, regions, False), _num(arg.comparators[0], regions, False)
        return tree, "INV" if (a is not None and a == b) else "NOT"
    if name != "yes_no" and any(isinstance(x, ast.Compare) for x in ast.walk(arg)):
        raise ProgramError(f"{name}() cannot take a comparison; a yes/no question is answered with "
                           "yes_no(...), e.g. yes_no(width(R0) > width(R1))")
    if name in ("pick_max", "pick_min"):
        if n_regions < 2:
            raise ProgramError(f"{name}() needs two regions")
        if "o" not in _names(arg):
            raise ProgramError(f"the score in {name}() must use o")
        k = _num(arg, regions, True)
        return tree, "INV" if k is not None else "NOT"
    k = _num(arg, regions, False)
    return tree, "INV" if k == 0 else "NOT"


def _eval(n, R, o):
    if isinstance(n, ast.Constant):
        return float(n.value)
    if isinstance(n, ast.UnaryOp):
        v = _eval(n.operand, R, o)
        return -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.BinOp):
        a, b = _eval(n.left, R, o), _eval(n.right, R, o)
        if isinstance(n.op, ast.Add):
            return a + b
        if isinstance(n.op, ast.Sub):
            return a - b
        if isinstance(n.op, ast.Mult):
            return a * b
        if b == 0:
            raise ProgramError("division by zero")
        return a / b
    if isinstance(n, ast.Call):
        args = [o if x.id == "o" else R[int(x.id[1:])] for x in n.args]
        if n.func.id in UNARY:
            return f_unary(n.func.id, args[0])
        return f_binary(n.func.id, args[0], args[1])
    raise ProgramError("bad expression")


def execute(src, regions):
    """regions: list of Region. Returns the answer: 'Yes'/'No', 'Region [k]', metres (float) or clock hour (int)."""
    tree, _ = check(src, len(regions))
    top = tree.body
    name = top.func.id
    if name == "clock":
        a, b = (regions[int(x.id[1:])] for x in top.args)
        return clock_of(a, b)
    arg = top.args[0]
    if name == "yes_no":
        a, b = _eval(arg.left, regions, None), _eval(arg.comparators[0], regions, None)
        op = arg.ops[0]
        ok = a > b if isinstance(op, ast.Gt) else a < b if isinstance(op, ast.Lt) else a >= b if isinstance(op, ast.GtE) else a <= b
        return "Yes" if ok else "No"
    if name in ("pick_max", "pick_min"):
        s = [_eval(arg, regions, r) for r in regions]
        k = int(np.argmax(s) if name == "pick_max" else np.argmin(s))
        return f"Region [{k}]"
    return float(_eval(arg, regions, None))


def dry_run(src, n_regions):
    rs = np.random.RandomState(1)
    regs = [Region(rs.rand(50, 3) + i) for i in range(n_regions)]
    return execute(src, regs)


GRAMMAR = """You write SceneDSL programs that answer questions about objects in one photograph.
The objects are given as regions R0 (Region [0]) and R1 (Region [1]). A depth sensor gives every region's 3D points,
measured from the viewer (the camera), in metres: x points to the viewer's right, y points up, z points away from the viewer.

A program is exactly one call:
{answers}

Inside the call, use arithmetic (+ - * /, numbers, parentheses) over these functions:
{funcs}
yes_no() takes exactly one comparison (<, >, <=, >=). Use only these names. No Python statements, variables or comments.

Example
Question: How deep is Region [0] along the viewing direction?
Regions: R0
<program>value(depth(R0))</program>
"""

DICTIONARY = """
Word meanings (apply them when a question uses these words):
- big / large / small / size of an object: size(o)
- tall / short / height of an object: height(o)
- wide / thin / narrow / width of an object: width(o)
- behind / in front of / closer to or farther (further) from the viewer or camera: distance_from_viewer(o)
- left / right (from the viewer's perspective): left_right(o)
- above / below / higher / lower: elevation(o)
- bigger, taller, wider, behind, farther, more to the right, above, higher mean a LARGER value of the function;
  smaller, shorter, thinner, narrower, in front, closer, more to the left, below, lower mean a SMALLER value
  (use pick_min or <)
- the distance between two objects: distance(A, B); "horizontally": horizontal_distance(A, B);
  "vertically": vertical_distance(A, B)
- "if you are at A, where is B" or an o'clock direction: clock(A, B)
"""

TAIL = ("\nA yes/no question about the regions is answered with yes_no; a question asking which of the two regions "
        "is answered with pick_max or pick_min.\nReply with the program only, inside <program></program>.")


def system_prompt(dictionary=True):
    answers = "\n".join(f"  {k}(...)  -- {v}" for k, v in ANSWERS.items())
    funcs = "\n".join([f"  {k}(R)  -- {v}" for k, v in UNARY.items()] + [f"  {k}(A, B)  -- {v}" for k, v in BINARY.items()])
    s = GRAMMAR.format(answers=answers, funcs=funcs)
    return s + (DICTIONARY if dictionary else "") + TAIL
