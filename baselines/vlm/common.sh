# Shared settings of the baseline runners in baselines/vlm/ (sourced, not run), on top of scripts/common.sh:
#   HEIGHTPROG_VLM_PYTHON   interpreter of the vLLM 0.7.3 environment: Qwen2.5-VL-7B and the API client
#                           (default: HEIGHTPROG_PYTHON)
#   HEIGHTPROG_VLM3_PYTHON  interpreter of the vLLM 0.11 environment: Qwen3-VL-8B (default: HEIGHTPROG_VLM_PYTHON)
#   VLM_MODEL               weights of a local runner, a Hugging Face id or a local folder (default: the runner's model;
#                           GeoChat, EarthDial and SpaceThinker: the pinned weights from rs_vlms/setup.sh)
#   API keys, one per provider: SILICONFLOW_API_KEY, DASHSCOPE_API_KEY, OPENROUTER_API_KEY, OPENAI_API_KEY
# Outputs go to $HEIGHTPROG_OUT/vlm/{altibench_ch,altibench_fr,geo3dvqa,street}/<model>_<input>.jsonl; API runs keep
# every reply with its token usage in <output>.raw, so a run that stops resumes without asking again.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/scripts/common.sh"
VLM_PY="${HEIGHTPROG_VLM_PYTHON:-$PY}"
VLM3_PY="${HEIGHTPROG_VLM3_PYTHON:-$VLM_PY}"
VO="$O/vlm"
ST="$O/street"
mkdir -p "$VO/altibench_ch" "$VO/altibench_fr" "$VO/geo3dvqa" "$VO/street" "$VO/measurements"
G3D_CATS=hard_pixel,sun_exposure,hard_ranking,regional_svf_variability,height_average,highest_region
G3D_CATS+=,land_use,landcover_type,sky_visibility,openness_assessment,urban_density,visibility_range
STREET_CONV="frame=camera,hdist=x,vdist=centre,dist=centre,front=centre"
QWEN3VL=(--gpu_util 0.90 --max_num_seqs 32 --max_image_pixels 1048576)
SILICONFLOW=(--base_url https://api.siliconflow.cn/v1 --key_name SILICONFLOW_API_KEY --workers 20 --redo_length)
OPENROUTER=(--base_url https://openrouter.ai/api/v1 --key_name OPENROUTER_API_KEY --timeout 600 --workers 4
            --redo_length)
OPENAI=(--base_url https://api.openai.com/v1 --key_name OPENAI_API_KEY --openai --timeout 120 --workers 8 --redo_length)

# output file of a tag (<model>_<input>) on AltiBench-CH / -FR
alti_out() { echo "$VO/altibench_$1/$2.jsonl"; }

# one API run; requests that failed are asked again (answered questions stay cached), at most six passes
api() {  # output file, then baselines.vlm.api_vlm arguments
  local out="$1" line pass
  shift
  for pass in 1 2 3 4 5 6; do
    line=$("$VLM_PY" -m baselines.vlm.api_vlm "$@" --out "$out" 2>&1 | grep "done:" || true)
    echo "  $(basename "$out") pass $pass: ${line:-no summary}"
    case "$line" in *"empty or failed 0,"*) return 0 ;; esac
    sleep 60
  done
}

# the same API run on AltiBench-CH and -FR
api_altibench() {  # tag, then baselines.vlm.api_vlm arguments
  local tag="$1" c
  shift
  for c in ch fr; do
    stamp "AltiBench-$c $tag"
    api "$(alti_out $c "$tag")" --bench altibench --bank "$(bank_of $c)" --tiles "$(tiles_of $c)" "$@"
  done
}

# AltiBench accuracy of a tag (CH, FR, pooled), and HeightProg minus it once scripts/eval_altibench.sh has run
alti_summary() {  # tag
  local own=()
  if [ -s "$O/altibench_ch/exec.jsonl" ] && [ -s "$O/altibench_fr/exec.jsonl" ]; then
    own=(--heightprog ch "$O/altibench_ch/exec.jsonl" --heightprog fr "$O/altibench_fr/exec.jsonl")
  fi
  "$PY" -m baselines.vlm.summary altibench --bank ch "$(bank_of ch)" --bank fr "$(bank_of fr)" \
    --pred ch "$(alti_out ch "$1")" --pred fr "$(alti_out fr "$1")" ${own[@]+"${own[@]}"}
}

# HeightProg's measurements as text, from the predicted layers and the GLO-30 ground of a set (ch, fr); needs
# scripts/perceive_altibench.sh and scripts/glo30.sh
measurements() {  # set -> file
  local f="$VO/measurements/$1.jsonl"
  if [ ! -s "$f" ]; then
    predicted "$1"
    "$PY" -m baselines.vlm.measurements_text --bank "$(bank_of "$1")" --tiles "$(tiles_of "$1")" "${PRED[@]}" \
      --dem_dir "$GLO30" --out "$f" >&2
  fi
  echo "$f"
}

# the same text reduced to heights
heights_only() {  # set -> file
  local f="$VO/measurements/$1_heights.jsonl"
  [ -s "$f" ] || "$PY" -m baselines.vlm.heights_only --measurements "$(measurements "$1")" --out "$f" >&2
  echo "$f"
}

# the predicted object heights and the ground elevation as images
height_maps() {  # set -> folder
  local d="$VO/height_maps/$1"
  [ -s "$d/ranges.jsonl" ] || "$PY" -m baselines.vlm.height_maps --bank "$(bank_of "$1")" --tiles "$(tiles_of "$1")" \
    --height_dir "$PERC/$1/height" --dem_dir "$GLO30" --out_dir "$d" >&2
  echo "$d"
}
