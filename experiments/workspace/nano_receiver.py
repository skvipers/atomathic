"""R693. Fit only three signed offsets in the frozen Rust model."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_cues as cues

RESULT = cues.expr.base.TRIALS / "nano_receiver.json"
STEPS = (60, 180)
RATE = 0.1


def fit(model, tok, fold, *, simultaneous=False):
    import torch
    from nano_coder.gpt import norm
    expr = cues.expr
    seed = expr.prefix(tok, {"en": "Compute the result."}, "rust")
    keep = np.flatnonzero(cues.train_mask(fold)[:8])
    tails = [tok.encode(" "+cues.TASKS[i]["expr"]+" }") for i in keep]
    for i, tail in zip(keep, tails):
        assert [tok.decode([t]).strip() for t in tail] == cues.TASKS[i]["expr"].split()+["}"]
    device = "cuda"
    ids = torch.tensor([seed+tail[:-1] for tail in tails], device=device)
    target = torch.tensor(tails, device=device)
    positions = (0,) if simultaneous else cues.POSITIONS
    pos = (len(seed)-1+torch.tensor(positions, device=device)).expand(len(keep), -1)
    signs = torch.tensor(2*cues.CODES[keep]-1, device=device, dtype=torch.float32)
    with torch.no_grad():
        states, _ = expr.forward(model, ids, pos, (expr.DEPTH,))
        native = states["core"+str(expr.DEPTH)].float()
    delta = native.new_zeros((len(cues.POSITIONS), native.size(-1)), requires_grad=True)
    opt = torch.optim.Adam([delta], lr=RATE)
    trace, checkpoints = [], {}
    for step in range(max(STEPS)):
        opt.zero_grad(set_to_none=True)
        offsets = signs[:, :, None]*delta
        values = native + (offsets.sum(1, keepdim=True) if simultaneous else offsets)
        _, h = expr.forward(model, ids, pos, patch=(expr.DEPTH, values, None))
        z = model.lm_head(norm(h[:, -6:])).float()[:, :, :model.config.vocab_size]
        logits = 15*torch.tanh(z/15)
        loss = torch.nn.functional.cross_entropy(logits.flatten(0, 1), target.flatten())
        loss.backward()
        opt.step()
        if step in (0, 9, 29) or step+1 in STEPS:
            trace.append([step+1, round(loss.item(), 6), int((logits.argmax(-1) == target).sum())])
        if step+1 in STEPS:
            checkpoints[str(step+1)] = (delta.detach().cpu().numpy().copy(), list(trace))
    return checkpoints


def run(cache):
    import torch
    model, tok = cues.expr.load(cache, "large")
    model.requires_grad_(False)
    results = {k: {} for k in ("60", "180", "mixed")}
    with torch.no_grad():
        cal = cues.expr.calibration(model, tok)
    for fold in (-1, 0, 1):
        fitted = fit(model, tok, fold)
        mixed = 8*cues.contrasts(cal, fold)
        mixed[0] = fitted["60"][0][0]
        fitted["mixed"] = (mixed, [])
        for kind, (directions, trace) in fitted.items():
            with torch.no_grad():
                tables = {mode: cues.generate(model, tok, cues.schedule(directions, 1, mode), mode == "first")
                          for mode in ("serial", "once", "first", "omit0", "omit1", "omit2")}
            results[kind][str(fold)] = dict(trace=trace, tables=tables)
            print(kind, fold, trace, tables["serial"], flush=True)
    return results


def exact(table):
    return [int("}" in value and cues.eq.signature(value.partition("}")[0])
                == cues.eq.signature(row["expr"])) for row, value in zip(cues.TASKS[:8], table, strict=True)]


def snapshot(result, natural):
    """Neutral prompts depend only on the three bits and the selected protocol."""
    tables = dict(result["180"]["-1"]["tables"])
    tables["short"] = result["60"]["-1"]["tables"]["serial"]
    tables["mixed"] = result["mixed"]["-1"]["tables"]["serial"]
    tables["raw"] = natural["channel"]["serial/8"]
    tables["letter"] = natural["channel"]["first/8"]
    return {"codes": {k: cues.indices(bits).tolist() for k, bits in cues.sources().items()},
            "tables": {k: [s.partition("}")[0].strip() + ("" if "}" in s else " …")
                           for s in rows] for k, rows in tables.items()}}


def summarize(result):
    for fold, data in result.items():
        print(fold, data["trace"])
        for method, table in data["tables"].items():
            print(method, *exact(table))
    for mode, counts in cues.evaluate({"channel": result["-1"]["tables"]}).items():
        print(mode, counts)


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
    for kind, rows in result.items():
        print(kind)
        summarize(rows)
