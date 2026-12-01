#!/usr/bin/env bash
# Qwen3-VL-8B-Instruct reading HeightProg's measurements, with vLLM (greedy, at most 1,024 output tokens): on
# AltiBench-CH and -FR the quantities that GeoDSL functions compute on the predicted layers and the GLO-30 ground, on
# the SpatialRGPT-Bench test split every SceneDSL quantity of the Depth Pro points of both regions.
# Needs scripts/perceive_altibench.sh ch / fr, scripts/glo30.sh and the data and sensor steps of scripts/eval_street.sh.
source "$(dirname "$0")/common.sh"
M="${VLM_MODEL:-Qwen/Qwen3-VL-8B-Instruct}"; T=qwen3-vl-8b_measurements
for c in ch fr; do
  stamp "AltiBench-$c"
  F="$(measurements $c)"
  "$VLM3_PY" -m baselines.vlm.altibench_measurements vlm --bank "$(bank_of $c)" --measurements "$F" --svf_dir "$PERC/$c/svf" \
    --input measurements --tiles "$(tiles_of $c)" --model "$M" "${QWEN3VL[@]}" --max_tokens 1024 \
    --out "$(alti_out $c $T)" 2>&1 | tail -n 1
done
stamp "SpatialRGPT-Bench"
"$VLM3_PY" -m baselines.vlm.street_vlm --bench "$ST/bench.jsonl" --split test --img_dir "$ST/images" \
  --depth_cache "$ST/depth" --conv "$STREET_CONV" --model "$M" "${QWEN3VL[@]}" --out "$VO/street/$T.jsonl" 2>&1 \
  | tail -n 1
alti_summary $T
"$PY" -m baselines.vlm.summary street "$VO/street/$T.jsonl" | head -n 1
