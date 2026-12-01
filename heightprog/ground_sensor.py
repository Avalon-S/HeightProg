"""Execution with the ground sensor (Copernicus GLO-30).

    python -m heightprog.ground_sensor run exec --bank questions.jsonl --programs programs.jsonl --tiles TILES --svf_dir D --height_dir D --seg_dir D --dem_dir GLO30 --dem_beta 1 --out exec.jsonl
    python -m heightprog.ground_sensor executor test --programs programs.jsonl --tiles GEONRW --svf_dir D --height_dir D --seg_dir D --dem_dir GLO30 --dem_beta 1 --out exec.jsonl

The first form is AltiBench (heightprog.run), the second Geo3DVQA (heightprog.executor). The executor's add_layers
runs first. When the tile uses predicted heights, HEIGHT becomes GROUND + OBJECT_HEIGHT with
GROUND = GLO-30 - beta * (predicted OBJECT_HEIGHT averaged over 31 x 31 m); the GLO-30 grid comes from sensors.glo30
(10 m, bilinear to 1 m). GROUND and SLOPE follow from HEIGHT, so GeoDSL, the programs and the other layers do not
change. Runs on reference maps are unchanged.
"""
import os
import runpy
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def pop(argv, name, default=None):
    if name not in argv:
        return default
    i = argv.index(name)
    v = argv[i + 1]
    del argv[i:i + 2]
    return v


target = sys.argv[1]
argv = sys.argv[2:]
dem_dir = pop(argv, "--dem_dir")
beta = float(pop(argv, "--dem_beta", "0"))
if target == "run":
    from heightprog import geodsl
    sys.modules["heightprog.geodsl_base"] = geodsl
from heightprog import executor as E

_add = E.add_layers


def add_layers(t, row, args):
    t = _add(t, row, args)
    if args.height_dir and dem_dir:
        import cv2
        z = np.load(os.path.join(dem_dir, row["image"].replace("_rgb.jp2", "_dem10.npy"))).astype(np.float64)
        g = cv2.resize(z, (t["nd"].shape[1], t["nd"].shape[0]), interpolation=cv2.INTER_LINEAR)
        if beta:
            g = g - beta * cv2.blur(np.asarray(t["nd"], np.float64), (31, 31), borderType=cv2.BORDER_REFLECT)
        t["vh"] = g + t["nd"]
    return t


E.add_layers = add_layers
sys.argv = [target + ".py"] + argv
if target == "executor":
    E.main()
else:
    runpy.run_path(os.path.join(HERE, target + ".py"), run_name="__main__")
