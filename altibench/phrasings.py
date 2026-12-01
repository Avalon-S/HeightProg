"""Candidate wordings of the question sentence of every question type, written by OLMo-2-1124-7B-Instruct (vLLM).

    python -m altibench.phrasings --out phrasings.jsonl

Only the question sentence varies; region and point lists, the scale line, the definition line and the answer format
are fixed text added by the generator. One request per type (temperature 0.7, top_p 0.95, seed s) asks for 6 wordings
as a JSON array of strings. Automatic checks: the placeholders of the reference sentence appear exactly once each and
no others; no digits; 20 to 220 characters; not equal to the reference or to an earlier wording (case-insensitive). The
first 5 that pass are kept; with fewer than 3 the next seed is tried (up to seed 2). altibench/phrasings.json holds the
wordings that the generator uses, after removing candidates that change the meaning.
"""
import argparse
import json
import re

MODEL = "allenai/OLMo-2-1124-7B-Instruct"
SYSTEM = "You help design a benchmark of questions about single aerial photographs."

TYPES = {
    "mean_building_height": ("the average height above the ground of the buildings inside one rectangular region",
                             "What is the average height above ground of the buildings in the region {region}?"),
    "tallest_building": ("the height above the ground of the tallest building inside one rectangular region",
                         "How tall is the tallest building in the region {region}?"),
    "mean_tree_height": ("the average height of the trees inside one rectangular region",
                         "What is the average height of the trees in the region {region}?"),
    "tree_cover": ("the share of one rectangular region that is covered by tree canopy, as a percentage",
                   "What percentage of the region {region} is covered by tree canopy?"),
    "building_cover": ("the share of one rectangular region that is covered by buildings, as a percentage",
                       "What percentage of the region {region} is covered by buildings?"),
    "most_built_up_region": ("which of several listed rectangular regions has the largest share of its area covered by buildings",
                             "Which of the following regions has the largest share of its area covered by buildings?"),
    "building_count": ("the number of separate buildings inside one rectangular region",
                       "How many buildings are there in the region {region}?"),
    "largest_building_volume": ("which of several listed rectangular regions contains the largest total volume of buildings",
                                "Which of the following regions contains the largest total volume of buildings?"),
    "svf_at_point": ("the sky view factor (the share of the sky hemisphere that is visible) at one point",
                     "What is the sky view factor at the point {point}?"),
    "most_open_sky": ("which of several listed rectangular regions has the most open view of the sky "
                      "(the highest average sky view factor)",
                      "Which of the following regions has the most open view of the sky?"),
    "best_solar_roof": ("which of several buildings, each marked by a point on its roof, has the least obstructed roof "
                        "(the most visible sky above the roof), which makes it the best place for solar panels",
                        "Which of the buildings at the following points has the least obstructed roof and is therefore "
                        "best suited for solar panels?"),
    "lowest_ground": ("which of several listed rectangular regions has the lowest average ground elevation",
                      "Which of the following regions lies lowest?"),
    "order_by_slope": ("the order of three listed rectangular regions from the steepest to the flattest terrain",
                       "Rank the following regions from the steepest terrain to the flattest."),
    "ground_elevation": ("the average elevation above sea level of the bare ground inside one rectangular region",
                         "What is the average elevation above sea level of the ground in the region {region}?"),
    "line_of_sight": ("whether a person standing at one point can see a person standing at another point, "
                      "or whether the line of sight between them is blocked",
                      "Can a person standing at {point_a} see a person standing at {point_b}?"),
}
USER = """We are writing questions for a benchmark about single aerial RGB photographs (1 km x 1 km, 1 m per pixel).
One question type asks about {meaning}.
Reference wording: "{ref}"

Write 6 different wordings of this question that a person could ask. Rules:
- Keep exactly the same meaning; do not make the question broader, narrower or easier.
- {ph_rule}
- Do not add numbers, units, definitions, answer options or hints; they are added separately.
- One sentence each; vary the sentence structure and the vocabulary.
Reply with a JSON array of 6 strings only."""
PH = re.compile(r"\{[^{}]*\}")


def ph_rule(ref):
    ph = PH.findall(ref)
    if not ph:
        return "There are no placeholders: the list of regions or points follows the question. Do not add any text in curly braces."
    return f"Keep the placeholder{'s' if len(ph) > 1 else ''} {', '.join(ph)} exactly as written, once each; do not add other text in curly braces."


def parse(raw):
    """The first JSON array of strings in the reply."""
    dec, i = json.JSONDecoder(), 0
    while True:
        i = raw.find("[", i)
        if i < 0:
            return []
        try:
            x, _ = dec.raw_decode(raw, i)
        except json.JSONDecodeError:
            i += 1
            continue
        if isinstance(x, list) and x and all(isinstance(s, str) for s in x):
            return x
        i += 1


def check(s, ref, seen):
    ph = PH.findall(ref)
    got = PH.findall(s)
    if sorted(got) != sorted(ph) or len(set(got)) != len(got):
        return "placeholders"
    if re.search(r"\d", s):
        return "digit"
    if not 20 <= len(s) <= 220:
        return "length"
    if s.strip().lower() in seen:
        return "duplicate"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    from vllm import LLM, SamplingParams
    llm = LLM(model=MODEL, max_model_len=4096, gpu_memory_utilization=0.85, seed=0)
    with open(args.out, "w", encoding="utf-8") as f, open(args.out + ".raw.txt", "w", encoding="utf-8") as g:
        for t, (meaning, ref) in TYPES.items():
            kept, rejected, seen, seeds = [], [], {ref.lower()}, []
            for s in range(3):
                conv = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": USER.format(meaning=meaning, ref=ref, ph_rule=ph_rule(ref))}]
                sp = SamplingParams(temperature=0.7, top_p=0.95, max_tokens=800, seed=s)
                raw = llm.chat([conv], sp, use_tqdm=False)[0].outputs[0].text
                g.write(f"===== {t} seed {s}\n{raw}\n")
                seeds.append(s)
                for x in parse(raw):
                    x = " ".join(x.split())
                    why = check(x, ref, seen) if len(kept) < 5 else "beyond five"
                    if why:
                        rejected.append({"seed": s, "text": x, "why": why})
                    else:
                        kept.append(x)
                        seen.add(x.lower())
                if len(kept) >= 3:
                    break
            f.write(json.dumps({"type": t, "reference": ref, "seeds": seeds, "phrasings": kept,
                                "rejected": rejected}, ensure_ascii=False) + "\n")
            print(f"{t}: kept {len(kept)}, rejected {len(rejected)}, seeds {seeds}", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
