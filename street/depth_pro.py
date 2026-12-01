"""Street-level sensor: Depth Pro metric depth to 3D points of every question region (transformers).

    python -m street.depth_pro --bench bench.jsonl --img_dir IMAGES --weights apple/DepthPro-hf --out DEPTH

Depth Pro gives metric depth and its own focal-length estimate; points are back-projected with the principal point at
the image centre. Every frame is processed once, whatever its questions ask. Per question one npz: r0[, r1] =
camera-frame points (x right, y down, z forward, metres) inside the region mask (eroded by 1 pixel, at most 6000
points, RandomState(0)); up = estimated up direction in camera coordinates (mean normal of upward-facing surfaces) or
NaN; support = share of pixels that voted for it; focal; med_depth.
"""
import argparse
import collections
import json
import os
import sys
import time

import cv2
import numpy as np
import torch
from PIL import Image

from street import scenedsl as D

MAX_PTS = 6000


def normals(P):
    """Unit normals of a point map (H, W, 3) from central differences, oriented towards the camera."""
    Ps = cv2.GaussianBlur(P.astype(np.float32), (5, 5), 0)
    du = np.zeros_like(Ps)
    dv = np.zeros_like(Ps)
    du[:, 1:-1] = Ps[:, 2:] - Ps[:, :-2]
    dv[1:-1] = Ps[2:] - Ps[:-2]
    n = np.cross(du, dv)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    flip = (n * Ps).sum(-1) > 0
    n[flip] *= -1
    return n


def estimate_up(P, valid):
    n = normals(P)[valid]
    up0 = np.array([0.0, -1.0, 0.0])
    cand = n[n @ up0 > np.cos(np.radians(40))]
    if len(cand) < 0.03 * len(n):
        return np.full(3, np.nan), len(cand) / max(len(n), 1)
    u = cand.mean(0)
    for _ in range(3):
        u /= np.linalg.norm(u)
        keep = cand[cand @ u > np.cos(np.radians(20))]
        if len(keep) == 0:
            break
        u = keep.mean(0)
    u /= np.linalg.norm(u)
    return u, len(cand) / len(n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--img_dir", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8") if l.strip()]
    by_frame = collections.defaultdict(list)
    for r in rows:
        by_frame[r["frame"]].append(r)

    from transformers import DepthProForDepthEstimation, DepthProImageProcessorFast
    proc = DepthProImageProcessorFast.from_pretrained(args.weights)
    model = DepthProForDepthEstimation.from_pretrained(args.weights, torch_dtype=torch.float16).cuda().eval()
    t0, done = time.time(), 0
    for frame, qs in sorted(by_frame.items()):
        if all(os.path.exists(os.path.join(args.out, q["question_id"] + ".npz")) for q in qs):
            continue
        img = Image.open(os.path.join(args.img_dir, qs[0]["question_id"] + ".png")).convert("RGB")
        W, H = img.size
        inp = proc(images=img, return_tensors="pt").to("cuda")
        inp["pixel_values"] = inp["pixel_values"].half()
        with torch.no_grad():
            out = model(**inp)
        post = proc.post_process_depth_estimation(out, target_sizes=[(H, W)])[0]
        Z = post["predicted_depth"].float().cpu().numpy()
        f = float(post["focal_length"])
        u, v = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        P = np.stack([(u - W / 2) * Z / f, (v - H / 2) * Z / f, Z], -1)
        valid = np.isfinite(Z) & (Z > 0) & (Z < 300)
        up, sup = estimate_up(P, valid)
        med = float(np.median(Z[valid]))
        for q in qs:
            pts = {}
            for k, rle in enumerate(q["rle"]):
                m = D.rle_decode(rle)
                if m.shape != (H, W):
                    m = cv2.resize(m.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST).astype(bool)
                e = cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
                sel = (e if (e & valid).sum() >= 20 else m) & valid
                p = P[sel]
                if len(p) > MAX_PTS:
                    p = p[np.random.RandomState(0).choice(len(p), MAX_PTS, replace=False)]
                pts[f"r{k}"] = p.astype(np.float32)
            np.savez_compressed(os.path.join(args.out, q["question_id"] + ".npz"), up=up, support=sup, focal=f,
                                med_depth=med, hw=np.array([H, W]), **pts)
        done += 1
        if done % 50 == 0:
            print(f"{done} frames, {time.time() - t0:.0f} s", flush=True)
    print(f"frames {len(by_frame)}, new {done}, {time.time() - t0:.0f} s")
    print("DONE")


if __name__ == "__main__":
    main()
