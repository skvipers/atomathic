"""R687. Three supervised binary probes for the expression benchmark."""
import argparse
import gc
import json
from pathlib import Path

import numpy as np

from . import nano_bridge as base
from .nano_expression import tasks, TRAIN, extract_source, load

RESULT = base.TRIALS / "nano_readout.json"


def probe(features, labels):
    x = base.normalize(features.astype(float))
    w = base.mapping(x[:TRAIN], x[TRAIN:])
    return (w @ labels >= .5).astype(int)


def run(cache):
    import torch
    data = {}
    rows = list(tasks())
    labels = np.array([r["bits"] for r in rows[:TRAIN]])
    for model_key in ("large", "small", "omi"):
        model, tok = load(cache, model_key)
        for lang in (("en", "ru") if model_key == "omi" else ("rust",)):
            hidden, scores = extract_source(model, tok, lang)
            texts = base.text_vectors([r["ru" if lang == "ru" else "en"] for r in rows])
            features = dict(last=hidden, four=scores-scores.mean(axis=1, keepdims=True), text=texts)
            key = lang if model_key == "omi" else model_key
            data[key] = {k: probe(x, labels).tolist() for k, x in features.items()}
            print(key, flush=True)
        del model, tok
        gc.collect()
        torch.cuda.empty_cache()
    return data


def measure(predicted):
    truth = np.array([r["bits"] for r in tasks()][TRAIN:])
    correct = (np.array(predicted) == truth).reshape(2, 32, 3)
    # Each pair differs in exactly one requested bit.
    pairs = []
    for i, mask in enumerate((4, 2, 1)):
        left = np.flatnonzero((np.arange(32) & mask) == 0)
        pairs.append((correct[:, left, i] & correct[:, left+mask, i]).sum(axis=1))
    return np.column_stack((correct.sum(axis=1), correct.all(axis=2).sum(axis=1), *pairs)).tolist()


def snapshot(result, native):
    examples = []
    for i, row in enumerate(list(tasks())[TRAIN:]):
        samples = {}
        for key in result:
            swap, div, minus = result[key]["last"][i]
            x, y = "ba" if swap else "ab"
            samples[key] = f"{x} {'-/'[div]} {y} {'+-'[minus]} c"
        examples.append([row["en"], row["ru"], row["expr"], native[i].partition("}")[0].strip(), samples])
    return examples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            result = run(args.cache)
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    print("order / first sign / second sign / exact / pairs for each bit")
    for model, methods in result.items():
        for k, predictions in methods.items():
            print(model, k, *measure(predictions))
