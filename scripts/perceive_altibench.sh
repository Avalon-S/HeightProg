#!/usr/bin/env bash
# AltiMap v2 perception of one AltiBench tile set: object heights at 0.25 m (scale 4), the segmentation head at
# 0.33 m (scale 3, land cover) and the sky view factor of the predicted heights. Question-independent.
# usage: scripts/perceive_altibench.sh ch|fr|ch_dev
source "$(dirname "$0")/common.sh"
SET="$1"
TILES="$(tiles_of "$SET")"
L="$(lists_of "$SET")/list.txt"
P="$PERC/$SET"
stamp "perception $SET"
"$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$TILES" --list "$L" \
  --out_dir "$P/height" --scale 4 | tail -n 1
"$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$TILES" --list "$L" \
  --out_dir "$P/seg" --scale 3 --save_seg | tail -n 1
"$PY" -m sensors.svf --height_dir "$P/height" --list "$L" --out_dir "$P/svf" | tail -n 1
echo "$SET: $(find "$P/height" -name '*_height.npy' | wc -l) height maps, $(find "$P/seg" -name '*_seg.npy' | wc -l)" \
  "land-cover maps, $(find "$P/svf" -name '*_svf.npy' | wc -l) SVF maps"
