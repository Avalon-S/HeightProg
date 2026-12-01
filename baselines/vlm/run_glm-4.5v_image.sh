#!/usr/bin/env bash
# GLM-4.5V, image only, through the SiliconFlow API (temperature 0, thinking off, at most 4,096 output tokens):
# AltiBench-CH and -FR. Needs SILICONFLOW_API_KEY.
source "$(dirname "$0")/common.sh"
T=glm-4.5v_image
api_altibench $T --model zai-org/GLM-4.5V --input image "${SILICONFLOW[@]}" --rpm 24 --max_tokens 4096
alti_summary $T
