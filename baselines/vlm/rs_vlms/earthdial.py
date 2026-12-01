"""EarthDial (EarthDial_4B_RGB) answers the image-only AltiBench prompts of baselines.vlm.rs_vlms.prompts,
following its official evaluation (src/earthdial/eval: InternVLChatModel in bfloat16, build_transform at the model's
image size, no dynamic tiling, model.chat, greedy decoding), at most 1,024 new tokens.

    python earthdial.py --prompts prompts.jsonl --images TILES --out replies.jsonl [--model M] [--limit N]     (run from the EarthDial repository)

Resumes from an existing --out file.
"""
import argparse
import json
import os
import sys

sys.path.append("./src")
import torch
from PIL import Image
from transformers import AutoTokenizer
from earthdial.model.internvl_chat import InternVLChatModel
from earthdial.train.dataset import build_transform

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="akshaydudhane/EarthDial_4B_RGB")
ap.add_argument("--prompts", required=True)
ap.add_argument("--images", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--limit", type=int, default=0)
args = ap.parse_args()
tok = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True, use_fast=False)
model = InternVLChatModel.from_pretrained(args.model, low_cpu_mem_usage=True, torch_dtype=torch.bfloat16).cuda().eval()
size = model.config.force_image_size or model.config.vision_config.image_size
tf = build_transform(is_train=False, input_size=size)
gen = dict(num_beams=1, max_new_tokens=1024, min_new_tokens=1, do_sample=False)
qs = [json.loads(l) for l in open(args.prompts, encoding="utf-8")]
qs = qs[:args.limit] if args.limit else qs
done = {json.loads(l)["question_id"] for l in open(args.out, encoding="utf-8")} if os.path.exists(args.out) else set()
with open(args.out, "a", encoding="utf-8") as f:
    for q in qs:
        if q["question_id"] in done:
            continue
        img = Image.open(os.path.join(args.images, q["image"])).convert("RGB")
        px = torch.stack([tf(img)]).to(torch.bfloat16).cuda()
        with torch.inference_mode():
            raw = model.chat(tokenizer=tok, pixel_values=px, question=q["text"], generation_config=gen, verbose=False)
        f.write(json.dumps({"question_id": q["question_id"], "raw": raw}, ensure_ascii=False) + "\n")
        f.flush()
print("DONE")
