#!/usr/bin/env bash
# Qwen3-VL-32B-Instruct, image only, through the SiliconFlow API (temperature 0, at most 4,096 output tokens):
# AltiBench-CH and -FR. Needs SILICONFLOW_API_KEY.
source "$(dirname "$0")/common.sh"
T=qwen3-vl-32b_image
api_altibench $T --model Qwen/Qwen3-VL-32B-Instruct --input image "${SILICONFLOW[@]}" --rpm 30 --max_tokens 4096
alti_summary $T
