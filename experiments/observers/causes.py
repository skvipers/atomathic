"""Paired interventions and exact local indistinguishability certificates."""
import json
from itertools import combinations
from math import lcm

from experiments.paths import TRIALS
from experiments.observers import causal
from experiments.observers import chaos
from experiments.observers.cause_cycles import NAMES
from experiments.observers.common import address

WARMUP = 16384
FOLLOW = 4096
LENGTHS = (1, 4, 16, 64, 256)
# Zero-based directed edges, in queue order. Both checkpoints have turns on.
EXAMPLES = {"move": [(16,14),(2,0),(0,1)], "queue": [(2,0),(2,0),(8,6)]}


def interventions(ports, state, before):
    u,v = state[0]
    row = ports[v]
    w = row[(row.index(u)+1) % len(row)]
    return dict(control=(state, before), law=(state, not before),
                queue=(state[::-1], before), move=([(v,w)]+state[1:], before),
                input=([(w,v)]+state[1:], before))


def boundary(ports, before, reverse):
    pulses = chaos.initial(ports, "2")
    if reverse:
        pulses.reverse()
    state = []
    chaos.simulate(ports, pulses, WARMUP, before, state_out=state)
    return state


def difference(a, b):
    return next((i for i,(x,y) in enumerate(zip(a,b),1) if x != y), None)


def text(bits):
    return "".join(map(str,bits))


def compare(words):
    """Only equally long, available prefixes count. Silence is not a timeout."""
    rows = []
    for length in LENGTHS:
        if min(map(len,words.values())) < length:
            rows.append(None)
            continue
        prefixes = [w[:length] for w in words.values()]
        rows.append([name for name,w in zip(words,prefixes) if prefixes.count(w)==1])
    return rows


def traffic(path, count, reverse, node):
    """One local symbol per global transfer. Identities survive queue reversal."""
    observations = []
    for i,(u,v,w,hit) in enumerate(path):
        pulse = count-1-i%count if reverse else i%count
        if v == node:
            observations.append(("out",pulse,u,w,int(hit)))
        elif w == node:
            observations.append(("in",pulse,v))
        else:
            observations.append(None)
    return observations


def certificate(ports, branches, other, node):
    """Compare two complete trajectories at a shared labelled return."""
    periods = []
    for name in ("law",other):
        state,rule = branches[name]
        period = chaos.simulate(ports,state,42,rule)[1]
        if period is None:
            raise AssertionError("Example no longer closes within 42 rounds")
        periods.append(period)
    rounds = lcm(*periods)
    paths = {}
    local = []
    for name in ("law",other):
        state,rule = branches[name]
        final = []
        path = chaos.simulate(ports,state,rounds,rule,len(state)*rounds,state_out=final)[2]
        if final != state:
            raise AssertionError("Unverified joint period")
        paths[name] = path
        local.append(traffic(path,len(state),name=="queue",node))
    return dict(periods=periods, rounds=rounds, paths=paths, local=local,
                firstTrafficDifference=difference(*local))


def experiment(case="move", node=1, size=27, before=True, reverse=False, other="move"):
    if case not in ("move","queue","trial") or other not in ("queue","move","input"):
        raise ValueError("Выберите опыт и причину.")
    if type(before) is not bool or type(reverse) is not bool or type(size) is not int or size not in (27,81):
        raise ValueError("Проверьте сеть и очередь.")
    exact = case != "trial"
    if exact:
        size,before,reverse,other = 27,True,False,case
    if type(node) is not int or not 1 <= node <= size:
        raise ValueError("Узла нет в этой сети.")
    ports = causal.run(size,0,"queue")["portOrder"]
    state = EXAMPLES[case] if exact else boundary(ports,before,reverse)
    branches = interventions(ports,state,before)
    v = node-1
    proof = certificate(ports,branches,other,v) if exact else None
    samples = {}
    words = {}
    for name,(pulses,rule) in branches.items():
        # A complete labelled cycle is at most 74 152 rounds here (R30).
        logs,period,path,cycle,_ = chaos.simulate(
            ports,pulses,74152 if exact else FOLLOW,rule,0 if exact else 256)
        if exact and not period:
            raise AssertionError("Missing complete period")
        bits = logs[v]
        words[name] = text(bits[:max(LENGTHS)])
        p = chaos.local_period(bits,cycle[v]) if cycle else None
        samples[name] = dict(bits=words[name], state=pulses, period=period,
                             localPeriod=p, path=proof["paths"][name] if proof and name in proof["paths"] else path)
    a,b = (samples[k] for k in ("law",other))
    first = difference(a["bits"],b["bits"])
    cells = [[2*k,t] for k,t in (address(i,3 if size==27 else 4) for i in range(size))]
    return dict(case=case, node=node, size=size, before=before, reverse=reverse, other=other,
                ports=ports,cells=cells,samples=samples, first=first, lengths=LENGTHS,
                unique=compare(words), warmup=0 if exact else WARMUP, follow=None if exact else FOLLOW,
                proof={k:v for k,v in proof.items() if k!="paths"} if proof else None)


def series():
    results = []
    for size in (27,81):
        ports = causal.run(size,0,"queue")["portOrder"]
        for before in (False,True):
            for reverse in (False,True):
                state = boundary(ports,before,reverse)
                logs = {k:chaos.simulate(ports,s,FOLLOW,r)[0]
                        for k,(s,r) in interventions(ports,state,before).items()}
                for node in (1,6,7):
                    words = {k:text(bits[node-1][:max(LENGTHS)]) for k,bits in logs.items()}
                    differences = {a+"-"+b:difference(words[a],words[b])
                                   for a,b in combinations(NAMES,2)}
                    results.append(dict(size=size,node=node,before=before,reverse=reverse,
                                        words=words,unique=compare(words),first=differences))
    return dict(warmup=WARMUP,follow=FOLLOW,lengths=LENGTHS,results=results)


if __name__ == "__main__":
    (TRIALS / 'cause_trials.json').write_text(
        json.dumps(series(),indent=2)+"\n", encoding="utf-8")
