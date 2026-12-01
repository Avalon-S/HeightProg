"""VLM baselines through an OpenAI-compatible chat API (urllib only), on AltiBench, Geo3DVQA and SpatialRGPT-Bench.

    python -m baselines.vlm.api_vlm --bench altibench|geo3dvqa|street --input image|measurements|height_maps --model MODEL --base_url URL --key_name ENV_VAR --out out.jsonl [--bank questions.jsonl --tiles TILES] [--measurements F] [--maps_dir D] [--street_bench B --street_images I --depth_cache D] [--max_tokens N] [--extra JSON]

The prompts are those of the local runs, so the rows are comparable:
  altibench, geo3dvqa  the prompt of baselines.vlm.local_vlm (with --input measurements the stored measurement
                       text before the question; with --input height_maps the two images of baselines.vlm.height_maps
                       after the photograph and a short text that names the three images)
  street               the outlined regions and answer-format line of baselines.vlm.street_vlm (with --input
                       measurements the SceneDSL quantities of the same sensor points); --street_bench, --street_images
                       and --depth_cache are the bench file, the images and the Depth Pro points of street.depth_pro
Answers are extracted and judged with the same code (baselines.vlm.local_vlm.extract and the official judge on
Geo3DVQA, baselines.vlm.street_vlm.extract and street.executor.correct at street level; AltiBench answers are
scored by baselines.vlm.summary).
The API key is read from the environment variable named by --key_name. Requests use temperature 0 and switch thinking
off (enable_thinking false) unless --thinking; --openai sends the fields of OpenAI's own API (max_completion_tokens,
no enable_thinking); --extra adds provider fields (reasoning settings, a pinned provider). Every reply is appended to
<out>.raw as it arrives (with the provider's token usage), so an interrupted run resumes without asking again;
--redo_length asks again the replies that hit the token limit. --batch submit / collect uses the provider's batch API
with the same request bodies.
"""
import argparse
import base64
import concurrent.futures as cf
import io
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

from http.client import HTTPException
from PIL import Image


def b64(img, quality=95):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def request_body(args, image_url, text):
    """The chat request, the same for a direct call and for a line of a batch file. image_url may be a list (height maps)."""
    urls = image_url if isinstance(image_url, list) else [image_url]
    body = {"model": args.model, "temperature": 0, "max_tokens": args.max_tokens,
            "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": u}} for u in urls]
                          + [{"type": "text", "text": text}]}]}
    body["enable_thinking"] = bool(args.thinking)
    if getattr(args, "openai", False):
        del body["enable_thinking"]
        body["max_completion_tokens"] = body.pop("max_tokens")
        if getattr(args, "no_temperature", False):
            del body["temperature"]
    if args.extra:
        body.update(json.loads(args.extra))
    return body


def http(args, key, method, path, data=None, ctype="application/json", raw=False):
    req = urllib.request.Request(args.base_url.rstrip("/") + path, data=data, method=method,
                                 headers={"Authorization": "Bearer " + key, "Content-Type": ctype})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                b = r.read()
                return b if raw else json.loads(b.decode())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise SystemExit(f"{method} {path}: http_{e.code} {e.read().decode(errors='replace')[:300]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt == 7:
                raise SystemExit(f"{method} {path}: {e}")
        time.sleep(min(60, 2 ** attempt + 1))


def batch_submit(args, key, todo, batches_path, max_mb=90):
    """Write the outstanding requests as .jsonl parts (custom_id = question id), upload each, start one batch per part."""
    parts, cur, size = [], [], 0
    for qid, _, img_fn, text in todo:
        line = json.dumps({"custom_id": qid, "method": "POST", "url": "/v1/chat/completions",
                           "body": request_body(args, b64(img_fn()), text)}, ensure_ascii=False) + "\n"
        if cur and size + len(line.encode()) > max_mb * 2 ** 20:
            parts.append(cur)
            cur, size = [], 0
        cur.append(line)
        size += len(line.encode())
    if cur:
        parts.append(cur)
    ids = json.load(open(batches_path)) if os.path.exists(batches_path) else []
    for k, lines in enumerate(parts):
        bnd = "----hpbatch%d" % int(time.time() * 1000)
        head = (f'--{bnd}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nbatch\r\n'
                f'--{bnd}\r\nContent-Disposition: form-data; name="file"; filename="part{k}.jsonl"\r\n'
                'Content-Type: application/jsonl\r\n\r\n')
        body = head.encode() + "".join(lines).encode() + f"\r\n--{bnd}--\r\n".encode()
        f = http(args, key, "POST", "/files", body, "multipart/form-data; boundary=" + bnd)
        fid = f.get("id") or (f.get("data") or {}).get("id")
        b = http(args, key, "POST", "/batches", json.dumps({"input_file_id": fid, "endpoint": "/v1/chat/completions",
                                                            "completion_window": "24h"}).encode())
        ids.append(b["id"])
        print(f"part {k}: {len(lines)} requests, file {fid}, batch {b['id']} {b.get('status')}", flush=True)
        json.dump(ids, open(batches_path, "w"))


def batch_collect(args, key, batches_path, raw_path):
    """Append the answers of ended batches to the .raw cache; True once every batch has ended."""
    seen = set()
    if os.path.exists(raw_path):
        seen = {json.loads(l)["question_id"] for l in open(raw_path, encoding="utf-8") if l.strip()}
    ended = True
    for bid in json.load(open(batches_path)):
        b = http(args, key, "GET", "/batches/" + bid)
        st = b.get("status")
        print(f"batch {bid}: {st} {b.get('request_counts')}", flush=True)
        if st not in ("completed", "expired", "failed", "cancelled"):
            ended = False
            continue
        for fk in ("output_file_id", "error_file_id"):
            if not b.get(fk):
                continue
            txt = http(args, key, "GET", f"/files/{b[fk]}/content", raw=True).decode()
            with open(raw_path, "a", encoding="utf-8") as f:
                for l in filter(str.strip, txt.splitlines()):
                    x = json.loads(l)
                    qid, resp = x["custom_id"], x.get("response") or {}
                    if qid in seen:
                        continue
                    d = resp.get("body") or {}
                    if resp.get("status_code") == 200 and d.get("choices"):
                        ch = d["choices"][0]
                        res = {"raw": ch["message"].get("content") or "", "finish": ch.get("finish_reason"),
                               "usage": d.get("usage", {})}
                    else:
                        res = {"raw": "", "finish": "failed", "error": json.dumps(x.get("error") or d)[:300], "usage": {}}
                    res["question_id"], res["batch"] = qid, bid
                    f.write(json.dumps(res, ensure_ascii=False) + "\n")
                    seen.add(qid)
    return ended


def call(args, key, image_url, text):
    t_start = time.time()
    body = request_body(args, image_url, text)
    req = urllib.request.Request(args.base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    last = ""
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=args.timeout) as r:
                d = json.loads(r.read().decode())
            if not d.get("choices"):
                last = "no choices: " + json.dumps(d.get("error") or d)[:200]
                time.sleep(min(60, 2 ** attempt + 1))
                continue
            ch = d["choices"][0]
            return {"raw": ch["message"].get("content") or "", "finish": ch.get("finish_reason"), "usage": d.get("usage", {}),
                    "latency_s": round(time.time() - t_start, 2)}
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503, 504):
                last = f"http_{e.code}: {msg}"
                time.sleep(min(60, 2 ** attempt + 1))
                continue
            return {"raw": "", "finish": f"http_{e.code}", "error": msg, "usage": {}}
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError, HTTPException,
                OSError) as e:
            time.sleep(min(60, 2 ** attempt + 1))
            last = str(e)[:200]
    return {"raw": "", "finish": "failed", "error": last, "usage": {}}


MAPS_DESC = ("Image 2 - Predicted height of objects (buildings, trees) above the ground, for the same area in the same "
             "orientation and extent as Image 1, with a colour bar in metres.\n"
             "Image 3 - Ground elevation above sea level from a global 30 m elevation model, for the same area, with a "
             "colour bar in metres.")


def build(args):
    """[(question_id, row, image_fn, text)] in the prompt format of the local runs."""
    items = []
    if args.bench in ("geo3dvqa", "altibench"):
        from geo3dvqa import data as A
        from baselines.vlm import local_vlm as V
        if args.bench == "altibench":
            from heightprog.bank_io import bank_rows
            rows = bank_rows(args.bank)
        else:
            cats = set(args.cats.split(","))
            rows = [r for r in A.load_rows("test") if r["category"] in cats]
        measurements = {}
        if args.input == "measurements":
            measurements = {x["question_id"]: x["facts"] for x in map(json.loads, filter(str.strip, open(args.measurements, encoding="utf-8")))}
        for r in rows:
            q = r["text"].replace(V.FT_SUFFIX, "")
            if args.input == "measurements":
                q = measurements[r["question_id"]] + "\n" + q
            path = os.path.join(args.tiles, r["image"])
            desc = f"Image 1 - {V.DESC}\n{MAPS_DESC}" if args.input == "height_maps" else V.DESC
            items.append((r["question_id"], r, (lambda p=path: Image.open(p)), f"{desc}\n\n**Question:** {q}\n\n{V.TAIL}"))
    else:
        from baselines.vlm import street_vlm as G
        rows = [json.loads(l) for l in open(args.street_bench, encoding="utf-8") if l.strip()]
        rows = [r for r in rows if r["split"] == args.split]
        for r in rows:
            q = r["text"]
            if args.input == "measurements":
                q = G.measurements(r, args.depth_cache) + "\n" + q
            text = ("The regions in the image are outlined and labelled: Region [0] in red, Region [1] in blue.\n"
                    f"Question: {q}\n{G.tail(r)}")
            path = os.path.join(args.street_images, r["question_id"] + ".png")
            items.append((r["question_id"], r, (lambda p=path, rl=r["rle"]: G.marked(p, rl)), text))
    return items[:args.limit] if args.limit else items


def score(args, items, got):
    out = []
    if args.bench in ("geo3dvqa", "altibench"):
        from baselines.vlm import local_vlm as V
        if args.bench == "geo3dvqa":
            from geo3dvqa import official_scorer as S
            from baselines.vlm.geo3dvqa_rescore import lenient
        for qid, r, _, _ in items:
            g = got[qid]
            pred = V.extract(g["raw"])
            row = {"question_id": qid, "category": r["category"], "image": r["image"], "raw": g["raw"], "pred": pred,
                   "answer": r["answer"], "finish": g["finish"]}
            if args.bench == "geo3dvqa":
                row["correct"], row["format_error"] = S.score_one(r, pred)
                row["correct_lenient"] = S.score_one(r, lenient(pred))[0]
            out.append(row)
    else:
        from baselines.vlm import street_vlm as G
        from street.executor import correct
        for qid, r, _, _ in items:
            g = got[qid]
            pred = G.extract(r, g["raw"])
            rel = (abs(pred - r["gt"]) / r["gt"] if isinstance(pred, float) and r["type"] == "quantitative"
                   and r["category"] != "direction" else None)
            out.append({"question_id": qid, "image": r["frame"], "type": r["category"], "category": r["category"],
                        "qtype": r["type"], "dataset": r["dataset"], "split": r["split"], "gt": r["gt"], "pred": pred,
                        "correct": bool(correct(r["category"], r["type"], r["gt"], pred)), "abs_rel": rel,
                        "raw": g["raw"], "finish": g["finish"]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True, choices=("geo3dvqa", "altibench", "street"))
    ap.add_argument("--input", default="image", choices=("image", "measurements", "height_maps"), help="height_maps: photograph + height-map images")
    ap.add_argument("--maps_dir", default="", help="height_maps: baselines.vlm.height_maps output (<stem>_objh.jpg, <stem>_ground.jpg)")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base_url", default="https://dashscope.aliyuncs.com/compatible-mode/v1")
    ap.add_argument("--key_name", default="DASHSCOPE_API_KEY")
    ap.add_argument("--thinking", action="store_true", help="default off (enable_thinking=false)")
    ap.add_argument("--max_tokens", type=int, default=1024)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rpm", type=float, default=0, help="client-side cap on request starts per minute (0 = none)")
    ap.add_argument("--redo_length", action="store_true", help="re-ask cached answers that were cut by max_tokens")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--timeout", type=float, default=180, help="seconds per request; thinking runs need more")
    ap.add_argument("--openai", action="store_true", help="OpenAI's own endpoint: no enable_thinking, max_completion_tokens")
    ap.add_argument("--no_temperature", action="store_true", help="with --openai: omit temperature if the model rejects 0")
    ap.add_argument("--extra", default="", help='JSON merged into the request body, e.g. {"thinking_budget": 1}')
    ap.add_argument("--batch", default="", choices=("", "submit", "collect"),
                    help="provider batch API (about half price): submit the outstanding requests; later collect them "
                         "into the same .raw cache and score. Batch ids are kept in <out>.batches.json")
    ap.add_argument("--bank", default="")
    ap.add_argument("--measurements", default="")
    ap.add_argument("--tiles", default="")
    ap.add_argument("--cats", default="hard_pixel,sun_exposure,hard_ranking,regional_svf_variability,height_average,"
                                      "highest_region,land_use,landcover_type,sky_visibility,openness_assessment,"
                                      "urban_density,visibility_range")
    ap.add_argument("--street_bench", default="")
    ap.add_argument("--street_images", default="")
    ap.add_argument("--depth_cache", default="")
    ap.add_argument("--split", default="test")
    args = ap.parse_args()
    key = os.environ[args.key_name]
    items = build(args)
    raw_path = args.out + ".raw"
    got = {}
    if os.path.exists(raw_path):
        for x in map(json.loads, filter(str.strip, open(raw_path, encoding="utf-8"))):
            if x.get("finish") not in ("failed",) and not str(x.get("finish", "")).startswith("http_"):
                got[x["question_id"]] = x
            elif x["question_id"] in got:
                pass
        if args.redo_length:
            got = {q: x for q, x in got.items() if x.get("finish") != "length"}
    todo = [it for it in items if it[0] not in got]
    print(f"model={args.model} bench={args.bench} input={args.input} items={len(items)} cached={len(got)} todo={len(todo)}", flush=True)
    if args.batch == "submit":
        if todo:
            batch_submit(args, key, todo, args.out + ".batches.json")
        print("batches submitted")
        return
    if args.batch == "collect":
        if not batch_collect(args, key, args.out + ".batches.json", raw_path):
            print("batches pending")
            return
        got = {}
        for x in map(json.loads, filter(str.strip, open(raw_path, encoding="utf-8"))):
            ok = x.get("finish") not in ("failed",) and not str(x.get("finish", "")).startswith("http_")
            if ok or x["question_id"] not in got:
                got[x["question_id"]] = x
        for it in items:
            got.setdefault(it[0], {"raw": "", "finish": "missing", "usage": {}})
        todo = []
    lock, t0, done = threading.Lock(), time.time(), [0]
    enc, enc_lock = {}, threading.Lock()

    def image_url(it):
        if args.bench == "street":
            return b64(it[2]())
        with enc_lock:
            if it[1]["image"] not in enc:
                enc[it[1]["image"]] = b64(it[2]())
                if args.input == "height_maps":
                    stem = os.path.join(args.maps_dir, it[1]["image"].replace("_rgb.jp2", ""))
                    enc[it[1]["image"]] = [enc[it[1]["image"]]] + [
                        "data:image/jpeg;base64," + base64.b64encode(open(stem + sfx, "rb").read()).decode()
                        for sfx in ("_objh.jpg", "_ground.jpg")]
            return enc[it[1]["image"]]
    pace, nxt = threading.Lock(), [time.time()]

    def wait_turn():
        if not args.rpm:
            return
        with pace:
            now = time.time()
            start = max(now, nxt[0])
            nxt[0] = start + 60.0 / args.rpm
        time.sleep(max(0.0, start - now))

    def work(it):
        qid, _, img_fn, text = it
        wait_turn()
        res = call(args, key, image_url(it), text)
        res["question_id"] = qid
        with lock:
            with open(raw_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            got[qid] = res
            done[0] += 1
            if done[0] % 100 == 0:
                print(f"{time.strftime('%H:%M:%S')} {done[0]}/{len(todo)} ({time.time() - t0:.0f} s)", flush=True)

    with cf.ThreadPoolExecutor(args.workers) as ex:
        list(ex.map(work, todo))
    missing = [it[0] for it in items if it[0] not in got or not got[it[0]].get("raw")]
    rows = score(args, items, got)
    with open(args.out, "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    tok_in = sum(got[q].get("usage", {}).get("prompt_tokens", 0) for q in got)
    tok_out = sum(got[q].get("usage", {}).get("completion_tokens", 0) for q in got)
    trunc = sum(got[q].get("finish") == "length" for q in got)
    print(f"done: {len(rows)} rows, empty or failed {len(missing)}, truncated {trunc}, tokens in {tok_in} out {tok_out}")
    if args.bench != "altibench":
        acc = 100 * sum(x["correct"] for x in rows) / max(len(rows), 1)
        print(f"accuracy {acc:.2f}" + (f", lenient {100 * sum(x['correct_lenient'] for x in rows) / len(rows):.2f}"
                                       if args.bench == "geo3dvqa" else ""))
    print("DONE")


if __name__ == "__main__":
    main()
