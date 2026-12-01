"""Downloads the released Geo3DVQA SVF maps (UMEP, computed from the reference surface model), with retries.

    python -m geo3dvqa.download_svf          # test images: DATA/svf_test/list.txt
    python -m geo3dvqa.download_svf train    # development images: DATA/svf_train/list.txt

DATA = $HEIGHTPROG_DATA/geo3dvqa.
"""
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = sys.argv[1] if len(sys.argv) > 1 else "test"
DST = os.path.join(os.environ.get("HEIGHTPROG_DATA", os.path.join(ROOT, "data")), "geo3dvqa", f"svf_{SPLIT}")
BASE = f"https://huggingface.co/datasets/mt129/Geo3DVQA/resolve/main/skyview_umep_{SPLIT}/"


def fetch(rel):
    out = os.path.join(DST, rel)
    if os.path.exists(out) and os.path.getsize(out) > 4_000_000:
        return rel, True, 0
    os.makedirs(os.path.dirname(out), exist_ok=True)
    for attempt in range(20):
        try:
            with urllib.request.urlopen(BASE + rel, timeout=120) as r:
                data = r.read()
            if len(data) < 4_000_000:
                raise IOError(f"short read {len(data)}")
            tmp = out + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, out)
            return rel, True, attempt
        except Exception:
            time.sleep(1 + attempt)
    return rel, False, 20


def main():
    with open(os.path.join(DST, "list.txt")) as f:
        rels = [l.strip() for l in f if l.strip()]
    ok = 0
    with ThreadPoolExecutor(4) as ex:
        for i, (rel, good, att) in enumerate(ex.map(fetch, rels), 1):
            ok += good
            if not good:
                print("FAIL", rel, flush=True)
            if i % 25 == 0:
                print(f"{i}/{len(rels)} ok={ok}", flush=True)
    print(f"DONE ok={ok} fail={len(rels) - ok}", flush=True)
    sys.exit(0 if ok == len(rels) else 1)


if __name__ == "__main__":
    main()
