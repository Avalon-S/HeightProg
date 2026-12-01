#!/usr/bin/env bash
# Scale check. Development split: every answer marked INV must stay the same when each tile's predicted heights are
# rescaled by a random factor. Test sets: share and accuracy of INV and other answers, and the INV answers split by
# what their programs read. Needs scripts/perceive_altibench.sh ch_dev, scripts/glo30.sh, and for the test part
# scripts/eval_altibench.sh, eval_geo3dvqa.sh, eval_street.sh, reference_maps.sh and estimator_testbed.sh.
source "$(dirname "$0")/common.sh"
S="$O/scale_check"; mkdir -p "$S"
DEV="$O/altibench_ch_dev"; mkdir -p "$DEV"
if [ ! -s "$DEV/programs.jsonl" ]; then
  stamp "writer on the development set"
  cp "$(bank_of ch_dev)" "$DEV/bank.jsonl"
  "$LLM_PY" -m heightprog.run gen --bank "$DEV/bank.jsonl" --model "$WRITER" --out "$DEV/programs.jsonl" 2>&1 | tail -n 3
fi
P="$PERC/ch_dev"; TILES="$(tiles_of ch_dev)"
stamp "development split: rescaled heights"
"$PY" -m analysis.scale_check_dev --scale_dir "$P/height" --out_dir "$S/height_scaled"
for v in original scaled; do
  H="$P/height"; [ $v = scaled ] && H="$S/height_scaled"
  "$PY" -m heightprog.ground_sensor run exec --bank "$DEV/bank.jsonl" --programs "$DEV/programs.jsonl" --tiles "$TILES" \
    --svf_dir "$P/svf" --height_dir "$H" --seg_dir "$P/seg" "${GROUND[@]}" --out "$S/dev_exec_$v.jsonl" > /dev/null
done
"$PY" -m analysis.scale_check_dev --programs "$DEV/programs.jsonl" --original "$S/dev_exec_original.jsonl" \
  --scaled "$S/dev_exec_scaled.jsonl"
rm -rf "$S/height_scaled"
stamp "test sets"
cd "$O"
"$PY" -m analysis.scale_check_test
"$PY" -m analysis.scale_check_groups
