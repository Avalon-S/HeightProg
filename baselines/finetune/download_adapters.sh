#!/usr/bin/env bash
# The two LoRA adapters of the reported runs from Hugging Face, placed where train.sh writes them
# ($HEIGHTPROG_OUT/finetune/{geo3dvqa,altibench}/out/lora), so that the evaluation runners use them without training.
source "$(dirname "$0")/common.sh"
"${HEIGHTPROG_FT_ENV:?set HEIGHTPROG_FT_ENV}/bin/python" - "$FTO" <<'EOF'
import os, shutil, sys
from huggingface_hub import snapshot_download
src = snapshot_download("Avalon-S/HeightProg-finetuned-baselines", allow_patterns=["geo3dvqa/*", "altibench/*"])
for m in ("geo3dvqa", "altibench"):
    dst = os.path.join(sys.argv[1], m, "out", "lora")
    os.makedirs(dst, exist_ok=True)
    for f in ("adapter_config.json", "adapter_model.safetensors"):
        shutil.copy(os.path.join(src, m, f), dst)
    print(dst)
EOF
