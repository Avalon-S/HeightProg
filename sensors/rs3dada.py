"""RS3DAda (SynRS3D, Song et al. 2024) height inference on RGB tiles.

Follows the released infer_height.py of SynRS3D (commit ab5a485): RGB in 0-255, normalised with mean
(123.675, 116.28, 103.53) and std (58.395, 57.12, 57.375), 1022-pixel patches with overlap 511 and their tapered
blending weights, the image zero-padded to the patch grid. --scale 2 upsamples the 1 m RGB to 0.5 m (bicubic) and
averages the prediction back to 1 m in 2 x 2 blocks. Output: metres above ground at 1 m, float32 .npy; --save_seg
also writes the argmax of the segmentation head (8 OpenEarthMap classes) at 1 m as uint8 .npy.

    python -m sensors.rs3dada --repo SYNRS3D_REPO --weights RS3DAda_vitl_DPT_height.pth --tiles TILES --list list.txt --out_dir D [--scale 2]
"""
import argparse
import os
import sys
import time

import numpy as np
import torch
from PIL import Image

from sensors import umep_svf as U

MEAN = np.array([123.675, 116.28, 103.53], np.float32)
STD = np.array([58.395, 57.12, 57.375], np.float32)
PATCH = 1022
STRIDE = 511


def load_model(repo, weights):
    sys.path.insert(0, repo)
    from models.dpt import DPT_DINOv2
    heads = [{"name": "regression", "nclass": 1}, {"name": "segmentation", "nclass": 8}]
    model = DPT_DINOv2(encoder="vitl", head_configs=heads, pretrained=False)
    model.load_state_dict(torch.load(weights, map_location="cpu"))
    return model.eval().cuda()


def blend_weights(w=PATCH, s1=STRIDE):
    s2 = w - s1
    d = 1 / (1 + s2)
    b1 = np.ones((w, w))
    b1[:, s1:] = np.dot(np.ones((w, 1)), (-np.arange(1, s2 + 1) * d + 1).reshape(1, s2))
    b3 = b1.T
    return b1 * np.flip(b1) * b3 * np.flip(b3)


@torch.no_grad()
def predict_patch(model, img):
    """-> (height HxW, segmentation logits 8xHxW) for one patch."""
    img = (img - MEAN) / STD
    views = [img]
    x = torch.stack([torch.from_numpy(np.ascontiguousarray(v.transpose(2, 0, 1))) for v in views]).cuda()
    out = model(x)
    p = out["regression"].float().cpu().numpy()[:, 0]
    g = out["segmentation"].float().cpu().numpy()
    return p[0], g[0]


def predict(model, rgb):
    """infer_height.py's patch loop."""
    h, w, _ = rgb.shape
    C = int(np.ceil((w - PATCH) / STRIDE) + 1)
    R = int(np.ceil((h - PATCH) / STRIDE) + 1)
    B = blend_weights()
    H, W = PATCH + STRIDE * (R - 1), PATCH + STRIDE * (C - 1)
    img = np.zeros((H, W, 3), np.float32)
    img[:h, :w] = rgb
    acc, wt, seg = np.zeros((H, W)), np.zeros((H, W)), np.zeros((8, H, W), np.float32)
    for r in range(R):
        for c in range(C):
            sl = (slice(r * STRIDE, r * STRIDE + PATCH), slice(c * STRIDE, c * STRIDE + PATCH))
            p, g = predict_patch(model, img[sl].copy())
            acc[sl] += p * B
            seg[(slice(None),) + sl] += g * B
            wt[sl] += B
    return (acc / wt)[:h, :w], (seg / wt)[:, :h, :w]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--scale", type=int, default=1, choices=(1, 2))
    ap.add_argument("--save_seg", action="store_true")
    args = ap.parse_args()
    model = load_model(args.repo, args.weights)
    done = 0
    for s in U.list_images(args.list):
        out = os.path.join(args.out_dir, s + "_height.npy")
        if os.path.exists(out):
            continue
        t = time.time()
        im = Image.open(os.path.join(args.tiles, s + "_rgb.jp2")).convert("RGB")
        if args.scale > 1:
            im = im.resize((im.width * args.scale, im.height * args.scale), Image.BICUBIC)
        p, g = predict(model, np.array(im, np.float32))
        if args.scale > 1:
            k = args.scale
            p = p.reshape(p.shape[0] // k, k, p.shape[1] // k, k).mean(axis=(1, 3))
            g = g.reshape(8, g.shape[1] // k, k, g.shape[2] // k, k).mean(axis=(2, 4))
        if args.save_seg:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            np.save(out.replace("_height.npy", "_seg.npy"), g.argmax(0).astype(np.uint8))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        np.save(out + ".tmp.npy", p.astype(np.float32))
        os.replace(out + ".tmp.npy", out)
        done += 1
        print(f"{s} {time.time() - t:.1f}s min={p.min():.2f} max={p.max():.2f} mean={p.mean():.2f}", flush=True)
    print(f"DONE new={done}", flush=True)


if __name__ == "__main__":
    main()
