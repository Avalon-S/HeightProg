#!/usr/bin/env bash
# Qwen2.5-VL-7B fine-tuned on the AltiBench-CH training questions (train.sh altibench): merge the adapter, then evaluate
# with vLLM (greedy, at most 1,024 output tokens) on AltiBench-CH and -FR, with the image-only prompt of the other VLMs
# and with the training format. The reported numbers are those of the training format.
source "$(dirname "$0")/common.sh"
merge altibench
M="$FTO/altibench/out/merged"; T=qwen2.5-vl-7b-ft-altibench
for p in vlm train; do
  for c in ch fr; do
    stamp "AltiBench-$c, $p prompt"
    "$VLM_PY" -m baselines.finetune.evaluate --prompt $p altibench --bank "$(bank_of $c)" --input image \
      --tiles "$(tiles_of $c)" --model "$M" --max_tokens 1024 --out "$FTO/altibench_$c/${T}_$p.jsonl" 2>&1 | tail -n 1
  done
done
for p in vlm train; do
  echo "== $p prompt"
  ft_summary "${T}_$p"
done
