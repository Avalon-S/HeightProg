#!/usr/bin/env bash
# Direct checks of the sensors on the AltiBench test tiles: height scale of AltiMap v2 against the LiDAR object heights,
# and the GLO-30 ground layer against the LiDAR terrain model. CPU only. Needs scripts/perceive_altibench.sh ch / fr
# and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
E="$O/sensor_errors"; mkdir -p "$E"
for c in ch fr; do
  TILES="$(tiles_of $c)"
  stamp "$c"
  "$PY" -m analysis.sensor_errors --root "$TILES" --list "$(lists_of $c)/list.txt" --height_dir "$PERC/$c/height" \
    --dem_dir "$GLO30" --out "$E/$c.txt"
  cat "$E/$c.txt"
done
