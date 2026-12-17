"""R704. Same prefix b /, different batch and padding shapes in BF16."""
import argparse
import json
from pathlib import Path

from . import nano_stop as stop

RESULT = stop.cues.expr.base.TRIALS / "nano_margin.json"


def predict(model, tok, v, size, suffix, replay):
    import torch
    from nano_coder.gpt import norm
    expr = stop.cues.expr
    seed = expr.prefix(tok, {"en": "Compute the result."}, "rust", stop.signature(5))
    ids = torch.tensor([seed+tok.encode(" b /")+suffix]*size, device="cuda")
    assert len(tok.encode(" b /")) == 2
    pos = (len(seed)-1+torch.arange(2, device="cuda")).expand(size, -1)
    if replay:
        vectors = []
        for j in range(2):
            states, _ = expr.forward(model, ids[:, :len(seed)+j].contiguous(), pos[:, j], (expr.DEPTH,))
            vectors.append(states["core"+str(expr.DEPTH)])
        native = torch.stack(vectors, dim=1)
    else:
        states, _ = expr.forward(model, ids, pos, (expr.DEPTH,))
        native = states["core"+str(expr.DEPTH)]
    values = native.float()+torch.tensor(v[:2], device="cuda")
    _, h = expr.forward(model, ids, pos, patch=(expr.DEPTH, values, None))
    z = model.lm_head(norm(h[:, len(seed)+1])).float()[:, :model.config.vocab_size]
    logits = 15*torch.tanh(z/15)
    assert (logits.argmax(-1) == logits[0].argmax()).all()
    return logits[0]


def run(cache):
    import torch
    model, tok = stop.cues.expr.load(cache, "large")
    model.requires_grad_(False)
    v, trace = stop.fit(model, tok, 5, 2)
    a, e = (tok.encode(" "+s)[0] for s in "ae")
    data = {}
    with torch.no_grad():
        for size in (1, 8, 16, 24):
            for replay in (False, True):
                for pad in (0, 1, 3, 6):
                    def probe(suffix):
                        return predict(model, tok, v, size, suffix, replay)
                    scores = probe([0]*pad)
                    changed = probe([a]*pad)
                    other = probe([e]*pad)
                    diff = max((x-scores).abs().max().item() for x in (changed, other))
                    data[f"{size}/{int(replay)}/{pad}"] = [
                        tok.decode([scores.argmax().item()]).strip(),
                        round(float(scores[a]-scores[e]), 6), diff]
    return {"trace": trace, "results": data}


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
    for name, row in result["results"].items():
        print(name, *row)
