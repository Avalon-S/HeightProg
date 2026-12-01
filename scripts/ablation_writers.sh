#!/usr/bin/env bash
# Writer swaps: the programs are written by another LLM behind an OpenAI-compatible API, with the prompts and repair
# rounds of HeightProg; executor, sensors and scorer unchanged. The API key is read from the environment variable
# KEY_ENV. Needs scripts/eval_altibench.sh.
# usage: scripts/ablation_writers.sh TAG API_MODEL BASE_URL KEY_ENV [EXTRA_JSON]
#        scripts/ablation_writers.sh all          (the eight writers of the paper)
source "$(dirname "$0")/common.sh"
if [ "$1" = all ]; then
  SF=https://api.siliconflow.cn/v1; DS=https://api.deepseek.com
  NT='{"enable_thinking": false}'; DT='{"thinking": {"type": "disabled"}}'
  bash "$0" qwen3-8b Qwen/Qwen3-8B "$SF" SILICONFLOW_API_KEY "$NT"
  bash "$0" qwen3-14b Qwen/Qwen3-14B "$SF" SILICONFLOW_API_KEY "$NT"
  bash "$0" qwen3-30b-a3b-instruct-2507 Qwen/Qwen3-30B-A3B-Instruct-2507 "$SF" SILICONFLOW_API_KEY '{}'
  bash "$0" qwen3.5-4b Qwen/Qwen3.5-4B "$SF" SILICONFLOW_API_KEY "$NT"
  bash "$0" qwen3.5-9b Qwen/Qwen3.5-9B "$SF" SILICONFLOW_API_KEY "$NT"
  bash "$0" qwen3.5-27b Qwen/Qwen3.5-27B "$SF" SILICONFLOW_API_KEY "$NT"
  bash "$0" deepseek-v4.1-flash deepseek-flash "$DS" DEEPSEEK_API_KEY "$DT"
  bash "$0" deepseek-v4-pro deepseek-v4-pro "$DS" DEEPSEEK_API_KEY "$DT"
  exit 0
fi
TAG="$1"; MODEL="$2"; BASE="$3"; KEY="$4"; EXTRA="${5:-}"
[ -n "$EXTRA" ] || EXTRA="{}"
A="$O/ablations/writers"; mkdir -p "$A"
for c in ch fr; do
  R="$O/altibench_$c"; predicted "$c"
  stamp "$TAG on $c"
  rm -f "$A/${c}_usage_$TAG.jsonl"
  "$PY" -m heightprog.writer_api --api_model "$MODEL" --base_url "$BASE" --key_name "$KEY" --extra "$EXTRA" --workers 8 \
    --usage "$A/${c}_usage_$TAG.jsonl" run gen --bank "$R/bank.jsonl" --model "$TAG" \
    --out "$A/${c}_programs_$TAG.jsonl" 2>&1 | tail -n 8
  "$PY" -m heightprog.ground_sensor run exec --bank "$R/bank.jsonl" --programs "$A/${c}_programs_$TAG.jsonl" \
    --tiles "$(tiles_of $c)" "${PRED[@]}" "${GROUND[@]}" --out "$A/${c}_exec_$TAG.jsonl" > /dev/null
  "$PY" -m altibench.score --bank "$R/bank.jsonl" --pred "$A/${c}_exec_$TAG.jsonl" --out "$A/${c}_score_$TAG.jsonl" | sed -n 1p
done
"$PY" -m evaluate.summary --bank ch "$O/altibench_ch/bank.jsonl" --bank fr "$O/altibench_fr/bank.jsonl" \
  --pred ch "$A/ch_exec_$TAG.jsonl" --pred fr "$A/fr_exec_$TAG.jsonl" --no_types \
  --against ch "$O/altibench_ch/exec.jsonl" --against fr "$O/altibench_fr/exec.jsonl"
