"""Development split of Geo3DVQA: 100 images of the training split (seed 0), and the SVF download list of these images.

Writes DATA/splits/dev_images.txt and DATA/svf_train/list.txt (DATA = $HEIGHTPROG_DATA/geo3dvqa). Image paths in the
training file start with /workspace/GeoNRW/, the path prefix inside the upstream Geo3DVQA files, which is removed.

    python -m geo3dvqa.make_dev_split
"""
import hashlib
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.environ.get("HEIGHTPROG_DATA", os.path.join(ROOT, "data")), "geo3dvqa")
TRAIN = os.path.join(DATA, "qas", "svf_large_answers_train_ft_factory.json")
N_DEV = 100


def main():
    with open(TRAIN, encoding="utf-8") as f:
        tr = json.load(f)
    imgs = sorted({x["images"][0].replace("/workspace/GeoNRW/", "") for x in tr})
    dev = sorted(random.Random(0).sample(imgs, N_DEV))
    os.makedirs(os.path.join(DATA, "splits"), exist_ok=True)
    p = os.path.join(DATA, "splits", "dev_images.txt")
    with open(p, "w", newline="\n") as f:
        f.write("\n".join(dev) + "\n")
    os.makedirs(os.path.join(DATA, "svf_train"), exist_ok=True)
    with open(os.path.join(DATA, "svf_train", "list.txt"), "w", newline="\n") as f:
        f.write("\n".join(i.replace("_rgb.jp2", "_dem_svf_umep.tif") for i in dev) + "\n")
    print(len(imgs), "train images;", len(dev), "dev; md5", hashlib.md5(open(p, "rb").read()).hexdigest())


if __name__ == "__main__":
    main()
