"""R720, R724. Precision of the fixed receiver and detected vs silent errors."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_letter as letter

RESULT = letter.d.expr.base.TRIALS / "nano_noise.json"
SEEDS = (11, 23, 37, 53)
DROPS = (1, 5, 10, 25, 50, 75, 90)
BITS = (8, 6, 5, 4, 3, 2, 1)


def quantize(v, bits):
    if bits == 1:
        return np.sign(v)*np.mean(np.abs(v), axis=1, keepdims=True)
    levels = (1 << (bits-1))-1
    step = np.max(np.abs(v), axis=1, keepdims=True)/levels
    return np.rint(v/step)*step


def variants(v):
    yield "base", v
    for b in BITS:
        yield f"bits/{b}", quantize(v, b)
    for decimals in (1, 0):
        yield f"round/{decimals}", np.round(v, decimals)
    for seed in (*SEEDS, "small", "large"):
        if seed == "small" or seed == "large":
            order = np.argsort((v*v).sum(axis=0), kind="stable")
            if seed == "large":
                order = order[::-1]
        else:
            order = np.random.default_rng(seed).permutation(v.shape[1])
        for percent in DROPS:
            w = v.copy()
            w[:, order[:round(v.shape[1]*percent/100)]] = 0
            yield f"drop/{seed}/{percent}", w


def run(cache):
    model, tok = letter.d.expr.load(cache, "large")
    v = np.asarray(json.loads(letter.RESULT.read_bytes())["vectors"], dtype=np.float32)
    tables, controls = {}, {}
    for key,w in variants(v):
        table = letter.receive(model,tok,letter.signals(w,letter.CODES))
        tables[key] = table
        print(key, metrics(table), flush=True)
        if key in ("bits/2", "bits/3", "drop/11/25"):
            msg = letter.signals(w,letter.inputs(letter.encode(letter.LETTER)))
            controls[key] = letter.receive(model,tok,msg)
    return dict(tables=tables, controls=controls)


def replay(table):
    lookup = dict(zip(letter.CODES,table,strict=True))
    return [lookup[c] for c in letter.inputs(letter.encode(letter.LETTER))]


def classify(c,s):
    if letter.d.correct(c,s):
        return "correct"
    if " ".join(letter.d.stop.words(s)) in letter.ALPHABET:
        return "substitution"
    return "invalid"


def metrics(table):
    labels = [classify(c,s) for c,s in zip(letter.CODES,table,strict=True)]
    codes = letter.inputs(letter.encode(letter.LETTER))
    message = [classify(c,s) for c,s in zip(codes,replay(table),strict=True)]
    return [xs.count(k) for xs in (labels,message)
            for k in ("correct","substitution","invalid")]


def bits_cost(b):
    return 4*1280*b//8+4*4


def paired(table):
    """Keep a symbol only if both representations agree on a valid expression."""
    outputs = {c: " ".join(letter.d.stop.words(s))
               for c,s in zip(letter.CODES,table,strict=True)}
    status = []
    for symbol in range(8):
        x,y = letter.inputs([symbol,symbol])
        a,b = outputs[x],outputs[y]
        if a != b or a not in letter.ALPHABET:
            status.append("reject")
        else:
            status.append("correct" if a == letter.ALPHABET[symbol] else "substitution")
    msg = [status[s] for s in letter.encode(letter.LETTER)]
    return [xs.count(k) for xs in (status,msg) for k in ("correct","substitution","reject")]


def snapshot(result):
    source = np.asarray(json.loads(letter.RESULT.read_bytes())["vectors"], dtype=np.float32)
    modes = ("bits/3", "bits/2", "drop/11/10", "drop/large/25")
    return {key: {"table": [" ".join(letter.d.stop.words(s)) for s in result["tables"][key]],
                  "samples": letter.signals(v,letter.CODES)[:,:,:6].astype(float).round(5).tolist()}
            for key,v in variants(source) if key in modes}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    if args.cache:
        result = run(args.cache)
        if args.save:
            RESULT.write_text(json.dumps(result,separators=(",",":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_bytes())
    for key,table in result["tables"].items():
        print(key,*metrics(table),"paired",*paired(table))
    for key,rows in result["controls"].items():
        print(key, "same bodies", all(letter.d.stop.words(a)==letter.d.stop.words(b)
              for a,b in zip(rows,replay(result["tables"][key]),strict=True)))
