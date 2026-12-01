#!/usr/bin/env bash
# Rebuilds an AltiBench-CH split from swisstopo open data: tile selection, RGB and surface model, reference SVF,
# swissTLM3D rasters, questions with the generator and the reference land cover. Writes below $HEIGHTPROG_OUT/build.
# usage: scripts/build_altibench_ch.sh test|dev|train      (dev needs test, train needs test and dev)
# SWISSTLM3D_SHP: folder of the swissTLM3D shapefile layers (altibench/ch/download_tlm.sh, altibench.ch.extract_tlm)
source "$(dirname "$0")/common.sh"
: "${SWISSTLM3D_SHP:?set SWISSTLM3D_SHP}"
SPLIT="$1"; B="$O/build"; D="$B/${SPLIT}_ch"; mkdir -p "$B/questions"
stamp "select $SPLIT"
case "$SPLIT" in
  test) "$PY" -m altibench.ch.select_tiles --out "$D" --per_area 10 | tail -n 3 ;;
  dev) "$PY" -m altibench.ch.select_dev_tiles --test_root "$B/test_ch" --out "$D" --per_area 4 | tail -n 3 ;;
  train) "$PY" -m altibench.ch.select_train_tiles --exclude "$B/test_ch" "$B/dev_ch" --out "$D" --per_area 50 | tail -n 3 ;;
esac
"$PY" -m altibench.ch.build_tiles --root "$D" | tail -n 1
"$PY" - "$D" <<'PYEOF'
import json, os, sys
d = sys.argv[1]
with open(os.path.join(d, "list.txt"), "w", newline="\n") as f:
    for r in map(json.loads, open(os.path.join(d, "manifest.jsonl"))):
        if r["kept"]:
            f.write(r["area"] + "/" + r["cell"].replace("-", "_") + "_dem.tif\n")
PYEOF
stamp "reference SVF"
"$PY" -m sensors.umep_svf compute --dsm_root "$D" --list "$D/list.txt" --out_dir "$D/svf" --patches 153 --no_zenith_fix | tail -n 1
"$PY" -m altibench.ch.rasterize_tlm --root "$D" --tlm "$SWISSTLM3D_SHP" | tail -n 1
stamp "questions"
"$PY" -m altibench.generate --root "$D" --tlm "$SWISSTLM3D_SHP" --phrasings "$REPO/altibench/phrasings.json" \
  --out "$B/questions/${SPLIT}_ch.jsonl" | grep -v "items so far"
[ "$SPLIT" = train ] || "$PY" -m altibench.reference_layers --root "$D" --tlm "$SWISSTLM3D_SHP" | tail -n 1
