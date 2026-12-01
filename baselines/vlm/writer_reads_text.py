"""HeightProg's writer model (Qwen3-4B-Instruct-2507) answers AltiBench questions from the measurement text alone,
without the image and without a program.

    python -m baselines.vlm.writer_reads_text --bank questions.jsonl --measurements measurements.jsonl --out out.jsonl [--max_tokens 4096]

Matched to the VLM readers: the same measurement file, the text placed before the question, the same instruction,
answer tag and extraction. Without an image the image description line is dropped and "the provided image(s)" reads
"the provided measurements". Decoding follows the writer (vLLM, temperature 0, seed 0, context 8,192). Scoring as for
every baseline (baselines.vlm.summary).
"""
import argparse
import json
import os
import re
import time

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
TAIL = ("Please analyze the provided measurements and answer the question. After your analysis, provide your final "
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", required=True)
    ap.add_argument("--measurements", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--max_tokens", type=int, default=1024)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(args.bank, encoding="utf-8") if l.strip()]
    measurements = {r["question_id"]: r["facts"] for r in map(json.loads, filter(str.strip, open(args.measurements, encoding="utf-8")))}
    assert {r["question_id"] for r in rows} <= set(measurements), "measurement file does not cover the question file"
    rows.sort(key=lambda r: r["question_id"])
    if args.limit:
        rows = rows[:args.limit]

    from vllm import LLM, SamplingParams
    llm = LLM(model=args.model, max_model_len=8192, gpu_memory_utilization=0.85, seed=0)
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)
    convs = []
    for r in rows:
        q = measurements[r["question_id"]] + "\n" + r["text"].replace(FT_SUFFIX, "")
        convs.append([{"role": "user", "content": f"**Question:** {q}\n\n{TAIL}"}])
    t0 = time.time()
    outs = llm.chat(convs, sp, use_tqdm=False)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for r, o in zip(rows, outs):
            raw = o.outputs[0].text
            f.write(json.dumps({"question_id": r["question_id"], "category": r["type"], "image": r["image"],
                                "raw": raw, "pred": extract(raw), "n_tokens": len(o.outputs[0].token_ids),
                                "n_prompt_tokens": len(o.prompt_token_ids), "finish": o.outputs[0].finish_reason},
                               ensure_ascii=False) + "\n")
    n_len = sum(o.outputs[0].finish_reason == "length" for o in outs)
    n_tag = sum(bool(ANS.search(o.outputs[0].text)) for o in outs)
    print(f"model={os.path.basename(args.model)} n={len(rows)} max_tokens={args.max_tokens} truncated={n_len} "
          f"with_tag={n_tag} prompt_tokens={sum(len(o.prompt_token_ids) for o in outs)} "
          f"output_tokens={sum(len(o.outputs[0].token_ids) for o in outs)} seconds={time.time() - t0:.0f}")
    print("DONE")


if __name__ == "__main__":
    main()
