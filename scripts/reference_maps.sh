#!/usr/bin/env bash
# HeightProg's programs on reference maps and the error decomposition: the same programs with the reference land cover
# (predicted geometry), with the reference geometry (predicted land cover) and with all reference layers, on
# AltiBench-CH, AltiBench-FR and Geo3DVQA. AltiBench reference geometry uses the LiDAR terrain model of the generator.
# Needs scripts/eval_altibench.sh and scripts/eval_geo3dvqa.sh.
source "$(dirname "$0")/common.sh"
D="$O/decomposition"; mkdir -p "$D"
for c in ch fr; do
  R="$O/altibench_$c"; TILES="$(tiles_of $c)"
  stamp "$c: all reference maps"
  "$PY" -m heightprog.reference_terrain run exec --bank "$R/bank.jsonl" --programs "$R/programs.jsonl" --tiles "$TILES" \
    --svf_dir "$TILES/svf" --out "$R/exec_reference.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$R/exec_reference.jsonl" --out "$R/score_reference.jsonl" | sed -n 1p
  stamp "$c: predicted geometry, reference land cover"
  "$PY" -m heightprog.ground_sensor run exec --bank "$R/bank.jsonl" --programs "$R/programs.jsonl" --tiles "$TILES" \
    --svf_dir "$PERC/$c/svf" --height_dir "$PERC/$c/height" "${GROUND[@]}" --out "$D/${c}_exec_ref_landcover.jsonl" > /dev/null
  stamp "$c: reference geometry, predicted land cover"
  "$PY" -m heightprog.reference_terrain run exec --bank "$R/bank.jsonl" --programs "$R/programs.jsonl" --tiles "$TILES" \
    --svf_dir "$TILES/svf" --seg_dir "$PERC/$c/seg" --out "$D/${c}_exec_ref_geometry.jsonl" > /dev/null
  for s in ref_landcover ref_geometry; do
    "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$D/${c}_exec_$s.jsonl" --out "$D/${c}_score_$s.jsonl" | sed -n 1p
  done
done
for s in ref_landcover ref_geometry; do
  stamp "AltiBench, $s"
  "$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
    --pred ch "$D/ch_exec_$s.jsonl" --pred fr "$D/fr_exec_$s.jsonl" --no_types
done
stamp "AltiBench, all reference maps"
"$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
  --pred ch "$O/altibench_ch/exec_reference.jsonl" --pred fr "$O/altibench_fr/exec_reference.jsonl"
G="$O/geo3dvqa"
stamp "Geo3DVQA (10 program categories)"
"$PY" -m heightprog.ground_sensor executor test --programs "$G/programs.jsonl" --tiles "$GEONRW" \
  --svf_dir "$PERC/geo3dvqa/svf" --height_dir "$PERC/geo3dvqa/height" "${GROUND[@]}" \
  --out "$D/geo3dvqa_exec_ref_landcover.jsonl" | sed -n 1p
"$PY" -m heightprog.executor test --programs "$G/programs.jsonl" --tiles "$GEONRW" --seg_dir "$PERC/geo3dvqa/seg" \
  --out "$D/geo3dvqa_exec_ref_geometry.jsonl" | sed -n 1p
"$PY" -m heightprog.executor test --programs "$G/programs.jsonl" --tiles "$GEONRW" \
  --out "$D/geo3dvqa_exec_reference.jsonl" | sed -n 1p
for s in ref_landcover ref_geometry reference; do
  echo "Geo3DVQA, $s minus HeightProg:"; "$PY" -m analysis.paired_bootstrap "$D/geo3dvqa_exec_$s.jsonl" "$G/exec.jsonl"
done
