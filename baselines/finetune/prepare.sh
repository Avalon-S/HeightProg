#!/usr/bin/env bash
# Training data for LLaMA-Factory.
#   baselines/finetune/prepare.sh geo3dvqa    the released Geo3DVQA training files (short answers and free-form
#                                             questions, in $HEIGHTPROG_DATA/geo3dvqa/qas/) with the local GeoNRW paths
#   baselines/finetune/prepare.sh altibench   the AltiBench-CH training questions ($HEIGHTPROG_DATA/altibench/questions/
#                                             train_ch.jsonl, tiles in $HEIGHTPROG_DATA/altibench/rasters/train_ch/)
source "$(dirname "$0")/common.sh"
case "$1" in
  geo3dvqa)  "$PY" -m baselines.finetune.prepare_geo3dvqa "$G3D/qas" "$GEONRW" "$FTO/geo3dvqa/data" ;;
  altibench) "$PY" -m baselines.finetune.prepare_altibench "$Q/train_ch.jsonl" "$RASTERS/train_ch" "$FTO/altibench/data" ;;
  *) echo "usage: $0 geo3dvqa|altibench"; exit 1 ;;
esac
