# Shared settings of the runners in baselines/visual_programs/ (sourced, not run), on top of scripts/common.sh.
# Outputs go to $HEIGHTPROG_OUT/visual_programs/{altibench_ch,altibench_fr,geo3dvqa,street}/<form>_<writer>_*.jsonl.
# The Qwen3-4B runners write with vLLM in the writer environment ($HEIGHTPROG_LLM_PYTHON, model
# Qwen/Qwen3-4B-Instruct-2507 from Hugging Face); the DeepSeek runners call its API with DEEPSEEK_API_KEY through
# heightprog.writer_api. Execution and scoring run in the main environment.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/scripts/common.sh"
VPO="$O/visual_programs"
mkdir -p "$VPO/altibench_ch" "$VPO/altibench_fr" "$VPO/geo3dvqa" "$VPO/street"
DEEPSEEK=(--api_model deepseek-flash --base_url https://api.deepseek.com --key_name DEEPSEEK_API_KEY
          --extra '{"thinking": {"type": "disabled"}}' --workers 8)

# a program file executed on the predicted layers with the GLO-30 ground; prints the accuracy of the run
vp_exec() {  # set (ch | fr | geo3dvqa), programs, output
  if [ "$1" = geo3dvqa ]; then
    predicted geo3dvqa
    "$PY" -m baselines.visual_programs.run_with_ground exec --bench geo3dvqa --split test --programs "$2" \
      --tiles "$GEONRW" "${PRED[@]}" "${GROUND[@]}" --out "$3" | tail -n 1
  else
    predicted "$1"
    "$PY" -m baselines.visual_programs.run_with_ground exec --bench altibench --bank "$(bank_of "$1")" --programs "$2" \
      --tiles "$(tiles_of "$1")" "${PRED[@]}" "${GROUND[@]}" --out "$3" | tail -n 1
  fi
}

# AltiBench accuracy of a tag (CH, FR, pooled), and HeightProg minus it once scripts/eval_altibench.sh has run
vp_summary() {  # tag (<form>_<writer>)
  local b=(--bank ch "$(bank_of ch)" --bank fr "$(bank_of fr)")
  local x=(--pred ch "$VPO/altibench_ch/$1_exec.jsonl" --pred fr "$VPO/altibench_fr/$1_exec.jsonl")
  "$PY" -m evaluate.summary "${b[@]}" "${x[@]}" --no_types
  if [ -s "$O/altibench_ch/exec.jsonl" ] && [ -s "$O/altibench_fr/exec.jsonl" ]; then
    echo "HeightProg minus $1:"
    "$PY" -m evaluate.summary "${b[@]}" --pred ch "$O/altibench_ch/exec.jsonl" --pred fr "$O/altibench_fr/exec.jsonl" \
      --against ch "$VPO/altibench_ch/$1_exec.jsonl" --against fr "$VPO/altibench_fr/$1_exec.jsonl" --no_types \
      | sed -n '/paired difference/,$p'
  fi
}
