#!/usr/bin/env bash
# HeightProg on AltiBench-CH and AltiBench-FR: the writer (Qwen3-4B) writes one program per question, the executor runs
# it on the predicted maps with the GLO-30 ground, the scorer compares with the exact answers. Also the constant answer.
# Needs scripts/perceive_altibench.sh ch / fr and scripts/glo30.sh. Prints CH, FR and pooled accuracy.
source "$(dirname "$0")/common.sh"
for c in ch fr; do
  R="$O/altibench_$c"; mkdir -p "$R"
  cp "$(bank_of $c)" "$R/bank.jsonl"
  predicted "$c"
  stamp "writer $c"
  "$LLM_PY" -m heightprog.run gen --bank "$R/bank.jsonl" --model "$WRITER" --out "$R/programs.jsonl" 2>&1 | tail -n 20
  stamp "executor $c"
  "$PY" -m heightprog.ground_sensor run exec --bank "$R/bank.jsonl" --programs "$R/programs.jsonl" \
    --tiles "$(tiles_of $c)" "${PRED[@]}" "${GROUND[@]}" --out "$R/exec.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$R/exec.jsonl" --out "$R/score.jsonl"
  "$PY" -m altibench.score --bank "$R/bank.jsonl" --const --out "$R/score_constant.jsonl" | sed -n 1p
done
stamp "constant answer"
"$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
  --pred ch const --pred fr const --no_types
stamp "HeightProg"
"$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
  --pred ch "$O/altibench_ch/exec.jsonl" --pred fr "$O/altibench_fr/exec.jsonl" \
  --against ch const --against fr const
