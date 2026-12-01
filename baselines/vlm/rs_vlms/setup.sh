#!/usr/bin/env bash
# Code, environments and weights of the remote sensing and spatial VLM baselines under RS_VLM_HOME (default:
# $HEIGHTPROG_OUT/rs_vlms), at the versions of the reported runs: GeoChat and EarthDial from their
# repositories (inference-only installs: training extras such as deepspeed and flash-attn are left out), SpaceThinker
# with transformers, each in its own conda environment; the weights at their Hugging Face revisions in weights/.
set -euo pipefail
H="${RS_VLM_HOME:-${HEIGHTPROG_OUT:?set HEIGHTPROG_OUT or RS_VLM_HOME}/rs_vlms}"
mkdir -p "$H/envs" "$H/weights"
cd "$H"
[ -d GeoChat ] || git clone https://github.com/mbzuai-oryx/GeoChat.git
[ -d EarthDial ] || git clone https://github.com/hiyamdebary/EarthDial.git
git -C GeoChat checkout -q 4850920e005a849bd224d0ce35aa9db031fa5155
git -C EarthDial checkout -q 92c1260703ae8b3ddcac17fce6e8234de717308b

# GeoChat (LLaVA-1.5 code base): the versions pinned in its pyproject
rm -rf "$H/envs/geochat"
conda create -y -p "$H/envs/geochat" python=3.10
GP="$H/envs/geochat/bin/pip"
"$GP" install torch==2.0.1 torchvision==0.15.2
"$GP" install transformers==4.31.0 accelerate==0.21.0 peft==0.4.0 bitsandbytes==0.41.0 "tokenizers>=0.12.1" \
  sentencepiece==0.1.99 einops==0.6.1 einops-exts==0.0.4 timm==0.6.13 scikit-learn==1.2.2 numpy==1.26.4 \
  shortuuid requests protobuf pillow
(cd GeoChat && "$GP" install --no-deps -e .)

# EarthDial (InternVL code base): its requirements without deepspeed and flash-attn
rm -rf "$H/envs/earthdial"
conda create -y -p "$H/envs/earthdial" python=3.9
EP="$H/envs/earthdial/bin/pip"
"$EP" install torch==2.1.2 torchvision==0.16.2
grep -vE '^(deepspeed|torch|torchvision|#|$)' EarthDial/requirements.txt > earthdial_requirements.txt
"$EP" install -r earthdial_requirements.txt
(cd EarthDial && "$EP" install --no-deps -e .)

# SpaceThinker (Qwen2.5-VL architecture, plain transformers)
rm -rf "$H/envs/spacethinker"
conda create -y -p "$H/envs/spacethinker" python=3.10
"$H/envs/spacethinker/bin/pip" install torch==2.4.1 torchvision==0.19.1 transformers==4.51.3 accelerate "numpy<2" pillow

for e in geochat earthdial spacethinker; do
  "$H/envs/$e/bin/python" -c "import torch, transformers; print('$e', torch.__version__, transformers.__version__)"
done

# Weights at the revisions of the reported runs (the runners read them from here unless VLM_MODEL is set)
"$H/envs/spacethinker/bin/python" - "$H/weights" <<'EOF'
import sys
from huggingface_hub import snapshot_download
for repo, rev in [("MBZUAI/geochat-7B", "cca91eb4c40d833c60579a5af95a7514181fe291"),
                  ("akshaydudhane/EarthDial_4B_RGB", "ae752c478051e573d30fc6b8478d733f32d7d651"),
                  ("remyxai/SpaceThinker-Qwen2.5VL-3B", "834c2a8dd8de3654748e9bfe2ee4925e48c63a8d")]:
    print(snapshot_download(repo, revision=rev, local_dir=f"{sys.argv[1]}/{repo.split('/')[1]}", ignore_patterns=["*.gguf"]))
EOF
