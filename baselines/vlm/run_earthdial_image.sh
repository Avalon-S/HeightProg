#!/usr/bin/env bash
# EarthDial (EarthDial_4B_RGB), image only, with its official inference code (greedy, at most 1,024 new tokens), on
# AltiBench-CH and -FR, with the image-only prompt of the other VLMs. Needs baselines/vlm/rs_vlms/setup.sh.
source "$(dirname "$0")/common.sh"
H="${RS_VLM_HOME:-$O/rs_vlms}"; M="${VLM_MODEL:-$H/weights/EarthDial_4B_RGB}"; T=earthdial_image
for c in ch fr; do
  stamp "AltiBench-$c"
  P="$VO/altibench_$c/prompts.jsonl"
  [ -s "$P" ] || "$PY" -m baselines.vlm.rs_vlms.prompts --bank "$(bank_of $c)" --out "$P" > /dev/null
  R="$VO/altibench_$c/${T}_replies.jsonl"
  (cd "$H/EarthDial" && "$H/envs/earthdial/bin/python" "$REPO/baselines/vlm/rs_vlms/earthdial.py" --model "$M" \
    --prompts "$P" --images "$(tiles_of $c)" --out "$R") 2>&1 | tail -n 1
  "$PY" -m baselines.vlm.rs_vlms.score --bank "$(bank_of $c)" --raw "$R" --out "$VO/altibench_$c/${T}_score.jsonl"
done
alti_summary ${T}_score_pred
