"""Evaluation of a merged fine-tuned Qwen2.5-VL-7B through baselines.finetune.local_vlm (Geo3DVQA) and
baselines.finetune.altibench_image (AltiBench).

    python -m baselines.finetune.evaluate --prompt vlm|train geo3dvqa  [local_vlm options]
    python -m baselines.finetune.evaluate --prompt vlm|train altibench [altibench_image options]

Two hooks only:
  * extraction: the leading <category>...</category> that the training files teach is removed before the answer is
    read (local_vlm.extract);
  * --prompt train: the user text becomes the training format, a line break, the question and the training suffix
    (the template puts the image first, as LLaMA-Factory does for "<image>" + text); --prompt vlm keeps the image-only
    prompt of the other VLMs.
The modules are patched in place and their main() is called directly.
"""
import os
import re
import sys

from baselines.finetune import local_vlm as V

CAT = re.compile(r"^\s*<category>.*?</category>\s*", re.S | re.I)


def main():
    argv = sys.argv[1:]
    i = argv.index("--prompt")
    prompt = argv[i + 1]
    del argv[i:i + 2]
    target, argv = argv[0], argv[1:]
    orig_extract = V.extract
    V.extract = lambda text: orig_extract(CAT.sub("", text))
    if prompt == "train":
        import transformers
        orig_from = transformers.AutoProcessor.from_pretrained
        head, tail = f"{V.DESC}\n\n**Question:** ", f"\n\n{V.TAIL}"

        def from_pretrained(*a, **k):
            proc = orig_from(*a, **k)
            orig_apply = proc.apply_chat_template

            def apply(msg, *aa, **kk):
                for m in msg:
                    for part in m["content"]:
                        if part.get("type") == "text":
                            t = part["text"]
                            assert t.startswith(head) and t.endswith(tail), "unexpected prompt layout"
                            part["text"] = "\n" + t[len(head):-len(tail)] + V.FT_SUFFIX
                return orig_apply(msg, *aa, **kk)

            proc.apply_chat_template = apply
            return proc

        transformers.AutoProcessor.from_pretrained = from_pretrained
    elif prompt != "vlm":
        raise SystemExit("--prompt vlm|train")
    if target == "geo3dvqa":
        sys.argv = ["local_vlm.py"] + argv
        V.main()
    elif target == "altibench":
        from baselines.finetune import altibench_image as C
        sys.argv = ["altibench_image.py"] + argv
        C.main()
    else:
        raise SystemExit("target geo3dvqa|altibench")


if __name__ == "__main__":
    main()
