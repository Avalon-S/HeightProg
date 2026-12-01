#!/usr/bin/env bash
# HeightProg without the ground sensor: the same programs executed on the predicted maps with a flat ground (the
# elevation is a constant prior). Needs scripts/eval_altibench.sh and scripts/eval_geo3dvqa.sh.
source "$(dirname "$0")/common.sh"
A="$O/ablations/no_ground"; mkdir -p "$A"
for c in ch fr; do
  R="$O/altibench_$c"; predicted "$c"
  stamp "$c"
  "$PY" -m heightprog.run exec --bank "$R/bank.jsonl" --programs "$R/programs.jsonl" --tiles "$(tiles_of $c)" \
    "${PRED[@]}" --out "$A/${c}_exec.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$A/${c}_exec.jsonl" --out "$A/${c}_score.jsonl" | sed -n 1p
done
"$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
  --pred ch "$A/ch_exec.jsonl" --pred fr "$A/fr_exec.jsonl" --no_types \
  --against ch "$O/altibench_ch/exec.jsonl" --against fr "$O/altibench_fr/exec.jsonl"
stamp "Geo3DVQA"
predicted geo3dvqa
"$PY" -m heightprog.executor test --programs "$O/geo3dvqa/programs.jsonl" --tiles "$GEONRW" "${PRED[@]}" \
  --out "$A/geo3dvqa_exec.jsonl" | sed -n 1p
echo "Geo3DVQA (10 program categories): with the ground sensor minus without"
"$PY" -m analysis.paired_bootstrap "$O/geo3dvqa/exec.jsonl" "$A/geo3dvqa_exec.jsonl"
