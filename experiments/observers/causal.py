"""Local graph rewrites and two signal channels without a common tick."""
import argparse
import json
import random
from collections import deque
from statistics import median

from experiments.models import emergence
from experiments.models.worlds import line, decode

SIZES = (27, 81, 243, 729)
ORDERS = ("random", "stack", "queue")


class Agenda:
    """Choice of serialization only. A rule cannot read its place in the agenda."""
    def __init__(self, order, rng):
        self.items = deque() if order == "queue" else []
        self.order = order
        self.rng = rng

    def add(self, *event):
        self.items.append(event)

    def pop(self):
        if self.order == "queue":
            return self.items.popleft()
        if self.order == "random":
            i = self.rng.randrange(len(self.items))
            self.items[i], self.items[-1] = self.items[-1], self.items[i]
        return self.items.pop()


def validate(size, seed, order):
    if type(size) is not int or size not in SIZES:
        raise ValueError("Выберите 27, 81, 243 или 729 частиц.")
    if type(seed) is not int or not 0 <= seed < 2**31 or order not in ORDERS:
        raise ValueError("Проверьте порядок событий и число для повтора.")


def run(size, seed, order, frozen=None):
    """The first channel sends only a pulse. The second advertises path lengths."""
    validate(size, seed, order)
    agenda = Agenda(order, random.Random(seed) if order == "random" else None)
    # A cluster owns its private supply. IDs name particles, never distances.
    ports = {0: [None]*3}
    terminal = set()
    parent = [None]*size
    best = [None]*size
    via = [None]*size
    arrivals = []
    split_count = []
    splits = []
    corrections = 0

    def connect(a, i, b, j):
        ports[a][i], ports[b][j] = (b,j), (a,i)

    def offer(a, b):
        if parent[a] is not None and parent[b] is None:
            agenda.add("pulse", a, b)
        if best[a] is not None and (best[b] is None or best[a]+1 < best[b]):
            agenda.add("path", a, b, best[a]+1)

    def neighbors(a):
        return [p[0] for p in ports[a] if p and p[0] in terminal]

    def ready(v):
        terminal.add(v)
        if v == 0:
            parent[v] = via[v] = v
            best[v] = 0
            arrivals.append(v)
            split_count.append(len(splits))
        for u in neighbors(v):
            offer(u,v)
            offer(v,u)

    def split(v, stock):
        part = stock//3
        children = [v, v+part, v+2*part]
        old = ports[v]
        for u in children:
            ports[u] = [None]*3
        for i,u in enumerate(children):
            # External bond in port i goes to child i. Splitting its other
            # endpoint before or after this operation gives the same bond.
            if old[i]:
                connect(u, i, *old[i])
            for j in range(i):
                connect(u, j, children[j], i)
        splits.append((v,stock))
        for u in children:
            if part == 1:
                ready(u)
            else:
                agenda.add("split",u,part)

    if frozen is None:
        agenda.add("split",0,size)
    else:
        ports = {i: [] for i in range(size)}
        for a,b in frozen:
            ports[a].append((b,0))
            ports[b].append((a,0))
        for v in range(size):
            ready(v)

    started = None
    while agenda.items:
        kind, a, b, *payload = agenda.pop()
        if kind == "split":
            split(a,b)
        elif kind == "pulse":
            if parent[b] is not None:
                continue
            if started is None:
                started = len(splits)
            parent[b] = a
            arrivals.append(b)
            split_count.append(len(splits))
            for u in neighbors(b):
                if parent[u] is None:
                    agenda.add("pulse",b,u)
        else:
            length, = payload
            if best[b] is not None:
                if length >= best[b]:
                    continue
                corrections += 1
            best[b], via[b] = length, a
            for u in neighbors(b):
                if best[u] is None or length+1 < best[u]:
                    agenda.add("path",b,u,length+1)

    # Reconstruct the depth afterwards. No pulse carries this number.
    depth = [0]*size
    for v in arrivals:
        if v:
            depth[v] = depth[parent[v]]+1
    edges = sorted((v,u) for v in terminal for u in neighbors(v) if v < u)
    exact = emergence.distances(emergence.adjacency(size,edges),0)
    if len(arrivals) != size or exact != best or not check_paths(edges, best, via):
        raise ArithmeticError("Нарушена связность или не восстановлены кратчайшие пути.")
    return dict(edges=edges, portOrder=[neighbors(v) for v in range(size)],
                parent=parent, depth=depth, best=best, via=via, arrivals=arrivals,
                splits=splits, splitsBeforeArrival=split_count, firstAfter=started, corrections=corrections,
                detours=sum(a>b for a,b in zip(depth,best)))


def check_paths(edges, best, via):
    """Local certificate: neighboring labels differ by at most one, with a descent to zero."""
    if (not best or len(best) != len(via) or best[0] != 0 or via[0] != 0
            or any(type(d) is not int or d < 1 for d in best[1:])):
        return False
    descends = {0}
    for a,b in edges:
        if abs(best[a] - best[b]) > 1:
            return False
        if via[a] == b and best[a] == best[b]+1:
            descends.add(a)
        if via[b] == a and best[b] == best[a]+1:
            descends.add(b)
    return len(descends) == len(best)


def experiment(size=729, seed=42, order="random", topology="live"):
    if topology not in ("live","assembled","control"):
        raise ValueError("Неизвестный тип опыта.")
    base = run(size, seed, order)
    power = SIZES.index(size)+3
    mapping = emergence.correspondence(size, base["edges"], power)
    if not mapping["exact"] or [t for x,t in mapping["cells"]] != base["best"]:
        raise ArithmeticError("Расхождение с 033-130.")
    if topology == "live":
        result = base
    else:
        edges = base["edges"]
        if topology == "control":
            edges = emergence.shuffled(size, edges, random.Random(42))
        result = run(size, seed, order, edges)
    return dict(size=size, seed=seed, order=order, topology=topology,
                cells=mapping["cells"], **result)


def study(size=729, trials=32):
    records = []
    for seed in range(1,trials+1):
        row = dict(seed=seed)
        for mode in ("live","assembled","control"):
            data = experiment(size,seed,"random",mode)
            row[mode] = dict(depth=max(data["depth"]), shortest=max(data["best"]),
                             detours=data["detours"], corrections=data["corrections"])
        records.append(row)
    summary = {mode: {key: median(r[mode][key] for r in records) for key in records[0][mode]}
               for mode in ("live","assembled","control")}
    return dict(size=size, medians=summary, records=records)


def compare(seed="111", ticks=16):
    if not isinstance(seed,str) or not 1 <= len(seed) <= 32 or set(seed)-set("01"):
        raise ValueError("Нужны от 1 до 32 двоичных цифр.")
    if type(ticks) is not int or not 1 <= ticks <= 256:
        raise ValueError("Допустимо от 1 до 256 тактов.")
    width = max(12, len(seed)+2*ticks)
    margin = 2*ticks+2
    pairs = []
    for a,b in zip(line("033-130",seed,ticks),line("033-132",seed,ticks)):
        pairs.append([decode(v>>margin,width) for v in (a,b)])
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сеть без общего такта")
    parser.add_argument("--size",type=int,choices=SIZES,default=729)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--order",choices=ORDERS,default="random")
    parser.add_argument("--topology",choices=("live","assembled","control"),default="live")
    parser.add_argument("--study",action="store_true")
    parser.add_argument("--out",type=argparse.FileType("w",encoding="utf-8"))
    args = parser.parse_args()
    result = study(args.size) if args.study else experiment(args.size,args.seed,args.order,args.topology)
    print(json.dumps(result,indent=2),file=args.out)
