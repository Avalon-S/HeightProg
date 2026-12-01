#!/usr/bin/env bash
# Qwen3-4B-Instruct-2507, HeightProg's writer, answers from the measurement text alone (no image, no program), in the
# writer environment: AltiBench-CH and -FR, vLLM, greedy, at most 4,096 output tokens.
# Needs scripts/perceive_altibench.sh ch / fr and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
T=qwen3-4b_measurements
for c in ch fr; do
  stamp "AltiBench-$c"
  F="$(measurements $c)"
  "$LLM_PY" -m baselines.vlm.writer_reads_text --bank "$(bank_of $c)" --measurements "$F" --model "$WRITER" --max_tokens 4096 \
    --out "$(alti_out $c $T)" 2>&1 | tail -n 2
done
alti_summary $T
