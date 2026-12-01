"""Output tokens per question of the DeepSeek-V4.1-Flash writer in the three program forms (GeoDSL, free Python, step
list), over both AltiBench test sets. A question's tokens are summed over the writer's first attempt and its repair
rounds; the usage files of heightprog.writer_api hold one row per API call.

    python -m baselines.visual_programs.output_tokens [results_dir]      (default: $HEIGHTPROG_OUT)
"""
import json
import os
import sys

R = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("HEIGHTPROG_OUT", "outputs")
N_QUESTIONS = {"ch": 1483, "fr": 1406}
FORMS = {
    "GeoDSL": "ablations/writers/{c}_usage_deepseek-v4.1-flash.jsonl",
    "free Python": "visual_programs/altibench_{c}/vipergpt_deepseek-v4.1-flash_usage.jsonl",
    "step list": "visual_programs/altibench_{c}/visprog_deepseek-v4.1-flash_usage.jsonl",
}


def main():
    for form, pat in FORMS.items():
        tok = calls = 0
        for c in N_QUESTIONS:
            for line in open(os.path.join(R, pat.format(c=c)), encoding="utf-8"):
                u = json.loads(line)
                tok += u["completion_tokens"]
                calls += 1
        n = sum(N_QUESTIONS.values())
        print(f"{form:12s} {tok / n:6.1f} output tokens per question  ({calls} calls for {n} questions)")


if __name__ == "__main__":
    main()
