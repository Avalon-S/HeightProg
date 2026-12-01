#!/usr/bin/env bash
# GPT-6.1 Terra with the image and only the heights of HeightProg's measurements (object heights and ground elevations,
# baselines/vlm/heights_only.py), through OpenAI's API (reasoning effort none, temperature 0, at most 4,096 output
# tokens): AltiBench-CH and -FR. Needs OPENAI_API_KEY, scripts/perceive_altibench.sh ch / fr and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
T=gpt-6.1-terra_heights
A=(--model gpt-6.1-terra --input measurements "${OPENAI[@]}" --max_tokens 4096 --extra '{"reasoning_effort": "none"}')
for c in ch fr; do
  stamp "AltiBench-$c"
  F="$(heights_only $c)"
  api "$(alti_out $c $T)" --bench altibench --bank "$(bank_of $c)" --tiles "$(tiles_of $c)" --measurements "$F" "${A[@]}"
done
alti_summary $T
