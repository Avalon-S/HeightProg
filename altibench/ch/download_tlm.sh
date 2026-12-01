#!/usr/bin/env bash
# swissTLM3D (vintage 2026-02, shapefile) from swisstopo, the land-cover and footprint source of AltiBench-CH, then the
# layers that AltiBench-CH uses. usage: altibench/ch/download_tlm.sh OUT_DIR
set -euo pipefail
OUT="$1"; mkdir -p "$OUT"
U=https://data.geo.admin.ch/ch.swisstopo.swisstlm3d/swisstlm3d_2026-02/swisstlm3d_2026-02_2056_5728.shp.zip
curl -fL --retry 10 -C - -o "$OUT/swisstlm3d.shp.zip" "$U"
want=$(curl -sI "$U" | grep -i content-length | tr -dc 0-9)
got=$(wc -c < "$OUT/swisstlm3d.shp.zip" | tr -d ' ')
[ "$got" = "$want" ] || { echo "size $got, expected $want"; exit 1; }
python -m altibench.ch.extract_tlm "$OUT/swisstlm3d.shp.zip" "$OUT/shp"
