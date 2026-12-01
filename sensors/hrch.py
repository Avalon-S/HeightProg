"""HighResCanopyHeight (Tolan et al. 2024) canopy height on RGB tiles.

SSLhuge_satellite.pth: SSL ViT-huge with a DPT head, trained on Maxar imagery of about 0.5 m with aerial-LiDAR canopy
heights of US forests. As in the released inference.py for aerial images (normtype 2), each 256-pixel crop in [0, 1]
is colour-matched to Maxar by the released quantile predictor (RNet: the Maxar 5th / 95th percentiles per channel),
then normalised with mean (0.420, 0.411, 0.296) and std (0.213, 0.156, 0.143); height = relu(10 * model(x)). Crops at
half stride with raised-cosine blending; --scale 2 resamples the 1 m tiles to 0.5 m (bicubic) and the output is
averaged back to 1 m.

    python -m sensors.hrch --hrch_repo HRCH_REPO --weights_dir HRCH_WEIGHTS --tiles TILES --list list.txt --out_dir D [--scale 2]
"""
import argparse
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

from sensors import altimap as A
from sensors import umep_svf as U

PATCH = 256
MEAN = torch.tensor([0.420, 0.411, 0.296]).view(1, 3, 1, 1)
STD = torch.tensor([0.213, 0.156, 0.143]).view(1, 3, 1, 1)


def safe_load(path, extra=()):
    """weights_only load; the Lightning checkpoints also pickle numpy scalars / dtypes.
    The pickle names numpy.core.multiarray.scalar, which numpy 2 reports as numpy._core...,
    so the allowlisted entry is a wrapper registered under the pickled name."""
    from numpy._core.multiarray import scalar as _scalar

    def scalar(*a):
        return _scalar(*a)
    scalar.__module__, scalar.__name__ = "numpy.core.multiarray", "scalar"
    allowed = [scalar, np.dtype, *extra] + [getattr(np.dtypes, n) for n in dir(np.dtypes) if n.endswith("DType")]
    with torch.serialization.safe_globals(allowed):
        return torch.load(path, map_location="cpu", weights_only=True)


class _Stub:
    """Inert stand-in for any pickled object that is not a tensor container."""
    def __new__(cls, *a, **k):
        return object.__new__(cls)

    def __init__(self, *a, **k):
        pass

    def __setstate__(self, state):
        pass

    def __call__(self, *a, **k):
        return _Stub()


class _StubUnpickler(__import__("pickle").Unpickler):
    """Rebuilds tensors and dicts only; every other global becomes _Stub, so nothing runs."""
    def find_class(self, module, name):
        if (module == "torch._utils" and name.startswith("_rebuild_")) or (module == "collections" and name == "OrderedDict")                 or (module == "torch" and (name.endswith("Storage") or name == "Size")):
            return super().find_class(module, name)
        return _Stub


def stub_load(path):
    """For the quantile-predictor checkpoint, which also pickles a Lightning module and functools.partial."""
    mod = type(sys)("stub_pickle")
    mod.Unpickler, mod.load, mod.__name__ = _StubUnpickler, None, "stub_pickle"
    return torch.load(path, map_location="cpu", weights_only=False, pickle_module=mod)


def load(repo, wdir):
    sys.path.insert(0, repo)
    from models.backbone import SSLVisionTransformer
    from models.dpt_head import DPTHead
    from models.regressor import RNet

    class SSLAE(nn.Module):
        def __init__(self):
            super().__init__()
            self.backbone = SSLVisionTransformer(embed_dim=1280, num_heads=20, out_indices=(9, 16, 22, 29), depth=32)
            self.decode_head = DPTHead(classify=True, in_channels=(1280, 1280, 1280, 1280), embed_dims=1280,
                                       post_process_channels=[160, 320, 640, 1280])

        def forward(self, x):
            return self.decode_head(self.backbone(x))

    chm = SSLAE()
    chm.load_state_dict(safe_load(os.path.join(wdir, "SSLhuge_satellite.pth"))["state_dict"])
    sd = stub_load(os.path.join(wdir, "aerial_normalization_quantiles_predictor.ckpt"))["state_dict"]
    sd = {k.replace("backbone.", ""): v for k, v in sd.items()}
    norm = RNet(n_classes=6)
    norm.load_state_dict(sd)
    return chm.eval().cuda(), norm.eval().cuda()


@torch.no_grad()
def predict_crops(chm, norm, x):
    """x: Bx3x256x256 in [0, 1] on GPU -> Bx256x256 metres."""
    q = norm(x)
    p5I, p95I = q[:, :3, None, None], q[:, 3:6, None, None]
    flat = x.flatten(2)
    p5In = torch.quantile(flat, 0.05, dim=2)[..., None, None]
    p95In = torch.quantile(flat, 0.95, dim=2)[..., None, None]
    xn = (x - p5In) * ((p95I - p5I) / (p95In - p5In)) + p5I
    xn = (xn - MEAN.to(x.device)) / STD.to(x.device)
    out = (10 * chm(xn)).relu()
    if out.shape[-2:] != x.shape[-2:]:
        out = torch.nn.functional.interpolate(out, x.shape[-2:], mode="bilinear", align_corners=False)
    return out[:, 0]


def predict(chm, norm, rgb, bs=16):
    h, w = rgb.shape[:2]
    x = torch.from_numpy(rgb.astype(np.float32) / 255.).permute(2, 0, 1)
    wt = A.feather(PATCH)
    acc, den = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    boxes = [(r, c) for r in A.starts(h, PATCH, PATCH // 2) for c in A.starts(w, PATCH, PATCH // 2)]
    for i in range(0, len(boxes), bs):
        chunk = boxes[i:i + bs]
        batch = torch.stack([x[:, r:r + PATCH, c:c + PATCH] for r, c in chunk]).cuda()
        hs = predict_crops(chm, norm, batch).cpu().numpy()
        for k, (r, c) in enumerate(chunk):
            acc[r:r + PATCH, c:c + PATCH] += hs[k] * wt
            den[r:r + PATCH, c:c + PATCH] += wt
    return acc / den


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hrch_repo", required=True)
    ap.add_argument("--weights_dir", required=True)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--scale", type=int, default=2)
    args = ap.parse_args()
    chm, norm = load(args.hrch_repo, args.weights_dir)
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
        p = predict(chm, norm, np.array(im, np.uint8))
        if k > 1:
            p = p.reshape(p.shape[0] // k, k, p.shape[1] // k, k).mean(axis=(1, 3))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        np.save(out + ".tmp.npy", p.astype(np.float32))
        os.replace(out + ".tmp.npy", out)
        done += 1
        print(f"{s} {time.time() - t:.1f}s max={p.max():.2f} mean={p.mean():.2f}", flush=True)
    print(f"DONE new={done}", flush=True)


if __name__ == "__main__":
    main()
