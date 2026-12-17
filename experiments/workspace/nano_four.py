"""R739, R743. Two independent requests, one short message, a private choice of request."""
import argparse
import json

import numpy as np

from . import nano_code as code

RESULT = code.joint.expr.base.TRIALS / "nano_four.json"
STEPS = 400


def gradient(x,w,v,gain,partner):
    """Average over both choices and all actions. Sample only the pairing of requests."""
    n = len(x)
    seeds,k,_ = v.shape
    f = (x @ w).reshape(n,2,seeds,k)
    logits = f[:,0]+f[partner,1]
    p = np.exp(logits-logits.max(axis=-1,keepdims=True))
    p /= p.sum(axis=-1,keepdims=True)
    q = code.sigmoid(v)
    # gain = reward(action 1) - reward(action 0), each action succeeds or fails.
    diff = np.stack((gain,gain[partner]),axis=1)
    returns = .5+(diff @ (q.reshape(-1,2)-.5).T).reshape(p.shape)/2
    score = (p*returns).sum(axis=-1,keepdims=True)
    d = p*(returns-score)
    both = np.empty_like(f)
    both[:,0] = d
    both[partner,1] = d
    dv = (p.reshape(n,-1).T @ diff).reshape(v.shape)*q*(1-q)/2
    return score.mean(axis=0).ravel(),x.T @ both.reshape(n,-1)/n,dv/n


def fit(x,gain,seeds=code.SEEDS,k=4,steps=STEPS):
    rngs = [np.random.default_rng(i) for i in range(seeds)]
    w = np.stack([g.normal(0,.1,(x.shape[1],2,k)) for g in rngs],axis=2).reshape(x.shape[1],-1)
    v = np.stack([g.normal(0,.1,(k,2)) for g in rngs])
    rng = np.random.default_rng(739)
    return code.optimize(w,v,lambda a,b:gradient(x,a,b,gain,rng.permutation(len(x))),steps)


def tests(split):
    # Every question occurs once in each slot per permutation. No prepared labels.
    n = len(list(code.cases(split)))
    rng = np.random.default_rng(740+code.SPLITS.index(split))
    return np.stack([rng.permutation(n) for _ in range(8)])


def goals(split):
    expected = np.array([int(x>y) for _,x,y,_,_ in code.cases(split)])
    return np.stack([np.broadcast_to(expected,tests(split).shape),expected[tests(split)]],axis=-1).reshape(-1,2)


def square(z,split):
    """Counts by seed, true pair of answers and sent symbol on the full product."""
    truth = np.array([int(x>y) for _,x,y,_,_ in code.cases(split)])
    base = 4*(2*truth[:,None]+truth[None,:])
    counts = []
    for seed in range(z.shape[2]):
        sent = (z[:,None,0,seed]+z[None,:,1,seed]).argmax(axis=-1)
        counts.append(np.bincount((base+sent).ravel(),minlength=16).reshape(4,4).tolist())
    return counts


def exact(data,split):
    errors = np.array([[int(a^b).bit_count() for b in range(4)] for a in range(4)])
    counts = np.asarray(data["counts"][split])
    missing = errors[np.arange(4)[None,:,None],profile(data)[:,None,:]]
    return 1-(counts*missing).sum(axis=(1,2))/(2*counts.sum(axis=(1,2)))


def run():
    rows = [r for s in code.SPLITS for r in code.cases(s)]
    with np.load(code.LOCAL) as raw:
        if raw["prompts"].tolist()!=[r[-1] for r in rows]:
            raise ValueError("Stale prompts")
        h,table = raw["h"].astype(float),raw["table"].tolist()
    n = len(list(code.cases("fit")))
    r = code.reward(rows[:n],table)[:,0]
    x = code.basis(h[:,:2].reshape(len(h),-1),n)
    w,v,trace = fit(x[:n],r[:,1]-r[:,0])
    f = (x @ w).reshape(len(x),2,code.SEEDS,4)
    output = dict(actions=(v>=0).astype(int).tolist(),trace=trace,sent={},counts={})
    offset = 0
    for s in code.SPLITS:
        perm = tests(s)
        size = perm.shape[1]
        z = f[offset:offset+size]
        output["counts"][s] = square(z,s)
        sent = (z[None,:,0]+z[perm,1]).argmax(axis=-1).reshape(-1,code.SEEDS).T
        output["sent"][s] = [code.encode(np.stack((m//2,m%2),axis=-1)) for m in sent]
        offset += size
    return output


def messages(data,split):
    return np.stack([code.decode(s).reshape(-1,2) @ [2,1] for s in data["sent"][split]])


def profile(data):
    return np.array(data["actions"]) @ [2,1]


def summary(data):
    actions = np.array(data["actions"])
    print("different reactions",np.unique([len(set(row)) for row in profile(data)],return_counts=True))
    print("distinct dictionaries",len(set(map(tuple,profile(data)))))
    for s in code.SPLITS:
        m = messages(data,s)
        ok = actions[np.arange(len(m))[:,None],m]==goals(s)
        scores = ok.mean(axis=(1,2))
        print(s,"min/mean/max",*(round(100*t,2) for t in (scores.min(),scores.mean(),scores.max())),
              "both",round(100*ok.all(axis=-1).mean(),2),"square",round(100*exact(data,s).mean(),3))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reuse",action="store_true",help="train using the R728 activation cache")
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    if args.save and not args.reuse:
        p.error("--save requires --reuse")
    result = run() if args.reuse else json.loads(RESULT.read_bytes())
    if args.save:
        RESULT.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8")
    summary(result)
