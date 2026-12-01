"""Open-weight VLMs with vLLM on Geo3DVQA and, through baselines.vlm.altibench_image and
baselines.vlm.altibench_measurements, on AltiBench: one image and one question per prompt, greedy decoding.

    python -m baselines.vlm.local_vlm --split test --input image --cats hard_pixel,... --tiles GEONRW --out out.jsonl [--model M] [--max_tokens 1024]

Prompt = the RGB-only prompt of Geo3DVQA's inference/qwen3_svf_qa.py, three paragraphs:
  RGB: Standard aerial/satellite RGB image showing natural colors.
  **Question:** <question>
  Please analyze the provided image(s) and answer the question. After your analysis, provide your final answer in
  the format: <final short answer>your answer</final short answer>
With --input measurements a block of measurements is put before the question (on Geo3DVQA: the SVF statistics of the
question's regions or points, from --svf_dir, predicted maps or 'gt' for the released ones).
The answer is the text inside <final short answer>...</final short answer> (else the last non-empty line), scored with
the official judge on Geo3DVQA. Qwen2.5-VL-7B runs with the vLLM defaults; other models (Qwen3-VL-8B) with the vLLM
generation config, no video input and, with --max_image_pixels, a bound on the processor's image size.
"""
import argparse
import collections
import json
import os
import re
import sys
import time

import numpy as np
from PIL import Image

from geo3dvqa import data as A
from heightprog import regions as R
from geo3dvqa import official_scorer as S

MODEL = "Qwen/Qwen2.5-VL-7B-Instruct"
DESC = "RGB: Standard aerial/satellite RGB image showing natural colors."
TAIL = ("Please analyze the provided image(s) and answer the question. After your analysis, provide your final "
        "answer in the format: <final short answer>your answer</final short answer>")
FT_SUFFIX = ("\nPlease first state the category in the format <category> </category> and then provide only "
             "the short answer to the question, without explanation.")
ANS = re.compile(r"<final short answer>(.*?)</final short answer>", re.S | re.I)


def extract(text):
    m = ANS.findall(text)
    if m:
        return m[-1].strip()
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    return lines[-1] if lines else ""


def svf_measurements(row, a):
    """The SVF statistics of the question's regions or points, as one text block."""
    cat, text = row["category"], row["text"]
    if cat == "hard_pixel":
        v = A.crop(a, R.single_box(text), R.region_size(text), "center").mean()
        return f"Measured mean Sky View Factor of the region: {v:.3f}."
    if cat in ("sun_exposure", "hard_ranking", "regional_svf_variability", "openness_assessment", "urban_density"):
        parts = []
        for k, b in R.labelled_boxes(text).items():
            c = A.crop(a, b, None, "edges")
            parts.append(f"Region {k}: mean SVF {c.mean():.3f}, std {c.std():.3f}")
        return "Measured Sky View Factor statistics per region: " + "; ".join(parts) + "."
    if cat in ("sky_visibility", "visibility_range"):
        parts = [f"{lab}: SVF {A.point_val(a, x, y, 'pixel'):.3f}" for lab, x, y in R.point_options(text)]
        return "Measured Sky View Factor at each candidate point: " + "; ".join(parts) + "."
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=("dev", "test"))
    ap.add_argument("--input", required=True, choices=("image", "measurements"))
    ap.add_argument("--svf_dir", default="", help="measurements: folder of predicted *_svf.npy, or 'gt'")
    ap.add_argument("--cats", required=True)
    ap.add_argument("--tiles", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--per_cat", type=int, default=0, help="keep the first N questions of each category")
    ap.add_argument("--max_tokens", type=int, default=256)
    ap.add_argument("--model", default=MODEL, help="Hugging Face id or local folder")
    ap.add_argument("--gpu_util", type=float, default=0.85)
    ap.add_argument("--max_num_seqs", type=int, default=0, help="0 = vLLM default; lower it on a 24 GB card")
    ap.add_argument("--max_image_pixels", type=int, default=0, help="Qwen3-VL processor size bound; 0 = default")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    cats = set(args.cats.split(","))
    rows = [r for r in A.load_rows(args.split) if r["category"] in cats]
    rows.sort(key=lambda r: r["question_id"] if args.split == "test" else int(r["question_id"][5:]))
    if args.per_cat:
        seen = collections.Counter()
        rows = [r for r in rows if seen.update([r["category"]]) or seen[r["category"]] <= args.per_cat]
    if args.limit:
        rows = rows[:args.limit]

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams
    proc = AutoProcessor.from_pretrained(args.model)
    reference = os.path.basename(os.path.normpath(args.model)) == os.path.basename(MODEL)
    extra = {} if reference else {"generation_config": "vllm"}
    if args.max_num_seqs:
        extra["max_num_seqs"] = args.max_num_seqs
    mm_limit = {"image": 1} if reference else {"image": 1, "video": 0}
    if args.max_image_pixels:
        extra["mm_processor_kwargs"] = {"size": {"longest_edge": args.max_image_pixels, "shortest_edge": 65536}}
    llm = LLM(model=args.model, max_model_len=8192, limit_mm_per_prompt=mm_limit,
              gpu_memory_utilization=args.gpu_util, seed=0, **extra)
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

    reqs, cache, imgs = [], {}, {}
    for r in rows:
        q = r["text"].replace(FT_SUFFIX, "")
        if args.input == "measurements":
            if r["image"] not in cache:
                cache.clear()
                p = (r["svf"] if args.svf_dir == "gt"
                     else os.path.join(args.svf_dir, r["image"].replace("_rgb.jp2", "_svf.npy")))
                cache[r["image"]] = A.svf_map(p) if args.svf_dir == "gt" else np.load(p).astype(np.float64)
            q = svf_measurements(r, cache[r["image"]]) + "\n" + q
        msg = [{"role": "user", "content": [{"type": "image"},
                                             {"type": "text", "text": f"{DESC}\n\n**Question:** {q}\n\n{TAIL}"}]}]
        prompt = proc.apply_chat_template(msg, tokenize=False, add_generation_prompt=True)
        if r["image"] not in imgs:
            imgs[r["image"]] = Image.open(os.path.join(args.tiles, r["image"])).convert("RGB")
        reqs.append({"prompt": prompt, "multi_modal_data": {"image": imgs[r["image"]]}})
    outs = []
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    for i in range(0, len(reqs), 256):
        outs += llm.generate(reqs[i:i + 256], sp)
        print(f"generated {len(outs)}/{len(reqs)}", flush=True)
        with open(args.out + ".progress", "a") as pf:
            pf.write(f"{time.strftime('%H:%M:%S')} {len(outs)}/{len(reqs)}\n")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    agg = collections.defaultdict(lambda: [0, 0, 0])
    with open(args.out, "w", encoding="utf-8") as f:
        for r, o in zip(rows, outs):
            raw = o.outputs[0].text
            pred = extract(raw)
            ok, fe = S.score_one(r, pred)
            agg[r["category"]][0] += ok
            agg[r["category"]][1] += 1
            agg[r["category"]][2] += fe
            f.write(json.dumps({"question_id": r["question_id"], "category": r["category"], "image": r["image"],
                                "raw": raw, "pred": pred, "answer": r["answer"], "correct": ok,
                                "format_error": fe, "n_tokens": len(o.outputs[0].token_ids),
                                "finish": o.outputs[0].finish_reason}, ensure_ascii=False) + "\n")
    n_len = sum(o.outputs[0].finish_reason == "length" for o in outs)
    print(f"model={os.path.basename(args.model)} input={args.input} split={args.split} svf={args.svf_dir or '-'} n={len(rows)} "
          f"max_tokens={args.max_tokens} truncated={n_len}")
    for c, (k, n, fe) in sorted(agg.items()):
        print(f"  {c:26s} {k:4d}/{n:4d} = {100 * k / n:6.2f}  format_err={fe}")
    print("DONE")


if __name__ == "__main__":
    main()
