"""Parsing of region and point specifications in Geo3DVQA-style question text.

Questions state their regions as integer-percent boxes [xmin%, ymin%, xmax%, ymax%] (with or without "xmin=" keys) or
as points (x%, y%) with one decimal. Images are 1000 x 1000 pixels (1 m per pixel). Percentages are rounded, so a box
is known to about +-5 pixels per edge; some questions also give "Region size: WxH pixels".
"""
import re

W = H = 1000

_BOX = r"\[\s*(?:xmin=)?(\d+(?:\.\d+)?)%,\s*(?:ymin=)?(\d+(?:\.\d+)?)%,\s*(?:xmax=)?(\d+(?:\.\d+)?)%,\s*(?:ymax=)?(\d+(?:\.\d+)?)%\s*\]"
_LABELLED_BOX = re.compile(r"^\s*(?:-\s*)?(?:Region\s+)?([A-D]):\s*" + _BOX, re.M)
_ANY_BOX = re.compile(_BOX)
_SIZE = re.compile(r"Region size:\s*(\d+)\D+(\d+)\s*pixels")
_POINT_LINE = re.compile(r"^(Point )?\((\d+(?:\.\d+)?)%, (\d+(?:\.\d+)?)%\)$")


def labelled_boxes(text):
    """{'A': (x0,y0,x1,y1) in percent, ...} in the order listed."""
    out = {}
    for m in _LABELLED_BOX.finditer(text):
        out[m.group(1)] = tuple(float(m.group(i)) for i in range(2, 6))
    return out


def single_box(text):
    m = _ANY_BOX.search(text)
    return tuple(float(m.group(i)) for i in range(1, 5)) if m else None


def region_size(text):
    m = _SIZE.search(text)
    return (int(m.group(1)), int(m.group(2))) if m else None


def point_options(text):
    """[(label_string, x%, y%), ...] in the order listed."""
    out = []
    for l in text.split("\n"):
        m = _POINT_LINE.match(l.strip())
        if m:
            out.append((l.strip(), float(m.group(2)), float(m.group(3))))
    return out


def box_px(box_pct, size=None, mode="edges"):
    """Pixel slice bounds (r0, r1, c0, c1).

    mode="edges": edges = pct * 10, rounded.
    mode="center": centre of the percent box, side length from `size` (px).
    """
    x0, y0, x1, y1 = box_pct
    if mode == "center" and size is not None:
        cx, cy = (x0 + x1) / 200 * W, (y0 + y1) / 200 * H
        w, h = size
        c0 = int(round(cx - w / 2)); r0 = int(round(cy - h / 2))
        c0 = min(max(c0, 0), W - w); r0 = min(max(r0, 0), H - h)
        return r0, r0 + h, c0, c0 + w
    c0, c1 = int(round(x0 / 100 * W)), int(round(x1 / 100 * W))
    r0, r1 = int(round(y0 / 100 * H)), int(round(y1 / 100 * H))
    return r0, max(r1, r0 + 1), c0, max(c1, c0 + 1)
