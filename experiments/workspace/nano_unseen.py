"""R694. No labelled example of a test combination on either side of the channel."""
import argparse
import gc
import json
from pathlib import Path

import numpy as np

from . import nano_cues as cues, nano_receiver as receiver

expr = cues.expr
RESULT = expr.base.TRIALS / "nano_unseen.json"


def test_mask(fold):
    return np.tile(cues.CODES.sum(1) % 2 == fold, 8)


def predict(features, fold):
    keep = cues.train_mask(fold)
    labels = np.tile(cues.CODES, (4, 1))[keep]
    x = expr.base.normalize(features.astype(float))
    w = expr.base.mapping(x[:expr.TRAIN][keep], x[expr.TRAIN:][test_mask(fold)])
    return (w @ labels >= .5).astype(int).tolist()


def run(cache):
    import torch
    result = {str(fold): {"bits": {}} for fold in (0, 1)}
    for lang in ("en", "ru"):
        x = expr.base.text_vectors([r[lang] for r in cues.TASKS])
        for k, row in result.items():
            row["bits"]["text_"+lang] = predict(x, int(k))
    for key in ("omi", "small", "large"):
        model, tok = expr.load(cache, key)
        for lang in (("en", "ru") if key == "omi" else ("rust",)):
            h, _ = expr.extract_source(model, tok, lang)
            for k, row in result.items():
                row["bits"][lang if key == "omi" else key] = predict(h, int(k))
        if key == "large":
            cal = expr.calibration(model, tok)
            for k, row in result.items():
                directions = cues.contrasts(cal, int(k))
                row["hybrid"] = cues.generate(model, tok, cues.schedule(directions, 8, "first"), True)
        del model, tok
        gc.collect()
        torch.cuda.empty_cache()
        print(key, flush=True)
    return result


def measure(result, trained):
    out = {}
    for k, row in result.items():
        labels = np.tile(cues.CODES, (8, 1))[test_mask(int(k))]
        methods = {"hybrid": row["hybrid"], **{name: data[k]["tables"]["serial"]
                                               for name, data in trained.items()}}
        out[k] = {}
        for src, codes in {"true": labels, **row["bits"]}.items():
            correct = np.array(codes) == labels
            counts = [*correct.sum(axis=0).tolist(), int(correct.all(axis=1).sum())]
            for table in methods.values():
                # Incorrect input bits might still yield a correct formula. Compare to the task.
                answers = [table[i] for i in cues.indices(codes)]
                counts.append(sum("}" in value and cues.eq.signature(value.partition("}")[0])
                                  == cues.eq.signature(cues.TASKS[j]["expr"])
                                  for value, j in zip(answers, cues.indices(labels), strict=True)))
            out[k][src] = counts
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            result = run(args.cache)
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    trained = json.loads(receiver.RESULT.read_text(encoding="utf-8"))
    for fold, data in measure(result, trained).items():
        print(fold, "order sign1 sign2 decoded hybrid", *trained)
        for src, counts in data.items():
            print(src, *counts)
