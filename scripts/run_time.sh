#!/usr/bin/env bash
# Run time of HeightProg on AltiBench-CH, one stage after the other on one GPU, model loading included: perception into
# a scratch folder (deleted afterwards), writer, executor with the GLO-30 ground. Needs scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
TILES="$(tiles_of ch)"; L="$(lists_of ch)/list.txt"; T="$O/run_time"; S="$T/perception"
rm -rf "$S"; mkdir -p "$S"
cp "$(bank_of ch)" "$T/bank.jsonl"
t0=$(date +%s)
"$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$TILES" --list "$L" \
  --out_dir "$S/height" --scale 4 | tail -n 1
t1=$(date +%s)
"$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$TILES" --list "$L" \
  --out_dir "$S/seg" --scale 3 --save_seg | tail -n 1
t2=$(date +%s)
"$PY" -m sensors.svf --height_dir "$S/height" --list "$L" --out_dir "$S/svf" | tail -n 1
t3=$(date +%s)
"$LLM_PY" -m heightprog.run gen --bank "$T/bank.jsonl" --model "$WRITER" --out "$T/programs.jsonl" 2>&1 | tail -n 3
t4=$(date +%s)
"$PY" -m heightprog.ground_sensor run exec --bank "$T/bank.jsonl" --programs "$T/programs.jsonl" --tiles "$TILES" \
  --svf_dir "$S/svf" --height_dir "$S/height" --seg_dir "$S/seg" "${GROUND[@]}" --out "$T/exec.jsonl" > /dev/null
t5=$(date +%s)
rm -rf "$S"
"$PY" -m altibench.score --bank "$T/bank.jsonl" --pred "$T/exec.jsonl" --out "$T/score.jsonl" | sed -n 1p
n_tiles=$(grep -c . "$L"); n_q=$(grep -c . "$T/bank.jsonl")
echo "seconds: heights $((t1 - t0)), land cover $((t2 - t1)), SVF $((t3 - t2)), writer $((t4 - t3)), executor $((t5 - t4))"
awk -v a=$((t3 - t0)) -v b=$((t5 - t3)) -v all=$((t5 - t0)) -v nt="$n_tiles" -v nq="$n_q" 'BEGIN {
  printf "total %.1f min; perception %.1f s per tile; writer and executor %.2f s per question\n", all / 60, a / nt, b / nq }'
