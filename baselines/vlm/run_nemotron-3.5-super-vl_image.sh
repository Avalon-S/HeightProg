#!/usr/bin/env bash
# Nemotron 3.5 Super VL, image only, through OpenRouter with one pinned provider (Crusoe, bf16, no fallback; reasoning
# off, temperature 0, at most 4,096 output tokens): AltiBench-CH and -FR. Needs OPENROUTER_API_KEY.
source "$(dirname "$0")/common.sh"
T=nemotron-3.5-super-vl_image
api_altibench $T --model nvidia/nemotron-3.5-super-vl --input image "${OPENROUTER[@]}" --max_tokens 4096 \
  --extra '{"provider": {"order": ["Crusoe"], "allow_fallbacks": false}, "reasoning": {"enabled": false}}'
alti_summary $T
