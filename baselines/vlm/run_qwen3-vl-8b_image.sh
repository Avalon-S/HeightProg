#!/usr/bin/env bash
# Qwen3-VL-8B-Instruct, image only, with vLLM (greedy) on AltiBench-CH and -FR (at most 1,024 output tokens), Geo3DVQA
# (512) and the SpatialRGPT-Bench test split (1,024). Prints the accuracy on each benchmark.
# Needs scripts/prepare_geo3dvqa.sh and the data step of scripts/eval_street.sh.
source "$(dirname "$0")/common.sh"
M="${VLM_MODEL:-Qwen/Qwen3-VL-8B-Instruct}"; T=qwen3-vl-8b_image
for c in ch fr; do
  stamp "AltiBench-$c"
  "$VLM3_PY" -m baselines.vlm.altibench_image --bank "$(bank_of $c)" --input image --tiles "$(tiles_of $c)" \
    --model "$M" "${QWEN3VL[@]}" --max_tokens 1024 --out "$(alti_out $c $T)" 2>&1 | tail -n 1
done
stamp "Geo3DVQA"
"$VLM3_PY" -m baselines.vlm.local_vlm --split test --input image --cats "$G3D_CATS" --tiles "$GEONRW" --model "$M" \
  "${QWEN3VL[@]}" --max_tokens 512 --out "$VO/geo3dvqa/$T.jsonl" 2>&1 | tail -n 1
stamp "SpatialRGPT-Bench"
"$VLM3_PY" -m baselines.vlm.street_vlm --bench "$ST/bench.jsonl" --split test --img_dir "$ST/images" --model "$M" \
  "${QWEN3VL[@]}" --out "$VO/street/$T.jsonl" 2>&1 | tail -n 1
alti_summary $T
"$PY" -m baselines.vlm.summary geo3dvqa "$VO/geo3dvqa/$T.jsonl" | head -n 1
"$PY" -m baselines.vlm.summary street "$VO/street/$T.jsonl" | head -n 1
