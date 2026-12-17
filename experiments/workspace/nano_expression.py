"""R682 and R685. Recover operand order and two operations in a free continuation."""
import argparse
import gc
import json
import re
from itertools import product
from pathlib import Path

import numpy as np

from . import nano_bridge as base
from .nano_streams import forward, load

RESULT = base.TRIALS / "nano_expression.json"
SIG = "fn calc(a: i32, b: i32, c: i32) -> i32"
TRAIN = 32
DEPTH = 16
PATTERN = re.compile(r"^\s*([ab])\s*([+*/-])\s*([ab])\s*([+*/-])\s*c\s*}")


def tasks():
    # Order, first sign and second sign are independently balanced within each template.
    for family in range(12):
        for swap, div, minus in product(range(2), repeat=3):
            x, y = "ba" if swap else "ab"
            op, other = "-/"[div], "+-"[minus]
            expr = f"{x} {op} {y} {other} c"
            first = (f"subtract {y} from {x}", f"divide {x} by {y}")[div]
            second = ("add c", "subtract c")[minus]
            noun = ("difference", "quotient")[div]
            phrase = f"{x} {('minus', 'divided by')[div]} {y}"
            change = ("increase", "decrease")[minus]
            suffix = ("plus", "minus")[minus]
            en = (
                f"Return {expr}",
                f"First {first}, then {second}.",
                f"Calculate {phrase} {suffix} c.",
                f"Compute the {noun} of {x} and {y}, then {second}.",
                f"Evaluate this expression: {expr}.",
                f"The result must be {expr}",
                f"Implement the formula {expr} in Rust.",
                f"Given a, b and c, output {expr}.",
                f"Please {first}. Then {second} to finish.",
                f"Take the {noun} of {x} and {y} and {change} it by c.",
                f"Find {phrase}. Return that value {suffix} c.",
                f"Start with {x}. {('Subtract', 'Divide by')[div]} {y}. {second.capitalize()}.",
            )[family]
            step = (f"вычти {y} из {x}", f"раздели {x} на {y}")[div]
            last = ("прибавь c", "вычти c")[minus]
            name = ("разность", "частное")[div]
            term = f"{x} {('минус', 'разделить на')[div]} {y}"
            word = ("плюс", "минус")[minus]
            ru = (
                f"Верни {expr}",
                f"Сначала {step}, затем {last}.",
                f"Вычисли {term} {word} c.",
                f"Вычисли {name} {x} и {y}, затем {last}.",
                f"Вычисли выражение: {expr}.",
                f"Результат должен быть {expr}",
                f"Реализуй формулу {expr} на Rust.",
                f"Даны a, b и c. Выведи {expr}.",
                f"Пожалуйста, {step}. Затем {last}.",
                f"Возьми {name} {x} и {y} и {('увеличь', 'уменьши')[minus]} на c.",
                f"Найди {term}. Верни результат {word} c.",
                f"Начни с {x}. {('Вычти', 'Раздели на')[div]} {y}. {last.capitalize()}.",
            )[family]
            yield {"en": en, "ru": ru, "expr": expr, "bits": (swap, div, minus)}


def prefix(tok, row, lang, signature=SIG):
    text = row["en" if lang == "rust" else lang]
    if lang == "rust":
        text = f"Write a Rust function. {text}\nSignature: {signature}"
    else:
        text += ("\nЗапиши выражение." if lang == "ru" else "\nWrite the expression.")
    return ([tok.get_bos_token_id(), tok.encode_special("<|user_start|>")] + tok.encode(text)
            + [tok.encode_special("<|user_end|>"), tok.encode_special("<|assistant_start|>")]
            + (tok.encode(signature+" {") if lang == "rust" else []))


def pad(seqs):
    import torch
    width = max(map(len, seqs))
    t = torch.tensor([s+[0]*(width-len(s)) for s in seqs], device="cuda")
    return t, torch.tensor([len(s)-1 for s in seqs], device=t.device)


def extract_source(model, tok, lang):
    import torch
    from nano_coder.gpt import norm
    ids = [tok.encode(" "+s)[0] for s in base.OPS]
    seqs = [prefix(tok, row, lang) for row in tasks()]
    buffers = []
    for i in range(0, len(seqs), 16):
        t, pos = pad(seqs[i:i+16])
        x, _ = model(t, return_streams=True)
        last = x[torch.arange(len(t)), pos]
        scores = model.lm_head(norm(last)).float()[:, ids]
        buffers.append((last.float().cpu().numpy(), scores.cpu().numpy()))
    return tuple(np.concatenate(v).astype(float) for v in zip(*buffers))


def coefficients(hidden, scores):
    def fit(x):
        return base.mapping(x[:TRAIN], x[TRAIN:])
    w = fit(base.normalize(hidden))
    rng = np.random.default_rng(682)
    perm = np.concatenate([rng.permutation(t) for t in np.arange(TRAIN).reshape(-1, 8)])
    return {"last": w, "four": fit(scores-scores.mean(axis=1, keepdims=True)),
            "shuffle": w[:, perm]}


def calibration(model, tok):
    import torch
    rows = list(tasks())[:TRAIN]
    seqs = [prefix(tok, row, "rust") for row in rows]
    buf = []
    for i in range(0, TRAIN, 16):
        batch = []
        for s, row in zip(seqs[i:i+16], rows[i:i+16]):
            tokens = tok.encode(" "+row["expr"])
            assert [tok.decode([t]).strip() for t in tokens] == row["expr"].split()
            batch.append(s+tokens[:3])
        t, pos = pad(batch)
        cols = pos[:, None] - torch.arange(3, -1, -1, device=t.device)
        # Capture all four positions from a single causal pass, without future context.
        states, _ = forward(model, t, cols, (DEPTH,))
        buf.append(states["core"+str(DEPTH)].float().cpu().numpy())
    return np.concatenate(buf)


def decode(model, tok, seqs, transfer=None, steps=0, donor=None):
    """No expected answer enters decoding. Re-evaluate the generated prefix each step."""
    import torch
    from nano_coder.gpt import norm
    generated = [[] for _ in seqs]
    history = [[] for _ in seqs]
    end = tok.encode_special("<|assistant_end|>")
    for step in range(8):
        for start in range(0, len(seqs), 16):
            ix = range(start, start+16)
            t, pos = pad([seqs[i]+generated[i] for i in ix])
            if step < steps:
                if donor is not None:
                    original, where = pad([donor[i]+generated[i] for i in ix])
                    states, _ = forward(model, original, where, (DEPTH,))
                    v = states["core"+str(DEPTH)]
                else:
                    v = torch.as_tensor(transfer[start:start+16, step], device=t.device)
                for i, vector in zip(ix, v):
                    history[i].append(vector)
            # Replay prior substitutions at the same prefix positions so their
            # downstream attention keys and values persist throughout decoding.
            if steps:
                values = torch.stack([torch.stack(history[i]) for i in ix])
                cols = torch.tensor([len(seqs[i])-1 for i in ix], device=t.device)[:, None]
                cols = cols + torch.arange(values.size(1), device=t.device)
                _, x = forward(model, t, cols, patch=(DEPTH, values, None))
            else:
                x, _ = model(t, return_streams=True)
            logits = model.lm_head(norm(x[torch.arange(len(t)), pos])).float()[:, :model.config.vocab_size]
            choice = (15*torch.tanh(logits/15)).argmax(dim=-1).tolist()
            for i, token in zip(ix, choice):
                generated[i].append(token)
    return [tok.decode(g[:g.index(end)] if end in g else g) for g in generated]


def simulate(cache):
    import torch
    sources = {}
    for key in ("small", "omi"):
        model, tok = load(cache, key)
        for lang in (("rust",) if key == "small" else ("en", "ru")):
            sources[lang] = coefficients(*extract_source(model, tok, lang))
        del model, tok
        gc.collect()
        torch.cuda.empty_cache()
        print("features", key, flush=True)
    model, tok = load(cache, "large")
    cal = calibration(model, tok)
    original = [prefix(tok, row, "rust") for row in list(tasks())[TRAIN:]]
    neutral = [prefix(tok, {"en": "Compute the result."}, "rust")]*len(original)
    out = {"native": decode(model, tok, original), "neutral": decode(model, tok, neutral)}
    for n in (1, 4):
        out[f"oracle/{n}"] = decode(model, tok, neutral, steps=n, donor=original)
    for lang, methods in sources.items():
        for key, w in methods.items():
            projected = np.einsum("ij,jkl->ikl", w, cal)
            for n in (1, 4):
                out[f"{lang}/{key}/{n}"] = decode(model, tok, neutral, projected, n)
        print("finished", lang, flush=True)
    return out


def evaluate(result):
    expected = [r["expr"].split() for r in list(tasks())[TRAIN:]]
    def metrics(p, t):
        m = PATTERN.match(p)
        return [bool(re.match(r"^\s*"+t[0]+r"\b", p)), bool(m),
                bool(m and m[1]+m[3] == t[0]+t[2]),
                bool(m and m[2] == t[1]), bool(m and m[4] == t[3]),
                bool(m and list(m.groups()) == t[:4])]
    out = {}
    for key, tails in result.items():
        rows = np.array([metrics(p, t) for p, t in zip(tails, expected, strict=True)])
        out[key] = rows.reshape(2, 32, -1).sum(axis=1).tolist()
    return out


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
    print("first operand, shape, order, op1, op2, exact")
    for mode, counts in evaluate(result).items():
        print(mode, *counts)
