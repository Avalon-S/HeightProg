#!/usr/bin/env bash
# Rebuilds AltiBench-FR (test and development split) from IGN open data: tile selection with RGB, DSM and DTM, BD TOPO
# layers, surface model input, reference SVF, questions with the generator and the reference land cover.
# Writes below $HEIGHTPROG_OUT/build.
source "$(dirname "$0")/common.sh"
B="$O/build"; F="$B/fr"; mkdir -p "$B/questions"
stamp "select"
"$PY" -m altibench.fr.select_tiles --out "$F" --per_area 10 --dev_per_area 4 | tail -n 3
for SPLIT in test dev; do
  D="$F/$SPLIT"
  stamp "$SPLIT: layers"
  "$PY" -m altibench.fr.topo_layers --root "$D" | tail -n 1
  "$PY" -m altibench.fr.build_tiles --root "$D" | tail -n 1
  "$PY" - "$D" <<'PYEOF'
import json, os, sys
d = sys.argv[1]
with open(os.path.join(d, "list.txt"), "w", newline="\n") as f:
    for r in map(json.loads, open(os.path.join(d, "manifest.jsonl"))):
        if r["kept"]:
            f.write(r["area"] + "/" + r["cell"].replace("-", "_") + "_dem.tif\n")
PYEOF
  "$PY" -m sensors.umep_svf compute --dsm_root "$D" --list "$D/list.txt" --out_dir "$D/svf" --patches 153 --no_zenith_fix | tail -n 1
  stamp "$SPLIT: questions"
  "$PY" -m altibench.fr.generate gt --root "$D" --phrasings "$REPO/altibench/phrasings.json" \
    --out "$B/questions/${SPLIT}_fr.jsonl" | grep -v "items so far"
  "$PY" -m altibench.fr.generate layers --root "$D" | tail -n 1
done
