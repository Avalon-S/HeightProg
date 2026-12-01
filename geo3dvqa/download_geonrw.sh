#!/usr/bin/env bash
# GeoNRW (Hugging Face torchgeo/geonrw, about 32 GB), checked against its SHA-256 and extracted.
# usage: geo3dvqa/download_geonrw.sh DOWNLOAD_DIR GEONRW_DIR
set -euo pipefail
DL="$1"; OUT="$2"; mkdir -p "$DL" "$OUT"
U=https://huggingface.co/datasets/torchgeo/geonrw/resolve/main/nrw_dataset.tar.gz
SHA=de3cdda6a5718a8ae7f0e1479829a06c0fcebdab4eaf70274c56adfde696b972
curl -fL --retry 20 -C - -o "$DL/nrw_dataset.tar.gz" "$U"
echo "$SHA  $DL/nrw_dataset.tar.gz" | sha256sum -c -
tar -xzf "$DL/nrw_dataset.tar.gz" -C "$OUT"
