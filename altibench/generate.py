"""AltiBench question generator: questions and exact answers computed from the reference layers only.

    python -m altibench.generate --root TILES --tlm SWISSTLM3D_SHP --phrasings altibench/phrasings.json --out questions.jsonl

Inputs per tile: <area>/<x>_<y>_{dsm,dtm}.npy, svf/<area>/<x>_<y>_svf.npy and <area>/<x>_<y>_tlm.npz
(altibench.ch.rasterize_tlm), plus manifest.jsonl, tlm_buildings.jsonl and tlm_lc_codes.json in the root. Road and rail
bridges are read from the swissTLM3D shapefiles (altibench.fr.generate supplies the French bridges instead). Bridge
buffer = half the nominal width + 3 m; the nominal width is the number in the road class ("6m Strasse" -> 6 m), else
Autobahn 12 m, Autostrasse 10 m, other roads 6 m, rail 5 m per line. The rules are in altibench/ANSWER_RULES.md.

Every question slot has its own random streams, np.random.default_rng([0, tile, type, slot]) for sampling and
np.random.default_rng([1, tile, type, slot]) for the wording (tile = index in manifest.jsonl, type = index in TYPES;
ground_elevation uses [0, 1000 + area] to pick its tiles and [0 / 1, 2000 + area, i] per question), so a rule change
in one type leaves the questions of the other types as they are. Correct option positions (and the order_by_slope
permutation) cycle per type; line_of_sight takes one "Yes" and one "No" per tile. Points and regions of the sky view
types (the whole building for best_solar_roof) keep 100 m from the tile edge, since the SVF of a tile cannot see
obstacles outside it; regions of lowest_ground, order_by_slope and ground_elevation have at most 10% water.
"""
import argparse
import collections
import json
import os
import re

import cv2
import numpy as np
import shapefile

from altibench.ch.rasterize_tlm import N_PX, record_bboxes

BUILDING = {"Gebaeude", "Hochhaus", "Sakrales Gebaeude", "Kapelle", "Sakraler Turm", "Turm",
            "Offenes Gebaeude", "Flugdach", "Treibhaus"}
VERIFY_M, TREE_M, GROUND_M, EYE_M = 2.0, 2.5, 0.5, 1.6
BRIDGE_KB = {"Bruecke", "Bruecke mit Treppe", "Gedeckte Bruecke", "Steg"}
WATER = ("Stehende Gewaesser", "Fliessgewaesser")
SIDES = (100, 150, 200, 250, 300)
TRIES = 3000
PER_CELL = 2
SHARE_BINS = ((0, 20), (20, 40), (40, 60), (60, 100.001))
SVF_BINS = ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.001))
TYPES = ("mean_building_height", "tallest_building", "mean_tree_height",
         "tree_cover", "building_cover", "most_built_up_region",
         "building_count", "largest_building_volume", "svf_at_point",
         "most_open_sky", "best_solar_roof", "lowest_ground",
         "order_by_slope", "line_of_sight")
N_GROUND_ELEVATION_PER_AREA = 5
SVF_MARGIN = 100
MAX_WATER = 0.10

SCALE = "Image scale: the image covers 1 km × 1 km on the ground (1 m per pixel)."
SINGLE_NOTE = "Note: The coordinates are given as percentages of the image dimensions in [xmin%, ymin%, xmax%, ymax%] format."
COORD_GUIDE = ("Coordinate Guide: Each region shows [left%, top%, right%, bottom%] as percentage of image size.\n"
               "Think of the image like a map: [4%, 58%, 20%, 76%] means:\n"
               "• Start 4% from left edge, 58% down from top\n"
               "• End 20% from left edge, 76% down from top\n"
               "This creates a rectangular region in that area of the image.")
POINT_GUIDE = ("Coordinate system: Each point is specified by (x, y) coordinates as percentages of the image dimensions, "
               "where (0, 0) is the top-left corner. 'x' represents the horizontal position (from left to right), "
               "and 'y' represents the vertical position (from top to bottom).")
DEFS = {
    "mean_building_height": "building height is the height of the roof surface above the surrounding ground, averaged over all building area inside the region.",
    "tallest_building": "the height of a building is the typical (median) height of its roof above the surrounding ground; give the height of the tallest building that lies at least half inside the region.",
    "mean_tree_height": "trees are all vegetation taller than 2.5 m; give the height of the tree canopy above the ground, averaged over all tree area inside the region.",
    "tree_cover": "tree canopy is all vegetation taller than 2.5 m above the ground, seen from above.",
    "building_cover": "building coverage is the share of the region's area occupied by building roofs seen from above.",
    "most_built_up_region": "building coverage is the share of the region's area occupied by building roofs seen from above.",
    "building_count": "count separate buildings; buildings whose roofs touch count as one, structures smaller than 20 m² are ignored, and a building counts if at least half of it lies inside the region.",
    "largest_building_volume": "the total building volume of a region is the roof area times the roof height above the ground, summed over all building area inside the region.",
    "svf_at_point": "the sky view factor is the share of the sky hemisphere that is visible from the surface at that point (the roof if the point is on a building), from 0 (no sky visible) to 1 (the whole sky visible), averaged over a 3 m × 3 m patch around the point.",
    "most_open_sky": "the answer is the region with the highest sky view factor (the share of the sky hemisphere visible from the surface) averaged over the region.",
    "best_solar_roof": "the least obstructed roof is the one with the highest sky view factor (the share of the sky hemisphere visible from the roof) averaged over the roof.",
    "lowest_ground": "compare the average elevation of the bare ground (the terrain without buildings and trees) in each region.",
    "order_by_slope": "steepness is the average slope of the bare ground (the terrain without buildings and trees) in each region.",
    "ground_elevation": "the elevation of the bare ground (the terrain without buildings and trees) above sea level, averaged over the region.",
    "line_of_sight": "both people have their eyes 1.6 m above the ground; the view is blocked if buildings, trees or terrain rise above the straight line between their eyes.",
}
FMT = {
    "mean_building_height": "Please answer in whole meters. Answer format: X m",
    "tallest_building": "Please answer in whole meters. Answer format: X m",
    "mean_tree_height": "Please answer in whole meters. Answer format: X m",
    "tree_cover": "Please answer in 10-percent steps. Answer format: X%",
    "building_cover": "Please answer in 10-percent steps. Answer format: X%",
    "building_count": "Please answer with a whole number. Answer format: X",
    "svf_at_point": "Provide the value rounded to 1 decimal place, between 0.0 and 1.0. Answer format: X.X",
    "ground_elevation": "Please answer in 10-meter increments. Answer format: X m",
}
TOL = {"mean_building_height": {"abs": 2.0, "rel": 0.2}, "tallest_building": {"abs": 2.0, "rel": 0.2}, "mean_tree_height": {"abs": 2.0, "rel": 0.2},
       "tree_cover": {"abs": 10.0}, "building_cover": {"abs": 10.0}, "building_count": {"abs": 1.0, "rel": 0.2}, "svf_at_point": {"abs": 0.1},
       "ground_elevation": {"rel": 0.1}}
PERMS = ("ABC", "ACB", "BAC", "BCA", "CAB", "CBA")
ID_PREFIX = "ch_"


def rhu(x):
    return int(np.floor(x + 0.5))


def sat(a):
    s = np.zeros((N_PX + 1, N_PX + 1))
    s[1:, 1:] = np.asarray(a, np.float64).cumsum(0).cumsum(1)
    return s


def rsum(s, reg):
    x0, y0, w = reg
    return s[y0 + w, x0 + w] - s[y0, x0 + w] - s[y0 + w, x0] + s[y0, x0]


def disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def is_bridge(rec):
    try:
        stufe = int(rec["STUFE"])
    except (TypeError, ValueError):
        stufe = 0
    return rec["KUNSTBAUTE"] in BRIDGE_KB or stufe >= 1


def nominal_width(layer, art):
    if layer == "EISENBAHN":
        return 5.0
    m = re.match(r"(\d+)m ", art or "")
    if m:
        return float(m.group(1))
    return {"Autobahn": 12.0, "Autostrasse": 10.0}.get(art, 6.0)


def bridge_masks(tlm, cells):
    out = {c: np.zeros((N_PX, N_PX), bool) for c in cells}
    n = collections.Counter()
    for layer in ("STRASSE", "EISENBAHN"):
        stem = os.path.join(tlm, f"swissTLM3D_TLM_{layer}")
        box = record_bboxes(stem)
        rd = shapefile.Reader(stem, encodingErrors="replace")
        for c in cells:
            x0, y0, pad = c[1] * 1000, c[2] * 1000, 20
            hit = np.nonzero((box[:, 2] > x0 - pad) & (box[:, 0] < x0 + N_PX + pad)
                             & (box[:, 3] > y0 - pad) & (box[:, 1] < y0 + N_PX + pad))[0]
            for i in hit:
                rec = rd.record(int(i))
                if not is_bridge(rec):
                    continue
                n[layer] += 1
                rad = nominal_width(layer, rec["OBJEKTART"]) / 2 + 3
                shp = rd.shape(int(i))
                p = np.asarray(shp.points, np.float64)[:, :2]
                u, v = p[:, 0] - x0 - 0.5, y0 + N_PX - p[:, 1] - 0.5
                ends = set(np.asarray(shp.parts[1:]) - 1)
                for j in (j for j in range(len(p) - 1) if j not in ends):
                    ua, va, ub, vb = u[j], v[j], u[j + 1], v[j + 1]
                    c0, c1 = int(max(np.floor(min(ua, ub) - rad), 0)), int(min(np.ceil(max(ua, ub) + rad), N_PX - 1))
                    r0, r1 = int(max(np.floor(min(va, vb) - rad), 0)), int(min(np.ceil(max(va, vb) + rad), N_PX - 1))
                    if c0 > c1 or r0 > r1:
                        continue
                    rr, cc = np.mgrid[r0:r1 + 1, c0:c1 + 1]
                    du, dv = ub - ua, vb - va
                    t = np.clip(((cc - ua) * du + (rr - va) * dv) / max(du * du + dv * dv, 1e-12), 0, 1)
                    out[c][r0:r1 + 1, c0:c1 + 1] |= np.hypot(cc - ua - t * du, rr - va - t * dv) <= rad
    print("bridge lines reaching a cell:", dict(n), flush=True)
    return out


class Cell:
    def __init__(self, root, area, e, n, fps, codes, bridge):
        stem = os.path.join(root, area, f"{e}_{n}")
        self.area, self.cell, self.image = area, f"{e}-{n}", f"{area}/{e}_{n}_rgb.jp2"
        dsm, dtm = np.load(stem + "_dsm.npy").astype(np.float64), np.load(stem + "_dtm.npy").astype(np.float64)
        svf = np.load(os.path.join(root, "svf", area, f"{e}_{n}_svf.npy")).astype(np.float64)
        bad = ~np.isfinite(dsm) | ~np.isfinite(dtm) | ~np.isfinite(svf)
        self.dsm, self.dtm, self.svf = [np.where(bad, 0.0, a) for a in (dsm, dtm, svf)]
        self.nd = self.dsm - self.dtm
        z = np.load(stem + "_tlm.npz")
        pix = [[] for _ in range(len(fps) + 1)]
        for i, r, a, b in z["bld_spans"]:
            pix[i].append(np.arange(r * N_PX + a, r * N_PX + b))
        self.fp_pix = [np.concatenate(p) if p else np.zeros(0, np.int64) for p in pix]
        anyfp, B, U = (np.zeros(N_PX * N_PX, bool) for _ in range(3))
        self.fp_ok = []
        for i, m in enumerate(fps, start=1):
            p = self.fp_pix[i]
            anyfp[p] = True
            med = float(np.median(self.nd.flat[p])) if len(p) else 0.0
            if m["objektart"] in BUILDING and med >= VERIFY_M:
                B[p] = True
                self.fp_ok.append((med, p))
            elif m["objektart"] in BUILDING or m["objektart"] == "Im Bau":
                U[p] = True
        self.B, self.U = B.reshape(N_PX, N_PX), U.reshape(N_PX, N_PX)
        tall = [(med, p // N_PX, p % N_PX) for med, p in self.fp_ok if len(p) >= 50]
        self.tall_med = np.array([m for m, _, _ in tall])
        self.tall_rc = [(r, cc) for _, r, cc in tall]
        self.tall_box = np.array([[r.min(), r.max(), cc.min(), cc.max()] for _, r, cc in tall]).reshape(-1, 4)
        near = cv2.dilate(anyfp.reshape(N_PX, N_PX).astype(np.uint8), disk(2)).astype(bool)
        tree0 = ((self.nd > TREE_M) & ~near & ~bridge & ~bad).astype(np.uint8)
        k, lab, st, _ = cv2.connectedComponentsWithStats(tree0, connectivity=8)
        keep = st[:, cv2.CC_STAT_AREA] >= 5
        keep[0] = False
        self.tree = keep[lab]
        water_codes = [codes[w] for w in WATER if w in codes]
        water = np.zeros((N_PX, N_PX), bool)
        for code, r, a, b in z["lc_spans"]:
            if code in water_codes:
                water[r, a:b] = True
        self.nlab, self.lab, st, _ = cv2.connectedComponentsWithStats(self.B.astype(np.uint8), connectivity=4)
        self.comp_area = st[:, cv2.CC_STAT_AREA].astype(np.int64)
        self.comp_area[0] = 0
        self.comp_box = st[:, :4]
        self.comp_u = np.bincount(self.lab[self.U], minlength=self.nlab) > 0
        sm = cv2.blur(self.dtm, (5, 5), borderType=cv2.BORDER_REFLECT)
        gy, gx = np.gradient(sm)
        slope = np.degrees(np.arctan(np.hypot(gx, gy)))
        bad_s = cv2.dilate(bad.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        self.S = {"bad": sat(bad), "bad_s": sat(bad_s), "B": sat(self.B), "U": sat(self.U), "tree": sat(self.tree),
                  "ndB": sat(self.nd * self.B), "ndT": sat(self.nd * self.tree), "svf": sat(self.svf),
                  "dtm": sat(self.dtm), "slope": sat(np.where(bad_s, 0, slope)), "water": sat(water)}
        m3 = cv2.blur(self.svf, (3, 3), borderType=cv2.BORDER_REFLECT)
        m5 = cv2.blur(self.svf, (5, 5), borderType=cv2.BORDER_REFLECT)
        sd5 = np.sqrt(np.maximum(cv2.blur(self.svf ** 2, (5, 5), borderType=cv2.BORDER_REFLECT) - m5 ** 2, 0))
        inner = np.zeros((N_PX, N_PX), bool)
        inner[3:-3, 3:-3] = True
        inner_svf = np.zeros((N_PX, N_PX), bool)
        inner_svf[SVF_MARGIN:-SVF_MARGIN, SVF_MARGIN:-SVF_MARGIN] = True
        ok = inner_svf & (sd5 <= 0.05) & ~cv2.dilate(bad.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        self.svf3 = m3
        self.svf_pts = [np.flatnonzero(ok & (m3 >= lo) & (m3 < hi)) for lo, hi in SVF_BINS]
        self.ground = np.flatnonzero((inner & (self.nd < GROUND_M) & ~near & ~water & ~bad).ravel())

    def clean(self, reg, key="bad"):
        return rsum(self.S[key], reg) == 0

    def mean(self, key, reg):
        return rsum(self.S[key], reg) / reg[2] ** 2


def rand_region(rng, side=None, margin=0):
    s = int(side or rng.choice(SIDES))
    k = (N_PX - 2 * margin - s) // 10 + 1
    return (margin + 10 * int(rng.integers(0, k)), margin + 10 * int(rng.integers(0, k)), s)


def disjoint(regs):
    for i in range(len(regs)):
        for j in range(i + 1, len(regs)):
            (a, b, s), (c, d, t) = regs[i], regs[j]
            if a < c + t and c < a + s and b < d + t and d < b + s:
                return False
    return True


def box_txt(reg, named=False):
    x0, y0, s = reg
    v = (x0 // 10, y0 // 10, (x0 + s) // 10, (y0 + s) // 10)
    if named:
        return "[xmin={}%, ymin={}%, xmax={}%, ymax={}%]".format(*v)
    return "[{}%, {}%, {}%, {}%]".format(*v)


def pt_txt(p):
    r, c = divmod(int(p), N_PX)
    return f"({c / 10:.1f}%, {r / 10:.1f}%)"


class Bank:
    def __init__(self, phrasings):
        self.rng = self.rng_ph = None
        self.ph = phrasings
        self.cycle = collections.Counter()
        self.items = []

    def seed(self, *key):
        self.rng = np.random.default_rng([0, *key])
        self.rng_ph = np.random.default_rng([1, *key])

    def phrase(self, t, **kw):
        q = self.ph[t][int(self.rng_ph.integers(0, len(self.ph[t])))]
        for k, v in kw.items():
            q = q.replace("{" + k + "}", v)
        return q

    def next_pos(self, t, n):
        p = self.cycle[t] % n
        self.cycle[t] += 1
        return p

    def add(self, c, t, form, text, answer, value=None, choices=None, meta=None):
        self.items.append({"question_id": f"{ID_PREFIX}{len(self.items):05d}", "type": t, "area": c.area, "tile": c.cell,
                           "image": c.image, "answer_form": form, "text": text, "answer": answer,
                           "value": value, "tolerance": TOL.get(t), "choices": choices, "meta": meta or {}})

    def tail(self, t):
        return f"\n\n{SCALE}\nDefinition: {DEFS[t]}" + (f"\n{FMT[t]}" if t in FMT else "")

    def number(self, c, t, reg, value, fmt):
        q = self.phrase(t, region=box_txt(reg))
        text = f"{q}\n{SINGLE_NOTE}\nRegion size: {reg[2]}×{reg[2]} pixels" + self.tail(t)
        self.add(c, t, "number", text, fmt(value), float(value), meta={"region_px": list(reg)})

    def gen_mean_building_height(self, c):
        for _ in range(TRIES):
            reg = self.rand()
            nb = rsum(c.S["B"], reg)
            if c.clean(reg) and c.clean(reg, "U") and nb >= 0.15 * reg[2] ** 2:
                return self.number(c, "mean_building_height", reg, rsum(c.S["ndB"], reg) / nb, lambda v: f"{rhu(v)} m")

    def gen_tallest_building(self, c):
        bx = c.tall_box
        for _ in range(TRIES):
            reg = self.rand()
            if not (c.clean(reg) and c.clean(reg, "U")):
                continue
            x0, y0, s = reg
            near = np.flatnonzero((bx[:, 1] >= y0) & (bx[:, 0] < y0 + s) & (bx[:, 3] >= x0) & (bx[:, 2] < x0 + s))
            meds = [c.tall_med[i] for i in near
                    if ((c.tall_rc[i][0] >= y0) & (c.tall_rc[i][0] < y0 + s)
                        & (c.tall_rc[i][1] >= x0) & (c.tall_rc[i][1] < x0 + s)).mean() >= 0.5]
            if len(meds) >= 3:
                return self.number(c, "tallest_building", reg, max(meds), lambda v: f"{rhu(v)} m")

    def gen_mean_tree_height(self, c):
        for _ in range(TRIES):
            reg = self.rand()
            nt = rsum(c.S["tree"], reg)
            if c.clean(reg) and nt >= 0.20 * reg[2] ** 2:
                return self.number(c, "mean_tree_height", reg, rsum(c.S["ndT"], reg) / nt, lambda v: f"{rhu(v)} m")

    def gen_share(self, c, t, key):
        b0 = self.next_pos(t, len(SHARE_BINS))
        for k in range(len(SHARE_BINS)):
            lo, hi = SHARE_BINS[(b0 + k) % len(SHARE_BINS)]
            for _ in range(TRIES):
                reg = self.rand()
                if not c.clean(reg) or (key == "B" and not c.clean(reg, "U")):
                    continue
                v = 100 * c.mean(key, reg)
                if lo <= v < hi:
                    return self.number(c, t, reg, v, lambda x: f"{10 * rhu(x / 10)}%")

    def gen_building_count(self, c):
        big = c.comp_area >= 20
        for _ in range(TRIES):
            reg = self.rand()
            if not (c.clean(reg) and c.clean(reg, "U")):
                continue
            x0, y0, s = reg
            inside = np.bincount(c.lab[y0:y0 + s, x0:x0 + s].ravel(), minlength=c.nlab)
            f = np.where(big, inside / np.maximum(c.comp_area, 1), 0)
            if ((f >= 0.3) & (f <= 0.7)).any():
                continue
            n = int((f >= 0.5).sum())
            if 3 <= n <= 40:
                return self.number(c, "building_count", reg, n, lambda v: str(int(v)))

    def choose(self, c, t, n_opt, score, accept, best, extra_ok=lambda reg: True, order=False, margin=0):
        for _ in range(TRIES):
            side = int(self.rng.choice(SIDES))
            regs = [rand_region(self.rng, side, margin) for _ in range(n_opt)]
            if not disjoint(regs) or not all(c.clean(r, "bad_s" if t == "order_by_slope" else "bad") and extra_ok(r) for r in regs):
                continue
            v = [score(r) for r in regs]
            if not accept(v):
                continue
            if order:
                rank = list(np.argsort(v)[::-1])
                perm = PERMS[self.next_pos(t, len(PERMS))]
                lab = {rank[k]: perm[k] for k in range(3)}
                regs_l = {lab[i]: regs[i] for i in range(3)}
                vals_l = {lab[i]: v[i] for i in range(3)}
                q = self.phrase(t)
                lines = "\n".join(f"- {L}: {box_txt(regs_l[L], True)}" for L in "ABC")
                text = (f"{q}\n\nPlease consider the following regions for comparison:\n{lines}\n{COORD_GUIDE}"
                        + self.tail(t) + "\nFormat your answer as: Region A, Region B, Region C")
                ans = ", ".join(f"Region {L}" for L in perm)
                choices = [", ".join(f"Region {L}" for L in p) for p in PERMS]
                return self.add(c, t, "ordering", text, ans, choices=choices,
                                meta={"regions_px": {L: list(regs_l[L]) for L in "ABC"}, "values": vals_l})
            k = best(v)
            pos = self.next_pos(t, n_opt)
            rest = [i for i in range(n_opt) if i != k]
            self.rng.shuffle(rest)
            idx = rest[:pos] + [k] + rest[pos:]
            letters = "ABCD"[:n_opt]
            q = self.phrase(t)
            lines = "\n".join(f"{letters[j]}: {box_txt(regs[i], True)}" for j, i in enumerate(idx))
            opts = "\n".join(f"Region {L}" for L in letters)
            text = f"{q}\n\n{lines}\n\nPlease choose from:\n{opts}\n{COORD_GUIDE}" + self.tail(t)
            return self.add(c, t, "choose", text, f"Region {letters[pos]}", choices=[f"Region {L}" for L in letters],
                            meta={"regions_px": {letters[j]: list(regs[i]) for j, i in enumerate(idx)},
                                  "values": {letters[j]: float(v[i]) for j, i in enumerate(idx)}})

    @staticmethod
    def top_gap(gap, ratio=None, low=False):
        def ok(v):
            s = sorted(v, reverse=not low)
            if ratio is not None:
                return s[0] >= ratio * s[1] and s[0] > 0
            return abs(s[0] - s[1]) >= gap
        return ok

    def gen_most_built_up_region(self, c):
        return self.choose(c, "most_built_up_region", 4, lambda r: 100 * c.mean("B", r), self.top_gap(10.0), np.argmax,
                           lambda r: c.clean(r, "U"))

    def gen_largest_building_volume(self, c):
        return self.choose(c, "largest_building_volume", 4, lambda r: rsum(c.S["ndB"], r), self.top_gap(None, ratio=1.25), np.argmax,
                           lambda r: c.clean(r, "U"))

    def gen_most_open_sky(self, c):
        return self.choose(c, "most_open_sky", 4, lambda r: c.mean("svf", r), self.top_gap(0.05), np.argmax,
                           margin=SVF_MARGIN)

    def gen_lowest_ground(self, c):
        return self.choose(c, "lowest_ground", 4, lambda r: c.mean("dtm", r), self.top_gap(5.0, low=True), np.argmin,
                           lambda r: c.mean("water", r) <= MAX_WATER)

    def gen_order_by_slope(self, c):
        def ok(v):
            s = sorted(v, reverse=True)
            return s[0] - s[1] >= 3.0 and s[1] - s[2] >= 3.0
        return self.choose(c, "order_by_slope", 3, lambda r: c.mean("slope", r), ok, None,
                           lambda r: c.mean("water", r) <= MAX_WATER, order=True)

    def gen_svf_at_point(self, c):
        b0 = self.next_pos("svf_at_point", len(SVF_BINS))
        for k in range(len(SVF_BINS)):
            pts = c.svf_pts[(b0 + k) % len(SVF_BINS)]
            if len(pts):
                p = int(pts[int(self.rng.integers(0, len(pts)))])
                q = self.phrase("svf_at_point", point=pt_txt(p))
                text = f"{q}\n{POINT_GUIDE}" + self.tail("svf_at_point")
                v = float(c.svf3.flat[p])
                return self.add(c, "svf_at_point", "number", text, f"{rhu(10 * v) / 10:.1f}", v, meta={"point_px": p})

    def gen_best_solar_roof(self, c):
        cand = []
        for l in np.flatnonzero((c.comp_area >= 100) & ~c.comp_u):
            x, y, w, h = c.comp_box[l]
            if min(x, y) < SVF_MARGIN or max(x + w, y + h) > N_PX - SVF_MARGIN:
                continue
            m = (c.lab[y:y + h, x:x + w] == l).astype(np.uint8)
            roof = cv2.erode(np.pad(m, 1), np.ones((3, 3), np.uint8))[1:-1, 1:-1].astype(bool)
            if roof.sum() < 25:
                continue
            dt = cv2.distanceTransform(np.pad(m, 1), cv2.DIST_L2, 3)[1:-1, 1:-1]
            r, cc = np.unravel_index(int(np.argmax(dt)), dt.shape)
            cand.append(((y + r) * N_PX + x + cc, float(c.svf[y:y + h, x:x + w][roof].mean())))
        if len(cand) < 4:
            return None
        for _ in range(TRIES):
            pick = self.rng.choice(len(cand), 4, replace=False)
            v = [cand[i][1] for i in pick]
            s = sorted(v, reverse=True)
            if s[0] - s[1] < 0.05:
                continue
            k = int(np.argmax(v))
            pos = self.next_pos("best_solar_roof", 4)
            rest = [i for i in range(4) if i != k]
            self.rng.shuffle(rest)
            idx = rest[:pos] + [k] + rest[pos:]
            opts = [f"Point {pt_txt(cand[pick[i]][0])}" for i in idx]
            q = self.phrase("best_solar_roof")
            text = f"{q}\n{POINT_GUIDE}\nPlease choose from:\n" + "\n".join(opts) + self.tail("best_solar_roof")
            return self.add(c, "best_solar_roof", "choose", text, opts[pos], choices=opts,
                            meta={"points_px": [int(cand[pick[i]][0]) for i in idx],
                                  "values": [float(v[i]) for i in idx]})

    def los(self, c, a, b):
        ra, ca = divmod(int(a), N_PX)
        rb, cb = divmod(int(b), N_PX)
        L = float(np.hypot(rb - ra, cb - ca))
        ts = np.arange(2.0, L - 2.0 + 1e-9, 0.5)
        r, cc = ra + (rb - ra) * ts / L, ca + (cb - ca) * ts / L
        r0, c0 = np.floor(r).astype(int), np.floor(cc).astype(int)
        fr, fc = r - r0, cc - c0
        d = c.dsm
        z = (d[r0, c0] * (1 - fr) * (1 - fc) + d[r0 + 1, c0] * fr * (1 - fc)
             + d[r0, c0 + 1] * (1 - fr) * fc + d[r0 + 1, c0 + 1] * fr * fc)
        za, zb = c.dtm.flat[a] + EYE_M, c.dtm.flat[b] + EYE_M
        return float(np.max(z - (za + (zb - za) * ts / L))), L

    def gen_line_of_sight(self, c, want):
        g = c.ground
        if len(g) < 2:
            return None
        gset = np.zeros(N_PX * N_PX, bool)
        gset[g] = True
        for _ in range(TRIES):
            a = int(g[int(self.rng.integers(0, len(g)))])
            dist, ang = self.rng.uniform(50, 300), self.rng.uniform(0, 2 * np.pi)
            ra, ca = divmod(a, N_PX)
            rb, cb = rhu(ra + dist * np.sin(ang)), rhu(ca + dist * np.cos(ang))
            if not (0 <= rb < N_PX and 0 <= cb < N_PX) or not gset[rb * N_PX + cb]:
                continue
            b = rb * N_PX + cb
            clear, L = self.los(c, a, b)
            if not 50 <= L <= 300:
                continue
            ans = "Yes" if clear < -0.5 else ("No" if clear > 1.0 else None)
            if ans != want:
                continue
            q = self.phrase("line_of_sight", point_a=pt_txt(a), point_b=pt_txt(b))
            text = f"{q}\n{POINT_GUIDE}" + self.tail("line_of_sight") + "\nPlease answer Yes or No."
            return self.add(c, "line_of_sight", "yes_no", text, ans, choices=["Yes", "No"],
                            meta={"points_px": [a, b], "clearance_m": clear, "distance_m": L})

    def gen_ground_elevation(self, c):
        for _ in range(TRIES):
            reg = self.rand()
            if c.clean(reg) and c.mean("water", reg) <= MAX_WATER:
                return self.number(c, "ground_elevation", reg, c.mean("dtm", reg), lambda v: f"{10 * rhu(v / 10)} m")

    def rand(self):
        return rand_region(self.rng)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--tlm", required=True)
    ap.add_argument("--phrasings", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    man = [json.loads(l) for l in open(os.path.join(args.root, "manifest.jsonl")) if l.strip()]
    cells = [(r["area"], *map(int, r["cell"].split("-"))) for r in man if r["kept"]]
    fps = {(r["area"], *map(int, r["cell"].split("-"))): r["footprints"]
           for r in map(json.loads, open(os.path.join(args.root, "tlm_buildings.jsonl")))}
    codes = json.load(open(os.path.join(args.root, "tlm_lc_codes.json")))
    bridges = bridge_masks(args.tlm, cells)
    bank = Bank(json.load(open(args.phrasings, encoding="utf-8")))
    skipped = collections.Counter()
    by_area = collections.defaultdict(list)
    for ci, key in enumerate(cells):
        c = Cell(args.root, *key, fps[key], codes, bridges[key])
        by_area[key[0]].append(key)
        for ti, t in enumerate(TYPES):
            for k in range(PER_CELL):
                if t == "building_cover" and k or t == "most_built_up_region" and k:
                    continue
                bank.seed(ci, ti, k)
                before = len(bank.items)
                if t == "line_of_sight":
                    bank.gen_line_of_sight(c, ("Yes", "No")[k])
                elif t in ("tree_cover", "building_cover"):
                    bank.gen_share(c, t, "tree" if t == "tree_cover" else "B")
                else:
                    getattr(bank, "gen_" + t.lower())(c)
                if len(bank.items) == before:
                    skipped[t] += 1
        print(f"{c.area} {c.cell}: {len(bank.items)} items so far", flush=True)
    for ai, (area, keys) in enumerate(by_area.items()):
        pick = np.random.default_rng([0, 1000 + ai]).choice(len(keys), min(N_GROUND_ELEVATION_PER_AREA, len(keys)), replace=False)
        for j, i in enumerate(sorted(pick)):
            key = keys[int(i)]
            bank.seed(2000 + ai, j)
            before = len(bank.items)
            bank.gen_ground_elevation(Cell(args.root, *key, fps[key], codes, bridges[key]))
            if len(bank.items) == before:
                skipped["ground_elevation"] += 1
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for it in bank.items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    cnt = collections.Counter(it["type"] for it in bank.items)
    print("items per type:", {t: cnt[t] for t in TYPES + ("ground_elevation",)}, "total", len(bank.items))
    print("skipped (cell, slot):", dict(skipped))
    pos = collections.defaultdict(collections.Counter)
    for it in bank.items:
        if it["answer_form"] in ("choose", "ordering", "yes_no"):
            pos[it["type"]][it["choices"].index(it["answer"])] += 1
    print("answer position counts:", {t: dict(sorted(v.items())) for t, v in pos.items()})
    print("items per area:", dict(collections.Counter(it["area"] for it in bank.items)))
    print("DONE")


if __name__ == "__main__":
    main()
