#!/usr/bin/env bash
# Type-given reference of the writer ablation: every test question gets the program that the writer wrote most often
# for its type on the AltiBench-CH development set. Also the tree-height ratio of the height sensor.
# Needs scripts/eval_altibench.sh.
source "$(dirname "$0")/common.sh"
A="$O/ablations/type_given"; mkdir -p "$A"
DEV="$O/altibench_ch_dev"; mkdir -p "$DEV"
if [ ! -s "$DEV/programs.jsonl" ]; then
  stamp "writer on the development set"
  cp "$(bank_of ch_dev)" "$DEV/bank.jsonl"
  "$LLM_PY" -m heightprog.run gen --bank "$DEV/bank.jsonl" --model "$WRITER" --out "$DEV/programs.jsonl" 2>&1 | tail -n 3
fi
for c in ch fr; do
  R="$O/altibench_$c"; predicted "$c"
  "$PY" -m analysis.type_templates --dev_bank "$DEV/bank.jsonl" --dev_programs "$DEV/programs.jsonl" \
    --out "$A/templates.json" --bank "$R/bank.jsonl" --programs_out "$A/${c}_programs.jsonl"
  stamp "$c"
  "$PY" -m heightprog.ground_sensor run exec --bank "$R/bank.jsonl" --programs "$A/${c}_programs.jsonl" \
    --tiles "$(tiles_of $c)" "${PRED[@]}" "${GROUND[@]}" --out "$A/${c}_exec.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$A/${c}_exec.jsonl" --out "$A/${c}_score.jsonl" | sed -n 1p
  echo "$c: HeightProg minus type-given programs"; "$PY" -m analysis.paired_bootstrap "$R/score.jsonl" "$A/${c}_score.jsonl"
done
cd "$O"
"$PY" -m analysis.type_templates --dev_bank "$DEV/bank.jsonl" --dev_programs "$DEV/programs.jsonl" --test
"$PY" -m analysis.tree_height_ratio
