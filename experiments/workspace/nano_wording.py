"""R690. Cross naming and wording with fixed centroids and head indices."""
import argparse
import json
import re
from pathlib import Path

from . import nano_dictionary as dictionary
from . import nano_heads as heads

RESULT = heads.base.TRIALS / "nano_wording.json"
ALTERNATE = [
    "Combine a with b|Deduct b from a|Scale a by factor b|Split a into b equal parts and give one part",
    "Increment a by b|Decrement a by b|Count a items in each of b rows and report the total|Share a evenly among b and report one share",
    "Merge two counts a and b|Remove b items from a items and report what remains|Find the rectangle area given sides a and b|Find the rectangle width given area a and length b",
    "Start at a and move forward b units|Start at a and move backward b units|Count the items in a groups of size b|How many groups of size b fit in a",
]


def rename(rows):
    def edit(s):
        return re.sub(r"\b[ab]\b(?! Rust)", lambda m: {"a": "x", "b": "y"}[m[0]], s)
    return [dict(row, **{k: edit(row[k]) for k in ("en", "rust", "prefix")}) for row in rows]


def cases():
    direct = heads.conditions()["new"]
    alt = list(heads.base.tasks([(s, s) for s in ALTERNATE]))
    return {"direct": direct, "xy": rename(direct), "alt": alt, "alt_xy": rename(alt)}


def run(cache):
    import numpy as np
    model, tok = heads.load(cache, "large")
    x, _ = dictionary.capture(model, tok, heads.conditions()["discovery"])
    centers = dictionary.centroids(x, np.arange(len(x)) % 4)
    out = {}
    for key, rows in cases().items():
        x, responses = dictionary.capture(model, tok, rows)
        channel = dictionary.CHANNEL
        d = dictionary.read(x[:, channel].reshape(64, -1), centers[:, channel].reshape(4, -1))
        control = dictionary.read(np.delete(x, channel, axis=1).reshape(64, -1),
                                  np.delete(centers, channel, axis=1).reshape(4, -1))
        out[key] = dict(answers=responses, distance=d.round(6).tolist(),
                        rest=control.argmin(axis=1).tolist())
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
    for name, row in dictionary.summary(result).items():
        print(name, *row)
