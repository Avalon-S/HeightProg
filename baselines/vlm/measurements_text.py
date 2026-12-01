"""Measurement text of baselines.vlm.altibench_measurements with HeightProg's ground sensor (GLO-30, beta = 1).

    python -m baselines.vlm.measurements_text --bank questions.jsonl --tiles TILES --svf_dir S --height_dir H --seg_dir P --dem_dir GLO30 --out measurements.jsonl

heightprog.executor.add_layers is extended as heightprog.ground_sensor does (HEIGHT = GLO-30 bilinear to 1 m minus the
31 x 31 m mean of the predicted object heights, plus the object heights), so the text reads the same ground as
HeightProg; the text says that the ground elevation is from a global 30 m elevation model.
"""
import os
import sys

import numpy as np

from heightprog import geodsl

sys.modules["heightprog.geodsl_base"] = geodsl
from heightprog import executor as E

argv = sys.argv[1:]
i = argv.index("--dem_dir")
DEM = argv[i + 1]
del argv[i:i + 2]
BETA = 1.0
_add = E.add_layers


def add_layers(t, row, args):
    t = _add(t, row, args)
    if args.height_dir:
        import cv2
        z = np.load(os.path.join(DEM, row["image"].replace("_rgb.jp2", "_dem10.npy"))).astype(np.float64)
        g = cv2.resize(z, (t["nd"].shape[1], t["nd"].shape[0]), interpolation=cv2.INTER_LINEAR)
        g = g - BETA * cv2.blur(np.asarray(t["nd"], np.float64), (31, 31), borderType=cv2.BORDER_REFLECT)
        t["vh"] = g + t["nd"]
    return t


E.add_layers = add_layers
from baselines.vlm import altibench_measurements

altibench_measurements.PREDICTED_GROUND = "from a global 30 m elevation model"
altibench_measurements.measurements_main(argv)
