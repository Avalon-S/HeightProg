#!/usr/bin/env bash
# GPT-6.1 Terra reading HeightProg's measurements, through OpenAI's API (reasoning effort none, temperature 0, at most
# 4,096 output tokens): the image plus the measurement text of baselines/vlm/measurements_text.py on AltiBench-CH and
# -FR, and every SceneDSL quantity of the Depth Pro points on the SpatialRGPT-Bench test split. Needs OPENAI_API_KEY,
# scripts/perceive_altibench.sh ch / fr, scripts/glo30.sh and the data and sensor steps of scripts/eval_street.sh.
source "$(dirname "$0")/common.sh"
T=gpt-6.1-terra_measurements
A=(--model gpt-6.1-terra --input measurements "${OPENAI[@]}" --max_tokens 4096 --extra '{"reasoning_effort": "none"}')
for c in ch fr; do
  stamp "AltiBench-$c"
  F="$(measurements $c)"
  api "$(alti_out $c $T)" --bench altibench --bank "$(bank_of $c)" --tiles "$(tiles_of $c)" --measurements "$F" "${A[@]}"
done
stamp "SpatialRGPT-Bench"
api "$VO/street/$T.jsonl" --bench street --split test --street_bench "$ST/bench.jsonl" --street_images "$ST/images" \
  --depth_cache "$ST/depth" "${A[@]}"
alti_summary $T
"$PY" -m baselines.vlm.summary street "$VO/street/$T.jsonl" | head -n 1
