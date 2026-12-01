"""Execution of baselines.visual_programs.vipergpt programs (and compiled step lists) with HeightProg's ground sensor
(Copernicus GLO-30, beta = 1): heightprog.executor.add_layers is extended as heightprog.ground_sensor does.

    python -m baselines.visual_programs.run_with_ground exec --bench altibench|geo3dvqa ... --dem_dir GLO30 --dem_beta 1     (arguments of vipergpt exec)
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


argv = sys.argv[1:]
dem_dir = pop(argv, "--dem_dir")
beta = float(pop(argv, "--dem_beta", "0"))
if "--bench" in argv and argv[argv.index("--bench") + 1] == "altibench":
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
sys.argv = ["vipergpt.py"] + argv
runpy.run_path(os.path.join(HERE, "vipergpt.py"), run_name="__main__")
