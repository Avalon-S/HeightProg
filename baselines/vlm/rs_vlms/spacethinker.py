"""SpaceThinker (SpaceThinker-Qwen2.5VL-3B) answers the image-only AltiBench prompts of baselines.vlm.rs_vlms.prompts
(transformers Qwen2_5_VLForConditionalGeneration, the model's chat template, default image processor, greedy decoding,
at most 1,024 new tokens).

    python spacethinker.py --prompts prompts.jsonl --images TILES --out replies.jsonl [--model M] [--limit N]

Resumes from an existing --out file.
"""
import argparse
import json
import os

import torch
from PIL import Image
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="remyxai/SpaceThinker-Qwen2.5VL-3B")
ap.add_argument("--prompts", required=True)
ap.add_argument("--images", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--limit", type=int, default=0)
args = ap.parse_args()
model = Qwen2_5_VLForConditionalGeneration.from_pretrained(args.model, torch_dtype=torch.bfloat16).cuda().eval()
proc = AutoProcessor.from_pretrained(args.model)
qs = [json.loads(l) for l in open(args.prompts, encoding="utf-8")]
qs = qs[:args.limit] if args.limit else qs
done = {json.loads(l)["question_id"] for l in open(args.out, encoding="utf-8")} if os.path.exists(args.out) else set()
with open(args.out, "a", encoding="utf-8") as f:
    for q in qs:
        if q["question_id"] in done:
            continue
        img = Image.open(os.path.join(args.images, q["image"])).convert("RGB")
        msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q["text"]}]}]
        text = proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        inp = proc(text=[text], images=[img], return_tensors="pt").to("cuda")
        with torch.inference_mode():
            out = model.generate(**inp, do_sample=False, max_new_tokens=1024)
        new = out[0, inp["input_ids"].shape[1]:]
        raw = proc.decode(new, skip_special_tokens=True).strip()
        f.write(json.dumps({"question_id": q["question_id"], "raw": raw, "finish": "length" if len(new) >= 1024 else "stop"},
                           ensure_ascii=False) + "\n")
        f.flush()
print("DONE")
