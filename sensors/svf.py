"""Sky view factor of predicted object heights with sensors.umep_svf (153 sky patches, no zenith term).

Predicted heights are clipped at 0 (flat ground at 0).

    python -m sensors.svf --height_dir D --list list.txt --out_dir D_svf
"""
import argparse
import os
import sys
import time

import numpy as np

from sensors import umep_svf as U


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--height_dir", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out_dir", required=True)
    args = ap.parse_args()
    done = 0
    for s in U.list_images(args.list):
        out = os.path.join(args.out_dir, s + "_svf.npy")
        if os.path.exists(out):
            continue
        t = time.time()
        a = np.maximum(np.load(os.path.join(args.height_dir, s + "_height.npy")).astype(np.float64), 0)
        v = U.svf_torch(a, option=153, zenith_fix=0.)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        np.save(out + ".tmp.npy", v.astype(np.float32))
        os.replace(out + ".tmp.npy", out)
        done += 1
        print(f"{s} {time.time() - t:.1f}s", flush=True)
    print(f"DONE new={done}", flush=True)


if __name__ == "__main__":
    main()
