#!/usr/bin/env bash
# Height-estimator testbed: HeightProg's AltiBench programs executed with five height estimators (AltiMap v2 at scale 4
# and 3, AltiMap v1 at scale 3, RS3DAda, HighResCanopyHeight at scale 2); land cover, GLO-30 ground, programs and scorer
# unchanged. Then the checks of the programs and of the agreement proxy for choosing an estimator.
# Needs scripts/eval_altibench.sh and scripts/reference_maps.sh.
source "$(dirname "$0")/common.sh"
for c in ch fr; do
  TILES="$(tiles_of $c)"; L="$(lists_of $c)/list.txt"; E="$PERC/$c/estimators"; R="$O/altibench_$c"; T="$O/estimators/$c"
  mkdir -p "$T"
  stamp "$c: estimators"
  "$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$TILES" --list "$L" \
    --out_dir "$E/altimap_v2_x3" --scale 3 | tail -n 1
  "$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V1" --tiles "$TILES" --list "$L" \
    --out_dir "$E/altimap_v1_x3" --scale 3 | tail -n 1
  "$PY" -m sensors.rs3dada --repo "$SYNRS3D" --weights "$RS3DADA" --tiles "$TILES" --list "$L" \
    --out_dir "$E/rs3dada" | tail -n 1
  "$PY" -m sensors.hrch --hrch_repo "$HRCH" --weights_dir "$HRCH_WEIGHTS" --tiles "$TILES" --list "$L" \
    --out_dir "$E/hrch_x2" --scale 2 | tail -n 1
  for s in altimap_v2_x3 altimap_v1_x3 rs3dada hrch_x2; do
    "$PY" -m sensors.svf --height_dir "$E/$s" --list "$L" --out_dir "$E/${s}_svf" | tail -n 1
  done
  for s in altimap_v2_x4 altimap_v2_x3 altimap_v1_x3 rs3dada hrch_x2; do
    if [ $s = altimap_v2_x4 ]; then H="$PERC/$c/height"; V="$PERC/$c/svf"; else H="$E/$s"; V="$E/${s}_svf"; fi
    "$PY" -m heightprog.ground_sensor run exec --bank "$R/bank.jsonl" --programs "$R/programs.jsonl" --tiles "$TILES" \
      --svf_dir "$V" --height_dir "$H" --seg_dir "$PERC/$c/seg" "${GROUND[@]}" --out "$T/exec_$s.jsonl" > /dev/null
    echo "$c, $s:"; "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$T/exec_$s.jsonl" --out "$T/score_$s.jsonl" | sed -n 1p
  done
done
for s in altimap_v2_x4 altimap_v2_x3 altimap_v1_x3 rs3dada hrch_x2; do
  stamp "AltiBench, $s"
  "$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
    --pred ch "$O/estimators/ch/exec_$s.jsonl" --pred fr "$O/estimators/fr/exec_$s.jsonl" --no_types
done
cd "$O"
"$PY" -m analysis.program_checks
