#!/usr/bin/env bash
# HeightProg at street level on the SpatialRGPT-Bench test split: Depth Pro points per question region, the writer
# (Qwen3-4B) writes one SceneDSL program per question, the executor runs and scores it. Also the scale-free sensor and
# the scale analysis. Needs $HEIGHTPROG_DATA/spatialrgpt from street/download.sh.
source "$(dirname "$0")/common.sh"
S="$HEIGHTPROG_DATA/spatialrgpt"
R="$O/street"; mkdir -p "$R"
CONV="frame=camera,hdist=x,vdist=centre,dist=centre,front=centre"
# scale-free sensor: every frame is rescaled to this median depth (metres), the median over the 172 development
# frames of each frame's median Depth Pro depth
MEDIAN_DEPTH=3.2627
stamp "data"
"$PY" -m street.data --json "$S/SpatialRGPT-Bench_v1.json" --out "$R/bench.jsonl" --parquet_dir "$S/data" \
  --img_dir "$R/images" | tail -n 3
stamp "sensor"
"$LLM_PY" -m street.depth_pro --bench "$R/bench.jsonl" --img_dir "$R/images" --weights "${DEPTH_PRO:-apple/DepthPro-hf}" \
  --out "$R/depth" | tail -n 1
stamp "writer"
"$LLM_PY" -m street.writer --bench "$R/bench.jsonl" --split test --model "$WRITER" --out "$R/programs.jsonl" 2>&1 | tail -n 22
stamp "executor (all / qualitative / quantitative, then per category)"
"$PY" -m street.executor --bench "$R/bench.jsonl" --programs "$R/programs.jsonl" --cache "$R/depth" --conv "$CONV" \
  --out "$R/exec.jsonl" | tail -n 4
stamp "scale-free sensor"
"$PY" -m street.executor --bench "$R/bench.jsonl" --programs "$R/programs.jsonl" --cache "$R/depth" --conv "$CONV" \
  --scale_free "$MEDIAN_DEPTH" --out "$R/exec_scale_free.jsonl" | tail -n 4
"$PY" -m street.scale_analysis --main "$R/exec.jsonl" --scale_free "$R/exec_scale_free.jsonl"
