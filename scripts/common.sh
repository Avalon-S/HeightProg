# Shared settings of the runners in scripts/ (sourced, not run). Everything comes from the environment:
#   HEIGHTPROG_DATA        data root: altibench/, geo3dvqa/, geonrw/, spatialrgpt/ (see README)
#   HEIGHTPROG_OUT         output root; every runner writes below it
#   HEIGHTPROG_WEIGHTS     model weights: altimap-height/, RS3DAda_vitl_DPT_height.pth, hrch/
#   HEIGHTPROG_PYTHON      interpreter of the main environment (default: python)
#   HEIGHTPROG_LLM_PYTHON  interpreter of the vLLM environment (default: HEIGHTPROG_PYTHON)
#   HEIGHTPROG_WRITER      writer model (default: Qwen/Qwen3-4B-Instruct-2507, a Hugging Face id or a local folder)
#   SYNRS3D_REPO           clone of the SynRS3D repository (model code of AltiMap and RS3DAda)
#   HRCH_REPO              clone of the HighResCanopyHeight repository (estimator testbed only)
#   GEO3DVQA_REPO          clone of the Geo3DVQA repository (official scorer)
set -euo pipefail
: "${HEIGHTPROG_DATA:?set HEIGHTPROG_DATA}"
: "${HEIGHTPROG_OUT:?set HEIGHTPROG_OUT}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"
export HEIGHTPROG_DATA HEIGHTPROG_OUT
PY="${HEIGHTPROG_PYTHON:-python}"
LLM_PY="${HEIGHTPROG_LLM_PYTHON:-$PY}"
WRITER="${HEIGHTPROG_WRITER:-Qwen/Qwen3-4B-Instruct-2507}"

W="${HEIGHTPROG_WEIGHTS:-$HEIGHTPROG_DATA/weights}"
SYNRS3D="${SYNRS3D_REPO:-$W/SynRS3D}"
ALTIMAP_V2="$W/altimap-height/v2/best.pth"
ALTIMAP_V1="$W/altimap-height/best.pth"
RS3DADA="$W/RS3DAda_vitl_DPT_height.pth"
HRCH="${HRCH_REPO:-$W/HighResCanopyHeight}"
HRCH_WEIGHTS="$W/hrch"

ALTIBENCH="${ALTIBENCH:-$HEIGHTPROG_DATA/altibench}"
Q="$ALTIBENCH/questions"
RASTERS="${ALTIBENCH_RASTERS:-$ALTIBENCH/rasters}"
GEONRW="${GEONRW:-$HEIGHTPROG_DATA/geonrw}"
G3D="$HEIGHTPROG_DATA/geo3dvqa"

O="$HEIGHTPROG_OUT"
PERC="$O/perception"
GLO30="$O/glo30"
GROUND=(--dem_dir "$GLO30" --dem_beta 1)
mkdir -p "$O"

# question file and tile folder of a set: ch, fr (test), ch_dev, fr_dev
bank_of() { case "$1" in ch) echo "$Q/test_ch.jsonl" ;; fr) echo "$Q/test_fr.jsonl" ;;
                         ch_dev) echo "$Q/dev_ch.jsonl" ;; fr_dev) echo "$Q/dev_fr.jsonl" ;; esac; }
tiles_of() { case "$1" in ch) echo "$RASTERS/test_ch" ;; fr) echo "$RASTERS/test_fr" ;;
                          ch_dev) echo "$RASTERS/dev_ch" ;; fr_dev) echo "$RASTERS/dev_fr" ;; esac; }

# predicted layers of a set (scripts/perceive_altibench.sh, scripts/perceive_geo3dvqa.sh)
predicted() { PRED=(--svf_dir "$PERC/$1/svf" --height_dir "$PERC/$1/height" --seg_dir "$PERC/$1/seg"); }

# tile list (<area>/<x>_<y>_dem.tif lines) and manifest of a set, written to $O/lists/<set>/ from its tile folder
lists_of() {
  local d="$O/lists/$1"
  if [ ! -s "$d/list.txt" ]; then
    mkdir -p "$d"
    "$PY" - "$(tiles_of "$1")" "$d" <<'EOF'
import glob, json, os, sys
t, d = sys.argv[1:]
stems = sorted(os.path.relpath(p, t).replace(os.sep, "/")[:-len("_dem.tif")]
               for p in glob.glob(os.path.join(t, "*", "*_dem.tif")))
stems = [s for s in stems if not s.startswith("svf/")]
with open(os.path.join(d, "list.txt"), "w", newline="\n") as f:
    f.write("".join(s + "_dem.tif\n" for s in stems))
with open(os.path.join(d, "manifest.jsonl"), "w", newline="\n") as f:
    for s in stems:
        area, xy = s.split("/")
        f.write(json.dumps({"area": area, "cell": xy.replace("_", "-"), "kept": True}) + "\n")
EOF
  fi
  echo "$d"
}

stamp() { echo "== $1 $(date +%H:%M:%S)"; }
