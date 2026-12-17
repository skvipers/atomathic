"""R683–684. Transfer selected head outputs before the projection of block 14."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np

from . import nano_bridge as base
from .nano_streams import DIRECT, load, prompt

RESULT = base.TRIALS / "nano_heads.json"
HEADS = tuple(range(20))
NEW = [
    "Produce the sum of a and b|Produce the difference a minus b|Produce the product of a and b|Produce the quotient a over b",
    "The function should add b to a|The function should subtract b from a|The function should multiply a by b|The function should divide a by b",
    "Output a plus b|Output a minus b|Output a times b|Output a divided by b",
    "Apply addition to the two inputs|Apply subtraction to the two inputs in order|Apply multiplication to the two inputs|Apply division to the two inputs in order",
]


def conditions():
    old = list(base.tasks(DIRECT))
    fresh = list(base.tasks([(text, text) for text in NEW]))
    shifted = [dict(r, prefix=r["prefix"][:-1]+"let result = a") for r in fresh]
    return {"discovery": old, "new": fresh, "shift": shifted}


def subsets(top):
    return [s for n in range(1, len(top)+1) for s in combinations(top, n)]


def tag(group):
    return "+".join(str(h+1) for h in sorted(group)) or "none"


def targets():
    host = np.arange(64)
    return np.concatenate([host//4*4+(host+k)%4 for k in (1, 2, 3)])


def metrics(logits, native):
    donor = native[targets()].argmax(axis=1)
    host = np.tile(native.argmax(axis=1), 3)
    distinct = donor != host
    pred = logits.argmax(axis=1)
    def margin(x):
        return (x[np.arange(len(x)), donor] - x[np.arange(len(x)), host])[distinct]
    gain = margin(logits) - margin(np.tile(native, (3, 1)))
    return [int(distinct.sum()), int((distinct & (pred == donor)).sum()),
            int((distinct & (pred == host)).sum()), round(float(gain.mean()), 6),
            int((~distinct & (pred != host)).sum())]


def select_heads(rows):
    return tuple(sorted(HEADS, key=lambda i: (-rows[tag([i])][3], i))[:4])


def simulate(model, tok):
    import torch
    from nano_coder.gpt import norm
    cfg = model.config
    assert cfg.n_head == 20 and cfg.n_embd == 1280
    projection = model.transformer.h[13].attn.c_proj
    ids = [tok.encode(" "+s)[0] for s in base.OPS]
    out = {}
    top = None
    for name, examples in conditions().items():
        seqs = [prompt(tok, r, "rust") for r in examples]
        batches = []
        for start in range(0, 64, 16):
            seq = seqs[start:start+16]
            w = max(map(len, seq))
            t = torch.tensor([s+[0]*(w-len(s)) for s in seq], device="cuda")
            pos = torch.tensor([len(s)-1 for s in seq], device="cuda")
            batches.append((t, pos))
        index = torch.arange(16, device="cuda")

        def forward(t, pos, shift, group):
            def replace(module, args):
                x = args[0].clone()
                y = x[index, pos].reshape(16, 20, 64)
                donor = index//4*4+(index+shift)%4
                cols = list(group)
                y[:, cols] = y[donor][:, cols]
                x[index, pos] = y.flatten(1)
                return (x,)
            hook = projection.register_forward_pre_hook(replace) if group else None
            try:
                h, _ = model(t, return_streams=True)
                return model.lm_head(norm(h[index, pos])).float()[:, ids]
            finally:
                if hook is not None:
                    hook.remove()

        native = torch.cat([forward(t, p, 0, ()) for t, p in batches]).cpu().numpy()
        results = {}
        def probe(group):
            if tag(group) in results:
                return
            scores = torch.cat([forward(t, p, shift, group) for shift in range(1, 4)
                                for t, p in batches]).cpu().numpy()
            results[tag(group)] = metrics(scores, native)

        probe(HEADS)
        for h in HEADS:
            probe((h,))
        if top is None:
            top = select_heads(results)
            out["top"] = [i+1 for i in top]
        for group in subsets(top):
            probe(group)
        probe(tuple(h for h in HEADS if h not in top))
        for h in top:
            probe(tuple(j for j in HEADS if j != h))
        out[name] = dict(native=native.argmax(axis=1).tolist(), results=results)
        print(name, out["top"], results[tag(HEADS)], results[tag(top)], flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            result = simulate(*load(args.cache, "large"))
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    for name in conditions():
        print(name)
        for group, row in result[name]["results"].items():
            print(group, *row)
