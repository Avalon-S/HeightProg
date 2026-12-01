#!/usr/bin/env bash
# ViperGPT-style free Python written by DeepSeek-V4.1-Flash (thinking off, temperature 0) through heightprog.writer_api,
# with the prompts and repair rounds of the Qwen3-4B runs, on AltiBench-CH and -FR; the token usage of every request
# goes to <tag>_usage.jsonl. Needs DEEPSEEK_API_KEY, scripts/perceive_altibench.sh ch / fr and scripts/glo30.sh.
source "$(dirname "$0")/common.sh"
T=vipergpt_deepseek-v4.1-flash
for c in ch fr; do
  stamp "AltiBench-$c"
  rm -f "$VPO/altibench_$c/${T}_usage.jsonl"
  "$PY" -m heightprog.writer_api "${DEEPSEEK[@]}" --usage "$VPO/altibench_$c/${T}_usage.jsonl" \
    ../baselines/visual_programs/vipergpt gen --bench altibench --bank "$(bank_of $c)" \
    --out "$VPO/altibench_$c/${T}_programs.jsonl" 2>&1 | tail -n 4
  vp_exec $c "$VPO/altibench_$c/${T}_programs.jsonl" "$VPO/altibench_$c/${T}_exec.jsonl"
done
vp_summary $T
