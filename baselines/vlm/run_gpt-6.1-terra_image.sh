#!/usr/bin/env bash
# GPT-6.1 Terra, image only, through OpenAI's API (reasoning effort none, temperature 0, at most 4,096 output tokens):
# AltiBench-CH and -FR, Geo3DVQA and the SpatialRGPT-Bench test split. Needs OPENAI_API_KEY,
# scripts/prepare_geo3dvqa.sh and the data step of scripts/eval_street.sh.
source "$(dirname "$0")/common.sh"
T=gpt-6.1-terra_image
A=(--model gpt-6.1-terra --input image "${OPENAI[@]}" --max_tokens 4096 --extra '{"reasoning_effort": "none"}')
api_altibench $T "${A[@]}"
stamp "Geo3DVQA"
api "$VO/geo3dvqa/$T.jsonl" --bench geo3dvqa --tiles "$GEONRW" "${A[@]}"
stamp "SpatialRGPT-Bench"
api "$VO/street/$T.jsonl" --bench street --split test --street_bench "$ST/bench.jsonl" --street_images "$ST/images" "${A[@]}"
alti_summary $T
"$PY" -m baselines.vlm.summary geo3dvqa "$VO/geo3dvqa/$T.jsonl" | head -n 1
"$PY" -m baselines.vlm.summary street "$VO/street/$T.jsonl" | head -n 1
