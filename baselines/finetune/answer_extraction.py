"""Answer extraction for the baselines, applied to the stored replies before baselines.finetune.option_letters.

The first extraction (in baselines.finetune.local_vlm and the other runners) takes the text inside a well-formed
<final short answer>...</final short answer> pair and otherwise falls back to the last non-empty line. Some models
answer in a near miss of the requested tag (a wrong closing tag, <final answer>, <answer>, "Final Answer: ..."), where
the fallback picks a reasoning line. The rules below only change replies that lack the requested tag pair, plus markup
cleaning and, for AltiBench region choices that the scorer cannot read, a single unambiguous option letter:
  answer_span    after an opening <final short answer> tag (any or no closing tag), else inside an
                 <answer> / <final answer> / <final> block, else after an "Answer:" label, else inside a LaTeX boxed{}
                 command; otherwise the first extraction stays
  clean_answer   markdown and an "Answer:" label removed, white space collapsed, a final full stop dropped
  option_letter  AltiBench region choices only: "C", "(C)" or "Region C" naming exactly one of the options becomes
                 "Region C"

    repair(row, item=None, parse=None) -> prediction string
        row    a result row with "raw" (the reply) and "pred" (the first extraction)
        item   the question (AltiBench) for option_letter, or None
        parse  altibench.score.parse, used by option_letter
    fixer(questions.jsonl) -> function row -> normalised prediction (repair, then baselines.finetune.option_letters.fix)
"""
import re

PAIR = re.compile(r"<final short answer>(.*?)</final short answer>", re.S | re.I)
OPEN_FSA = re.compile(r"<final[ _]short[ _]answer>", re.I)
CLOSE_ANY = re.compile(r"</[^<>]{1,40}>")
BLOCK = re.compile(r"<(final[ _]answer|answer|final)>(.*?)(?:</[^<>]{1,40}>|$)", re.S | re.I)
LABEL_LINE = re.compile(r"^\s*(?:[*_#>\-\s]*)(?:final\s+answer|answer)\s*(?:[*_]*)\s*[:\uFF1A]\s*(.+?)\s*$", re.I | re.M)
BOXED = re.compile(r"\\boxed\{([^{}]*)\}")
LABEL = re.compile(r"^\s*(?:final\s+answer|answer)\s*[:\uFF1A]\s*", re.I)
MARK = re.compile(r"\*\*|__|`|\*")
LETTER = re.compile(r"(?:Region\s+([A-D])\b|(?<![A-Za-z])([A-D])\s*[:)]|\(\s*([A-D])\s*\))")


def _last_line(text):
    lines = [l.strip() for l in str(text).strip().splitlines() if l.strip()]
    return lines[-1] if lines else ""


def answer_span(raw):
    """The answer span of a reply without a well-formed <final short answer> pair, or None to keep the first
    extraction."""
    opens = list(OPEN_FSA.finditer(raw))
    if opens:
        rest = raw[opens[-1].end():]
        m = CLOSE_ANY.search(rest)
        return rest[:m.start()] if m else rest
    blocks = BLOCK.findall(raw)
    if blocks:
        return blocks[-1][1]
    labels = LABEL_LINE.findall(raw)
    if labels:
        return labels[-1]
    boxed = BOXED.findall(raw)
    if boxed:
        return boxed[-1]
    return None


def clean_answer(text):
    t = MARK.sub("", str(text))
    t = " ".join(t.split())
    t = LABEL.sub("", t).strip()
    return t[:-1].rstrip() if t.endswith(".") else t


def option_letter(pred, item, parse):
    """A single option letter for AltiBench region choices that the scorer cannot read."""
    if item is None or parse is None or item.get("answer_form") != "choose":
        return pred
    choices = item.get("choices") or []
    letters = {c.split()[-1] for c in choices if str(c).startswith("Region ")}
    if not letters or parse(item, pred) is not None:
        return pred
    found = {next(g for g in m.groups() if g).upper() for m in LETTER.finditer(pred)}
    found &= letters
    return f"Region {found.pop()}" if len(found) == 1 else pred


def repair(row, item=None, parse=None):
    raw, pred = row.get("raw"), row.get("pred")
    if isinstance(raw, list):
        raw = raw[-1] if raw else ""
    if isinstance(raw, str) and raw.strip() and not PAIR.search(raw):
        fell_back = pred is None or str(pred).strip() == "" or str(pred).strip() == _last_line(raw)
        if fell_back:
            span = answer_span(raw)
            if span is not None:
                pred = span
    if pred is None:
        return pred
    return option_letter(clean_answer(pred), item, parse)


def fixer(bank_path):
    """row -> normalised prediction for the AltiBench scorer: repair, then option_letters.fix."""
    import json
    import os
    import sys
    from baselines.finetune.option_letters import fix
    from altibench.score import parse
    items = {}
    with open(bank_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                it = json.loads(line)
                items[it["question_id"]] = it
    return lambda row: fix(repair(row, items.get(row.get("question_id")), parse))
