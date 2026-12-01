#!/usr/bin/env bash
# Gemma 4 31B, image only, through OpenRouter with one pinned provider (CoreWeave, no fallback; temperature 0, at most
# 4,096 output tokens): AltiBench-CH and -FR. Needs OPENROUTER_API_KEY.
source "$(dirname "$0")/common.sh"
T=gemma-4-31b_image
api_altibench $T --model google/gemma-4-31b-it --input image "${OPENROUTER[@]}" --max_tokens 4096 \
  --extra '{"provider": {"order": ["CoreWeave"], "allow_fallbacks": false}}'
alti_summary $T
