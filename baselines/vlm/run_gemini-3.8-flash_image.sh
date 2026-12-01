#!/usr/bin/env bash
# Gemini 3.8 Flash, image only, through OpenRouter (temperature 0, at most 4,096 output tokens): AltiBench-CH and -FR.
# Reasoning cannot be switched off for this model; it runs at the lowest effort. Needs OPENROUTER_API_KEY.
source "$(dirname "$0")/common.sh"
T=gemini-3.8-flash_image
api_altibench $T --model google/gemini-3.8-flash --input image "${OPENROUTER[@]}" --max_tokens 4096 \
  --extra '{"reasoning": {"effort": "minimal"}}'
alti_summary $T
