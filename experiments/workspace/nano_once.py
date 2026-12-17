"""R696. Train the simultaneous receiver under the same budget as R693."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_receiver as receiver
from . import nano_cues as cues

RESULT = cues.expr.base.TRIALS / "nano_once.json"


def run(cache):
    import torch
    model, tok = cues.expr.load(cache, "large")
    model.requires_grad_(False)
    result = {}
    for fold in (-1, 0, 1):
        result[str(fold)] = {}
        for step, (directions, trace) in receiver.fit(model, tok, fold, simultaneous=True).items():
            with torch.no_grad():
                table = cues.generate(model, tok, cues.schedule(directions, 1, "once"))
            print(fold, step, table, flush=True)
            result[str(fold)][step] = {"table": table, "trace": trace}
    return result


def compare(result, sequential):
    out = {}
    for step in map(str, receiver.STEPS):
        for method in ("serial", "once"):
            counts = []
            for fold in (-1, 0, 1):
                table = (result[str(fold)][step]["table"] if method == "once"
                         else sequential[step][str(fold)]["tables"]["serial"])
                keep = cues.train_mask(fold)[:8]
                counts.append(int(np.array(receiver.exact(table))[keep if fold < 0 else ~keep].sum()))
            out[step+"/"+method] = counts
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
    print(compare(result, json.loads(receiver.RESULT.read_text(encoding="utf-8"))))
