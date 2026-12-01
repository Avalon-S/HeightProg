#!/usr/bin/env bash
# Qwen2.5-VL-7B fine-tuned on the Geo3DVQA training questions (train.sh geo3dvqa): merge the adapter, then evaluate with
# vLLM (greedy, at most 1,024 output tokens) on the Geo3DVQA test set and on AltiBench-CH and -FR, with the image-only
# prompt of the other VLMs and with the training format. The reported numbers are those of the training format.
# Needs scripts/prepare_geo3dvqa.sh.
source "$(dirname "$0")/common.sh"
merge geo3dvqa
M="$FTO/geo3dvqa/out/merged"; T=qwen2.5-vl-7b-ft-geo3dvqa
for p in vlm train; do
  stamp "Geo3DVQA, $p prompt"
  "$VLM_PY" -m baselines.finetune.evaluate --prompt $p geo3dvqa --split test --input image --cats "$G3D_CATS" \
    --tiles "$GEONRW" --model "$M" --max_tokens 1024 --out "$FTO/geo3dvqa_test/${T}_$p.jsonl" 2>&1 | tail -n 1
  for c in ch fr; do
    stamp "AltiBench-$c, $p prompt"
    "$VLM_PY" -m baselines.finetune.evaluate --prompt $p altibench --bank "$(bank_of $c)" --input image \
      --tiles "$(tiles_of $c)" --model "$M" --max_tokens 1024 --out "$FTO/altibench_$c/${T}_$p.jsonl" 2>&1 | tail -n 1
  done
done
for p in vlm train; do
  echo "== $p prompt"
  "$PY" -m baselines.finetune.summary geo3dvqa "$FTO/geo3dvqa_test/${T}_$p.jsonl" | head -n 1
  if [ -s "$O/geo3dvqa/exec.jsonl" ]; then
    echo "Geo3DVQA, ten program categories: HeightProg (A) minus the fine-tuned model (B)"
    "$PY" -m analysis.paired_bootstrap "$O/geo3dvqa/exec.jsonl" "$FTO/geo3dvqa_test/${T}_$p.jsonl"
  fi
  ft_summary "${T}_$p"
done
