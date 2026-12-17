"""R733–734. Isolated numbers and calibration range."""
import argparse
import json
from itertools import permutations
from pathlib import Path

import numpy as np

from . import nano_roles as roles

joint = roles.joint
RESULT = joint.expr.base.TRIALS / "nano_isolated.json"
VALUES = tuple(range(10,100))
GROUPS = {"train":tuple(range(10,26,2)), "odd":tuple(range(11,26,2)),
          "extra":(30,33,34,37,38,41,42,45), "far":tuple(range(26,100))}
CALIBRATION = {"low":GROUPS["train"], "high":tuple(range(84,100,2)),
               "spread1":tuple(range(10,88,11)), "spread2":tuple(range(22,100,11))}
GROUPS["shared"] = tuple(sorted(set(VALUES).difference(*CALIBRATION.values())))


def extract(cache):
    import torch
    model,tok = joint.expr.load(cache,"omi")
    pre = [tok.get_bos_token_id(),tok.encode_special("<|user_start|>")]
    texts = [f"Число {i}" for i in VALUES]
    seqs = [pre+tok.encode(t) for t in texts]
    states,embeddings = [],[]
    with torch.inference_mode():
        for i in range(0,len(seqs),16):
            tokens,pos = joint.expr.pad(seqs[i:i+16])
            h,_ = model(tokens,return_streams=True)
            index = torch.arange(len(tokens),device=tokens.device),pos
            states.append(h[index].float().cpu().numpy())
            embeddings.append(model.transformer.wte(tokens[index]).float().cpu().numpy())
    return {"isolated":np.concatenate(states).astype(float),
            "embedding":np.concatenate(embeddings).astype(float),
            "digits":np.eye(10)[np.array([divmod(i,10) for i in VALUES])].reshape(len(VALUES),-1)}, len({s[-1] for s in seqs})


def predictions(features,calibration="low"):
    # Same calibration rows, including repetitions, as in R732.
    train = [pair for _ in range(4) for pair in permutations(CALIBRATION[calibration],2) for _ in range(2)]
    labels = np.array([int(x>y) for x,y in train])
    pairs = list(permutations(VALUES,2))
    seq = np.array(train+pairs)-10
    result = {}
    for key,table in features.items():
        x = table[seq].reshape(len(seq),-1)
        bits = joint.classify(x,labels)[len(train):]
        result[key] = "".join(map(str,bits))
    return result


def measures(bits,group):
    table = dict(zip(permutations(VALUES,2),map(int,bits),strict=True))
    pairs = list(permutations(GROUPS[group],2))
    def score(subset):
        return [sum(table[x,y]==int(x>y) for x,y in subset),len(subset)]
    return dict(all=score(pairs), near=score([(x,y) for x,y in pairs if abs(x-y)<=3]),
                wide=score([(x,y) for x,y in pairs if abs(x-y)>=10]),
                both=sum(table[x,y]==1 and table[y,x]==0 for x,y in pairs if x>y))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    if args.save and not args.cache:
        p.error("--save requires --cache")
    if args.cache:
        features,n = extract(args.cache)
        data = dict(unique_last_tokens=n, sent={k:predictions(features,k) for k in CALIBRATION})
    else:
        data = json.loads(RESULT.read_bytes())
    if args.save:
        RESULT.write_text(json.dumps(data,separators=(",",":"))+"\n",encoding="utf-8")
    print("different last tokens",data["unique_last_tokens"])
    for k,methods in data["sent"].items():
        for name,bits in methods.items():
            for group in (GROUPS if k=="low" else ("shared",)):
                print(k,name,group,measures(bits,group))
