#!/usr/bin/env bash
# The four composite types, which no prompt shows (questions/composite_types_{ch,fr}.jsonl, made by
# altibench.composite_types):
# HeightProg on predicted and on reference maps, and the share of programs that compute the defined quantity.
# Needs scripts/perceive_altibench.sh ch / fr and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
N="$O/composite_types"; mkdir -p "$N"
for c in ch fr; do
  TILES="$(tiles_of $c)"; predicted "$c"
  cp "$Q/composite_types_$c.jsonl" "$N/${c}_bank.jsonl"
  stamp "$c"
  "$LLM_PY" -m heightprog.run gen --bank "$N/${c}_bank.jsonl" --model "$WRITER" --out "$N/${c}_programs.jsonl" 2>&1 | tail -n 4
  "$PY" -m heightprog.ground_sensor run exec --bank "$N/${c}_bank.jsonl" --programs "$N/${c}_programs.jsonl" \
    --tiles "$TILES" "${PRED[@]}" "${GROUND[@]}" --out "$N/${c}_exec.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$N/${c}_bank.jsonl" --pred "$N/${c}_exec.jsonl" --out "$N/${c}_score.jsonl" | sed -n 1p
  "$PY" -m heightprog.reference_terrain run exec --bank "$N/${c}_bank.jsonl" --programs "$N/${c}_programs.jsonl" \
    --tiles "$TILES" --svf_dir "$TILES/svf" --out "$N/${c}_exec_reference.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$N/${c}_bank.jsonl" --pred "$N/${c}_exec_reference.jsonl" \
    --out "$N/${c}_score_reference.jsonl" | sed -n 1p
done
"$PY" -m evaluate.summary --bank ch "$N/ch_bank.jsonl" --bank fr "$N/fr_bank.jsonl" \
  --pred ch "$N/ch_exec.jsonl" --pred fr "$N/fr_exec.jsonl" --no_types
"$PY" -m analysis.composite_types_summary "$O"
