"""R732. Compare the same numerical mentions in reading order and by role."""
import argparse
import json
import re
from itertools import permutations
from pathlib import Path

import numpy as np

from . import nano_joint as joint

RESULT = joint.expr.base.TRIALS / "nano_roles.json"
EXTRA = (
    ("Запросов {x}. Предел {y}.", "Предел {y}. Запросов {x}.", "Предел нарушен?"),
    ("До базы {x} км. Запас хода {y} км.", "Запас хода {y} км. До базы {x} км.", "Топлива не хватит?"),
    ("Заявлено {x} команд. Допускается {y}.", "Допускается {y}. Заявлено {x} команд.", "Есть лишние команды?"),
    ("Для сборки нужно {x} деталей. На складе {y}.", "На складе {y}. Для сборки нужно {x} деталей.", "Нужны дополнительные детали?"),
)
SPLITS = joint.SPLITS + ("extra",)


def cases(split):
    if split != "extra":
        yield from joint.cases(split)
        return
    for k,family in enumerate(EXTRA,8):
        for x,y in permutations((30,33,34,37,38,41,42,45),2):
            for order in range(2):
                prompt = family[order].format(x=x,y=y)+" "+family[2]+joint.SUFFIX
                yield k,x,y,order,prompt


def tokenize(tok,prompt):
    pre = [tok.get_bos_token_id(),tok.encode_special("<|user_start|>")]
    post = [tok.encode_special("<|user_end|>"),tok.encode_special("<|assistant_start|>")]
    ids = tok.encode(prompt)
    positions = []
    for m in list(re.finditer(r"\d+",prompt))[:2]:
        head = tok.encode(prompt[:m.end()])
        if ids[:len(head)] != head:
            raise ValueError(f"Unaligned token boundary in {prompt}")
        positions.append(len(pre)+len(head)-1)
    return pre+ids+post,positions


def extract(cache,rows):
    import torch
    model,tok = joint.expr.load(cache,"omi")
    seqs,ends = zip(*(tokenize(tok,r[-1]) for r in rows))
    buffers = []
    with torch.inference_mode():
        for i in range(0,len(rows),16):
            tokens,pos = joint.expr.pad(seqs[i:i+16])
            h,_ = model(tokens,return_streams=True)
            indices = torch.tensor(ends[i:i+16],device=tokens.device)
            at = torch.cat((indices,pos[:,None]),dim=1)
            buffers.append(h[torch.arange(len(tokens),device=tokens.device)[:,None],at].float().cpu().numpy())
    return np.concatenate(buffers).astype(float)


def features(rows,h):
    n = len(rows)
    yield "last",h[:,2]
    first = np.array([r[3] for r in rows])
    yield "order",h[:,:2].reshape(n,-1)
    yield "roles",h[np.arange(n)[:,None], np.stack((first,1-first),axis=1)].reshape(n,-1)
    # Position-specific digit identities. No numeric ranks supplied.
    digits = np.array([[int(c) for c in f"{x}{y}"] for _,x,y,_,_ in rows])
    yield "digits",np.eye(10)[digits].reshape(n,-1)


def run(cache):
    rows = [r for s in SPLITS for r in cases(s)]
    y = np.array([int(x>limit) for _,x,limit,_,_ in cases("train")])
    h = extract(cache,rows)
    predictions = {key: joint.classify(x,y).reshape(len(SPLITS),-1)
                   for key,x in features(rows,h)}
    return {s:{key:bits[i].tolist() for key,bits in predictions.items()}
            for i,s in enumerate(SPLITS)}


def measures(data,split):
    y = np.array([int(x>limit) for _,x,limit,_,_ in cases(split)])
    out = {}
    for key,bits in data[split].items():
        ok = (np.array(bits)==y).reshape(4,56,2)
        out[key] = [int(ok.sum()),int(ok.all(axis=2).sum()),*ok.sum(axis=(1,2)).tolist()]
    return out


def snapshot(original,roles,route):
    """All held-out story/number requests, encoded in cases('both') order."""
    send = {k:bits for k,_,bits in joint.channels(original,"both")}
    send.update(roles["both"])
    send.update({k:route["both"][k] for k in ("omi","reversed","order_omi")})
    return dict(families=joint.FAMILIES[4:],suffix=joint.SUFFIX,alphabet=joint.letter.ALPHABET,
                pairs=list(permutations(range(11,26,2),2)),
                sent={k:"".join(map(str,v)) for k,v in send.items()
                      if k not in ("hidden","silence","no_local")},
                receiver={k:[" ".join(joint.letter.d.stop.words(s)) for s in rows]
                          for k,rows in original["receiver"].items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    if args.save and not args.cache:
        p.error("--save requires --cache")
    result = run(args.cache) if args.cache else json.loads(RESULT.read_bytes())
    original = json.loads(joint.RESULT.read_bytes())["sent"]
    for s in joint.SPLITS:
        if result[s]["last"] != original[s]["hidden"]:
            raise ValueError("R727 did not reproduce")
    if args.save:
        RESULT.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8")
    for s in SPLITS:
        print(s,measures(result,s))
