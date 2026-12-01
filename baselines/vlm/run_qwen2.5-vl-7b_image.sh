#!/usr/bin/env bash
# Qwen2.5-VL-7B-Instruct, image only, with vLLM (greedy, at most 1,024 output tokens), on AltiBench-CH and -FR,
# Geo3DVQA and the SpatialRGPT-Bench test split. Prints the accuracy on each benchmark.
# Needs scripts/prepare_geo3dvqa.sh and the data step of scripts/eval_street.sh.
source "$(dirname "$0")/common.sh"
M="${VLM_MODEL:-Qwen/Qwen2.5-VL-7B-Instruct}"; T=qwen2.5-vl-7b_image
for c in ch fr; do
  stamp "AltiBench-$c"
  "$VLM_PY" -m baselines.vlm.altibench_image --bank "$(bank_of $c)" --input image --tiles "$(tiles_of $c)" \
    --model "$M" --max_tokens 1024 --out "$(alti_out $c $T)" 2>&1 | tail -n 1
done
stamp "Geo3DVQA"
"$VLM_PY" -m baselines.vlm.local_vlm --split test --input image --cats "$G3D_CATS" --tiles "$GEONRW" --model "$M" \
  --max_tokens 1024 --out "$VO/geo3dvqa/$T.jsonl" 2>&1 | tail -n 1
stamp "SpatialRGPT-Bench"
"$VLM_PY" -m baselines.vlm.street_vlm --bench "$ST/bench.jsonl" --split test --img_dir "$ST/images" --model "$M" \
  --out "$VO/street/$T.jsonl" 2>&1 | tail -n 1
alti_summary $T
"$PY" -m baselines.vlm.summary geo3dvqa "$VO/geo3dvqa/$T.jsonl" | head -n 1
"$PY" -m baselines.vlm.summary street "$VO/street/$T.jsonl" | head -n 1
