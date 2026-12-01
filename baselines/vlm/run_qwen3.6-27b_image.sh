#!/usr/bin/env bash
# Qwen3.6-27B, image only, through the SiliconFlow API (temperature 0, thinking off): AltiBench-CH and -FR and
# Geo3DVQA (at most 4,096 output tokens), the SpatialRGPT-Bench test split (1,024). Needs SILICONFLOW_API_KEY,
# scripts/prepare_geo3dvqa.sh and the data step of scripts/eval_street.sh.
source "$(dirname "$0")/common.sh"
T=qwen3.6-27b_image; A=(--model Qwen/Qwen3.6-27B --input image "${SILICONFLOW[@]}" --rpm 28)
api_altibench $T "${A[@]}" --max_tokens 4096
stamp "Geo3DVQA"
api "$VO/geo3dvqa/$T.jsonl" --bench geo3dvqa --tiles "$GEONRW" "${A[@]}" --max_tokens 4096
stamp "SpatialRGPT-Bench"
api "$VO/street/$T.jsonl" --bench street --split test --street_bench "$ST/bench.jsonl" --street_images "$ST/images" "${A[@]}" \
  --max_tokens 1024
alti_summary $T
"$PY" -m baselines.vlm.summary geo3dvqa "$VO/geo3dvqa/$T.jsonl" | head -n 1
"$PY" -m baselines.vlm.summary street "$VO/street/$T.jsonl" | head -n 1
