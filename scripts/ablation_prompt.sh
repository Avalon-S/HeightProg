#!/usr/bin/env bash
# Prompt ablation: the writer with the grammar only (no metric notes, no execution feedback) and with grammar and
# metric notes (no feedback), on AltiBench-CH, AltiBench-FR and Geo3DVQA; executor, sensors and scorer unchanged.
# Needs scripts/eval_altibench.sh and scripts/eval_geo3dvqa.sh (the full prompt).
source "$(dirname "$0")/common.sh"
A="$O/ablations/prompt"; mkdir -p "$A"
for p in grammar notes; do
  for c in ch fr; do
    R="$O/altibench_$c"; predicted "$c"
    stamp "$c, prompt $p"
    "$LLM_PY" -m heightprog.run gen --bank "$R/bank.jsonl" --prompt "$p" --model "$WRITER" \
      --out "$A/${c}_programs_$p.jsonl" 2>&1 | tail -n 3
    "$PY" -m heightprog.ground_sensor run exec --bank "$R/bank.jsonl" --programs "$A/${c}_programs_$p.jsonl" \
      --tiles "$(tiles_of $c)" "${PRED[@]}" "${GROUND[@]}" --out "$A/${c}_exec_$p.jsonl" > /dev/null
    "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$A/${c}_exec_$p.jsonl" --out "$A/${c}_score_$p.jsonl" | sed -n 1p
    echo "$c: full prompt minus $p"; "$PY" -m analysis.paired_bootstrap "$R/score.jsonl" "$A/${c}_score_$p.jsonl"
  done
  "$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
    --pred ch "$A/ch_exec_$p.jsonl" --pred fr "$A/fr_exec_$p.jsonl" --no_types
  stamp "Geo3DVQA, prompt $p"
  predicted geo3dvqa
  "$LLM_PY" -m heightprog.writer --split test --prompt "$p" --model "$WRITER" --out "$A/geo3dvqa_programs_$p.jsonl" 2>&1 | tail -n 3
  "$PY" -m heightprog.ground_sensor executor test --programs "$A/geo3dvqa_programs_$p.jsonl" --tiles "$GEONRW" \
    "${PRED[@]}" "${GROUND[@]}" --out "$A/geo3dvqa_exec_$p.jsonl" | sed -n 1p
  echo "Geo3DVQA (10 program categories): full prompt minus $p"
  "$PY" -m analysis.paired_bootstrap "$O/geo3dvqa/exec.jsonl" "$A/geo3dvqa_exec_$p.jsonl"
done
