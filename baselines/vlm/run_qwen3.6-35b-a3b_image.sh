#!/usr/bin/env bash
# Qwen3.6-35B-A3B, image only, through the SiliconFlow API (temperature 0, thinking off, at most 4,096 output tokens):
# AltiBench-CH and -FR and Geo3DVQA. Needs SILICONFLOW_API_KEY and scripts/prepare_geo3dvqa.sh.
source "$(dirname "$0")/common.sh"
T=qwen3.6-35b-a3b_image; A=(--model Qwen/Qwen3.6-35B-A3B --input image "${SILICONFLOW[@]}" --rpm 28 --max_tokens 4096)
api_altibench $T "${A[@]}"
stamp "Geo3DVQA"
api "$VO/geo3dvqa/$T.jsonl" --bench geo3dvqa --tiles "$GEONRW" "${A[@]}"
alti_summary $T
"$PY" -m baselines.vlm.summary geo3dvqa "$VO/geo3dvqa/$T.jsonl" | head -n 1
