"""R689, R691–692. Three binary cues during unrestricted Rust generation."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_expression as expr, nano_readout as readout, nano_equivalence as eq

RESULT = expr.base.TRIALS / "nano_cues.json"
TASKS = list(expr.tasks())
CODES = np.array([r["bits"] for r in TASKS[:8]])
POSITIONS = (0, 1, 3)
GAINS = (1, 2, 4, 8)


def indices(bits):
    return np.asarray(bits, dtype=int) @ np.array([4, 2, 1])


def train_mask(fold):
    # Hold the indicated parity OUT of calibration.
    return np.tile(CODES.sum(1) % 2 != fold, expr.TRAIN//8)


def contrasts(cal, fold=-1):
    labels = np.tile(CODES, (expr.TRAIN//8, 1))
    keep = train_mask(fold)
    return np.stack([(cal[keep & (labels[:, j] == 1), pos].mean(0)
                      - cal[keep & (labels[:, j] == 0), pos].mean(0))/2
                     for j, pos in enumerate(POSITIONS)])


def schedule(directions, gain, mode="serial"):
    delta = (2*CODES[:, :, None]-1)*directions[None]*gain
    if mode == "once":
        return {0: delta.sum(1)}
    return {p: delta[:, j] for j, p in enumerate(POSITIONS)
            if mode != f"omit{j}" and not (mode == "first" and j == 0)}


def generate(model, tok, cues, first=False, *, signature=expr.SIG, limit=8, forced=None):
    """Neutral prompts with scheduled interventions and no logit mask."""
    import torch
    from nano_coder.gpt import norm
    seed = expr.prefix(tok, {"en": "Compute the result."}, "rust", signature)
    count = len(next(iter(cues.values()))) if cues else len(CODES)
    x = torch.tensor([seed]*count, device="cuda")
    if first:
        letters = [tok.encode(" "+"ab"[b]) for b in CODES[:, 0]]
        assert all(len(s) == 1 for s in letters) and 0 not in cues
        x = torch.cat((x, torch.tensor(letters, device=x.device)), 1)
    history = []
    end = tok.encode_special("<|assistant_end|>")
    for step in range(int(first), limit):
        if step in cues:
            # At the cut, earlier interventions only affect subsequent blocks.
            pos = torch.full((count,), x.shape[1]-1, device=x.device)
            states, _ = expr.forward(model, x, pos, (expr.DEPTH,))
            v = states["core"+str(expr.DEPTH)].float()
            history.append((x.shape[1]-1, v+torch.as_tensor(cues[step], device=x.device).float()))
        if history:
            cols = torch.tensor([p for p, _ in history], device=x.device).expand(count, -1)
            values = torch.stack([v for _, v in history], dim=1)
            _, h = expr.forward(model, x, cols, patch=(expr.DEPTH, values, None))
        else:
            h, _ = model(x, return_streams=True)
        logits = model.lm_head(norm(h[:, -1])).float()[:, :model.config.vocab_size]
        choice = (15*torch.tanh(logits/15)).argmax(dim=-1, keepdim=True)
        if forced is not None and step < forced.shape[1]:
            choice = forced[:, step:step+1]
        x = torch.cat((x, choice), 1)
    return [tok.decode(g[:g.index(end)] if end in g else g) for g in x[:, len(seed):].tolist()]


def forced(model, tok):
    rows = TASKS[expr.TRAIN:]
    prompts = [expr.prefix(tok, r, "rust") for r in rows]
    out = {}
    for n in (1, 2, 3, 4):
        starts = [tok.encode(" "+r["expr"])[:n] for r in rows]
        tails = expr.decode(model, tok, [p+s for p, s in zip(prompts, starts)])
        out[str(n)] = [tok.decode(s)+t for s, t in zip(starts, tails)]
    return out


def simulate(cache):
    model, tok = expr.load(cache, "large")
    cal = expr.calibration(model, tok)
    result = {"forced": forced(model, tok), "channel": {}}
    print("forced", {n: eq.audit(v)[1] for n, v in result["forced"].items()}, flush=True)
    out = result["channel"]
    out["none"] = generate(model, tok, {})
    out["first"] = generate(model, tok, {}, True)
    for gain in GAINS:
        for mode in ("serial", "once", "first", "omit0", "omit1", "omit2"):
            out[f"{mode}/{gain}"] = generate(model, tok, schedule(contrasts(cal), gain, mode), mode == "first")
        split = [generate(model, tok, schedule(contrasts(cal, fold), gain)) for fold in (0, 1)]
        out[f"held/{gain}"] = [split[sum(code) % 2][i] for i, code in enumerate(CODES)]
        print(gain, out[f"serial/{gain}"], flush=True)
    return result


def sources():
    read = json.loads(readout.RESULT.read_text(encoding="utf-8"))
    return {"true": np.tile(CODES, (8, 1)), "text": read["large"]["text"],
            "text_ru": read["ru"]["text"], **{k: row["last"] for k, row in read.items()}}


def evaluate(result):
    inputs = sources()
    # The held table combines two different receivers. Only the true code
    # selects the right split here. R694 evaluates predicted bits per split.
    return {mode: {src: eq.audit([table[i] for i in indices(codes)])[1]
                   for src, codes in inputs.items()
                   if src == "true" or not mode.startswith("held/")}
            for mode, table in result["channel"].items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            result = simulate(args.cache)
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    for name, rows in result["forced"].items():
        print("given", name, eq.audit(rows))
    print("mode", *sources())
    for name, scores in evaluate(result).items():
        print(name, *scores.values())
