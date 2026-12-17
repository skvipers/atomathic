"""R716–717. A three-bit alphabet over the XOR receiver and held-out openings."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_delay as d

RESULT = d.expr.base.TRIALS / "nano_letter.json"
LETTER = "Привет, Дим!"
CODES = d.cases("xor")
ALPHABET = [" ".join(d.stop.tokens(d.goal(c))) for c in d.cases("early")]
TIMES = (0, 1, 3)


def encode(text):
    bits = "".join(f"{b:08b}" for b in text.encode("utf-8"))
    return [int(bits[i:i+3].ljust(3, "0"), 2) for i in range(0, len(bits), 3)]


def decode(table):
    # A byte string has at most two trailing pad bits. No original text or input codes needed.
    bits = "".join(f'{ALPHABET.index(" ".join(d.stop.words(s))):03b}' for s in table)
    n = len(bits)//8*8
    if len(bits)-n > 2 or "1" in bits[n:]:
        raise ValueError("Invalid padding")
    return bytes(int(bits[i:i+8], 2) for i in range(0, n, 8)).decode("utf-8")


def inputs(symbols):
    return [(v>>2, v>>1&1, i&1, (i&1)^(v&1)) for i,v in enumerate(symbols)]


def signals(v, rows):
    return d.design("xor", rows) @ np.asarray(v, dtype=np.float32)


def fit(model, tok, rows):
    start = np.zeros((4, model.config.n_embd), dtype=np.float32)
    start[2:] = np.random.default_rng(1).normal(0, .5, start[2:].shape)
    v, _ = d.stop.fit_schedule(model, tok, 3, [d.goal(c) for c in rows],
                               d.design("xor", rows), 180, initial=start)
    return v


def receive(model, tok, packet, forced=None):
    import torch
    out = []
    with torch.inference_mode():
        for i in range(0,len(packet),16):
            batch = packet[i:i+16]
            w = np.pad(batch, ((0,16-len(batch)), (0,0), (0,0)))
            by = {p:w[:,j] for j,p in enumerate(TIMES)}
            out.extend(d.stop.cues.generate(model, tok, by, forced=forced)[:len(batch)])
    return out


def send(model, tok, vectors, text):
    msg = signals(vectors,inputs(encode(text)))
    changed = msg.copy()
    changed[:,2] *= -1
    return {"actual":receive(model, tok, msg), "late_flip":receive(model, tok, changed),
            "silence":receive(model, tok, np.zeros_like(msg))}


def run(cache, text, replay=False):
    import torch
    model, tok = d.expr.load(cache, "large")
    model.requires_grad_(False)
    if replay:
        v = json.loads(RESULT.read_bytes())["vectors"]
        return send(model, tok, v, text)
    v = fit(model,tok,CODES)
    # Force binary32 -> JSON -> binary32 before even the first transmission.
    v = json.loads(json.dumps(v.tolist()))
    result = send(model, tok, v, text)
    print("received", decode(result["actual"]), flush=True)
    result["vectors"] = v
    result["openings"] = []
    prefix = [d.stop.tokens(d.goal(c))[:3] for c in CODES]
    tokens = [tok.encode(" "+" ".join(p)) for p in prefix]
    assert all([tok.decode([x]).strip() for x in t] == p for t,p in zip(tokens,prefix))
    fixed = torch.tensor(tokens,device="cuda")
    for group in range(4):
        train = [c for i,c in enumerate(CODES) if i//4 != group]
        packet = signals(fit(model,tok,train),CODES)
        tables = {key: receive(model,tok,packet,f) for key,f in (("free",None),("fixed",fixed))}
        print(group, tables["free"][group*4:group*4+4], tables["fixed"][group*4:group*4+4], flush=True)
        result["openings"].append(tables)
    return result


def metrics(data):
    out = {}
    for mode in ("free","fixed"):
        table = [data["openings"][i//4][mode][i] for i in range(16)]
        expected = [d.stop.tokens(d.goal(c)) for c in CODES]
        pairs = list(zip(map(d.stop.words,table),expected))
        good = [a[3:] == b[3:] for a,b in pairs]
        out[mode] = [sum(a==b for a,b in pairs),sum(good),
                     sum(all(good[i:i+4]) for i in range(0,16,4))]
    return out


def snapshot(data):
    seen = {}
    for code, s in zip(inputs(encode(LETTER)), data["actual"], strict=True):
        body = " ".join(d.stop.words(s))
        if seen.setdefault(code, body) != body:
            raise ValueError("Inconsistent response")
    return {"alphabet": ALPHABET, "table": [seen[c] for c in CODES],
            "samples": signals(data["vectors"], CODES)[:, :, :6].astype(float).round(5).tolist()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument("--save", action="store_true")
    p.add_argument("--replay", action="store_true")
    p.add_argument("--text", default=LETTER)
    args = p.parse_args()
    if args.replay and not args.cache:
        p.error("--replay requires --cache")
    if args.text != LETTER and not args.replay:
        p.error("custom input requires --replay")
    if args.save and (not args.cache or args.replay):
        p.error("--save only for the original training run")
    if args.cache:
        data = run(args.cache,args.text,args.replay)
        if args.save:
            RESULT.write_text(json.dumps(data,separators=(",",":"))+"\n",encoding="utf-8")
    else:
        data = json.loads(RESULT.read_bytes())
    print(decode(data["actual"]))
    if "openings" in data:
        print(metrics(data))
    elif args.text == LETTER:
        saved = json.loads(RESULT.read_bytes())
        print("identical", all(saved[key]==value for key,value in data.items()))
