#!/usr/bin/env bash
# Qwen2.5-VL-7B-Instruct reading HeightProg's measurements: the image and, before the question, every quantity that
# GeoDSL functions compute for the question's options on the predicted layers and the GLO-30 ground. AltiBench-CH and
# -FR, vLLM, greedy, at most 1,024 output tokens. Needs scripts/perceive_altibench.sh ch / fr and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
M="${VLM_MODEL:-Qwen/Qwen2.5-VL-7B-Instruct}"; T=qwen2.5-vl-7b_measurements
for c in ch fr; do
  stamp "AltiBench-$c"
  F="$(measurements $c)"
  "$VLM_PY" -m baselines.vlm.altibench_measurements vlm --bank "$(bank_of $c)" --measurements "$F" --svf_dir "$PERC/$c/svf" \
    --input measurements --tiles "$(tiles_of $c)" --model "$M" --max_tokens 1024 --out "$(alti_out $c $T)" 2>&1 \
    | tail -n 1
done
alti_summary $T
