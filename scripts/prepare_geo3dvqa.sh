#!/usr/bin/env bash
# Geo3DVQA inputs: the development split, the list of test images and the released SVF maps of both.
# Expects $HEIGHTPROG_DATA/geo3dvqa/qas/{svf_short-qas_answers_test.jsonl,svf_large_answers_train_ft_factory.json}
# (Hugging Face mt129/Geo3DVQA) and GeoNRW in $HEIGHTPROG_DATA/geonrw (geo3dvqa/download_geonrw.sh).
source "$(dirname "$0")/common.sh"
"$PY" -m geo3dvqa.make_dev_split
mkdir -p "$G3D/svf_test"
"$PY" - "$G3D" <<'PYEOF'
import json, os, sys
d = sys.argv[1]
imgs = sorted({json.loads(l)["image"] for l in open(os.path.join(d, "qas", "svf_short-qas_answers_test.jsonl"),
                                                      encoding="utf-8") if l.strip()})
with open(os.path.join(d, "svf_test", "list.txt"), "w", newline="\n") as f:
    f.write("\n".join(i.replace("_rgb.jp2", "_dem_svf_umep.tif") for i in imgs) + "\n")
print(len(imgs), "test images")
PYEOF
"$PY" -m geo3dvqa.download_svf | tail -n 1
"$PY" -m geo3dvqa.download_svf train | tail -n 1
