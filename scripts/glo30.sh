#!/usr/bin/env bash
# Ground sensor input: Copernicus GLO-30 grids (10 m) for every AltiBench tile (test and development, both countries)
# and every Geo3DVQA test and development image, from the public AWS bucket. Run scripts/prepare_geo3dvqa.sh first.
source "$(dirname "$0")/common.sh"
"$PY" -m sensors.glo30 --out "$GLO30" --ch_roots "$(lists_of ch),$(lists_of ch_dev)" --geonrw "$GEONRW" | tail -n 2
"$PY" -m sensors.glo30_lambert93 --roots "$(lists_of fr),$(lists_of fr_dev)" --out "$GLO30" --raw "$GLO30/cop30" | tail -n 2
echo "GLO-30 grids: $(find "$GLO30" -name '*_dem10.npy' | wc -l)"
