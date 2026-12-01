"""Program writer behind an OpenAI-compatible chat API, with the prompts of heightprog.writer (writer swaps).

    python -m heightprog.writer_api --api_model Qwen/Qwen3-8B --base_url https://api.siliconflow.cn/v1 --key_name SILICONFLOW_API_KEY [--extra '{"enable_thinking": false}'] [--workers 8] [--usage usage.jsonl] run gen --bank questions.jsonl --out programs.jsonl

A stand-in `vllm` module is registered before heightprog.run starts, so the prompts, repair rounds and extraction are
those of heightprog.writer: each conversation is sent with temperature 0 and the writer's max_tokens, and the reply
text is returned where vLLM would return it. The API key is read from the environment variable named by --key_name.
Per request the prompt and completion tokens and the latency go to --usage. A request that still fails after the
retries stops the run.
"""
import concurrent.futures as cf
import json
import os
import runpy
import sys
import time
import types
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def pop(argv, name, default=None):
    if name not in argv:
        return default
    i = argv.index(name)
    v = argv[i + 1]
    del argv[i:i + 2]
    return v


argv = sys.argv[1:]
API_MODEL = pop(argv, "--api_model")
BASE = pop(argv, "--base_url").rstrip("/")
KEY = os.environ[pop(argv, "--key_name")]
EXTRA = json.loads(pop(argv, "--extra", "{}"))
WORKERS = int(pop(argv, "--workers", "8"))
USAGE = pop(argv, "--usage", "")


class SamplingParams:
    def __init__(self, temperature=0.0, max_tokens=512, **_):
        self.temperature, self.max_tokens = temperature, max_tokens


class _Out:
    def __init__(self, text):
        self.outputs = [types.SimpleNamespace(text=text)]


def _ask(conv, sp):
    body = {"model": API_MODEL, "messages": conv, "temperature": sp.temperature, "max_tokens": sp.max_tokens,
            "stream": False, **EXTRA}
    data = json.dumps(body).encode()
    for attempt in range(40):
        t0 = time.time()
        try:
            req = urllib.request.Request(BASE + "/chat/completions", data=data, method="POST",
                                         headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read())
            u = d.get("usage") or {}
            return d["choices"][0]["message"].get("content") or "", {
                "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                "cached_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens", u.get("prompt_cache_hit_tokens")),
                "latency_s": round(time.time() - t0, 3), "finish": d["choices"][0].get("finish_reason")}
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode(errors="replace")
            if e.code in (400, 401, 404):
                raise SystemExit(f"API error {e.code}: {msg}")
        except Exception:
            pass
        time.sleep(min(60, 2 ** attempt))
    return "", {"failed": True}


class LLM:
    def __init__(self, *a, **k):
        print(f"writer via API: {API_MODEL} at {BASE} extra={EXTRA}", flush=True)

    def chat(self, convs, sp, use_tqdm=False, **_):
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            res = list(ex.map(lambda c: _ask(c, sp), convs))
        if USAGE:
            with open(USAGE, "a", encoding="utf-8") as f:
                for _, u in res:
                    f.write(json.dumps(u) + "\n")
        nf = sum(bool(u.get("failed")) for _, u in res)
        print(f"  api: {len(res)} requests, failed {nf}", flush=True)
        if nf:
            raise SystemExit(f"API failure: {nf} requests failed after retries")
        return [_Out(t) for t, _ in res]


sys.modules["vllm"] = types.SimpleNamespace(LLM=LLM, SamplingParams=SamplingParams)
target = argv[0]
sys.argv = [target + ".py"] + argv[1:]
runpy.run_path(os.path.join(HERE, target + ".py"), run_name="__main__")
