"""R676–678. Replace one position of Core or Mantle in a neutral Rust context."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_bridge as base
from .nano_streams import DEPTHS, load, prompt, tasks

RESULT = base.TRIALS / "nano_patch.json"
PREVIOUS = base.TRIALS / "nano_patch_previous.json"
FEATURES = base.ROOT / ".lab" / "streams"
SOURCES = ("small", "en", "ru")


def weights(src, index, middle):
    def fit(x):
        return base.mapping(x[:24], x[24:])
    def vectors(key):
        return base.normalize(src[key][index].astype(float))
    scores = src["scores"][index].astype(float)
    controls = dict(last=fit(vectors("last")),
                    four=fit(scores-scores.mean(axis=1, keepdims=True)))
    core = vectors("core"+str(middle))
    mantle = vectors("mantle"+str(middle))
    joint = fit(np.column_stack((core, mantle)))
    rng = np.random.default_rng(676)
    perm = np.concatenate([rng.permutation(t) for t in np.arange(24).reshape(6, 4)])
    return dict(core=fit(core), mantle=fit(mantle), both=joint, **controls, shuffled=joint[:, perm])


def patches(data, index, depth):
    target = data["large"]
    x, m = [target[name+str(depth)][index] for name in ("core", "mantle")]
    yield "oracle/core", x[24:], None
    yield "oracle/mantle", None, m[24:]
    yield "oracle/both", x[24:], m[24:]
    for key in SOURCES:
        coefficients = weights(data[key], index, 5 if key == "small" else 6)
        for method, w in coefficients.items():
            yield key+"/"+method, (w @ x[:24] if method != "mantle" else None), (
                w @ m[:24] if method != "core" else None)


def generate(model, tok, seq, patch, count, check=False):
    import torch
    from nano_coder.engine import KVCache
    from nano_coder.gpt import COMPUTE_DTYPE, norm
    from .nano_streams import forward
    t = torch.tensor([seq]*count, device="cuda")
    cfg = model.config
    kv = KVCache(count, cfg.n_kv_head, len(seq)+5, cfg.n_embd//cfg.n_head,
                 cfg.n_layer, t.device, COMPUTE_DTYPE)
    _, state = forward(model, t, -1, patch=patch, cache=kv)
    logits = model.lm_head(norm(state[:, -1])).float()[:, :cfg.vocab_size]
    logits = 15*torch.tanh(logits/15)
    if check:
        regular = model(t)[:, -1]
        assert torch.equal(regular.argmax(dim=-1), logits.argmax(dim=-1))
    ids = [tok.encode(" "+s)[0] for s in base.OPS]
    choice = logits[:, ids].argmax(dim=-1).tolist()
    generated = []
    for step in range(5):
        token = logits.argmax(dim=-1)
        generated.append(token)
        if step < 4:
            logits = model(token[:, None], kv_cache=kv)[:, -1]
    result = torch.stack(generated, dim=1).tolist()
    if check:
        # Compare cached continuation with an independent, uncached replay.
        replay = t
        for step in range(5):
            _, state = forward(model, replay, len(seq)-1, patch=patch)
            y = model.lm_head(norm(state[:, -1])).float()[:, :cfg.vocab_size]
            next_id = (15*torch.tanh(y/15)).argmax(dim=-1)
            assert next_id.tolist() == [r[step] for r in result]
            replay = torch.cat((replay, next_id[:, None]), dim=1)
    end = tok.encode_special("<|assistant_end|>")
    return choice, [tok.decode(r[:r.index(end)] if end in r else r) for r in result]


def simulate(cache, previous=False):
    import torch
    model, tok = load(cache, "large")
    folder = FEATURES.with_name("streams-previous") if previous else FEATURES
    data = {k: dict(np.load(folder / (k+".npz"))) for k in (*SOURCES, "large")}
    rows = list(base.tasks()) if previous else tasks()
    if previous:
        for key in (*SOURCES, "large"):
            with np.load(FEATURES / (key+".npz")) as fresh:
                for field in fresh.files:
                    np.testing.assert_array_equal(fresh[field][:base.TRAIN], data[key][field][:base.TRAIN])
    size = len(rows)-base.TRAIN
    native = data["large"]["scores"][base.TRAIN:].argmax(axis=1)
    out = {"native": native.tolist(), "runs": {}, "tokens": []}
    for typ in range(4):
        index = np.flatnonzero(np.arange(len(rows))//4 % 4 == typ)
        seq = prompt(tok, rows[index[0]], "rust", neutral=True)
        assert all(prompt(tok, rows[i], "rust", neutral=True) == seq for i in index)
        def run(name, patch=None):
            ans, tails = generate(model, tok, seq, patch, size//4, check=patch is None and typ == 0)
            dst = out["runs"].setdefault(name, {"pred": [None]*size, "tail": [None]*size})
            for i, action, tail in zip(index[24:], ans, tails, strict=True):
                if tail not in out["tokens"]:
                    out["tokens"].append(tail)
                dst["pred"][i-base.TRAIN] = action
                dst["tail"][i-base.TRAIN] = out["tokens"].index(tail)
        run("neutral")
        for depth in DEPTHS:
            for name, core, mantle in patches(data, index, depth):
                patch = (depth, *[torch.as_tensor(z, device="cuda") if z is not None else None
                                  for z in (core, mantle)])
                run(f"{depth}/{name}", patch)
            print("finished", base.TYPES[typ], depth, flush=True)
    return out


def evaluate(result):
    import re
    truth = np.arange(len(result["native"])) % 4
    native = np.array(result["native"])
    tails = result["tokens"]
    metrics = {}
    for key, row in result["runs"].items():
        pred = np.array(row["pred"])
        free = np.array([tails[i] for i in row["tail"]])
        complete = np.array([bool(re.match(r"^\s*"+re.escape(base.OPS[op])+r"\s*b\s*}", s))
                             for op, s in zip(truth, free)])
        metrics[key] = [[int(v[part].sum()) for v in (pred==truth, pred==native, complete)]
                        for part in splits(result)]
    return metrics


def splits(result):
    n = len(result["native"])
    return slice(0, n-128), slice(n-128, n)


def snapshot(result):
    """Keep i32 continuations as examples, aggregate all four types."""
    examples = np.flatnonzero(np.arange(192)//4 % 4 == 0)
    rows = tasks()[base.TRAIN:]
    return dict(scores=evaluate(result), tokens=result["tokens"],
                examples=[[rows[i][lang] for lang in ("ru", "en")] for i in examples],
                tails={k: [r["tail"][i] for i in examples] for k, r in result["runs"].items()})


def report(result):
    truth = np.arange(len(result["native"])) % 4
    print("Native", [sum(np.array(result["native"])[s] == truth[s]) for s in splits(result)])
    print("correct / match native / correct expression closed in five greedy tokens")
    for key, row in evaluate(result).items():
        print(key, *row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--previous", action="store_true")
    args = parser.parse_args()
    path = PREVIOUS if args.previous else RESULT
    if args.cache:
        import torch
        with torch.inference_mode():
            result = simulate(args.cache, args.previous)
        if args.save:
            path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":"))+"\n",
                              encoding="utf-8")
    else:
        result = json.loads(path.read_text(encoding="utf-8"))
    report(result)
