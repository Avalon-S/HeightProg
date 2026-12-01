"""GeoChat-7B answers the image-only AltiBench prompts of baselines.vlm.rs_vlms.prompts, following its official
VQA script (geochat/eval/batch_geochat_vqa.py: llava_v1 template, image token before the text, CLIP preprocessing at
504 px, greedy decoding), batch size 1 and at most 1,024 new tokens.

    python geochat.py --prompts prompts.jsonl --images TILES --out replies.jsonl [--model M] [--limit N]     (GeoChat environment)

Resumes from an existing --out file.
"""
import argparse
import json
import os

import torch
from PIL import Image
from geochat.constants import IMAGE_TOKEN_INDEX, DEFAULT_IMAGE_TOKEN, DEFAULT_IM_START_TOKEN, DEFAULT_IM_END_TOKEN
from geochat.conversation import conv_templates, SeparatorStyle
from geochat.model.builder import load_pretrained_model
from geochat.utils import disable_torch_init
from geochat.mm_utils import tokenizer_image_token, get_model_name_from_path, KeywordsStoppingCriteria

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="MBZUAI/geochat-7B")
ap.add_argument("--prompts", required=True)
ap.add_argument("--images", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--limit", type=int, default=0)
args = ap.parse_args()
disable_torch_init()
tok, model, proc, _ = load_pretrained_model(args.model, None, get_model_name_from_path(args.model))
qs = [json.loads(l) for l in open(args.prompts, encoding="utf-8")]
qs = qs[:args.limit] if args.limit else qs
done = {json.loads(l)["question_id"] for l in open(args.out, encoding="utf-8")} if os.path.exists(args.out) else set()
with open(args.out, "a", encoding="utf-8") as f:
    for q in qs:
        if q["question_id"] in done:
            continue
        text = q["text"]
        text = (DEFAULT_IM_START_TOKEN + DEFAULT_IMAGE_TOKEN + DEFAULT_IM_END_TOKEN if model.config.mm_use_im_start_end
                else DEFAULT_IMAGE_TOKEN) + "\n" + text
        conv = conv_templates["llava_v1"].copy()
        conv.append_message(conv.roles[0], text)
        conv.append_message(conv.roles[1], None)
        ids = tokenizer_image_token(conv.get_prompt(), tok, IMAGE_TOKEN_INDEX, return_tensors="pt").unsqueeze(0).cuda()
        img = Image.open(os.path.join(args.images, q["image"])).convert("RGB")
        px = proc.preprocess([img], crop_size={"height": 504, "width": 504}, size={"shortest_edge": 504},
                             return_tensors="pt")["pixel_values"]
        stop = conv.sep if conv.sep_style != SeparatorStyle.TWO else conv.sep2
        with torch.inference_mode():
            out = model.generate(ids, images=px.half().cuda(), do_sample=False, num_beams=1, max_new_tokens=1024,
                                 use_cache=True, stopping_criteria=[KeywordsStoppingCriteria([stop], tok, ids)])
        n_new = out.shape[1] - ids.shape[1]
        raw = tok.batch_decode(out[:, ids.shape[1]:], skip_special_tokens=True)[0].strip()
        if raw.endswith(stop):
            raw = raw[:-len(stop)].strip()
        f.write(json.dumps({"question_id": q["question_id"], "raw": raw, "finish": "length" if n_new >= 1024 else "stop"},
                           ensure_ascii=False) + "\n")
        f.flush()
print("DONE")
