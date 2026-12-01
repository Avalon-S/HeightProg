"""Open-weight VLMs with vLLM on the SpatialRGPT-Bench split of street.data, with the regions drawn on the image.

    python -m baselines.visual_programs.street_vlm --bench bench.jsonl --split test --img_dir IMAGES --out out.jsonl [--model M] [--depth_cache DEPTH --conv k=v,...]

Image only: the regions are outlined on the image (Region [0] red, Region [1] blue, each with its label) and the
prompt asks for the answer format of the question type. With --depth_cache the model also reads, before the question,
every quantity the SceneDSL functions compute on the same sensor points (street.depth_pro output). Answers are read
deterministically (extract: number and unit, clock hour, yes / no, region) and judged by street.executor.correct.
Qwen2.5-VL-7B runs with the vLLM defaults; other models (Qwen3-VL-8B) with the vLLM generation config, no video input
and, with --max_image_pixels, a bound on the processor's image size.
"""
import argparse
import json
import os
import re
import sys
import time

import cv2
import numpy as np
from PIL import Image

from street import scenedsl as D
from street.executor import correct, summary

MODEL = "Qwen/Qwen2.5-VL-7B-Instruct"
COLORS = [(230, 40, 40), (40, 90, 235)]
MAX_SIDE = 1280
UNITS = {"m": 1.0, "meter": 1.0, "meters": 1.0, "metre": 1.0, "metres": 1.0, "cm": 0.01, "centimeter": 0.01,
         "centimeters": 0.01, "centimetres": 0.01, "mm": 0.001, "millimeters": 0.001, "inch": 0.0254,
         "inches": 0.0254, "in": 0.0254, "foot": 0.3048, "feet": 0.3048, "ft": 0.3048}
NUM_UNIT = re.compile(r"(-?\d+(?:\.\d+)?)\s*(" + "|".join(sorted(UNITS, key=len, reverse=True)) + r")\b", re.I)
NUM = re.compile(r"-?\d+(?:\.\d+)?")
CLOCK = re.compile(r"(\d{1,2})\s*o['’]?\s*clock", re.I)
REGION = re.compile(r"Region\s*\[?\s*(\d)\s*\]?", re.I)


def marked(img_path, rles):
    im = np.array(Image.open(img_path).convert("RGB"))
    H, W = im.shape[:2]
    th = max(2, round(max(H, W) / 400))
    for k, rle in enumerate(rles):
        m = D.rle_decode(rle).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(im, cs, -1, COLORS[k], th)
    for k, rle in enumerate(rles):
        m = D.rle_decode(rle)
        ys, xs = np.nonzero(m)
        if len(xs) == 0:
            continue
        x, y = int(np.median(xs)), int(np.median(ys))
        lab, fs = f"Region [{k}]", max(H, W) / 1400
        (tw, tht), _ = cv2.getTextSize(lab, cv2.FONT_HERSHEY_SIMPLEX, fs, 2)
        x = min(max(0, x - tw // 2), W - tw - 4)
        y = min(max(tht + 4, y), H - 4)
        cv2.rectangle(im, (x - 2, y - tht - 4), (x + tw + 2, y + 4), COLORS[k], -1)
        cv2.putText(im, lab, (x, y), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), 2, cv2.LINE_AA)
    img = Image.fromarray(im)
    s = MAX_SIDE / max(H, W)
    return img.resize((round(W * s), round(H * s)), Image.BICUBIC) if s < 1 else img


def measurements(r, cache):
    z = np.load(os.path.join(cache, r["question_id"] + ".npz"))
    up = z["up"] if np.all(np.isfinite(z["up"])) else None
    regs = []
    for i in range(len(r["rle"])):
        try:
            regs.append(D.Region(D.to_frame(z[f"r{i}"], up)))
        except D.ProgramError:
            regs.append(None)
    parts = []
    for k, a in enumerate(regs):
        if a is None:
            parts.append(f"Region [{k}]: no depth measurement")
            continue
        parts.append(f"Region [{k}]: centre {D.f_unary('left_right', a):.2f} m to the right, "
                     f"{D.f_unary('elevation', a):.2f} m up, {D.f_unary('distance_from_viewer', a):.2f} m from the viewer; "
                     f"width {D.f_unary('width', a):.2f} m, height {D.f_unary('height', a):.2f} m, "
                     f"depth {D.f_unary('depth', a):.2f} m, box volume {D.f_unary('size', a):.3f} m^3")
    if len(regs) == 2 and None not in regs:
        a, b = regs
        parts.append(f"Between them: distance {D.f_binary('distance', a, b):.2f} m, horizontal distance "
                     f"{D.f_binary('horizontal_distance', a, b):.2f} m, vertical distance "
                     f"{D.f_binary('vertical_distance', a, b):.2f} m; standing at Region [0] and facing the same way "
                     f"as the camera, Region [1] is at {D.clock_of(a, b)} o'clock; standing at Region [1], Region [0] "
                     f"is at {D.clock_of(b, a)} o'clock")
    return ("Measured with a depth sensor (metres; positions relative to the camera, which is at 0 m to the right, "
            "0 m up and 0 m from the viewer): " + "; ".join(parts) + ".")


def tail(r):
    c = r["category"]
    if r["type"] == "quantitative":
        return ("Answer with a clock direction, for example: 3 o'clock." if c == "direction"
                else "Answer with one number and its unit, for example: 1.2 meters.")
    return "Answer Yes or No." if c.endswith("_predicate") else "Answer with Region [0] or Region [1]."


def extract(r, text):
    t = text.strip()
    c = r["category"]
    if r["type"] == "quantitative":
        if c == "direction":
            m = CLOCK.findall(t) or [x for x in NUM.findall(t) if x.isdigit() and 1 <= int(x) <= 12]
            return int(m[0]) if m else None
        m = NUM_UNIT.findall(t)
        if m:
            return float(m[0][0]) * UNITS[m[0][1].lower()]
        m = NUM.findall(t)
        return float(m[0]) if m else None
    if c.endswith("_predicate"):
        low = t.lower()
        y, n = re.search(r"\byes\b", low), re.search(r"\bno\b", low)
        if y and n:
            return "Yes" if y.start() < n.start() else "No"
        return "Yes" if y else "No" if n else None
    m = REGION.findall(t)
    return f"Region [{m[0]}]" if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--split", required=True, choices=("dev", "test", "all"))
    ap.add_argument("--img_dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--depth_cache", default="")
    ap.add_argument("--conv", default="")
    ap.add_argument("--max_tokens", type=int, default=1024)
    ap.add_argument("--gpu_util", type=float, default=0.85)
    ap.add_argument("--max_num_seqs", type=int, default=0)
    ap.add_argument("--max_image_pixels", type=int, default=0, help="Qwen3-VL processor size bound")
    args = ap.parse_args()
    for kv in filter(None, args.conv.split(",")):
        k, v = kv.split("=")
        D.CONV[k] = v
    rows = [json.loads(l) for l in open(args.bench, encoding="utf-8") if l.strip()]
    rows = [r for r in rows if args.split == "all" or r["split"] == args.split]

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams
    proc = AutoProcessor.from_pretrained(args.model)
    reference = os.path.basename(os.path.normpath(args.model)) == os.path.basename(MODEL)
    extra = {} if reference else {"generation_config": "vllm"}
    mm = {"image": 1} if reference else {"image": 1, "video": 0}
    if args.max_num_seqs:
        extra["max_num_seqs"] = args.max_num_seqs
    if args.max_image_pixels:
        extra["mm_processor_kwargs"] = {"size": {"longest_edge": args.max_image_pixels, "shortest_edge": 65536}}
    llm = LLM(model=args.model, max_model_len=8192, limit_mm_per_prompt=mm, gpu_memory_utilization=args.gpu_util,
              seed=0, **extra)
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)
    outs = []
    for i in range(0, len(rows), 128):
        reqs = []
        for r in rows[i:i + 128]:
            q = r["text"]
            if args.depth_cache:
                q = measurements(r, args.depth_cache) + "\n" + q
            text = ("The regions in the image are outlined and labelled: Region [0] in red, Region [1] in blue.\n"
                    f"Question: {q}\n{tail(r)}")
            msg = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": text}]}]
            prompt = proc.apply_chat_template(msg, tokenize=False, add_generation_prompt=True)
            img = marked(os.path.join(args.img_dir, r["question_id"] + ".png"), r["rle"])
            reqs.append({"prompt": prompt, "multi_modal_data": {"image": img}})
        outs += llm.generate(reqs, sp, use_tqdm=False)
        print(f"{time.strftime('%H:%M:%S')} generated {len(outs)}/{len(rows)}", flush=True)
    res = []
    for r, o in zip(rows, outs):
        raw = o.outputs[0].text
        pred = extract(r, raw)
        ok = correct(r["category"], r["type"], r["gt"], pred)
        rel = (abs(pred - r["gt"]) / r["gt"] if isinstance(pred, float) and r["type"] == "quantitative"
               and r["category"] != "direction" else None)
        res.append({"question_id": r["question_id"], "image": r["frame"], "type": r["category"], "category": r["category"],
                    "qtype": r["type"], "dataset": r["dataset"], "split": r["split"], "gt": r["gt"], "pred": pred,
                    "correct": bool(ok), "abs_rel": rel, "raw": raw,
                    "truncated": o.outputs[0].finish_reason == "length"})
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for x in res:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    s = summary(res)
    print(f"model={os.path.basename(args.model)} measurements={bool(args.depth_cache)} n={len(res)} "
          f"unparsed={sum(x['pred'] is None for x in res)} truncated={sum(x['truncated'] for x in res)}")
    print("  " + "  ".join(f"{k} {v:.1f}" for k, v in s.items()))
    print("DONE")


if __name__ == "__main__":
    main()
