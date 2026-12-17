"""R697, R699–700. Stop/continue and operator as separately switchable offsets."""
import argparse
import json
from itertools import product
from pathlib import Path

import numpy as np

from . import nano_cues as cues
from . import nano_receiver as receiver

RESULT = cues.expr.base.TRIALS / "nano_stop.json"
POSITIONS = (0, 1, 3, 5, 7, 9, 11, 13)


def signature(arity):
    return "fn calc("+", ".join(x+": i32" for x in "abcdefg"[:arity])+") -> i32"


def cases(length):
    # The last sign is a distractor that is sent alongside stop.
    return list(product((0, 1), repeat=length+2))


def tokens(code):
    swap, div, *signs = code
    x, y = "ba" if swap else "ab"
    out = [x, "-/"[div], y]
    for name, sign in zip("cdefg", signs[:-1]):
        out.extend(["+-"[sign], name])
    return out+["}"]


def fold_of(code):
    return (code[0]+code[1]+len(code)-3) % 2


def weights(rows, length, mode="full"):
    w = np.zeros((len(rows), length+2, 4), dtype=np.float32)
    for i, (swap, div, *signs) in enumerate(rows):
        w[i, 0, 0] = 2*swap-1
        w[i, 1, 1] = 2*div-1
        for j, sign in enumerate(signs):
            w[i, j+2, 2] = 1 if j < len(signs)-1 else -1
            w[i, j+2, 3] = 2*sign-1
    if mode == "silence":
        w[:, 2, :] = 0
    elif mode == "no_gate":
        w[:, 2, 2] = 0
    elif mode == "no_sign":
        w[:, 2, 3] = 0
    elif mode == "no_stop":
        w[np.arange(len(rows)), [len(c)-1 for c in rows], 2] = 0
    elif mode != "full":
        raise ValueError(mode)
    return w


def fit(model, tok, arity, longest, fold=-1, steps=180, checkpoints=None):
    rows = [c for n in range(1, longest+1) for c in cases(n) if fold_of(c) != fold]
    return fit_schedule(model, tok, arity, rows, weights(rows, longest), steps, checkpoints)


def fit_schedule(model, tok, arity, rows, design, steps, checkpoints=None, initial=None):
    import torch
    from nano_coder.gpt import norm
    expr = cues.expr
    seed = expr.prefix(tok, {"en": "Compute the result."}, "rust", signature(arity))
    tails = [tok.encode(" "+" ".join(tokens(c))) for c in rows]
    for tail, c in zip(tails, rows):
        assert [tok.decode([t]).strip() for t in tail] == tokens(c)
    width = max(map(len, tails))
    target = torch.tensor([t+[-100]*(width-len(t)) for t in tails], device="cuda")
    ids = torch.tensor([seed+t[:-1]+[0]*(width-len(t)) for t in tails], device="cuda")
    pos = (len(seed)-1+torch.tensor(POSITIONS[:design.shape[1]], device="cuda")).expand(len(rows), -1)
    w = torch.tensor(design, device="cuda")
    with torch.no_grad():
        states, _ = expr.forward(model, ids, pos, (expr.DEPTH,))
        native = states["core"+str(expr.DEPTH)].float()
    v = native.new_zeros((design.shape[2], native.size(-1)), requires_grad=True)
    if initial is not None:
        with torch.no_grad():
            v.copy_(torch.as_tensor(initial, device=v.device))
    opt = torch.optim.Adam([v], lr=receiver.RATE)
    count = int((target != -100).sum())
    trace = []
    for step in range(steps):
        opt.zero_grad(set_to_none=True)
        total, hits = 0, 0
        # One full update, accumulating the same token-weighted loss in smaller batches.
        for start in range(0, len(rows), 24):
            batch = slice(start, start+24)
            delta = native[batch]+w[batch]@v
            _, h = expr.forward(model, ids[batch], pos[batch], patch=(expr.DEPTH, delta, None))
            z = model.lm_head(norm(h[:, -width:])).float()[:, :, :model.config.vocab_size]
            logits = 15*torch.tanh(z/15)
            loss = torch.nn.functional.cross_entropy(logits.flatten(0, 1), target[batch].flatten(),
                                                     reduction="sum" if len(rows) > 24 else "mean")
            if len(rows) > 24:
                loss = loss/count
            loss.backward()
            if step+1 in (1, 60, 180, steps):
                total += loss.item()
                hits += int((logits.argmax(-1) == target[batch]).sum())
        opt.step()
        if checkpoints is not None and step+1 in checkpoints:
            checkpoints[step+1] = v.detach().cpu().numpy().copy()
        if step+1 in (1, 60, 180, steps):
            trace.append([step+1, round(total, 6), hits, count])
    return v.detach().cpu().numpy(), trace


def decode(model, tok, arity, v, length, mode="full"):
    offsets = weights(cases(length), length, mode) @ v
    out = []
    for start in range(0, len(offsets), 16):
        by_time = {p: offsets[start:start+16, j] for j, p in enumerate(POSITIONS[:length+2])}
        out.extend(cues.generate(model, tok, by_time, signature=signature(arity), limit=max(12, length*2+2)))
    return out


def words(value):
    body, end, _ = value.partition("}")
    return body.split() + ([end] if end else [])


def score(table, length, fold=-1):
    """Count correct initial operation, requested next token, and exact closed answer."""
    data = [(c, words(s)) for c, s in zip(cases(length), table, strict=True)
            if fold < 0 or fold_of(c) == fold]
    return [len(data), *[sum(row[:n] == tokens(c)[:n] for c, row in data)
                         for n in range(3, 2*length+3)]]


def run(cache):
    import torch
    model, tok = cues.expr.load(cache, "large")
    model.requires_grad_(False)
    result = {}
    for arity, fold in [(3, -1), (3, 0), (3, 1), (5, -1)]:
        v, trace = fit(model, tok, arity, 2, fold)
        key = f"{arity}/{fold}"
        tables = {}
        with torch.no_grad():
            for n in range(1, arity):
                modes = ["full"]
                if fold < 0 and n <= 2:
                    modes += ["no_gate", "no_sign", "silence", "no_stop"]
                tables[str(n)] = {mode: decode(model, tok, arity, v, n, mode) for mode in modes}
        result[key] = {"trace": trace, "tables": tables}
        print(key, trace[-1], [score(t["full"], int(n), fold) for n,t in tables.items()], flush=True)
    return result


def summarize(result):
    for key, series in result.items():
        fold = int(key.split("/")[1])
        for length, tables in series["tables"].items():
            for mode, table in tables.items():
                print(key, length, mode, *score(table, int(length), fold))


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
    summarize(result)
