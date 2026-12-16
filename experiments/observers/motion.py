"""Travelling clocks. All three schedules use the same local route decisions."""
import json
import random
from statistics import mean

from experiments.observers import causal
from experiments.observers import common
from experiments.observers.clock_race import circuits
from experiments.observers.local_clock import forward, orbit

MODES = ("shared","separate","dummy")
PROBS = (10,25,50,75,90)


def triangles(ports):
    """Select the same three-transfer mechanism at every site, before travel."""
    return [next(path for u in neighbors if len(path:=orbit(ports,(v,u)))==4)
            for v,neighbors in enumerate(ports)]


def travel(ports,loops,route,mode,p,laps,seed,replay=False):
    # Independent random streams keep route decisions paired across schedules.
    actions = random.Random(seed)
    scheduler = random.Random(seed ^ 0x5C138)
    origin = route[0]
    here = origin
    reference = (origin,loops[origin][1])
    pulse = None
    home = beats = steps = moves = 0
    trace,meetings = [],[]
    length = len(route)-1
    while steps < length*laps:
        recording = replay and not meetings
        ready = pulse is None
        # While docked the traveller chooses between a step and starting a beat.
        # In the independent control R and the portable pulse keep equal weight.
        ref_weight = 100-p if mode=="separate" and ready else 100
        if scheduler.randrange(100+ref_weight)<ref_weight:
            event = "ref"
            reference = forward(ports,reference)
            home += reference[0]==origin
        elif ready and actions.randrange(100)<p:
            steps += 1
            if mode=="dummy":
                event = "wait"
            else:
                event = "move"
                here = route[steps%length]
                moves += 1
            if steps%length==0:
                meetings.append((home,beats))
        else:
            event = "clock"
            if ready:
                pulse = here,loops[here][1]
            pulse = forward(ports,pulse)
            if pulse[0]==here:
                beats += 1
                pulse = None
        if recording:
            trace.append((event,here,reference[0],pulse[0] if pulse else here,home,beats,steps))
    return dict(home=home,beats=beats,moves=moves,steps=steps,trace=trace,meetings=meetings,
                ratio=beats/home if home else None)


def experiment(p=75,laps=64,seed=7,channel=2,reverse=False):
    causal.validate(27,seed,"random")
    if type(p) is not int or p not in PROBS or type(laps) is not int or laps not in (8,64,256):
        raise ValueError("Недопустимый шанс шага или число кругов.")
    if type(channel) is not int or channel not in (0,1,2) or type(reverse) is not bool:
        raise ValueError("Проверьте маршрут.")
    ports,paths = circuits()
    loops = triangles(ports)
    route = paths[channel][::-1] if reverse else paths[channel]
    runs = {m:travel(ports,loops,route,m,p,laps,seed,True) for m in MODES}
    net = causal.run(27,42,"queue")
    return dict(p=p,laps=laps,seed=seed,channel=channel,reverse=reverse,
                cells=common.verify(27,net["edges"])["cells"],edges=net["edges"],loops=loops,
                route=route,runs=runs,limit=3*(100-p)/(3*(100-p)+p))


def study(trials=64,laps=64):
    ports,paths = circuits()
    loops = triangles(ports)
    rows = []
    for p in PROBS:
        totals = {m:[0,0] for m in MODES}
        ratios = {m:[] for m in MODES}
        for seed in range(1,trials+1):
            results = {m:travel(ports,loops,paths[2],m,p,laps,seed) for m in MODES}
            if results["shared"]["meetings"]!=results["dummy"]["meetings"]:
                raise ArithmeticError("Расхождение с неподвижным контролем.")
            for m,r in results.items():
                totals[m][0] += r["beats"]
                totals[m][1] += r["home"]
                ratios[m].append(r["ratio"])
        rows.append(dict(p=p,limit=3*(100-p)/(3*(100-p)+p),totals=totals,
                         pooled={m:a/b for m,(a,b) in totals.items()},
                         averages={m:mean(v) for m,v in ratios.items()}))
    return dict(seeds=[1,trials],route=paths[2],laps=laps,rows=rows)


if __name__=="__main__":
    print(json.dumps(study(),indent=2))
