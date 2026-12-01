"""AltiMap height model (Hugging Face Dilavesh/altimap-height; RS3DAda fine-tuned on GAMUS): object heights and land cover.

Re-implements AltiMap's inference: ImageNet normalisation of 0-255 RGB, 518-pixel windows at half stride (the last
window flush with the edge), raised-cosine blending, bf16 autocast, heights clamped at 0. The checkpoint is
{"model": state_dict, ...}, loaded with weights_only=True. The model was trained at 0.33 m, so the 1 m tiles are
upsampled by --scale (bicubic) and the prediction is averaged back to 1 m in scale x scale blocks. --save_seg also
writes the argmax of the segmentation head (8 OpenEarthMap classes, 4 = tree, 7 = building) at 1 m as uint8 .npy.
The model code comes from the SynRS3D repository (--synrs3d).

    python -m sensors.altimap --synrs3d SYNRS3D_REPO --weights altimap-height/v2/best.pth --tiles TILES --list list.txt --out_dir D [--scale 4] [--save_seg]
"""
import argparse
import os
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

from sensors import umep_svf as U

MEAN = np.array([123.675, 116.28, 103.53], np.float32)
STD = np.array([58.395, 57.12, 57.375], np.float32)
PATCH = 518


def load_model(synrs3d, weights):
    sys.path.insert(0, synrs3d)
    from models.dpt import DPT_DINOv2
    heads = [{"name": "regression", "nclass": 1}, {"name": "segmentation", "nclass": 8}]
    model = DPT_DINOv2(encoder="vitl", head_configs=heads, pretrained=False)
    state = torch.load(weights, map_location="cpu", weights_only=True)
    model.load_state_dict(state["model"] if "model" in state else state)
    return model.eval().cuda()


def starts(length, patch, stride):
    if length <= patch:
        return [0]
    s = list(range(0, length - patch + 1, stride))
    if s[-1] + patch < length:
        s.append(length - patch)
    return s


def feather(patch):
    t = 0.5 - 0.5 * np.cos(2 * np.pi * (np.arange(patch) + 0.5) / patch)
    return np.outer(t, t).astype(np.float32)


def predict(model, rgb):
    h, w = rgb.shape[:2]
    x = torch.from_numpy(((rgb.astype(np.float32) - MEAN) / STD).transpose(2, 0, 1))
    wt = feather(PATCH)
    acc, den = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    seg = np.zeros((8, h, w), np.float32)
    flips = [()]
    boxes = [(r, c) for r in starts(h, PATCH, PATCH // 2) for c in starts(w, PATCH, PATCH // 2)]
    for i in range(0, len(boxes), 2):
        chunk = boxes[i:i + 2]
        batch = torch.stack([x[:, r:r + PATCH, c:c + PATCH] for r, c in chunk]).cuda()
        hs, ss = 0, 0
        for dims in flips:
            b = batch.flip(dims) if dims else batch
            with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
                o = model(b)
            out, sg = o["regression"].float(), o["segmentation"].float()
            if out.shape[-2:] != b.shape[-2:]:
                out = F.interpolate(out, b.shape[-2:], mode="bilinear", align_corners=False)
                sg = F.interpolate(sg, b.shape[-2:], mode="bilinear", align_corners=False)
            out = out[:, 0]
            hs = hs + (out.flip(dims) if dims else out)
            ss = ss + (sg.flip(dims) if dims else sg)
        hs = (hs / len(flips)).cpu().numpy()
        ss = (ss / len(flips)).cpu().numpy()
        for k, (r, c) in enumerate(chunk):
            acc[r:r + PATCH, c:c + PATCH] += hs[k] * wt
            seg[:, r:r + PATCH, c:c + PATCH] += ss[k] * wt
            den[r:r + PATCH, c:c + PATCH] += wt
    return np.maximum(acc / den, 0.), seg / den


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synrs3d", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--scale", type=int, default=3)
    ap.add_argument("--save_seg", action="store_true")
    args = ap.parse_args()
    model = load_model(args.synrs3d, args.weights)
    done = 0
    for s in U.list_images(args.list):
        out = os.path.join(args.out_dir, s + "_height.npy")
        if os.path.exists(out):
            continue
        t = time.time()
        im = Image.open(os.path.join(args.tiles, s + "_rgb.jp2")).convert("RGB")
        k = args.scale
        if k > 1:
            im = im.resize((im.width * k, im.height * k), Image.BICUBIC)
        p, g = predict(model, np.array(im, np.uint8))
        if k > 1:
            p = p.reshape(p.shape[0] // k, k, p.shape[1] // k, k).mean(axis=(1, 3))
            g = g.reshape(8, g.shape[1] // k, k, g.shape[2] // k, k).mean(axis=(2, 4))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if args.save_seg:
            np.save(out.replace("_height.npy", "_seg.npy"), g.argmax(0).astype(np.uint8))
        np.save(out + ".tmp.npy", p.astype(np.float32))
        os.replace(out + ".tmp.npy", out)
        done += 1
        print(f"{s} {time.time() - t:.1f}s max={p.max():.2f} mean={p.mean():.2f}", flush=True)
    print(f"DONE new={done}", flush=True)


if __name__ == "__main__":
    main()
