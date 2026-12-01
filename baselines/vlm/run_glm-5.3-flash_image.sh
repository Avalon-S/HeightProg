#!/usr/bin/env bash
# GLM-5.3-Flash, image only, through the SiliconFlow API (temperature 0, at most 4,096 output tokens): AltiBench-CH and
# -FR. Thinking cannot be switched off for this model; a thinking budget of one token is the closest setting.
# Needs SILICONFLOW_API_KEY.
source "$(dirname "$0")/common.sh"
T=glm-5.3-flash_image
api_altibench $T --model zai-org/GLM-5.3-Flash --input image "${SILICONFLOW[@]}" --rpm 100 --max_tokens 4096 \
  --extra '{"thinking_budget": 1}'
alti_summary $T
