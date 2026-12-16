"""Audit of the three returning channels at node 6, including the stopping rule."""
from collections import Counter
from functools import lru_cache
import json
from math import comb
import random
from statistics import median

from experiments.observers import causal
from experiments.observers.local_clock import Observer, forward, orbit


@lru_cache(maxsize=1)
def circuits():
    ports = causal.run(27,42,"queue")["portOrder"]
    paths = [orbit(ports,(5,u)) for u in ports[5]]
    return ports, paths


def history(seed=7, weight=1, threshold=4, laps=128):
    causal.validate(27,seed,"random")
    if type(weight) is not int or weight not in (1,2,3):
        raise ValueError("Вес должен быть 1, 2 или 3.")
    if type(threshold) is not int or not 1<=threshold<=64:
        raise ValueError("Порог должен быть от 1 до 64.")
    if type(laps) is not int or not 1<=laps<=512:
        raise ValueError("Нужно от 1 до 512 интервалов.")
    ports,paths = circuits()
    rng = random.Random(seed)
    active = [(5,v) for v in ports[5]]
    observer = Observer(3,threshold)
    choices = [0,1,2]
    counts = [0,0,0]
    events, samples, decisions = [],[],[]
    last = chosen = None
    for hop in range(1,200001):
        channel = rng.choice(choices)
        edge = active[channel]
        active[channel] = forward(ports,edge)
        if edge[1] != 5:
            continue
        i = ports[5].index(active[channel][1])
        counts[i] += 1
        events.append((i,hop,*counts))
        if chosen is None:
            if min(counts):
                while len(decisions)<min(threshold,max(counts)):
                    decisions.append(len(events))
            observer.hear(i)
            if observer.clock is not None:
                chosen = len(events)
                choices += [observer.clock]*(weight-1)
        elif i==2:
            if last is not None:
                samples.append((counts[0]-last[0],counts[1]-last[1]))
                if len(samples)==laps:
                    break
            last = counts[:2]
    else:
        raise ArithmeticError("Не хватило доставок для опыта.")
    return dict(seed=seed,weight=weight,threshold=threshold,lengths=[len(p)-1 for p in paths],
                events=events,decisions=decisions,chosen=chosen,counts=observer.counts,
                winner=observer.clock,probe=observer.probe,samples=samples)


def stopping_risk(maximum=16, cutoff=336):
    """Integer prefix counts. Only the wait for the last unseen port has a tail."""
    lengths = [len(p)-1 for p in circuits()[1]]
    if not 1<=maximum<=cutoff//sum(lengths):
        raise ValueError("Предел перебора слишком мал.")
    denom = 3**cutoff
    powers = [3**n for n in range(cutoff+1)]
    late = [[0]*3 for _ in range(maximum+1)]
    early = [[0]*3 for _ in range(maximum+1)]

    def prefixes(z,x,y):
        # z-th occurrence of one letter ends the prefix. The others have x,y.
        return comb(z+x+y-1,z-1)*comb(x+y,x)*powers[cutoff-z-x-y]

    for i,li in enumerate(lengths):
        j,k = [n for n in range(3) if n!=i]
        lj,lk = lengths[j],lengths[k]
        for threshold in range(2,maximum+1):
            # The other two have both returned, neither has met the threshold.
            early[threshold][i] = sum(prefixes(threshold*li,x,y)
                                      for x in range(lj,threshold*lj)
                                      for y in range(lk,threshold*lk))
        # Last new channel. Every threshold up through the maximum is eligible.
        for x in range(lj,cutoff-li-lk+1):
            for y in range(lk,cutoff-li-x+1):
                counts = [1]*3
                counts[j],counts[k] = x//lj,y//lk
                lead = max(counts)
                late[min(lead,maximum)][counts.index(lead)] += prefixes(li,x,y)
    result = []
    total_late = [0]*3
    for t in range(maximum,0,-1):
        total_late = [a+b for a,b in zip(total_late,late[t])]
        hits = [a+b for a,b in zip(total_late,early[t])]
        error = hits[0]+hits[2]
        result.append(dict(threshold=t,probability=error/denom,counts=hits))
    missing = denom-sum(result[0]["counts"])
    if any(denom-sum(row["counts"])!=missing for row in result):
        raise ArithmeticError("Число незавершённых цепочек зависит от порога.")
    return dict(cutoff=cutoff,denominator=denom,unresolved=missing,risks=result[::-1])


def long_run(laps,weight,seed=7,continuation=None):
    """Same RNG and pulse orbits as history, keeping only the phases."""
    rng = random.Random(seed)
    lengths = [len(p)-1 for p in circuits()[1]]
    observer = Observer(3,4)
    choices = [0,1,2]
    phase = [0]*3
    counts = [0]*3
    started = False
    samples = []
    while len(samples)<laps:
        i = rng.choice(choices)
        phase[i] += 1
        if phase[i]<lengths[i]:
            continue
        phase[i] = 0
        if observer.clock is None:
            observer.hear(i)
            if observer.clock is not None:
                choices += [observer.clock]*(weight-1)
                if continuation is not None:
                    rng.seed(continuation)
        elif i==2:
            if started:
                samples.append(tuple(counts[:2]))
            started = True
            counts = [0]*3
        else:
            counts[i] += 1
    return samples


def infer(samples,block):
    """The estimator sees only two local counts per C interval."""
    n = len(samples)//block
    if n<2:
        raise ValueError("Недостаточно наблюдений.")
    pairs = [tuple(map(sum,zip(*samples[i:i+block]))) for i in range(0,n*block,block)]
    x,y = (sum(s)/n for s in zip(*pairs))
    a,b = x/block,y/block
    va = sum((u-x)**2 for u,v in pairs)/n/block
    vb = sum((v-y)**2 for u,v in pairs)/n/block
    cov = sum((u-x)*(v-y) for u,v in pairs)/n/block
    def ratio(u,v):
        return u/v if v>0 else None
    return dict(block=block,blocks=n,means=[a,b],variances=[va,vb],covariance=cov,
                estimate=[ratio(a*b,va*b-a*cov),ratio(a*b,vb*a-b*cov),ratio(a*b,cov)])


def validation():
    # Keep the actual seed-7 election and in-flight phases. Resample only the future.
    estimates = [infer(long_run(16384,2,continuation=s),8)["estimate"] for s in range(1,33)]
    return dict(block=8,laps=16384,seeds=[1,32],estimates=estimates,
                medians=[median(xs) for xs in zip(*estimates)])


def study(trials=4096):
    risk = stopping_risk()
    histogram = [Counter() for _ in risk["risks"]]
    switched = Counter()
    for seed in range(1,trials+1):
        trace = history(seed,1,16,1)
        leaders = []
        for i,index in enumerate(trace["decisions"]):
            counts = trace["events"][index-1][2:]
            winner = counts.index(max(counts))
            leaders.append(winner)
            histogram[i][winner] += 1
        switched[(leaders[3],leaders[15])] += 1
    for row,hist in zip(risk["risks"],histogram):
        row["observed"] = [hist[i] for i in range(3)]
    weights = []
    for weight in (1,2,3):
        trace = history(7,weight,4,512)
        samples = long_run(131072,weight)
        if trace["samples"]!=samples[:512]:
            raise ArithmeticError("Проверка фаз не прошла.")
        weights.append(dict(weight=weight,means=[sum(s)/512 for s in zip(*trace["samples"])],
                            noise=[infer(samples,k) for k in (1,4,8,16,32)]))
    return dict(trials=trials,transitions=[[i,j,k] for (i,j),k in sorted(switched.items())],
                seed7=weights,validation=validation(),**risk)


if __name__=="__main__":
    print(json.dumps(study(),indent=2))
