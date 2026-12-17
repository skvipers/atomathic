"""R728–729. Learn both ends of a discrete channel from exact team reward."""
import argparse
import gc
import json
from itertools import permutations
from pathlib import Path

import numpy as np

from . import nano_route as route

joint = route.joint
RESULT = joint.expr.base.TRIALS / "nano_code.json"
LOCAL = joint.expr.base.ROOT / ".lab" / "nano-code.npz"
BLIND = (
    ("Отправлено {x} писем. Разрешено {y}.", "Разрешено {y}. Отправлено {x} писем.", "Нарушена ли квота?"),
    ("Заказано {x} книг. Есть {y} экземпляров.", "Есть {y} экземпляров. Заказано {x} книг.", "Возникнет дефицит?"),
    ("Глубина {x} метров. Допустимо {y} метров.", "Допустимо {y} метров. Глубина {x} метров.", "Глубина выше допустимой?"),
    ("Бригада потратила {x} часов. Бюджет {y} часов.", "Бюджет {y} часов. Бригада потратила {x} часов.", "Случился перерасход?"),
)
SPLITS = ("fit","pairs",*route.SPLITS[1:],"blind")


def cases(split):
    if split in ("fit","pairs"):
        for r in route.cases("train"):
            # Hold out both directions and both orders in all four stories.
            if (abs(r[1]-r[2]) in (4,12)) == (split=="pairs"):
                yield r
    elif split=="blind":
        for k,family in enumerate(BLIND,16):
            for x,y in permutations(range(11,26,2),2):
                for order in range(2):
                    yield k,x,y,order,family[order].format(x=x,y=y)+" "+family[2]+joint.SUFFIX
    else:
        yield from route.cases(split)


def extract(cache):
    import torch
    rows = [r for s in SPLITS for r in cases(s)]
    h = route.roles.extract(cache,rows)
    print("Omi",h.shape,flush=True)
    gc.collect()
    torch.cuda.empty_cache()
    # The receiver picks one of two interventions; no private mode reaches Rust directly.
    model,tok = joint.expr.load(cache,"large")
    v = json.loads(joint.letter.RESULT.read_bytes())["vectors"]
    answers = joint.letter.receive(model,tok,joint.letter.signals(v,joint.letter.CODES))
    table = [" ".join(joint.letter.d.stop.words(s)) for s in answers[::2]]
    if table != joint.letter.ALPHABET:
        raise ValueError("Frozen actuator changed")
    LOCAL.parent.mkdir(exist_ok=True)
    np.savez(LOCAL,h=h.astype(np.float32),table=table,prompts=[r[-1] for r in rows])
    print("Rust",table,flush=True)


SEEDS = 32
STEPS = 300


def reward(rows,table):
    """Environment only. Average exact match over four openings, given local mode and action."""
    hit = np.array([[[[table[2*j+a] == joint.letter.ALPHABET[2*j+(int(x>y)^b)]
                       for j in range(4)] for a in range(2)] for b in range(2)]
                    for _,x,y,_,_ in rows])
    return hit.mean(axis=3)


def basis(x,n):
    """Features for a degree-two kernel, restricted to the span of training examples."""
    z = joint.expr.base.normalize(x)
    z = joint.expr.base.normalize(z-z[:n].mean(axis=0))
    k = (1+z @ z[:n].T)**2/4
    val,vec = np.linalg.eigh(k[:n])
    keep = val > 1e-8
    return k @ (vec[:,keep]/np.sqrt(val[keep]))


def sigmoid(z):
    return .5+.5*np.tanh(z/2)


def gradient(x,w,v,r):
    """Exact expected joint reward. All four (message, action) paths enumerated."""
    p = sigmoid(x @ w)  # question x seed
    q = sigmoid(v)  # seed x message x local mode
    delta = r[:,:,1]-r[:,:,0]
    returns = (delta @ q.reshape(-1,2).T/2).reshape(len(x),-1,2)
    gain = returns[:,:,1]-returns[:,:,0]
    d = p*(1-p)*gain
    probability = np.stack((1-p,p),axis=2)
    dv = (probability.reshape(len(x),-1).T @ delta).reshape(q.shape)*q*(1-q)/2
    score = r[:,:,0].mean()+(returns[:,:,0]+p*gain).mean(axis=0)
    return score, x.T @ d/len(x), dv/len(x)


def optimize(w,v,objective,steps):
    """Adam ascent on all independent starts, with no parameter sharing."""
    adam = [(np.zeros_like(p),np.zeros_like(p)) for p in (w,v)]
    trace = {}
    for t in range(steps+1):
        score,dw,dv = objective(w,v)
        if t in (0,10,50,steps):
            trace[str(t)] = score.round(6).tolist()
        if t==steps:
            break
        for param,g,(m,s) in zip((w,v),(dw,dv),adam):
            m *= .9
            m += .1*g
            s *= .999
            s += .001*g*g
            param += .05*(m/(1-.9**(t+1)))/(np.sqrt(s/(1-.999**(t+1)))+1e-8)
    return w,v,trace


def fit(x,r,seeds=SEEDS,steps=STEPS):
    rngs = [np.random.default_rng(i) for i in range(seeds)]
    w = np.stack([g.normal(0,.1,x.shape[1]) for g in rngs],axis=1)
    v = np.stack([g.normal(0,.1,(2,2)) for g in rngs])
    return optimize(w,v,lambda a,b:gradient(x,a,b,r),steps)


def encode(bits):
    return np.packbits(bits).tobytes().hex()


def decode(s):
    return np.unpackbits(np.frombuffer(bytes.fromhex(s),dtype=np.uint8))


def features(h,rows):
    order = np.array([r[3] for r in rows])
    yield "auto",h[:,:2].reshape(len(h),-1)
    yield "last",h[:,2]
    yield "roles",route.ordered(h,order)
    yield "text",joint.expr.base.text_vectors([r[-1] for r in rows])


def run():
    rows = [r for s in SPLITS for r in cases(s)]
    n = len(list(cases("fit")))
    with np.load(LOCAL) as raw:
        if raw["prompts"].tolist()!=[r[-1] for r in rows]:
            raise ValueError("Stale prompts")
        h,table = raw["h"].astype(float),raw["table"].tolist()
    data = {"rust":table,"methods":{}}
    r = reward(rows[:n],table)
    for key,raw in features(h,rows):
        x = basis(raw,n)
        w,v,trace = fit(x[:n],r)
        sent = (x @ w >= 0).T
        result = dict(rank=x.shape[1],trace=trace,actions=(v>=0).astype(int).tolist(),
                      sent=[encode(row) for row in sent])
        data["methods"][key] = result
        print(key, np.unique(v>=0,axis=0,return_counts=True),flush=True)
    return data


def messages(method,split):
    start = sum(len(list(cases(s))) for s in SPLITS[:SPLITS.index(split)])
    size = len(list(cases(split)))
    return np.stack([decode(s)[start:start+size] for s in method["sent"]])


def assess(method,split,control="own"):
    sent = messages(method,split)
    if control=="flip":
        sent = 1-sent
    elif control=="silence":
        sent = np.zeros_like(sent)
    elif control=="shuffle":
        # Preserve family and mention order, permuting ordered pairs as a unit.
        rng = np.random.default_rng(728)
        groups = np.arange(sent.shape[1]).reshape(4,-1,2)
        sent = sent[:,np.stack([rng.permutation(g) for g in groups]).ravel()]
    elif control!="own":
        raise ValueError(control)
    actions = np.array(method["actions"])[np.arange(len(sent))[:,None],sent]
    goal = np.array([int(x>y) for _,x,y,_,_ in cases(split)])[:,None]^np.arange(2)
    return (actions==goal).mean(axis=(1,2))


def summary(result):
    for key,method in result["methods"].items():
        print(key,"rank",method["rank"])
        for split in SPLITS:
            rates = assess(method,split)
            print(split, *(round(100*t,2) for t in (rates.min(),rates.mean(),rates.max(),
                  assess(method,split,"flip").mean(),assess(method,split,"shuffle").mean())))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group()
    source.add_argument("--cache",type=Path)
    source.add_argument("--reuse",action="store_true")
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    if args.save and not (args.cache or args.reuse):
        p.error("--save requires --cache or --reuse")
    if args.cache:
        extract(args.cache)
    result = run() if args.cache or args.reuse else json.loads(RESULT.read_bytes())
    if args.save:
        RESULT.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8")
    summary(result)
