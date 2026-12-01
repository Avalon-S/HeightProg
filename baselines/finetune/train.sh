#!/usr/bin/env bash
# LoRA fine-tuning of Qwen2.5-VL-7B-Instruct with LLaMA-Factory (configs/<model>_train.yaml: rank 8 on all linear layers
# of the language model, learning rate 3e-5, 3 epochs, cosine schedule, 10% warm-up, weight decay 0.01, clipping 1.0,
# bf16) on two GPUs: 1 question per GPU x 4 accumulation steps x 2 GPUs = effective batch 8. After an interruption the
# same command resumes from the last checkpoint.
# usage: baselines/finetune/train.sh geo3dvqa|altibench      (after baselines/finetune/prepare.sh)
source "$(dirname "$0")/common.sh"
case "$1" in geo3dvqa|altibench) ;; *) echo "usage: $0 geo3dvqa|altibench"; exit 1 ;; esac
D="$FTO/$1"
[ -s "$D/data/dataset_info.json" ] || { echo "no training data in $D/data (run prepare.sh $1)"; exit 1; }
cd "$D"
config "$1_train.yaml" > train.yaml
export FORCE_TORCHRUN=1 CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0,1}" NCCL_P2P_DISABLE=1 NCCL_IB_DISABLE=1
last=$(ls -d out/lora/checkpoint-* 2>/dev/null | sort -t- -k2 -n | tail -n 1 || true)
if [ -n "$last" ]; then
  sed -e "s#overwrite_output_dir: true#overwrite_output_dir: false#" -e "s#overwrite_cache: true#overwrite_cache: false#" \
    train.yaml > train_resume.yaml
  echo "resume_from_checkpoint: $last" >> train_resume.yaml
  ft_cli train train_resume.yaml
else
  ft_cli train train.yaml
fi
