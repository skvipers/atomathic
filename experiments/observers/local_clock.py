"""An observer learns a reference from local returns on a finished port graph."""
import argparse
import json
import random
from collections import Counter
from statistics import mean

from experiments.observers import causal
from experiments.models import emergence


MODES = ("random", "queue", "fast", "slow")


class Observer:
    """Only the local output selected by an incoming pulse is visible."""
    def __init__(self, degree, threshold=4):
        self.threshold = threshold
        self.counts = [0]*degree
        self.clock = self.probe = None
        self.pending = None
        self.readings = []

    def hear(self, port):
        if self.clock is None:
            self.counts[port] += 1
            if min(self.counts) and max(self.counts) >= self.threshold:
                self.clock = self.counts.index(max(self.counts))
                self.probe = min((i for i in range(len(self.counts)) if i != self.clock),
                                 key=self.counts.__getitem__)
        elif port == self.probe:
            if self.pending is not None:
                self.readings.append(self.pending)
            self.pending = 0
        elif port == self.clock and self.pending is not None:
            self.pending += 1


def forward(ports, edge):
    a,b = edge
    near = ports[b]
    return b, near[(near.index(a)+1) % len(near)]


def orbit(ports, edge):
    """External audit only. An oriented edge has a unique predecessor."""
    path = [edge[0]]
    current = edge
    while True:
        path.append(current[1])
        current = forward(ports, current)
        if current == edge:
            return path


def measure(ports, node, seed, mode, samples, replay=True, threshold=4):
    rng = random.Random(seed)
    outgoing = ports[node]
    observer = Observer(len(outgoing),threshold)
    active = [(node,v) for v in outgoing]
    choices = list(range(len(active)))
    trace = []
    learned = started = None
    turn = 0
    # Guard for a broken graph or starvation. The observer never sees this limit.
    for _ in range(500000):
        if mode == "queue":
            i = turn
            turn = (turn+1) % len(active)
        else:
            i = rng.choice(choices)
        edge = active[i]
        active[i] = forward(ports, edge)
        if replay and not observer.readings:
            trace.append(i)
        if edge[1] != node:
            continue
        port = outgoing.index(active[i][1])
        if port != i:
            raise ArithmeticError("Контуры пересекаются в точке наблюдения.")
        observer.hear(port)
        if observer.clock is not None and learned is None:
            learned = len(trace)
            if mode in ("fast","slow"):
                choices.append(observer.clock if mode == "fast" else observer.probe)
        if observer.pending is not None and started is None:
            started = len(trace)
        if len(observer.readings) == samples:
            break
    else:
        raise ArithmeticError("Защитный предел опыта исчерпан.")
    return dict(clock=observer.clock, probe=observer.probe, counts=observer.counts,
                readings=observer.readings, trace=trace, learned=learned, started=started)


def experiment(size=243, node=0, seed=42, mode="random", samples=32, threshold=4):
    causal.validate(size, seed, "random")
    if type(node) is not int or not 0 <= node < size or mode not in MODES:
        raise ValueError("Проверьте номер узла и порядок доставки.")
    if type(samples) is not int or not 1 <= samples <= 128:
        raise ValueError("Нужно от 1 до 128 измерений.")
    if type(threshold) is not int or threshold not in (4,16,64):
        raise ValueError("Выберите порог 4, 16 или 64.")
    net = causal.run(size, seed, "random")
    ports = net["portOrder"]
    result = measure(ports, node, seed, mode, samples, threshold=threshold)
    # No path lengths, coordinates or node numbers enter Observer.hear().
    paths = [orbit(ports,(node,v)) for v in ports[node]]
    cells = emergence.correspondence(size, net["edges"], causal.SIZES.index(size)+3)["cells"]
    return dict(size=size, node=node, seed=seed, mode=mode, samples=samples, threshold=threshold,
                edges=net["edges"], cells=cells, paths=paths, **result)


def calibration(trials=1024):
    ports = causal.run(27,42,"queue")["portOrder"]
    lengths = [len(orbit(ports,(5,v)))-1 for v in ports[5]]
    errors = {}
    for threshold in (4,16,64):
        runs = (measure(ports,5,s,"random",1,False,threshold) for s in range(1,trials+1))
        errors[threshold] = sum(lengths[r["clock"]] != min(lengths) for r in runs)
    return dict(size=27,node=5,lengths=lengths,seeds=[1,trials],errors=errors)


def study(trials=32, samples=32):
    rows = []
    for size in causal.SIZES:
        ports = causal.run(size, 42, "queue")["portOrder"]
        lengths = [len(orbit(ports,(0,v)))-1 for v in ports[0]]
        for mode in MODES:
            runs = [measure(ports,0,s,mode,samples,False) for s in range(1,trials+1)]
            values = [x for run in runs for x in run["readings"]]
            rows.append(dict(size=size, mode=mode, lengths=lengths,
                             shortestChosen=sum(lengths[r["clock"]] == min(lengths) for r in runs),
                             mean=mean(values), histogram=sorted(Counter(values).items())))
    return dict(node=0, seeds=[1,trials], samples=samples, rows=rows,calibration=calibration())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Часы из локальных возвращений")
    parser.add_argument("--study",action="store_true")
    parser.add_argument("--out")
    parser.add_argument("--size",type=int,default=243)
    parser.add_argument("--node",type=int,default=0)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--mode",choices=MODES,default="random")
    parser.add_argument("--samples",type=int,default=32)
    parser.add_argument("--threshold",type=int,default=4)
    args = vars(parser.parse_args())
    out = args.pop("out")
    data = study(samples=args["samples"]) if args.pop("study") else experiment(**args)
    if out:
        with open(out,"w",encoding="utf-8") as file:
            json.dump(data,file,ensure_ascii=False,indent=2)
    else:
        print(json.dumps(data,ensure_ascii=False))
