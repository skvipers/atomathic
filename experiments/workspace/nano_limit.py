"""R702–703. Probe the b / a error and the length limit with a longer signature."""
import argparse
import json
from pathlib import Path

from . import nano_stop as stop, nano_repeat as repeat

RESULT = stop.cues.expr.base.TRIALS / "nano_limit.json"


def branches(tables):
    """For each prefix, require both stop signs and both one-step continuations."""
    passing = {}
    for key, rows in tables.items():
        passing[int(key)] = {c for c, s in zip(stop.cases(int(key)), rows, strict=True)
                             if stop.words(s) == stop.tokens(c)}
    out = {}
    for n in range(1, len(tables)):
        prefixes = [c[:-1] for c in stop.cases(n)[::2]]
        out[n] = [c for c in prefixes
                  if all(c+(a,) in passing[n] for a in (0, 1))
                  and all(c+(a,b) in passing[n+1] for a in (0, 1) for b in (0, 1))]
    return out


def snapshot(result):
    view = repeat.snapshot(json.loads(stop.RESULT.read_text(encoding="utf-8")),
                           json.loads(repeat.RESULT.read_text(encoding="utf-8")))
    for arity, name in (("5", "five"), ("7", "seven")):
        if arity in result:
            view[name] = {n: {"full": [" ".join(stop.words(s)) for s in rows]}
                          for n, rows in result[arity]["tables"].items()}
    return view


def audit(model, tok, v):
    import torch
    from nano_coder.gpt import norm
    expr = stop.cues.expr
    seed = expr.prefix(tok, {"en": "Compute the result."}, "rust", stop.signature(5))
    rows = stop.cases(1)+stop.cases(2)
    tails = [tok.encode(" "+" ".join(stop.tokens(c))) for c in rows]
    ids = torch.tensor([seed+t[:-1]+[0]*(6-len(t)) for t in tails], device="cuda")
    pos = (len(seed)-1+torch.tensor(stop.POSITIONS[:4], device="cuda")).expand(len(rows), -1)
    states, _ = expr.forward(model, ids, pos, (expr.DEPTH,))
    base = states["core"+str(expr.DEPTH)].float()
    values = base+torch.tensor(stop.weights(rows, 2), device="cuda")@torch.tensor(v, device="cuda")
    _, h = expr.forward(model, ids, pos, patch=(expr.DEPTH, values, None))
    z = model.lm_head(norm(h[:, -6:])).float()[:, :, :model.config.vocab_size]
    logits = 15*torch.tanh(z/15)
    answers = logits.argmax(-1).tolist()
    hits = sum(sum(x == y for x, y in zip(got, target)) for got, target in zip(answers, tails))
    i = rows.index((1, 1, 0))
    a, e = (tok.encode(" "+name)[0] for name in "ae")
    sample = tok.decode([answers[i][2]]).strip()
    margin = float(logits[i, 2, a]-logits[i, 2, e])
    short = stop.decode(model, tok, 5, v, 1)
    return dict(correct=hits, teacher=sample, margin=round(margin, 6), short=short)


def run(cache):
    import torch
    model, tok = stop.cues.expr.load(cache, "large")
    model.requires_grad_(False)
    checkpoints = dict.fromkeys((179, 180, 360))
    v, trace = stop.fit(model, tok, 5, 2, steps=360, checkpoints=checkpoints)
    with torch.no_grad():
        audit_log = {str(k): audit(model, tok, vector) for k, vector in checkpoints.items()}
        print(audit_log, flush=True)
        tables = {str(n): stop.decode(model, tok, 5, v, n) for n in range(1, 5)}
    long_v, long_trace = stop.fit(model, tok, 7, 2, steps=360)
    longer = {}
    with torch.no_grad():
        for n in range(1, 7):
            longer[str(n)] = stop.decode(model, tok, 7, long_v, n)
            print(n, stop.score(longer[str(n)], n), flush=True)
    return {"audit": audit_log, "5": {"trace": trace, "tables": tables},
            "7": {"trace": long_trace, "tables": longer}}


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
    for step, log in result["audit"].items():
        print(step, log["correct"], log["teacher"], log["margin"], log["short"][6])
    for arity in ("5", "7"):
        for n, table in result[arity]["tables"].items():
            print(arity, n, repeat.pairs(table, int(n)), stop.score(table, int(n)))
        print("all branches", {n: len(v) for n, v in branches(result[arity]["tables"]).items()})
