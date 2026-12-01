#!/usr/bin/env bash
# The program-form comparison on AltiBench: for each writer (Qwen3-4B, DeepSeek-V4.1-Flash) and form (GeoDSL, step list,
# free Python) the share of programs that run, the share whose answer equals the type's reference program, pooled and
# per-country paired differences, and the DeepSeek writer's output tokens per question. Needs the four AltiBench runners
# of this folder and, from scripts/, eval_altibench.sh, ablation_type_given.sh and ablation_writers.sh (the
# DeepSeek-V4.1-Flash writer of "ablation_writers.sh all").
source "$(dirname "$0")/common.sh"
cd "$O"
stamp "runs and reference programs"
"$PY" -m baselines.visual_programs.program_forms
stamp "pooled differences, DeepSeek-V4.1-Flash"
"$PY" -m baselines.visual_programs.program_forms_pooled
stamp "per country"
DS=ablations/writers
for c in ch fr; do
  for f in visprog vipergpt; do
    B="$VPO/altibench_$c/${f}_deepseek-v4.1-flash_exec.jsonl"
    echo "$c: HeightProg (A) minus $f, DeepSeek-V4.1-Flash (B)"
    "$PY" -m analysis.paired_bootstrap "altibench_$c/score.jsonl" "$B"
    echo "$c: GeoDSL, DeepSeek-V4.1-Flash (A) minus $f, DeepSeek-V4.1-Flash (B)"
    "$PY" -m analysis.paired_bootstrap "$DS/${c}_score_deepseek-v4.1-flash.jsonl" "$B"
  done
done
stamp "output tokens per question, DeepSeek-V4.1-Flash"
"$PY" -m baselines.visual_programs.output_tokens "$O"
