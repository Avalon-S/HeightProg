"""The released Geo3DVQA training files for LLaMA-Factory, with the image paths pointed at the local GeoNRW copy; nothing
else changes.

    python -m baselines.finetune.prepare_geo3dvqa QAS_DIR GEONRW OUT_DIR

QAS_DIR holds svf_large_answers_train_ft_factory.json (the short-answer training questions) and
free_qas_train_1000q_gpt_4_1_mini_factory.json (the free-form questions) of the Hugging Face dataset mt129/Geo3DVQA.
Writes OUT_DIR/geo3dvqa_short.json, OUT_DIR/geo3dvqa_free.json and OUT_DIR/dataset_info.json, and prints the number of
items and of missing images per file.
"""
import json
import os
import sys

QAS, GEONRW, OUT_DIR = sys.argv[1:4]
SRC = {"geo3dvqa_short": os.path.join(QAS, "svf_large_answers_train_ft_factory.json"),
       "geo3dvqa_free": os.path.join(QAS, "free_qas_train_1000q_gpt_4_1_mini_factory.json")}
os.makedirs(OUT_DIR, exist_ok=True)
info = {}
for name, path in SRC.items():
    d = json.load(open(path, encoding="utf-8"))
    for x in d:
        x["images"] = [p.replace("/workspace/GeoNRW/", GEONRW.rstrip("/") + "/") for p in x["images"]]
    missing = sorted({p for x in d for p in x["images"] if not os.path.exists(p)})
    out = os.path.join(OUT_DIR, f"{name}.json")
    json.dump(d, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    info[name] = {"file_name": f"{name}.json", "formatting": "sharegpt", "columns": {"messages": "messages", "images": "images"},
                  "tags": {"role_tag": "role", "content_tag": "content", "user_tag": "user", "assistant_tag": "assistant"}}
    print(name, len(d), "items, missing images:", len(missing), missing[:3])
json.dump(info, open(os.path.join(OUT_DIR, "dataset_info.json"), "w"), indent=1)
