"""R713. Break the symmetry of the two XOR inputs at initialization."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_delay as delay

RESULT = delay.expr.base.TRIALS / "nano_xor.json"


def run(cache):
    import torch
    model, tok = delay.expr.load(cache, "large")
    model.requires_grad_(False)
    codes = delay.cases("xor")
    design = delay.design("xor", codes)
    out = {}
    for seed in (0, 1, 2, 3):
        start = np.zeros((4, model.config.n_embd), dtype=np.float32)
        if seed:
            start[2:] = np.random.default_rng(seed).normal(0, .5, start[2:].shape)
        checkpoints = {180: None, 360: None}
        _, trace = delay.stop.fit_schedule(model, tok, 3, [delay.goal(c) for c in codes],
                                           design, 360, checkpoints, start)
        out[str(seed)] = {"trace": trace}
        for step, v in checkpoints.items():
            with torch.no_grad():
                w = design @ v
                by = {t: w[:,j] for j,t in enumerate((0,1,3))}
                table = delay.stop.cues.generate(model, tok, by)
            out[str(seed)][str(step)] = table
            print(seed, step, score(table), flush=True)
    return out


def score(table):
    ok = [delay.correct(c, s) for c,s in zip(delay.cases("xor"),table,strict=True)]
    return [sum(ok),sum(all(ok[i:i+4]) for i in range(0,16,4))]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    if args.cache:
        result = run(args.cache)
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    for seed,row in result.items():
        print(seed, score(row["180"]), score(row["360"]))
