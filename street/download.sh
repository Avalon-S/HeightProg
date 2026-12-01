#!/usr/bin/env bash
# SpatialRGPT-Bench (Hugging Face a8cheng/SpatialRGPT-Bench): the question file and the three image parquet files.
# usage: street/download.sh SPATIALRGPT_DIR        (then HEIGHTPROG_DATA/spatialrgpt = SPATIALRGPT_DIR)
set -euo pipefail
OUT="$1"; mkdir -p "$OUT/data"
H=https://huggingface.co/datasets/a8cheng/SpatialRGPT-Bench/resolve/main
curl -fL --retry 10 -C - -o "$OUT/SpatialRGPT-Bench_v1.json" "$H/SpatialRGPT-Bench_v1.json"
for k in 0 1 2; do
  f="val-0000$k-of-00003.parquet"
  curl -fL --retry 10 -C - -o "$OUT/data/$f" "$H/data/$f"
done
