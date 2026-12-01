#!/usr/bin/env bash
# ViperGPT-style free Python written by Qwen3-4B (HeightProg's writer, prompts and repair rounds; vLLM, greedy) over
# HeightProg's sensors, on AltiBench-CH and -FR, Geo3DVQA (the ten program categories) and the SpatialRGPT-Bench test
# split. Needs the perception, GLO-30, Geo3DVQA and street-level steps of scripts/ (see the README).
source "$(dirname "$0")/common.sh"
T=vipergpt_qwen3-4b
for c in ch fr; do
  stamp "AltiBench-$c"
  "$LLM_PY" -m baselines.visual_programs.vipergpt gen --bench altibench --bank "$(bank_of $c)" \
    --out "$VPO/altibench_$c/${T}_programs.jsonl" 2>&1 | tail -n 3
  vp_exec $c "$VPO/altibench_$c/${T}_programs.jsonl" "$VPO/altibench_$c/${T}_exec.jsonl"
done
stamp "Geo3DVQA"
"$LLM_PY" -m baselines.visual_programs.vipergpt gen --bench geo3dvqa --split test --out "$VPO/geo3dvqa/${T}_programs.jsonl" \
  2>&1 | tail -n 3
vp_exec geo3dvqa "$VPO/geo3dvqa/${T}_programs.jsonl" "$VPO/geo3dvqa/${T}_exec.jsonl"
stamp "SpatialRGPT-Bench"
"$LLM_PY" -m baselines.visual_programs.vipergpt_street gen --bench "$O/street/bench.jsonl" --split test \
  --out "$VPO/street/${T}_programs.jsonl" 2>&1 | tail -n 3
"$PY" -m baselines.visual_programs.vipergpt_street exec --bench "$O/street/bench.jsonl" --split test \
  --programs "$VPO/street/${T}_programs.jsonl" --cache "$O/street/depth" --out "$VPO/street/${T}_exec.jsonl" | tail -n 3
vp_summary $T
if [ -s "$O/geo3dvqa/exec.jsonl" ]; then
  echo "Geo3DVQA, ten program categories: HeightProg (A) minus $T (B)"
  "$PY" -m analysis.paired_bootstrap "$O/geo3dvqa/exec.jsonl" "$VPO/geo3dvqa/${T}_exec.jsonl"
fi
if [ -s "$O/street/exec.jsonl" ]; then
  echo "SpatialRGPT-Bench: HeightProg (A) minus $T (B)"
  "$PY" -m analysis.paired_bootstrap "$O/street/exec.jsonl" "$VPO/street/${T}_exec.jsonl"
fi
