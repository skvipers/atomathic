"""R714. Check unseen prefixes and separate choice of length from arithmetic."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_delay as d

RESULT = d.expr.base.TRIALS / "nano_condition.json"


def run(cache):
    import torch
    model, tok = d.expr.load(cache, "large")
    model.requires_grad_(False)
    codes = d.cases("xor")
    out = {}
    for fold in (0, 1, -1):
        train = [c for c in codes if (c[0]^c[1]) != fold]
        init = np.zeros((4, model.config.n_embd), dtype=np.float32)
        init[2:] = np.random.default_rng(1).normal(0, .5, init[2:].shape)
        v, trace = d.stop.fit_schedule(model,tok,3,[d.goal(c) for c in train],
                                       d.design("xor",train),180,initial=init)
        row = {"trace": trace}
        with torch.no_grad():
            for mode in ("all", "early_off", "late_off"):
                w = d.design("xor",codes)
                if mode != "all":
                    w[:, :, 2 if mode == "early_off" else 3] = 0
                offsets = w @ v
                row[mode] = d.stop.cues.generate(model,tok,{p: offsets[:,j] for j,p in enumerate((0,1,3))})
        print(fold, row["all"], flush=True)
        out[str(fold)] = row
    return out


def evaluate(result):
    codes = d.cases("xor")
    out = {}
    for test in (False, True):
        for mode in ("all","early_off","late_off"):
            responses = [result[str(c[0]^c[1] if test else -1)][mode][i] for i,c in enumerate(codes)]
            actual = [d.stop.words(s) for s in responses]
            targets = [d.stop.tokens(d.goal(c)) for c in codes]
            ok = [a==b for a,b in zip(actual,targets)]
            suffix = [a[3:]==b[3:] for a,b in zip(actual,targets)]
            same = [len({tuple(row[:3]) for row in actual[i:i+4]}) == 1 for i in range(0,16,4)]
            out[f"{int(test)}/{mode}"] = [sum(ok),sum(suffix),sum(same),
                                         sum(all(suffix[i:i+4]) and same[i//4] for i in range(0,16,4))]
    return out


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
    print(evaluate(result))
