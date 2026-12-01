"""Height helpers for Geo3DVQA: surface-model reading, ground estimation and the box statistics of the two height
categories.

  read_tif, dem_path  the surface model of an image (<city>/<x>_<y>_dem.tif)
  dtm_from_dsm        the ground: a grey opening of the surface model with a k x k window followed by a mean filter
  box_stat, to_bin    box mean / median / max, and the 10 m bin of height_average ("X m", rounding rule round or floor)
"""
import os
import sys

import numpy as np
from scipy import ndimage

from heightprog import regions as R

CATS = ("height_average", "highest_region")


def read_tif(path):
    try:
        import tifffile
        return tifffile.imread(path).astype(np.float64)
    except ImportError:
        from PIL import Image
        return np.array(Image.open(path), dtype=np.float64)


def dem_path(root, image):
    return os.path.join(root, image.replace("_rgb.jp2", "_dem.tif"))


def dtm_from_dsm(dsm, k):
    return ndimage.uniform_filter(ndimage.grey_opening(dsm, size=(k, k)), size=k)


def box_stat(a, box, stat):
    r0, r1, c0, c1 = R.box_px(box)
    v = a[r0:r1, c0:c1]
    return {"mean": v.mean, "median": lambda: np.median(v), "max": v.max}[stat]()


def to_bin(v, rule):
    b = int(np.floor(v / 10.0)) * 10 if rule == "floor" else int(round(v / 10.0)) * 10
    return f"{b} m"
