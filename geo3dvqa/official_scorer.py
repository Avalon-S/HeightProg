"""Official Geo3DVQA short-answer scoring, per question.

Imports judge_correct and normalize_answer from inference/calc_acc_res.py of the Geo3DVQA repository (commit
a574ce5), unchanged; GEO3DVQA_REPO points at the clone. That file imports three helper modules that are not in the
repository (prediction_scanner, csv_writer, category_mappings); only its CSV aggregation uses them, so they are stubbed
before the import. score_one() reproduces the per-question logic of calculate_category_accuracy_from_files():
normalisation, the "too long" format error rule and judge_correct().

Paths: DATA = $HEIGHTPROG_DATA/geo3dvqa (qas/, svf_test/, svf_train/, splits/), OUT = $HEIGHTPROG_OUT.
"""
import json
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.environ.get("HEIGHTPROG_DATA", os.path.join(ROOT, "data")), "geo3dvqa")
OUT = os.environ.get("HEIGHTPROG_OUT", os.path.join(ROOT, "outputs"))
OFFICIAL_DIR = os.path.join(os.environ.get("GEO3DVQA_REPO", os.path.join(ROOT, "Geo3DVQA")), "inference")

for _name in ("prediction_scanner", "csv_writer", "category_mappings"):
    if _name not in sys.modules:
        _m = types.ModuleType(_name)
        _m.list_jsonl_files = lambda *a, **k: []
        _m.append_rows_csv = lambda *a, **k: None
        _m.build_csv_fieldnames_with_subcategories = lambda: []
        _m.get_major_to_subcategories = lambda: {}
        sys.modules[_name] = _m
_official = None


def _load_official():
    global _official
    if _official is None:
        sys.path.insert(0, OFFICIAL_DIR)
        import calc_acc_res
        _official = calc_acc_res
    return _official


TEST_FILE = os.path.join(DATA, "qas", "svf_short-qas_answers_test.jsonl")
HEIGHT_CATS = ("height_average", "highest_region")


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def load_test():
    return load_jsonl(TEST_FILE)


def score_one(gt_row, pred_answer):
    """Return (correct: bool, format_error: bool) exactly as the official loop."""
    correct_answer = str(gt_row["answer"]).strip()
    pred_answer = "" if pred_answer is None else str(pred_answer).strip()
    ans_norm = _load_official().normalize_answer(correct_answer)
    pred_norm = _load_official().normalize_answer(pred_answer)
    try:
        if len(pred_norm) <= 0 or len(pred_norm) - len(ans_norm) > 40:
            raise ValueError("pred_norm is too long")
        ok = _load_official().judge_correct(pred_norm, ans_norm, gt_row["category"],
                                     gt_row.get("text", ""), correct_answer, pred_answer)
        return bool(ok), False
    except (ValueError, TypeError):
        return False, True


def major_category(cat):
    return _load_official().get_major_category(cat)
