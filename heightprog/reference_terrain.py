"""Execution on AltiBench reference maps with the LiDAR terrain model from which the answers are computed.

    python -m heightprog.reference_terrain run exec --bank questions.jsonl --programs programs.jsonl --tiles TILES --svf_dir TILES/svf [--seg_dir D] --out exec.jsonl

Without --height_dir, heightprog.composite_metrics.load_tile estimates the ground from the surface model by a 100 m
grey opening (the Geo3DVQA convention). AltiBench tiles carry the LiDAR terrain model (<x>_<y>_dtm.npy), so here
OBJECT_HEIGHT = max(DSM - DTM, 0) and GROUND = min(DSM, DTM); pixels without a terrain value keep the estimate. Runs
with --height_dir (predicted maps) are unchanged.
"""
import os
import runpy
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

target = sys.argv[1]
argv = sys.argv[2:]
if target == "run":
    from heightprog import geodsl
    sys.modules["heightprog.geodsl_base"] = geodsl
from heightprog import executor as E

_add = E.add_layers


def add_layers(t, row, args):
    t = _add(t, row, args)
    if not args.height_dir:
        stem = os.path.join(args.tiles, row["image"].replace("_rgb.jp2", ""))
        dtm = np.load(stem + "_dtm.npy").astype(np.float64)
        ok = np.isfinite(dtm)
        dsm = np.asarray(t["vh"], np.float64)
        t["nd"] = np.where(ok, np.maximum(dsm - np.where(ok, dtm, 0.0), 0.0), t["nd"])
    return t


E.add_layers = add_layers
sys.argv = [target + ".py"] + argv
if target == "executor":
    E.main()
else:
    runpy.run_path(os.path.join(HERE, target + ".py"), run_name="__main__")
