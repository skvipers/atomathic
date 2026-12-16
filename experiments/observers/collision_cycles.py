"""R30. Exhaustive enumeration of the labelled three-pulse permutation."""
from collections import Counter
from itertools import product
import json

from experiments.paths import DATA_DIR
from experiments.observers import causal
from experiments.observers.chaos import initial


def census():
    ports = causal.run(27, 0, "queue")["portOrder"]
    edges = [(u, v) for v, row in enumerate(ports) for u in row]
    ids = {e:i for i,e in enumerate(edges)}
    abc = tuple(ids[e] for e in initial(ports, "abc"))
    base = len(edges)
    seen = bytearray(base**3)
    histogram = Counter()
    groups = {}
    example = None
    for start in product(range(base), repeat=3):
        at = list(start)
        length = exits = hits = 0
        contains_abc = False
        while True:
            index = (at[0]*base + at[1])*base + at[2]
            if seen[index]:
                if tuple(at) != start:
                    raise AssertionError("Transient in a permutation")
                break
            seen[index] = 1
            contains_abc |= tuple(at) == abc
            length += 1
            for i in range(3):
                u,v = edges[at[i]]
                hit = v in (edges[at[(i+1)%3]][1], edges[at[(i+2)%3]][1])
                if v == 5:
                    exits += 1
                    hits += hit
                row = ports[v]
                w = row[(row.index(u) + (-1 if hit else 1)) % len(row)]
                at[i] = ids[v,w]
        if not length:
            continue
        if contains_abc:
            example = dict(period=length, departures=exits, hits=hits)
        histogram[length] += 1
        g = groups.setdefault(length, dict(departures=0, hits=0, silentCycles=0))
        g["departures"] += exits
        g["hits"] += hits
        g["silentCycles"] += exits == 0
    return dict(states=sum(seen), cycles=sum(histogram.values()), abc=example,
                byPeriod=[dict(period=p, cycles=c, states=p*c, **groups[p])
                          for p,c in sorted(histogram.items())])


if __name__ == "__main__":
    (DATA_DIR / 'collision_cycles.json').write_text(
        json.dumps(census(), indent=2) + "\n", encoding="utf-8")
