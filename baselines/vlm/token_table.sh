#!/usr/bin/env bash
# Tokens of the API runs on both AltiBench test sets: input, output and reasoning tokens and output tokens per
# question, from the raw records that the API runners keep next to their outputs (every request counted). Run after
# the API runners.
source "$(dirname "$0")/common.sh"
"$PY" -m baselines.vlm.token_table "$VO"
