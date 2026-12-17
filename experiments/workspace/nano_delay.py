"""R708–709, R712. Delayed bit, two input bits, and control by a Russian readout."""
import argparse
import gc
import json
from itertools import product
from pathlib import Path

import numpy as np

from . import nano_stop as stop

expr = stop.cues.expr
RESULT = expr.base.TRIALS / "nano_delay.json"
KINDS = ("direct", "early", "xor")
PROMPTS = (
    ("Верни {x}.", "Верни {x}, затем прибавь c."),
    ("Вычисли только {x}.", "Вычисли {x} и добавь c."),
    ("Нужен ответ {x}.", "Нужен ответ {x} + c."),
    ("Результат равен {x}.", "Результат равен {x} плюс c."),
    ("Закончи на {x}.", "Закончи на {x} + c."),
    ("Найди {x} и остановись.", "Найди {x} и увеличь результат на c."),
    ("После {x} ничего не прибавляй.", "После {x} прибавь c."),
    ("Вычислив {x}, выведи результат.", "Вычислив {x}, сложи результат с c."),
)


def cases(kind):
    return list(product((0, 1), repeat=4 if kind == "xor" else 3))


def goal(code):
    a, d, b, *late = code
    return (a, d, 0, 0) if b ^ sum(late) else (a, d, 0)


def design(kind, rows):
    w = np.zeros((len(rows), 3, len(rows[0])), dtype=np.float32)
    for j, t in enumerate((0, 1, 2 if kind == "direct" else 0, 2)[:len(rows[0])]):
        w[:, t, j] = 2*np.array(rows)[:, j]-1
    return w


def texts():
    for pair in PROMPTS:
        for i,j,b in cases("early"):
            x = " ".join(stop.tokens((i,j,0))[:3])
            yield pair[b].format(x=x)


def controller(cache):
    import torch
    model, tok = expr.load(cache, "omi")
    prompts = list(texts())
    seqs = [expr.prefix(tok, {"ru": text}, "ru") for text in prompts]
    vectors = []
    with torch.inference_mode():
        for i in range(0, len(seqs), 16):
            t, pos = expr.pad(seqs[i:i+16])
            h, _ = model(t, return_streams=True)
            vectors.append(h[torch.arange(len(t)), pos].float().cpu().numpy())
    labels = np.arange(32)%2
    out = {}
    for key, x in (("omi", np.concatenate(vectors)), ("text", expr.base.text_vectors(prompts))):
        x = expr.base.normalize(x.astype(float))
        score = expr.base.mapping(x[:32], x[32:]) @ labels
        out[key] = (score >= .5).astype(int).tolist()
    return out


def run(cache):
    import torch
    result = {"controller": controller(cache)}
    gc.collect()
    torch.cuda.empty_cache()
    model, tok = expr.load(cache, "large")
    model.requires_grad_(False)
    for kind in KINDS:
        codes = cases(kind)
        result[kind] = {}
        for fold in (-1, 0, 1):
            train = [r for r in codes if (r[0]^r[1]) != fold]
            v, trace = stop.fit_schedule(model, tok, 3, [goal(c) for c in train],
                                         design(kind, train), 180)
            data = {"trace": trace}
            with torch.no_grad():
                for omit in range(1, len(codes[0])):
                    w = design(kind, codes)
                    if omit > 1:
                        w[:, :, omit] = 0
                    offsets = w @ v
                    cues = {p: offsets[:, j] for j, p in enumerate(stop.POSITIONS[:3])}
                    data["all" if omit == 1 else f"omit{omit}"] = stop.cues.generate(model, tok, cues)
            result[kind][str(fold)] = data
            print(kind, fold, trace[-1], data["all"], flush=True)
    return result


def correct(c, s):
    return stop.words(s) == stop.tokens(goal(c))


def summary(result):
    out = {}
    for kind in KINDS:
        for test in (False, True):
            rows = cases(kind)
            tables = [result[kind][str(c[0]^c[1] if test else -1)] for c in rows]
            for mode in tables[0]:
                if mode == "trace":
                    continue
                ok = [correct(c, t[mode][i]) for i, (c, t) in enumerate(zip(rows, tables))]
                n = len(rows)//4
                out[f"{kind}/{int(test)}/{mode}"] = [sum(ok), sum(all(ok[i:i+n]) for i in range(0,len(ok),n))]
    for key, bits in result["controller"].items():
        out[key] = [sum(b == i%2 for i, b in enumerate(bits))]
        for kind in KINDS[:2]:
            table = result[kind]["-1"]["all"]
            out[key].append(sum(correct(c, table[i%8//2*2+b])
                                for i, (b,c) in enumerate(zip(bits,cases(kind)*4,strict=True))))
    return out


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
    print(summary(result))
