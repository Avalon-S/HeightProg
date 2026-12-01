# HeightProg: Typed Programs over Frozen Sensors for Metric 3D Question Answering on Aerial Images

[English](README.md) · **简体中文**

[![arXiv](https://img.shields.io/badge/arXiv-2611.38730-b31b1b.svg)](https://arxiv.org/abs/2611.38730)
[![Project Page](https://img.shields.io/badge/Project-Page-red)](https://avalon-s.github.io/HeightProg/)
[![AltiBench](https://img.shields.io/badge/%F0%9F%A4%97-AltiBench-yellow)](https://huggingface.co/datasets/Avalon-S/AltiBench)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Yuhang Jiang<sup>1</sup>, Guohui Deng<sup>1</sup>, Zhongwen Hu<sup>2</sup>, Nan Wang<sup>3</sup>, Jian Ma<sup>1</sup>

<sup>1</sup>Anhui University · <sup>2</sup>Shenzhen University · <sup>3</sup>Anhui Normal University

![HeightProg 回答 AltiBench 的一道建筑体积题](assets/teaser.png)

HeightProg 不经训练回答航拍影像的米制三维问题。两个冻结的传感器，即单目高度估计器 AltiMap v2 和 Copernicus GLO-30 高程模型，把影像转成带米制单位的图层。一个从不看图的 4B 语言模型把每道题编译成带类型的 GeoDSL 程序，由确定性的执行器在图层上运行。类型系统在执行前标出不受高度尺度影响的答案。同一设计换用 Depth Pro 作为传感器后也能用于街景。

本仓库包含方法本身、AltiBench 的生成器与评分器，以及每组论文数字对应的运行脚本。

| 基准 | HeightProg |
|---|---|
| AltiBench-CH / AltiBench-FR / 合并 | 72.4 / 72.7 / 72.6 |
| Geo3DVQA（测试集，官方评分） | 74.6 |
| SpatialRGPT-Bench（我们的测试划分） | 82.0 |

## 目录

- [仓库结构](#仓库结构)
- [安装](#安装)
- [数据](#数据)
- [复现结果](#复现结果)
- [重建 AltiBench](#重建-altibench)
- [基线](#基线)
- [引用](#引用)
- [许可](#许可)
- [致谢](#致谢)

## 仓库结构

| 目录 | 内容 |
|---|---|
| `heightprog/` | GeoDSL、检查器、执行器、地面传感器、写手（vLLM 或 OpenAI 兼容 API）、尺度检查 |
| `sensors/` | AltiMap v2 与测试台中的其他估计器（AltiMap v1、RS3DAda、HighResCanopyHeight）、天空可视因子、GLO-30 |
| `altibench/` | AltiBench 生成器（瑞士与法国）、组合题型、评分器、答案规则 |
| `geo3dvqa/` | Geo3DVQA 数据准备、常数基线、官方评分器封装 |
| `street/` | 用于 SpatialRGPT-Bench 的 SceneDSL、Depth Pro 传感器、写手与执行器 |
| `analysis/`、`evaluate/` | 配对 bootstrap、尺度检查分析、传感器检查、准确率汇总 |
| `scripts/` | 每组论文数字一个运行脚本；设置在 `scripts/common.sh` |
| `docs/` | 项目主页 |

论文中的基线在单独的分支上：

| 分支 | 内容 |
|---|---|
| `baselines/vlm` | 只看图的 VLM（开源模型用 vLLM，闭源模型走各自的 API，遥感 VLM，SpaceThinker），以及读取 HeightProg 测量值的 VLM |
| `baselines/visual-programs` | 基于 HeightProg 传感器的 VisProg 式步骤表与 ViperGPT 式自由 Python |
| `baselines/finetune` | 在 Geo3DVQA 和 AltiBench-CH 训练集上用 LoRA 微调的 Qwen2.5-VL-7B（[适配器](https://huggingface.co/Avalon-S/HeightProg-finetuned-baselines)） |

## 安装

HeightProg 用两个环境：一个运行传感器、执行器和评分器，一个运行 vLLM 写手。论文数字由下列版本在一张 RTX 3090（驱动 CUDA 12.8）上得到。只跑 AltiBench 约需 35 GB 磁盘（环境、权重、数据与输出），全部运行（含 Geo3DVQA 用的 GeoNRW）约需 100 GB。

```bash
# 主环境
conda create -n heightprog python=3.10 -y
conda activate heightprog
pip install torch==2.5.1 torchvision==0.20.1
pip install -r requirements.txt

# 写手环境
conda create -n heightprog-writer python=3.11 -y
conda activate heightprog-writer
pip install -r requirements-writer.txt

# AltiMap 与 RS3DAda 的模型代码
git clone https://github.com/JTRNEO/SynRS3D.git && git -C SynRS3D checkout ab5a4857825448e4c5cd1fe3aa3045c7348814c5

# Geo3DVQA 官方评分器；HighResCanopyHeight 的模型代码（仅估计器测试台）
git clone https://github.com/mm1129/Geo3DVQA.git && git -C Geo3DVQA checkout a574ce5dfe46692186421ee6aada059e9791f025
git clone https://github.com/facebookresearch/HighResCanopyHeight.git \
  && git -C HighResCanopyHeight checkout 84971392fb3a017e53d19e28ee0409d0de5d5d61
```

AltiMap 首次运行时通过 `torch.hub` 加载 DINOv2 的代码，需要能访问 GitHub。

| 权重 | 用途 | 来源 |
|---|---|---|
| AltiMap v2（`v2/best.pth`） | 高度传感器与地物分类 | [Dilavesh/altimap-height](https://huggingface.co/Dilavesh/altimap-height) |
| Qwen3-4B-Instruct-2507 | 写手 | [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) |
| Depth Pro | 街景传感器 | [apple/DepthPro-hf](https://huggingface.co/apple/DepthPro-hf) |
| AltiMap v1（`best.pth`） | 估计器测试台 | [Dilavesh/altimap-height](https://huggingface.co/Dilavesh/altimap-height) |
| RS3DAda（`RS3DAda_vitl_DPT_height.pth`） | 估计器测试台 | [JTRNEO/RS3DAda](https://huggingface.co/JTRNEO/RS3DAda) |
| HighResCanopyHeight（`SSLhuge_satellite.pth`、`aerial_normalization_quantiles_predictor.ckpt`） | 估计器测试台 | [facebookresearch/HighResCanopyHeight](https://github.com/facebookresearch/HighResCanopyHeight) |

```bash
huggingface-cli download Dilavesh/altimap-height --local-dir weights/altimap-height
huggingface-cli download Qwen/Qwen3-4B-Instruct-2507 --local-dir weights/Qwen3-4B-Instruct-2507
```

运行脚本从 `$HEIGHTPROG_WEIGHTS` 读取权重：`altimap-height/`（`v2/best.pth`、`best.pth`）、`RS3DAda_vitl_DPT_height.pth`，以及放 HighResCanopyHeight 两个文件（`SSLhuge_satellite.pth`、`aerial_normalization_quantiles_predictor.ckpt`）的 `hrch/`。

AltiMap v2 的权重部分使用 SynRS3D 数据（CC BY-NC 4.0）训练，请仅用于非商业用途。

## 数据

| 数据 | 用途 | 来源 |
|---|---|---|
| AltiBench | 两国的题目、影像与参考图层 | [Avalon-S/AltiBench](https://huggingface.co/datasets/Avalon-S/AltiBench) |
| Geo3DVQA | 题目与 SVF 图 | [mt129/Geo3DVQA](https://huggingface.co/datasets/mt129/Geo3DVQA)；官方评分器在 Geo3DVQA 仓库 |
| GeoNRW | Geo3DVQA 的影像与表面模型 | [torchgeo/geonrw](https://huggingface.co/datasets/torchgeo/geonrw)（`geo3dvqa/download_geonrw.sh`） |
| SpatialRGPT-Bench | 街景题目与图像 | [a8cheng/SpatialRGPT-Bench](https://huggingface.co/datasets/a8cheng/SpatialRGPT-Bench)（`street/download.sh`） |
| Copernicus GLO-30 | 地面传感器 | AWS 公开存储桶，由 `scripts/glo30.sh` 下载 |

```bash
huggingface-cli download Avalon-S/AltiBench --repo-type dataset --local-dir data/altibench
cd data/altibench
for s in test_ch test_fr dev_ch dev_fr; do mkdir -p rasters/$s && tar -xzf data/$s.tar.gz -C rasters/$s; done
```

运行脚本的所有路径都从环境变量读取：

```bash
export HEIGHTPROG_DATA=$PWD/data            # altibench/、geo3dvqa/、geonrw/、spatialrgpt/
export HEIGHTPROG_OUT=$PWD/out
export HEIGHTPROG_WEIGHTS=$PWD/weights      # altimap-height/、RS3DAda_vitl_DPT_height.pth、hrch/
export HEIGHTPROG_PYTHON=$(conda run -n heightprog which python)
export HEIGHTPROG_LLM_PYTHON=$(conda run -n heightprog-writer which python)
export HEIGHTPROG_WRITER=$PWD/weights/Qwen3-4B-Instruct-2507
export SYNRS3D_REPO=$PWD/SynRS3D
export GEO3DVQA_REPO=$PWD/Geo3DVQA          # 官方评分器
export HRCH_REPO=$PWD/HighResCanopyHeight   # 仅估计器测试台
export SILICONFLOW_API_KEY=... DEEPSEEK_API_KEY=...   # 仅更换写手
```

## 复现结果

每个运行脚本最后会打印对应的数字。请先运行感知和 GLO-30 两步。

| 论文内容 | 运行脚本 |
|---|---|
| 传感器 | `scripts/perceive_altibench.sh ch`、`scripts/perceive_altibench.sh fr`、`scripts/prepare_geo3dvqa.sh`、`scripts/perceive_geo3dvqa.sh`、`scripts/glo30.sh` |
| AltiBench：HeightProg 与常数答案 | `scripts/eval_altibench.sh` |
| Geo3DVQA | `scripts/eval_geo3dvqa.sh` |
| SpatialRGPT-Bench | `scripts/eval_street.sh` |
| 提示词消融 | `scripts/ablation_prompt.sh` |
| 去掉地面传感器 | `scripts/ablation_no_ground.sh` |
| 更换写手（API 密钥放在 `SILICONFLOW_API_KEY` 与 `DEEPSEEK_API_KEY`） | `scripts/ablation_writers.sh all` |
| 给定题型的参考、树高比例 | `scripts/ablation_type_given.sh` |
| 参考图与误差分解 | `scripts/reference_maps.sh` |
| 高度估计器测试台与一致性代理 | `scripts/estimator_testbed.sh` |
| 尺度检查 | `scripts/perceive_altibench.sh ch_dev`，然后 `scripts/scale_check.sh` |
| 传感器误差 | `scripts/sensor_errors.sh` |
| 组合题型 | `scripts/composite_types.sh` |
| 运行时间 | `scripts/run_time.sh` |

执行器是确定性的。写手以固定种子做贪心解码，但 vLLM 的批量解码在不同次运行之间并非逐位一致：我们重跑时 AltiBench 有 1% 到 3% 的程序发生变化，准确率变化不超过 0.1 个百分点。15 种题型的答案规则见 [altibench/ANSWER_RULES.md](altibench/ANSWER_RULES.md)。

## 重建 AltiBench

发布的 AltiBench 可以用 swisstopo 与 IGN 的开放数据重建：

```bash
scripts/build_altibench_ch.sh test    # 然后是 dev 和 train
scripts/build_altibench_fr.sh
```

瑞士部分需要 swissTLM3D 图层（先运行 `altibench/ch/download_tlm.sh`，再运行 `python -m altibench.ch.extract_tlm`）；法国的类别对应见 [altibench/fr/CLASS_MAP.md](altibench/fr/CLASS_MAP.md)。

## 基线

本分支在 `baselines/finetune/` 中加入论文的微调基线：用 LoRA 微调的 Qwen2.5-VL-7B-Instruct，一个在 Geo3DVQA 训练题上训练（Geo3DVQA 的方案），一个用相同设置在 AltiBench-CH 训练集上训练。包含数据准备、LLaMA-Factory 配置（`baselines/finetune/configs/`）、训练启动脚本与评测脚本，评测脚本最后打印论文中的数字。

### 安装

| 环境 | 运行 | 版本 |
|---|---|---|
| 训练，Python 3.10 | LLaMA-Factory 的 LoRA 训练与合并 | LLaMA-Factory 0.9.3、torch 2.6.0（CUDA 12.4）、transformers 4.52.4、peft 0.15.2（`baselines/finetune/requirements-train.txt`） |
| 评测，Python 3.10 | 用 vLLM 运行合并后的模型 | vLLM 0.7.3、transformers 4.49.0、torch 2.5.1（`baselines/finetune/requirements-eval.txt`） |
| 主环境（`heightprog`） | 数据准备、评分 | 同上 |

```bash
python3.10 -m venv ft && ft/bin/pip install -r baselines/finetune/requirements-train.txt
python3.10 -m venv ft-eval && ft-eval/bin/pip install -r baselines/finetune/requirements-eval.txt
huggingface-cli download Qwen/Qwen2.5-VL-7B-Instruct --local-dir weights/Qwen2.5-VL-7B-Instruct
huggingface-cli download mt129/Geo3DVQA svf_large_answers_train_ft_factory.json \
  free_qas_train_1000q_gpt_4_1_mini_factory.json --repo-type dataset --local-dir data/geo3dvqa/qas
cd data/altibench && mkdir -p rasters/train_ch && tar -xzf data/train_ch.tar.gz -C rasters/train_ch && cd -
export HEIGHTPROG_FT_ENV=$PWD/ft HEIGHTPROG_VLM_PYTHON=$PWD/ft-eval/bin/python
export FT_BASE_MODEL=$PWD/weights/Qwen2.5-VL-7B-Instruct
```

### 复现基线

```bash
baselines/finetune/prepare.sh geo3dvqa && baselines/finetune/train.sh geo3dvqa
baselines/finetune/run_finetuned_geo3dvqa.sh
baselines/finetune/prepare.sh altibench && baselines/finetune/train.sh altibench
baselines/finetune/run_finetuned_altibench.sh
```

论文所用的两个适配器放在 Hugging Face
（[Avalon-S/HeightProg-finetuned-baselines](https://huggingface.co/Avalon-S/HeightProg-finetuned-baselines)）。不训练、直接评测它们：先运行 `baselines/finetune/download_adapters.sh`，再运行两个评测脚本。

训练使用两张 GPU（有效批大小 8）。每个评测脚本先合并适配器，再分别用其他 VLM 的只看图提示与训练格式评测并都打印出来；论文报告的是训练格式的数字。

| 模型 | AltiBench | Geo3DVQA | 运行脚本 |
|---|---|---|---|
| 在 Geo3DVQA 上微调的 Qwen2.5-VL-7B | 27.5 / 28.1 / 27.8 | 55.6 | `baselines/finetune/run_finetuned_geo3dvqa.sh` |
| 在 AltiBench-CH 上微调的 Qwen2.5-VL-7B | 41.7 / 41.0 / 41.3 | | `baselines/finetune/run_finetuned_altibench.sh` |

AltiBench 一列依次为 CH / FR / 合并；Geo3DVQA 为完整测试集，使用官方评分器。

## 引用

```bibtex
@article{heightprog2026,
  title  = {HeightProg: Typed Programs over Frozen Sensors for Metric 3D Question Answering on Aerial Images},
  author = {Jiang, Yuhang and Deng, Guohui and Hu, Zhongwen and Wang, Nan and Ma, Jian},
  journal = {arXiv preprint arXiv:2611.38730},
  year   = {2026}
}
```

## 许可

代码以 [MIT 许可](LICENSE) 发布。AltiBench 以 CC BY 4.0 发布，swisstopo 与 IGN 的署名见其数据集页面。

## 致谢

感谢 SynRS3D 与 RS3DAda、AltiMap、Qwen3、Depth Pro、HighResCanopyHeight、UMEP、Geo3DVQA、GeoNRW 和 SpatialRGPT-Bench 的作者，以及 swisstopo、IGN 和 Copernicus 计划提供的开放数据。
