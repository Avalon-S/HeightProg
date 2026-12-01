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

本分支在 `baselines/visual_programs/` 中加入论文的视觉编程基线：基于 HeightProg 传感器的 VisProg 式步骤表与 ViperGPT 式自由 Python。它们与 HeightProg 使用相同的写手、题目文本、度量说明、修复轮次、图层与函数，只改变程序形式；两种形式执行前都不做类型检查。每个运行脚本把程序与执行结果写到 `$HEIGHTPROG_OUT/visual_programs/`，最后打印论文中的数字。

### 安装

不需要额外的包：生成在写手环境中运行（vLLM 上的 Qwen3-4B，从 `Qwen/Qwen3-4B-Instruct-2507` 加载），执行与评分在主环境中运行；DeepSeek-V4.1-Flash 通过 `heightprog/writer_api.py` 调用其 API，密钥放在 `DEEPSEEK_API_KEY`。自由 Python 的沙箱用 `SIGALRM` 在 20 秒后中止程序，因此执行需要 Linux 或 macOS。

### 复现基线

先运行 main 分支的感知、GLO-30、Geo3DVQA 与街景步骤。若 HeightProg 自身的输出已存在，运行脚本还会打印 HeightProg 减去该基线的配对差。

| 写手与程序形式 | AltiBench | Geo3DVQA | SpatialRGPT-Bench | 运行脚本 |
|---|---|---|---|---|
| Qwen3-4B，VisProg 式 | 58.7 / 60.0 / 59.4 | 43.1 | | `baselines/visual_programs/run_qwen3-4b_visprog.sh` |
| Qwen3-4B，ViperGPT 式 | 55.8 / 56.6 / 56.2 | 76.7 | 88.9 / 72.7 / 80.5 | `baselines/visual_programs/run_qwen3-4b_vipergpt.sh` |
| DeepSeek-V4.1-Flash，VisProg 式 | 67.6 / 69.1 / 68.3 | | | `baselines/visual_programs/run_deepseek-v4.1-flash_visprog.sh` |
| DeepSeek-V4.1-Flash，ViperGPT 式 | 74.4 / 76.1 / 75.3 | | | `baselines/visual_programs/run_deepseek-v4.1-flash_vipergpt.sh` |

AltiBench 一列依次为 CH / FR / 合并，Geo3DVQA 为十个程序类别，SpatialRGPT-Bench 依次为定性 / 定量 / 全部。程序形式的比较（能运行的程序比例、与参考程序同答的比例、配对差、每题输出 token）在四个 AltiBench 运行、`scripts/ablation_type_given.sh` 与 `scripts/ablation_writers.sh all` 中的 DeepSeek-V4.1-Flash 写手之后，由 `baselines/visual_programs/program_forms.sh` 给出。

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
