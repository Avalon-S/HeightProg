#!/usr/bin/env bash
# Gemma 4 26B-A4B, image only, through OpenRouter with one pinned provider (AkashML, no fallback; temperature 0, at most
# 4,096 output tokens): AltiBench-CH and -FR. Needs OPENROUTER_API_KEY.
source "$(dirname "$0")/common.sh"
T=gemma-4-26b-a4b_image
api_altibench $T --model google/gemma-4-26b-a4b-it --input image "${OPENROUTER[@]}" --max_tokens 4096 \
  --extra '{"provider": {"order": ["AkashML"], "allow_fallbacks": false}}'
alti_summary $T
