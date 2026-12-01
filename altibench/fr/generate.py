"""AltiBench-FR question generator and reference land cover: altibench.generate and altibench.reference_layers on the
French tiles, with the bridges taken from BD TOPO instead of swissTLM3D.

    python -m altibench.fr.generate gt     --root TILES --phrasings altibench/phrasings.json --out questions.jsonl
    python -m altibench.fr.generate layers --root TILES

The French bridges are rasterised per tile by altibench.fr.topo_layers (<x>_<y>_bridge.npy, same buffer rule).
Everything else (rules, margins, wording, seeds) is the generator as it is; question ids start with fr_.
"""
import os
import sys

import numpy as np

from altibench import generate as G


def main():
    mode, argv = sys.argv[1], sys.argv[2:]
    root = argv[argv.index("--root") + 1]

    def bridge_masks(_tlm, cells):
        return {key: np.load(os.path.join(root, key[0], f"{key[1]}_{key[2]}_bridge.npy")) for key in cells}

    G.bridge_masks = bridge_masks
    G.ID_PREFIX = "fr_"
    if "--tlm" not in argv:
        argv += ["--tlm", "unused"]
    if mode == "gt":
        sys.argv = ["generate.py"] + argv
        G.main()
    elif mode == "layers":
        from altibench import reference_layers as L
        sys.argv = ["reference_layers.py"] + argv
        L.main()
    else:
        raise SystemExit("mode: gt | layers")


if __name__ == "__main__":
    main()
