#!/usr/bin/env bash
# HeightProg on the Geo3DVQA test set: programs for the 10 program categories (writer prompt with the metric notes and
# repairs), executed on the predicted maps with the GLO-30 ground; land_use and landcover_type take the training-split
# constants. Needs scripts/prepare_geo3dvqa.sh, scripts/perceive_geo3dvqa.sh and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
R="$O/geo3dvqa"; mkdir -p "$R"
predicted geo3dvqa
stamp "writer"
"$LLM_PY" -m heightprog.writer --split test --model "$WRITER" --out "$R/programs.jsonl" 2>&1 | tail -n 14
stamp "executor"
"$PY" -m heightprog.ground_sensor executor test --programs "$R/programs.jsonl" --tiles "$GEONRW" "${PRED[@]}" \
  "${GROUND[@]}" --out "$R/exec.jsonl" | tail -n 11
stamp "constant answers (training split)"
"$PY" -m geo3dvqa.constant_baseline | tail -n 3
stamp "HeightProg, 12 categories"
"$PY" -m geo3dvqa.assemble "$R/exec.jsonl" --name HeightProg --out "$R/assembled.jsonl"
