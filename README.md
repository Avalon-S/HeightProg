# HeightProg: Typed Programs over Frozen Sensors for Metric 3D Question Answering on Aerial Images

**English** · [简体中文](README_zh.md)

[![arXiv](https://img.shields.io/badge/arXiv-2611.38730-b31b1b.svg)](https://arxiv.org/abs/2611.38730)
[![Project Page](https://img.shields.io/badge/Project-Page-red)](https://avalon-s.github.io/HeightProg/)
[![AltiBench](https://img.shields.io/badge/%F0%9F%A4%97-AltiBench-yellow)](https://huggingface.co/datasets/Avalon-S/AltiBench)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Yuhang Jiang<sup>1</sup>, Guohui Deng<sup>1</sup>, Zhongwen Hu<sup>2</sup>, Nan Wang<sup>3</sup>, Jian Ma<sup>1</sup>

<sup>1</sup>Anhui University · <sup>2</sup>Shenzhen University · <sup>3</sup>Anhui Normal University

![HeightProg on a volume question from AltiBench](assets/teaser.png)

HeightProg answers metric 3D questions about aerial images without training. Two frozen sensors, the AltiMap v2
monocular height estimator and the Copernicus GLO-30 elevation model, turn the image into metric layers. A 4B
language model that never sees the image compiles each question into a typed GeoDSL program, and a deterministic
executor runs the program on the layers. The type system marks, before execution, the answers that do not depend on
the height scale. The same design runs at street level with Depth Pro as the sensor.

This repository holds the method, the generator and scorer of AltiBench, and one script per group of reported numbers.

| Benchmark | HeightProg |
|---|---|
| AltiBench-CH / AltiBench-FR / pooled | 72.4 / 72.7 / 72.6 |
| Geo3DVQA (test, official scorer) | 74.6 |
| SpatialRGPT-Bench (our test split) | 82.0 |

## Contents

- [Repository](#repository)
- [Installation](#installation)
- [Data](#data)
- [Reproducing the results](#reproducing-the-results)
- [Rebuilding AltiBench](#rebuilding-altibench)
- [Baselines](#baselines)
- [Citation](#citation)
- [License](#license)
- [Acknowledgements](#acknowledgements)

## Repository

| Folder | Content |
|---|---|
| `heightprog/` | GeoDSL, checker, executor, ground sensor, writer (vLLM or an OpenAI-compatible API), scale check |
| `sensors/` | AltiMap v2 and the testbed estimators (AltiMap v1, RS3DAda, HighResCanopyHeight), sky view factor, GLO-30 |
| `altibench/` | AltiBench generator (Switzerland and France), composite types, scorer, answer rules |
| `geo3dvqa/` | Geo3DVQA data preparation, constant baseline, official scorer wrapper |
| `street/` | SceneDSL, Depth Pro sensor, writer and executor for SpatialRGPT-Bench |
| `analysis/`, `evaluate/` | paired bootstrap, scale-check analyses, sensor checks, accuracy summaries |
| `scripts/` | one runner per group of reported numbers; settings in `scripts/common.sh` |
| `docs/` | project page |

The baselines of the paper are on separate branches:

| Branch | Content |
|---|---|
| `baselines/vlm` | image-only VLMs (open weights with vLLM, proprietary models through their APIs, remote sensing VLMs, SpaceThinker) and VLMs that read HeightProg's measurements |
| `baselines/visual-programs` | VisProg-style step lists and ViperGPT-style free Python over HeightProg's sensors |
| `baselines/finetune` | Qwen2.5-VL-7B fine-tuned with LoRA on Geo3DVQA and on the AltiBench-CH training split ([adapters](https://huggingface.co/Avalon-S/HeightProg-finetuned-baselines)) |

## Installation

HeightProg uses two environments: one for the sensors, the executor and the scorers, one for the vLLM writer. The
reported numbers come from the versions below on one RTX 3090 (driver CUDA 12.8). The AltiBench runs need about 35 GB
of disk for environments, weights, data and outputs; all runs, with GeoNRW for Geo3DVQA, need about 100 GB.

```bash
# main environment
conda create -n heightprog python=3.10 -y
conda activate heightprog
pip install torch==2.5.1 torchvision==0.20.1
pip install -r requirements.txt

# writer environment
conda create -n heightprog-writer python=3.11 -y
conda activate heightprog-writer
pip install -r requirements-writer.txt

# model code of AltiMap and RS3DAda
git clone https://github.com/JTRNEO/SynRS3D.git && git -C SynRS3D checkout ab5a4857825448e4c5cd1fe3aa3045c7348814c5

# official Geo3DVQA scorer; model code of HighResCanopyHeight (estimator testbed only)
git clone https://github.com/mm1129/Geo3DVQA.git && git -C Geo3DVQA checkout a574ce5dfe46692186421ee6aada059e9791f025
git clone https://github.com/facebookresearch/HighResCanopyHeight.git \
  && git -C HighResCanopyHeight checkout 84971392fb3a017e53d19e28ee0409d0de5d5d61
```

AltiMap loads the DINOv2 code through `torch.hub` on its first run, which needs access to GitHub.

| Weights | Use | Source |
|---|---|---|
| AltiMap v2 (`v2/best.pth`) | height sensor and land cover | [Dilavesh/altimap-height](https://huggingface.co/Dilavesh/altimap-height) |
| Qwen3-4B-Instruct-2507 | writer | [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) |
| Depth Pro | street-level sensor | [apple/DepthPro-hf](https://huggingface.co/apple/DepthPro-hf) |
| AltiMap v1 (`best.pth`) | estimator testbed | [Dilavesh/altimap-height](https://huggingface.co/Dilavesh/altimap-height) |
| RS3DAda (`RS3DAda_vitl_DPT_height.pth`) | estimator testbed | [JTRNEO/RS3DAda](https://huggingface.co/JTRNEO/RS3DAda) |
| HighResCanopyHeight (`SSLhuge_satellite.pth`, `aerial_normalization_quantiles_predictor.ckpt`) | estimator testbed | [facebookresearch/HighResCanopyHeight](https://github.com/facebookresearch/HighResCanopyHeight) |

```bash
huggingface-cli download Dilavesh/altimap-height --local-dir weights/altimap-height
huggingface-cli download Qwen/Qwen3-4B-Instruct-2507 --local-dir weights/Qwen3-4B-Instruct-2507
```

The runners read the weights from `$HEIGHTPROG_WEIGHTS`: `altimap-height/` (`v2/best.pth`, `best.pth`),
`RS3DAda_vitl_DPT_height.pth`, and `hrch/` with the two HighResCanopyHeight files (`SSLhuge_satellite.pth`,
`aerial_normalization_quantiles_predictor.ckpt`).

The AltiMap v2 weights were trained partly on SynRS3D data (CC BY-NC 4.0); use them for non-commercial work.

## Data

| Data | Use | Source |
|---|---|---|
| AltiBench | questions, images and reference layers of both countries | [Avalon-S/AltiBench](https://huggingface.co/datasets/Avalon-S/AltiBench) |
| Geo3DVQA | questions and SVF maps | [mt129/Geo3DVQA](https://huggingface.co/datasets/mt129/Geo3DVQA); official scorer in the Geo3DVQA repository |
| GeoNRW | Geo3DVQA images and surface models | [torchgeo/geonrw](https://huggingface.co/datasets/torchgeo/geonrw) (`geo3dvqa/download_geonrw.sh`) |
| SpatialRGPT-Bench | street-level questions and images | [a8cheng/SpatialRGPT-Bench](https://huggingface.co/datasets/a8cheng/SpatialRGPT-Bench) (`street/download.sh`) |
| Copernicus GLO-30 | ground sensor | public AWS bucket, fetched by `scripts/glo30.sh` |

```bash
huggingface-cli download Avalon-S/AltiBench --repo-type dataset --local-dir data/altibench
cd data/altibench
for s in test_ch test_fr dev_ch dev_fr; do mkdir -p rasters/$s && tar -xzf data/$s.tar.gz -C rasters/$s; done
```

The runners read every path from the environment:

```bash
export HEIGHTPROG_DATA=$PWD/data            # altibench/, geo3dvqa/, geonrw/, spatialrgpt/
export HEIGHTPROG_OUT=$PWD/out
export HEIGHTPROG_WEIGHTS=$PWD/weights      # altimap-height/, RS3DAda_vitl_DPT_height.pth, hrch/
export HEIGHTPROG_PYTHON=$(conda run -n heightprog which python)
export HEIGHTPROG_LLM_PYTHON=$(conda run -n heightprog-writer which python)
export HEIGHTPROG_WRITER=$PWD/weights/Qwen3-4B-Instruct-2507
export SYNRS3D_REPO=$PWD/SynRS3D
export GEO3DVQA_REPO=$PWD/Geo3DVQA          # official scorer
export HRCH_REPO=$PWD/HighResCanopyHeight   # estimator testbed only
export SILICONFLOW_API_KEY=... DEEPSEEK_API_KEY=...   # writer swaps only
```

## Reproducing the results

Each runner prints its numbers at the end. Run the perception and GLO-30 steps first.

| Paper | Runner |
|---|---|
| Sensors | `scripts/perceive_altibench.sh ch`, `scripts/perceive_altibench.sh fr`, `scripts/prepare_geo3dvqa.sh`, `scripts/perceive_geo3dvqa.sh`, `scripts/glo30.sh` |
| AltiBench, HeightProg and the constant answer | `scripts/eval_altibench.sh` |
| Geo3DVQA | `scripts/eval_geo3dvqa.sh` |
| SpatialRGPT-Bench | `scripts/eval_street.sh` |
| Prompt ablation | `scripts/ablation_prompt.sh` |
| Without the ground sensor | `scripts/ablation_no_ground.sh` |
| Writer swaps (API keys in `SILICONFLOW_API_KEY` and `DEEPSEEK_API_KEY`) | `scripts/ablation_writers.sh all` |
| Type-given reference, tree-height ratio | `scripts/ablation_type_given.sh` |
| Reference maps and error decomposition | `scripts/reference_maps.sh` |
| Height-estimator testbed and agreement proxy | `scripts/estimator_testbed.sh` |
| Scale check | `scripts/perceive_altibench.sh ch_dev`, then `scripts/scale_check.sh` |
| Sensor errors | `scripts/sensor_errors.sh` |
| Composite types | `scripts/composite_types.sh` |
| Run time | `scripts/run_time.sh` |

The executor is deterministic. The writer decodes greedily with a fixed seed, but batched decoding in vLLM is not
bit-exact across runs: in our reruns 1 to 3% of the AltiBench programs changed and the accuracy moved by at most
0.1 points. The answer rules of the 15 question types are in [altibench/ANSWER_RULES.md](altibench/ANSWER_RULES.md).

## Rebuilding AltiBench

The released AltiBench can be rebuilt from the open data of swisstopo and IGN:

```bash
scripts/build_altibench_ch.sh test    # then dev and train
scripts/build_altibench_fr.sh
```

The Swiss build needs the swissTLM3D layers (`altibench/ch/download_tlm.sh`, then `python -m altibench.ch.extract_tlm`);
the French class mapping is in [altibench/fr/CLASS_MAP.md](altibench/fr/CLASS_MAP.md).

## Baselines

This branch adds the vision-language baselines of the paper in `baselines/vlm/`: image-only VLMs (open weights with
vLLM, the other models through their providers' APIs), the remote sensing VLMs EarthDial and GeoChat, SpaceThinker,
and models that read HeightProg's measurements. They use the data loading and scorers of the main branch. Each runner
writes the per-question outputs to `$HEIGHTPROG_OUT/vlm/` and prints the reported numbers at the end. Every baseline
answer on AltiBench goes through the same normalisation before the scorer (`baselines/vlm/answer_extraction.py`,
`baselines/vlm/option_letters.py`), Geo3DVQA answers through the same answer extraction, and
`baselines/vlm/summary.py` prints the accuracy.

### Installation

| Environment | Runs | Versions |
|---|---|---|
| main (`heightprog`) | measurement text, height maps, scoring | as above |
| writer (`heightprog-writer`) | Qwen3-4B reading the measurements | as above |
| `heightprog-vlm`, Python 3.10 | Qwen2.5-VL-7B and the API client | vLLM 0.7.3, transformers 4.49.0, torch 2.5.1 (`baselines/vlm/requirements-vlm.txt`) |
| `heightprog-vlm3`, Python 3.11 | Qwen3-VL-8B | vLLM 0.11.0, transformers 4.57.6, torch 2.8.0 (`baselines/vlm/requirements-vlm3.txt`) |
| GeoChat, EarthDial, SpaceThinker | remote sensing and spatial VLMs | torch 2.0.1 / 2.1.2 / 2.4.1 with the pins of `baselines/vlm/rs_vlms/setup.sh` |

```bash
conda create -n heightprog-vlm python=3.10 -y
conda activate heightprog-vlm
pip install -r baselines/vlm/requirements-vlm.txt

python3.11 -m venv heightprog-vlm3 && heightprog-vlm3/bin/pip install -r baselines/vlm/requirements-vlm3.txt

bash baselines/vlm/rs_vlms/setup.sh    # GeoChat and EarthDial code and weights at fixed revisions, and three environments, in $RS_VLM_HOME
```

On top of the variables of the main branch, the runners read:

```bash
export HEIGHTPROG_VLM_PYTHON=$(conda run -n heightprog-vlm which python)
export HEIGHTPROG_VLM3_PYTHON=$PWD/heightprog-vlm3/bin/python
export RS_VLM_HOME=$PWD/rs_vlms                 # baselines/vlm/rs_vlms/setup.sh
export VLM_MODEL=...                            # optional: other weights for a local runner (default: as in the runner)
export SILICONFLOW_API_KEY=... DASHSCOPE_API_KEY=... OPENROUTER_API_KEY=... OPENAI_API_KEY=...
```

API keys are read from these variables only. Model identifiers, decoding settings, token limits, reasoning settings
and pinned providers are written in each runner as they were run.

### Reproducing the baselines

Run the perception, GLO-30, Geo3DVQA and street-level steps of the main branch first; runners that read measurements
build the measurement text once (`baselines/vlm/measurements_text.py`). With HeightProg's own outputs in place
(`scripts/eval_altibench.sh`), the AltiBench runners also print HeightProg minus the baseline.

| Model, input | AltiBench | Geo3DVQA | SpatialRGPT-Bench | Runner |
|---|---|---|---|---|
| Qwen2.5-VL-7B, image | 26.8 / 29.0 / 27.9 | 25.1 | 72.2 / 29.5 / 49.9 | `baselines/vlm/run_qwen2.5-vl-7b_image.sh` |
| Qwen3-VL-8B, image | 31.4 / 28.9 / 30.2 | 25.2 | 84.8 / 44.4 / 63.7 | `baselines/vlm/run_qwen3-vl-8b_image.sh` |
| Qwen3-VL-32B, image | 39.0 / 36.2 / 37.7 | | | `baselines/vlm/run_qwen3-vl-32b_image.sh` |
| Qwen3.6-27B, image | 42.9 / 40.8 / 41.8 | 41.3 | 90.9 / 46.1 / 67.5 | `baselines/vlm/run_qwen3.6-27b_image.sh` |
| Qwen3.6-35B-A3B, image | 42.8 / 39.7 / 41.3 | 41.0 | | `baselines/vlm/run_qwen3.6-35b-a3b_image.sh` |
| GLM-4.5V, image | 38.2 / 36.5 / 37.4 | | | `baselines/vlm/run_glm-4.5v_image.sh` |
| GLM-5.3-Flash, image | 41.3 / 42.0 / 41.6 | | | `baselines/vlm/run_glm-5.3-flash_image.sh` |
| Gemma 4 26B-A4B, image | 42.4 / 39.5 / 41.0 | | | `baselines/vlm/run_gemma-4-26b-a4b_image.sh` |
| Gemma 4 31B, image | 44.9 / 45.2 / 45.1 | | | `baselines/vlm/run_gemma-4-31b_image.sh` |
| Nemotron 3.5 Super VL, image | 39.9 / 40.1 / 40.0 | | | `baselines/vlm/run_nemotron-3.5-super-vl_image.sh` |
| Qwen3.7-Plus, image | 49.0 / 46.6 / 47.8 | | | `baselines/vlm/run_qwen3.7-plus_image.sh` |
| Gemini 3.8 Flash, image | 62.6 / 61.5 / 62.1 | | | `baselines/vlm/run_gemini-3.8-flash_image.sh` |
| GPT-6.1 Terra, image | 60.3 / 60.1 / 60.2 | 56.6 | 90.9 / 47.0 / 68.0 | `baselines/vlm/run_gpt-6.1-terra_image.sh` |
| EarthDial, image | 20.2 / 17.7 / 19.0 | | | `baselines/vlm/run_earthdial_image.sh` |
| GeoChat, image | 12.1 / 13.0 / 12.6 | | | `baselines/vlm/run_geochat_image.sh` |
| SpaceThinker, image | 21.0 / 24.2 / 22.6 | | | `baselines/vlm/run_spacethinker_image.sh` |
| Qwen3-4B, measurements as text | 61.0 / 64.4 / 62.7 | | | `baselines/vlm/run_qwen3-4b_measurements.sh` |
| Qwen2.5-VL-7B + measurements | 66.1 / 66.6 / 66.4 | | | `baselines/vlm/run_qwen2.5-vl-7b_measurements.sh` |
| Qwen3-VL-8B + measurements | 55.2 / 59.5 / 57.3 | | 87.0 / 70.3 / 78.3 | `baselines/vlm/run_qwen3-vl-8b_measurements.sh` |
| GPT-6.1 Terra + heights only | 61.6 / 65.2 / 63.3 | | | `baselines/vlm/run_gpt-6.1-terra_heights.sh` |
| GPT-6.1 Terra + height maps as images | 61.2 / 65.9 / 63.4 | | | `baselines/vlm/run_gpt-6.1-terra_height_maps.sh` |
| GPT-6.1 Terra + measurements | 72.8 / 75.7 / 74.2 | | 93.6 / 71.8 / 82.2 | `baselines/vlm/run_gpt-6.1-terra_measurements.sh` |

AltiBench columns are CH / FR / pooled, SpatialRGPT-Bench columns qualitative / quantitative / all. The token table of
the API runs comes from `baselines/vlm/token_table.sh` after the API runners.

## Citation

```bibtex
@article{heightprog2026,
  title  = {HeightProg: Typed Programs over Frozen Sensors for Metric 3D Question Answering on Aerial Images},
  author = {Jiang, Yuhang and Deng, Guohui and Hu, Zhongwen and Wang, Nan and Ma, Jian},
  journal = {arXiv preprint arXiv:2611.38730},
  year   = {2026}
}
```

## License

The code is released under the [MIT License](LICENSE). AltiBench is released under CC BY 4.0, with the attributions of
swisstopo and IGN given on its dataset page.

## Acknowledgements

We thank the authors of SynRS3D and RS3DAda, AltiMap, Qwen3, Depth Pro, HighResCanopyHeight, UMEP, Geo3DVQA, GeoNRW
and SpatialRGPT-Bench, and swisstopo, IGN and the Copernicus programme for their open data.
