"""R701. Repeat one stop/continue and one sign direction on longer expressions."""
import argparse
import json
from pathlib import Path

from . import nano_stop as stop

RESULT = stop.cues.expr.base.TRIALS / "nano_repeat.json"


def run(cache):
    import torch
    model, tok = stop.cues.expr.load(cache, "large")
    model.requires_grad_(False)
    v, trace = stop.fit(model, tok, 5, 3)
    print(trace, flush=True)
    with torch.no_grad():
        tables = {str(n): {mode: stop.decode(model, tok, 5, v, n, mode)
                           for mode in ("full", "no_stop")} for n in range(1, 5)}
    return {"trace": trace, "tables": tables}


def pairs(table, length):
    good = [stop.words(s) == stop.tokens(c) for s, c in zip(table, stop.cases(length), strict=True)]
    return [sum(good), sum(x and y for x, y in zip(good[::2], good[1::2])),
            sum(stop.words(x) != stop.words(y) for x, y in zip(table[::2], table[1::2]))]


def snapshot(first, repeated):
    def clean(table):
        return [" ".join(stop.words(s)) for s in table]
    return {key: {n: {mode: clean(table) for mode, table in modes.items()}
                  for n, modes in series["tables"].items()}
            for key, series in (("short", first["3/-1"]), ("two", first["5/-1"]), ("three", repeated))}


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
    first = json.loads(stop.RESULT.read_text(encoding="utf-8"))
    for key, series in snapshot(first, result).items():
        for n, modes in series.items():
            for mode, table in modes.items():
                print(key, n, mode, pairs(table, int(n)), stop.score(table, int(n)))
