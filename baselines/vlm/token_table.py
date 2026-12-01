"""Token table of the API runs on both AltiBench test sets: input, output and reasoning tokens and output tokens per
question, from the raw API records (<out>.raw: one JSON object per request, with the provider's usage), every request
included.

    python -m baselines.vlm.token_table [results_dir]      (default: $HEIGHTPROG_OUT/vlm)
"""
import json
import os
import sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get("HEIGHTPROG_OUT", "outputs"), "vlm")
N = 1483 + 1406
ROWS = [
    ("Qwen3-VL-32B", "image", "qwen3-vl-32b"),
    ("Qwen3.6-27B", "image", "qwen3.6-27b"),
    ("Qwen3.6-35B-A3B", "image", "qwen3.6-35b-a3b"),
    ("GLM-4.5V", "image", "glm-4.5v"),
    ("GLM-5.3-Flash", "image", "glm-5.3-flash"),
    ("Gemma 4 26B-A4B", "image", "gemma-4-26b-a4b"),
    ("Gemma 4 31B", "image", "gemma-4-31b"),
    ("Nemotron 3.5 Super VL", "image", "nemotron-3.5-super-vl"),
    ("Qwen3.7-Plus", "image", "qwen3.7-plus"),
    ("Gemini 3.8 Flash", "image", "gemini-3.8-flash"),
    ("GPT-6.1 Terra", "image", "gpt-6.1-terra"),
    ("  + heights only", "heights", "gpt-6.1-terra"),
    ("  + height maps", "height_maps", "gpt-6.1-terra"),
    ("  + measurements", "measurements", "gpt-6.1-terra"),
]


def reasoning(u):
    d = u.get("completion_tokens_details") or {}
    return d.get("reasoning_tokens") or u.get("reasoning_tokens") or 0


def main():
    print(f"{'row':24s} {'input':>8s} {'output':>8s} {'reason':>8s} {'out/q':>6s}   calls  questions")
    for name, inp, model in ROWS:
        tin = tout = tre = calls = 0
        qids = set()
        for c in ("ch", "fr"):
            for line in open(os.path.join(D, f"altibench_{c}", f"{model}_{inp}.jsonl.raw"), encoding="utf-8"):
                r = json.loads(line)
                u = r.get("usage") or {}
                tin += u.get("prompt_tokens") or 0
                tout += u.get("completion_tokens") or 0
                tre += reasoning(u)
                calls += 1
                qids.add((c, r.get("question_id")))
        print(f"{name:24s} {tin / 1e6:7.2f}M {tout / 1e6:7.2f}M {tre / 1e6:7.2f}M {tout / N:6.0f}   {calls:5d}  {len(qids)}")


if __name__ == "__main__":
    main()
