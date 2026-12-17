"""R680. Contrast whole-block and within-block Core substitutions."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_bridge as base
from .nano_streams import forward, prompt, tasks, load

RESULT = base.TRIALS / "nano_boundary.json"
CUTS = ("core13", "before", "delta", "attention", "core14")


def run(model, tok, rows):
    import torch
    from nano_coder.gpt import norm
    ids = [tok.encode(" "+s)[0] for s in base.OPS]
    out = {k: [] for k in ("native", *CUTS)}
    for start in range(0, len(rows), 16):
        seq = [prompt(tok, r, "rust") for r in rows[start:start+16]]
        t = torch.tensor([s+[0]*(max(map(len, seq))-len(s)) for s in seq], device="cuda")
        pos = torch.tensor([len(s)-1 for s in seq], device="cuda")
        def predict(state):
            logits = model.lm_head(norm(state[torch.arange(len(state)), pos])).float()
            return logits[:, ids].argmax(dim=-1).tolist()
        saved, state = forward(model, t, pos, (13, "before", 14))
        expected, _ = model(t, return_streams=True)
        torch.testing.assert_close(state, expected, rtol=0, atol=0)
        out["native"].extend(predict(state))
        for shift in range(1, 4):
            donor = np.arange(16)//4*4+(np.arange(16)+shift)%4
            for cut in CUTS:
                layer = int(cut[4:]) if cut.startswith("core") else cut
                _, state = forward(model, t, pos, patch=(layer, saved[cut][donor], None))
                out[cut].extend(predict(state))
    return out


def evaluate(rows):
    initial = np.array(rows["native"]).reshape(-1, 4, 4)
    host = np.repeat(initial[:, None], 3, axis=1)
    donor = np.stack([np.roll(initial, -k, axis=-1) for k in range(1, 4)], axis=1)
    distinct = donor != host
    result = {}
    for cut in CUTS:
        new = np.array(rows[cut]).reshape(host.shape)
        result[cut] = [int(x.sum()) for x in (distinct, distinct & (new == donor),
                                               distinct & (new == host), ~distinct & (new != host))]
    return result


def snapshot(result):
    return dict(counts={k: evaluate(v) for k, v in result.items()},
                example={k: result["direct"][k][:16] for k in CUTS})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            model, tok = load(args.cache, "large")
            fresh, old = tasks()[96:], list(base.tasks())[96:]
            result = {k: run(model, tok, rows) for k, rows in (
                ("direct", fresh[:64]), ("stories", fresh[64:]),
                ("previous", old[:96]), ("previous_stories", old[96:]))}
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    for name, rows in result.items():
        print(name, evaluate(rows))
