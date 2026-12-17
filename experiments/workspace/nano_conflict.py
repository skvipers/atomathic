"""R679. Move Core between prompts that demand different operations."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_bridge as base
from .nano_streams import forward, prompt, tasks, load
from .nano_patch import FEATURES, SOURCES

RESULT = base.TRIALS / "nano_conflict.json"
LAYERS = tuple(range(10, 20))


def contexts():
    # Keep the story and integer type fixed. Use every different operator.
    i = np.arange(64)
    return {str(k): i//4*4+(i+k)%4 for k in (1, 2, 3)}


def simulate(cache):
    import torch
    from nano_coder.gpt import norm
    model, tok = load(cache, "large")
    ids = [tok.encode(" "+s)[0] for s in base.OPS]
    rows = tasks()[:160]
    native = np.load(FEATURES/"large.npz")["scores"][96:160].argmax(axis=1)
    def batch(items, neutral=False):
        seqs = [prompt(tok, r, "rust", neutral=neutral) for r in items]
        width = max(map(len, seqs))
        idx = torch.tensor([s+[0]*(width-len(s)) for s in seqs], device="cuda")
        return idx, torch.tensor([len(s)-1 for s in seqs], device="cuda")
    def classify(x, pos):
        logits = model.lm_head(norm(x[torch.arange(len(x)), pos])).float()
        return logits[:, ids].argmax(dim=-1).tolist()
    captures = {d: [] for d in LAYERS}
    ref = []
    for i in range(0, len(rows), 16):
        t, pos = batch(rows[i:i+16])
        saved, state = forward(model, t, pos, LAYERS)
        ref.extend(classify(state, pos))
        for d in LAYERS:
            captures[d].append(saved["core"+str(d)].float().cpu().numpy())
    np.testing.assert_array_equal(native, ref[96:])
    # Translate only the final source state into the target Core.
    coefficients = {}
    for key in SOURCES:
        x = base.normalize(np.load(FEATURES/(key+".npz"))["last"][:160].astype(float))
        coeff = np.zeros((64, 96))
        for typ in range(4):
            train = np.flatnonzero(np.arange(96)//4 % 4 == typ)
            test = np.flatnonzero(np.arange(64)//4 % 4 == typ)
            coeff[np.ix_(test, train)] = base.mapping(x[train], x[96+test])
        coefficients[key] = coeff
    out = dict(native=native.tolist(), layers={})
    prompts = {"neutral": batch(rows[96:], True)}
    for shift, ix in contexts().items():
        prompts[shift] = batch([rows[96+i] for i in ix])
    out["before"] = {}
    for context, (t, pos) in prompts.items():
        _, h = forward(model, t, pos)
        out["before"][context] = classify(h, pos)
    for d, tensors in captures.items():
        core = np.concatenate(tensors)
        transfers = {"oracle": core[96:]}
        transfers.update({k: w@core[:96] for k, w in coefficients.items()})
        out["layers"][str(d)] = {}
        for key, x in transfers.items():
            runs = {}
            v = torch.as_tensor(x, device="cuda")
            for context, (t, pos) in prompts.items():
                _, h = forward(model, t, pos, patch=(d, v, None))
                runs[context] = classify(h, pos)
            out["layers"][str(d)][key] = runs
        print("finished", d, flush=True)
    return out


def evaluate(result):
    donor = np.array(result["native"])
    before = np.concatenate([result["before"][i] for i in contexts()])
    repeated = np.tile(donor, 3)
    distinct = before != repeated
    truth = np.arange(len(donor)) % 4
    stats = {}
    for depth, methods in result["layers"].items():
        stats[depth] = {}
        for method, runs in methods.items():
            neutral = np.array(runs["neutral"])
            conflict = np.concatenate([runs[i] for i in contexts()])
            stats[depth][method] = list(map(int, [
                (neutral == donor).sum(), (neutral == truth).sum(), distinct.sum(),
                (distinct & (conflict == repeated)).sum(),
                (distinct & (conflict == before)).sum(),
                (conflict == np.tile(truth, 3)).sum()]))
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            result = simulate(args.cache)
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    for d, stats in evaluate(result).items():
        print(d, stats)
