"""R729, R740–742. Translate by probing receiver reactions, with no view of sender inputs."""
import json
from itertools import combinations, permutations

import numpy as np

from . import nano_four as four

code = four.code
# One query asks for one bit of one symbol. First all first coordinates, then seconds.
WORDS = np.array(list(permutations(range(4))))
ANSWERS = np.concatenate((WORDS//2, WORDS%2),axis=1)
BUDGETS = (0,1,2,4,5,6,8)


def active(word,limit):
    pool = np.arange(len(WORDS))
    asked = []
    while len(pool)>1 and len(asked)<limit:
        counts = ANSWERS[pool].sum(axis=0)
        q = int(np.argmin(abs(2*counts-len(pool))))
        asked.append(q)
        pool = pool[ANSWERS[pool,q]==ANSWERS[word,q]]
    return asked,pool


def fixed(word,questions):
    cols = list(questions)
    return np.flatnonzero((ANSWERS[:,cols]==ANSWERS[word,cols]).all(axis=1))


def posterior(word,budget,adaptive):
    """Distribution of a uniformly chosen compatible dictionary, averaged over probes."""
    weights = np.zeros(len(WORDS))
    if adaptive:
        _,pool = active(word,budget)
        weights[pool] = 1/len(pool)
    else:
        for cols in combinations(range(8),budget):
            pool = fixed(word,cols)
            weights[pool] += 1/len(pool)
        weights /= weights.sum()
    return weights


def binary(method,split):
    actions = np.array(method["actions"])
    if not np.all((actions==[[0,1],[1,0]]).all(axis=(1,2)) |
                  (actions==[[1,0],[0,1]]).all(axis=(1,2))):
        raise ValueError("Non-bijective binary code")
    rates = code.assess(method,split)
    # The new table is given. One query to the old receiver suffices in either mode.
    symbols = code.messages(method,split)
    pairs = list(permutations(range(len(actions)),2))
    match = np.array([actions[j,symbols[i]]==actions[i,symbols[i]] for i,j in pairs])
    raw = np.array([rates[i] if agree.all() else 1-rates[i] for (i,j),agree in zip(pairs,match)])
    corrected = []
    for i,j in pairs:
        mappings = {int(actions[i,m,b]!=actions[j,m,b]) for m in range(2) for b in range(2)}
        if len(mappings)!=1 or not np.array_equal(actions[j,symbols[i]^mappings.pop()],actions[i,symbols[i]]):
            raise AssertionError("Probe mismatch")
        corrected.append(rates[i])
    return len(pairs),int(match.all(axis=(1,2)).sum()),float(raw.mean()),float(np.mean(corrected))


def transfer(data,split):
    """Ordered swaps without self-pairs. The new action table is fully known."""
    profiles = four.profile(data)
    sent = four.messages(data,split)
    target = four.goals(split)
    actions = np.array(data["actions"])
    full = [i for i,row in enumerate(profiles) if len(set(row))==4]
    # Precompute true task accuracy for a candidate old profile. Translation uses
    # only profiles. The task labels are used only for scoring after translation.
    bits = np.stack((WORDS//2,WORDS%2),axis=-1)
    ids = [int(np.flatnonzero((WORDS==profiles[i]).all(axis=1))[0]) for i in full]
    scores = np.stack([(bits[:,sent[i]]==target).mean(axis=(1,2)) for i in full])
    raw = np.mean([(actions[j,sent[i]]==target).mean() for i,j in permutations(full,2)])
    stats = {}
    for budget in BUDGETS:
        values = []
        for adaptive in (True,False):
            dist = np.stack([posterior(w,budget,adaptive) for w in ids])
            values.append((float(dist[np.arange(len(full)),ids].mean()),float((scores*dist).sum(axis=1).mean())))
        stats[budget] = values
    return len(full)*(len(full)-1),float(raw),stats


def coverage(data):
    profiles = four.profile(data)
    # A translation may send several old symbols to the same new one.
    pairs = list(permutations(range(len(profiles)),2))
    return sum(set(profiles[i])<=set(profiles[j]) for i,j in pairs),len(pairs)


def ceiling(row):
    # Uniform pair of truth values and uniform choice of one answer.
    return sum(max(2-(int(state)^int(answer)).bit_count() for answer in row)
               for state in range(4))/8


def snapshot(data):
    return [{"seed":i,"profile":row.tolist(),"counts":data["counts"]["pairs"][i]}
            for i,row in enumerate(four.profile(data)) if len(set(row))==4]


if __name__ == "__main__":
    d = json.loads(code.RESULT.read_bytes())["methods"]["auto"]
    for s in ("fit","pairs","numbers","blind"):
        print(s,binary(d,s))
    f = json.loads(four.RESULT.read_bytes())
    print("all compatible swaps",coverage(f))
    print("active depths",[len(active(w,8)[0]) for w in range(24)])
    for s in ("pairs","numbers","blind"):
        n,raw,stats = transfer(f,s)
        print(s,n,raw)
        for k,rates in stats.items():
            print(k,np.round(rates,5).tolist())
