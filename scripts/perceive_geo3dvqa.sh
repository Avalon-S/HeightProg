#!/usr/bin/env bash
# AltiMap v2 perception of the Geo3DVQA test images (GeoNRW), with the settings of scripts/perceive_altibench.sh.
# Needs scripts/prepare_geo3dvqa.sh first (image list).
source "$(dirname "$0")/common.sh"
L="$G3D/svf_test/list.txt"
P="$PERC/geo3dvqa"
stamp "perception geo3dvqa"
"$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$GEONRW" --list "$L" \
  --out_dir "$P/height" --scale 4 | tail -n 1
"$PY" -m sensors.altimap --synrs3d "$SYNRS3D" --weights "$ALTIMAP_V2" --tiles "$GEONRW" --list "$L" \
  --out_dir "$P/seg" --scale 3 --save_seg | tail -n 1
"$PY" -m sensors.svf --height_dir "$P/height" --list "$L" --out_dir "$P/svf" | tail -n 1
echo "geo3dvqa: $(find "$P/height" -name '*_height.npy' | wc -l) height maps, $(find "$P/svf" -name '*_svf.npy' | wc -l) SVF maps"
