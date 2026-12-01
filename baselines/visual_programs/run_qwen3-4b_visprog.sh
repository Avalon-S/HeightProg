#!/usr/bin/env bash
# VisProg-style step lists written by Qwen3-4B (HeightProg's writer, prompts and repair rounds; vLLM, greedy) over
# HeightProg's sensors, on AltiBench-CH and -FR and Geo3DVQA (the ten program categories). Needs the perception, GLO-30
# and Geo3DVQA steps of scripts/ (see the README).
source "$(dirname "$0")/common.sh"
T=visprog_qwen3-4b
for c in ch fr; do
  stamp "AltiBench-$c"
  "$LLM_PY" -m baselines.visual_programs.visprog gen --bench altibench --bank "$(bank_of $c)" \
    --out "$VPO/altibench_$c/${T}_programs.jsonl" 2>&1 | tail -n 3
  vp_exec $c "$VPO/altibench_$c/${T}_programs.jsonl" "$VPO/altibench_$c/${T}_exec.jsonl"
done
stamp "Geo3DVQA"
"$LLM_PY" -m baselines.visual_programs.visprog gen --bench geo3dvqa --split test --out "$VPO/geo3dvqa/${T}_programs.jsonl" \
  2>&1 | tail -n 3
vp_exec geo3dvqa "$VPO/geo3dvqa/${T}_programs.jsonl" "$VPO/geo3dvqa/${T}_exec.jsonl"
vp_summary $T
if [ -s "$O/geo3dvqa/exec.jsonl" ]; then
  echo "Geo3DVQA, ten program categories: HeightProg (A) minus $T (B)"
  "$PY" -m analysis.paired_bootstrap "$O/geo3dvqa/exec.jsonl" "$VPO/geo3dvqa/${T}_exec.jsonl"
fi
