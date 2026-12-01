# Shared settings of the runners in baselines/finetune/ (sourced, not run), on top of scripts/common.sh:
#   HEIGHTPROG_FT_ENV      the training environment (requirements-train.txt); its bin/ holds llamafactory-cli
#   HEIGHTPROG_VLM_PYTHON  interpreter of the evaluation environment (requirements-eval.txt; default: HEIGHTPROG_PYTHON)
#   FT_BASE_MODEL          local folder of Qwen/Qwen2.5-VL-7B-Instruct: the base of training and the source of the
#                          merged models' non-weight files
# Work folders: $HEIGHTPROG_OUT/finetune/{geo3dvqa,altibench}/ (data/, out/lora/, out/merged/); evaluation outputs:
# $HEIGHTPROG_OUT/finetune/{geo3dvqa_test,altibench_ch,altibench_fr}/<model>_<prompt>.jsonl.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/scripts/common.sh"
VLM_PY="${HEIGHTPROG_VLM_PYTHON:-$PY}"
FTO="$O/finetune"
CONFIGS="$REPO/baselines/finetune/configs"
mkdir -p "$FTO/geo3dvqa_test" "$FTO/altibench_ch" "$FTO/altibench_fr"
G3D_CATS=hard_pixel,sun_exposure,hard_ranking,regional_svf_variability,height_average,highest_region
G3D_CATS+=,land_use,landcover_type,sky_visibility,openness_assessment,urban_density,visibility_range

ft_cli() { PATH="${HEIGHTPROG_FT_ENV:?set HEIGHTPROG_FT_ENV}/bin:$PATH" llamafactory-cli "$@"; }

# AltiBench accuracy of an output tag (CH, FR, pooled), and HeightProg minus it once scripts/eval_altibench.sh has run
ft_summary() {  # tag (<model>_<prompt>)
  local own=()
  if [ -s "$O/altibench_ch/exec.jsonl" ] && [ -s "$O/altibench_fr/exec.jsonl" ]; then
    own=(--heightprog ch "$O/altibench_ch/exec.jsonl" --heightprog fr "$O/altibench_fr/exec.jsonl")
  fi
  "$PY" -m baselines.finetune.summary altibench --bank ch "$(bank_of ch)" --bank fr "$(bank_of fr)" \
    --pred ch "$FTO/altibench_ch/$1.jsonl" --pred fr "$FTO/altibench_fr/$1.jsonl" ${own[@]+"${own[@]}"}
}

# a config of configs/ with the base model's local folder
config() {  # name -> stdout
  sed "s#^model_name_or_path: .*#model_name_or_path: ${FT_BASE_MODEL:?set FT_BASE_MODEL}#" "$CONFIGS/$1"
}

# merge the LoRA adapter into the base model; the merged folder then takes the base model's non-weight files (config,
# tokenizer, processor, chat template), which the evaluation environment reads, and keeps the exported ones in
# lf_export/; the architecture of both configs is checked to be the same
merge() {  # model (geo3dvqa | altibench)
  local D="$FTO/$1"
  [ -f "$D/out/lora/adapter_model.safetensors" ] || { echo "no adapter in $D/out/lora (run train.sh $1)"; exit 1; }
  if [ ! -d "$D/out/merged/lf_export" ]; then
    config "$1_merge.yaml" > "$D/merge.yaml"
    (cd "$D" && ft_cli export merge.yaml) > "$D/merge.log" 2>&1
    mkdir -p "$D/out/merged/lf_export"
    for f in "$D"/out/merged/*; do
      case $(basename "$f") in model-*.safetensors|model.safetensors.index.json|lf_export) ;; *) mv "$f" "$D/out/merged/lf_export/" ;; esac
    done
    for f in "$FT_BASE_MODEL"/*; do
      case $(basename "$f") in model-*.safetensors|model.safetensors.index.json|README.md) ;; *) cp "$f" "$D/out/merged/" ;; esac
    done
  fi
  "$PY" - "$FT_BASE_MODEL/config.json" "$D/out/merged/lf_export/config.json" <<'EOF'
import json, sys
b, m = (json.load(open(p)) for p in sys.argv[1:3])
t = m.get("text_config", m)
keys = ["num_hidden_layers", "hidden_size", "num_attention_heads", "num_key_value_heads", "intermediate_size", "vocab_size"]
diff = {k: (b.get(k), t.get(k, m.get(k))) for k in keys if b.get(k) != t.get(k, m.get(k))}
vb, vm = b.get("vision_config", {}), m.get("vision_config", {})
diff.update({"vision." + k: (vb[k], vm.get(k)) for k in ("depth", "hidden_size", "out_hidden_size") if vb.get(k) != vm.get(k)})
print("merged model architecture", "matches the base model" if not diff else f"differs: {diff}")
raise SystemExit(1 if diff else 0)
EOF
}
