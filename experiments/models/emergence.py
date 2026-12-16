"""An exchangeable pool of particles. Distances are only measured after rewrites."""
import argparse
import json
import random
from itertools import combinations
from statistics import median

from experiments.models.worlds import line

MAX_STEPS = {2: 10, 3: 6, 4: 5, 5: 4}


def validate(group, probability, steps, seed):
    if type(group) is not int or group not in MAX_STEPS:
        raise ValueError("Размер группы должен быть от 2 до 5.")
    for value, lo, hi in ((probability, 1, 100), (steps, 1, MAX_STEPS[group]),
                          (seed, 0, 2147483647)):
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError(f"Допустимый диапазон {lo}–{hi}.")


def assemble(group, probability, steps, seed):
    """One active nucleus, others free. Number particles as they join the network."""
    validate(group, probability, steps, seed)
    rng = random.Random(seed)
    n, edges = 1, []
    yield n, edges
    for tick in range(steps):
        ports, updated = [], []
        for v in range(n):
            if tick and rng.randrange(100) >= probability:
                ports.append(None)
                continue
            members = [v, *range(n, n+group-1)]
            n += group-1
            updated.extend(combinations(members, 2))
            rng.shuffle(members)
            ports.append(members)
        # Each inherited bond takes a distinct port. A group's new members
        # only participate in the next round, never in the current one.
        for a,b in edges:
            x = a if ports[a] is None else ports[a].pop()
            y = b if ports[b] is None else ports[b].pop()
            updated.append((min(x,y), max(x,y)))
        edges = sorted(updated)
        yield n, edges


def adjacency(n, edges):
    neighbors = [[] for _ in range(n)]
    for a,b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    return neighbors


def distances(neighbors, root):
    d = [-1]*len(neighbors)
    d[root] = 0
    queue = [root]
    for v in queue:
        for w in neighbors[v]:
            if d[w] == -1:
                d[w] = d[v]+1
                queue.append(w)
    return d


def shuffled(n, edges, rng):
    """Degree-preserving simple-graph control; reject disconnected batches."""
    if len(edges) < 2:
        return edges[:]
    if len(edges) == n-1:  # Paths have no other connected degree-matched shape.
        return edges[:]
    for _ in range(8):
        result = edges[:]
        used = set(edges)
        for _ in range(5*len(edges)):
            i, j = rng.sample(range(len(edges)), 2)
            a,b = result[i]
            c,d = result[j]
            if len({a,b,c,d}) < 4:
                continue
            if rng.getrandbits(1):
                c,d = d,c
            x, y = (min(a,c),max(a,c)), (min(b,d),max(b,d))
            if x in used or y in used:
                continue
            used.remove(result[i])
            used.remove(result[j])
            used.update((x,y))
            result[i],result[j] = x,y
        if -1 not in distances(adjacency(n, result), 0):
            return sorted(result)
    raise RuntimeError("Не удалось получить связный контрольный граф.")


def measure(n, edges):
    """Exact shortest-path distribution over all ordered pairs, including self."""
    graph = adjacency(n, edges)
    hist = [0]*n
    for root in range(n):
        for d in distances(graph, root):
            if d < 0:
                raise ValueError("Связность нарушена.")
            hist[d] += 1
    while not hist[-1]:
        hist.pop()
    volume = []
    total = 0
    for count in hist:
        total += count
        volume.append(round(total/n, 6))
    mean = sum(i*count for i,count in enumerate(hist))/max(1,n*(n-1))
    return dict(diameter=len(hist)-1, mean=round(mean,4), volume=volume)


def sample(n, edges, rng):
    control = shuffled(n, edges, rng)
    return dict(n=n, changed=len(set(control)-set(edges)),
                grown=dict(edges=edges, **measure(n,edges)),
                control=dict(edges=control, **measure(n,control)))


def correspondence(n, edges, tick):
    """Derive addresses from the finished graph and compare with a separate automaton."""
    graph = adjacency(n, edges)
    if tick == 0:
        return dict(anchors=[], cells=[(0, 0)], exact=True)
    anchors = [i for i, neighbors in enumerate(graph) if len(neighbors) == 2]
    if len(anchors) != 3:
        raise ArithmeticError("Ожидалось три опорных узла")
    d0, d1, d2 = [distances(graph, i) for i in anchors]
    diameter = (1 << tick)-1
    cells = []
    for a,b,c in zip(d0,d1,d2):
        x,y,z = diameter-a,diameter-b,diameter-c
        if (x | y | z) != diameter or x & y or y & z or x & z:
            raise ArithmeticError("Нарушено разбиение разрядов")
        cells.append((2*z, y+z))
    margin = 2*diameter+2
    reference = {(x,t) for t,row in enumerate(line("033-130","1",diameter))
                 for x in range(0,2*t+1,2) if row & (1 << (margin+x))}
    return dict(anchors=anchors, cells=cells, exact=len(set(cells)) == n and set(cells) == reference)


def experiment(group=3, probability=100, steps=6, seed=42):
    validate(group, probability, steps, seed)
    rng = random.Random(seed ^ 0xA70)
    frames = [sample(n, edges, rng) for n, edges in assemble(group, probability, steps, seed)]
    if group == 3 and probability == 100:
        for tick, f in enumerate(frames):
            f["mapping"] = correspondence(f["n"], f["grown"]["edges"], tick)
    return dict(group=group, probability=probability, steps=steps, seed=seed, pool=group**steps,
                frames=frames)


def study(group, probability, steps, seed, trials):
    """Independent paired trials. Report medians and ranges, never fit a dimension."""
    if not 1 <= trials <= 1000:
        raise ValueError("Число повторов должно быть от 1 до 1000.")
    records = []
    for i in range(trials):
        f = experiment(group, probability, steps, seed+i)["frames"][-1]
        records.append(dict(seed=seed+i, n=f["n"], edges=len(f["grown"]["edges"]),
                            diameter=f["grown"]["diameter"], control=f["control"]["diameter"],
                            average=f["grown"]["mean"], control_average=f["control"]["mean"]))
    summary = {}
    for key in ("n","diameter","control","average","control_average"):
        values = [r[key] for r in records]
        summary[key] = dict(min=min(values), median=median(values), max=max(values))
    return dict(group=group, probability=probability, steps=steps, trials=trials,
                longer=sum(r["average"] > r["control_average"] for r in records),
                summary=summary, records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сборка сети без координат")
    parser.add_argument("--group", type=int, default=3)
    parser.add_argument("--probability", type=int, default=100)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--out", type=argparse.FileType("w", encoding="utf-8"))
    options = vars(parser.parse_args())
    out = options.pop("out")
    result = study(**options)
    print(json.dumps(result, indent=2), file=out)
