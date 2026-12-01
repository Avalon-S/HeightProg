#!/usr/bin/env bash
# Qwen3.7-Plus, image only, through the batch API of Alibaba Cloud Model Studio (OpenAI-compatible; the request bodies
# of a direct call: temperature 0, thinking off, at most 4,096 output tokens): AltiBench-CH and -FR. Batches finish
# within 24 hours; the runner waits for them. Needs DASHSCOPE_API_KEY.
source "$(dirname "$0")/common.sh"
T=qwen3.7-plus_image
A=(--bench altibench --model qwen3.7-plus --input image --base_url https://dashscope.aliyuncs.com/compatible-mode/v1
   --key_name DASHSCOPE_API_KEY --max_tokens 4096)
for c in ch fr; do
  stamp "AltiBench-$c"
  out="$(alti_out $c $T)"
  "$VLM_PY" -m baselines.vlm.api_vlm "${A[@]}" --bank "$(bank_of $c)" --tiles "$(tiles_of $c)" --batch submit \
    --out "$out" 2>&1 | tail -n 1
  while :; do
    r=$("$VLM_PY" -m baselines.vlm.api_vlm "${A[@]}" --bank "$(bank_of $c)" --tiles "$(tiles_of $c)" --batch collect \
      --out "$out" 2>&1 || true)
    case "$r" in
      *"done:"*) echo "$r" | grep "done:"; break ;;
    esac
    sleep 600
  done
done
alti_summary $T
