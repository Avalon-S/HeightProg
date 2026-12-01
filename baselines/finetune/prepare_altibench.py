"""The AltiBench-CH training questions as a LLaMA-Factory sharegpt file in the training format of the Geo3DVQA release.

    python -m baselines.finetune.prepare_altibench train_ch.jsonl TILES_TRAIN OUT_DIR

User turn: "<image>" + a line break + the question + the training suffix of Geo3DVQA (local_vlm.FT_SUFFIX, copied here
so that the script runs in the training environment); assistant turn: "<category>TYPE</category> ANSWER", the layout
of the released Geo3DVQA training file, with the question type as the category and the reference answer string.
Writes OUT_DIR/altibench_train.json and OUT_DIR/dataset_info.json.
"""
import json
import os
import sys

FT_SUFFIX = ("\nPlease first state the category in the format <category> </category> and then provide only "
             "the short answer to the question, without explanation.")

bank, root, out = sys.argv[1:4]
rows = [json.loads(l) for l in open(bank, encoding="utf-8") if l.strip()]
items, missing = [], set()
for r in rows:
    img = os.path.join(root, r["image"])
    if not os.path.exists(img):
        missing.add(img)
    items.append({"messages": [{"role": "user", "content": "<image>\n" + r["text"] + FT_SUFFIX},
                               {"role": "assistant", "content": f"<category>{r['type']}</category> {r['answer']}"}],
                  "images": [img]})
os.makedirs(out, exist_ok=True)
json.dump(items, open(os.path.join(out, "altibench_train.json"), "w", encoding="utf-8"), ensure_ascii=False)
info = {"altibench_train": {"file_name": "altibench_train.json", "formatting": "sharegpt",
                            "columns": {"messages": "messages", "images": "images"},
                            "tags": {"role_tag": "role", "content_tag": "content", "user_tag": "user",
                                     "assistant_tag": "assistant"}}}
json.dump(info, open(os.path.join(out, "dataset_info.json"), "w"), indent=1)
print(len(items), "items,", len({r["image"] for r in rows}), "tiles, missing images:", len(missing))
