"""R52, R54. One sweep, fixed pulse positions and order, variable inputs."""
from functools import lru_cache
from itertools import combinations, product
import json
from random import Random

from experiments.paths import TRIALS
from experiments.observers import observer_cover as cover


def incidence(n, edges):
    """The bipartite graph H, with left endpoint first."""
    hub = n + len(edges)
    return [(n+i, b) for i, (u, v) in enumerate(edges) for b in (u, v, hub)] + [(hub+1, hub)]


def triangles(width, rows):
    ports = cover.network(width)
    return ports, [cover.place(ports, width, row) for row in [(), *rows]]


def selectors(width, rows):
    """Redirect one pulse from its private readout to a shared readout."""
    links = [[] for _ in range(width)]

    def connect(a, b):
        links[a].append(b)
        links[b].append(a)

    switch = {}
    for a, b in rows:
        if a not in switch:
            switch[a] = len(links)
            links.append([])
            connect(switch[a], a)
        connect(switch[a], b)

    # Readouts have no edges to each other. Inert triangles and a chain
    # keep the port graph connected with minimum degree two.
    reads = []
    for v in range(width):
        x = len(links)
        links.extend([[], []])
        connect(v, x)
        connect(v, x+1)
        connect(x, x+1)
        if v:
            connect(x-2, x)
        reads.append((x, v))

    def aim(s, target):
        return links[s][links[s].index(target)-1], s

    base = [aim(s, a) for a, s in switch.items()] + reads
    slots = {a: i for i, a in enumerate(switch)}
    starts = [base]
    for a, b in rows:
        state = base.copy()
        state[slots[a]] = aim(switch[a], b)
        starts.append(state)
    return tuple(map(tuple, links)), starts


def origins(starts):
    result = [-1]
    for state in starts[1:]:
        changed = [v for (u, v), (w, z) in zip(starts[0], state, strict=True) if u != w]
        if len(changed) != 1 or any(v != z for (_, v), (_, z) in zip(starts[0], state)):
            raise ValueError("Expected one changed input and fixed positions")
        result.append(changed[0])
    return result


def recursive_minimum(ports, starts, rounds=1):
    """Exact for any horizon, polynomial for fixed horizons (R52, R55, R58)."""
    n = len(ports)
    if ports != cover.network(n//3):
        raise ValueError("Expected the recursive network in canonical order")
    origin = origins(starts)
    records = cover.measure(ports, starts, rounds)
    if len(set(records)) != len(records):
        return None, 0
    # Later sweeps allow multiple different non-control words at one node.
    diffs = [(i, j, sum(1 << v for v, (a, b) in enumerate(zip(records[i], records[j]))
                        if a != b)) for i, j in combinations(range(len(records)), 2)]
    peak = 0

    def table(lo, size):
        nonlocal peak
        mask = ((1 << size)-1) << lo
        # Classify internal rows by exterior observations, external rows by interior ones.
        types = [(True, row[:lo]+row[lo+size:]) if lo <= v < lo+size
                 else (False, row[lo:lo+size]) for v, row in zip(origin, records)]
        ids = {key: i for i, key in enumerate(dict.fromkeys(types))}
        if rounds == 1 and len(ids) > 16:
            raise AssertionError("Boundary type bound violated")
        pairs = []
        for i, j, diff in diffs:
            a, b = sorted((ids[types[i]], ids[types[j]]))
            pairs.append((diff, 1 << (len(ids)*a+b)))
        if size == 1:
            candidates = (0, mask)
        else:
            third = size//3
            children = [table(lo+i*third, third) for i in range(3)]
            candidates = map(sum, product(*children))
        best = {}
        for sensors in candidates:
            profile = 0
            for diff, flag in pairs:
                if not diff & sensors:
                    if not diff & ~mask:  # no outside sensor could resolve this pair
                        break
                    profile |= flag
            else:
                if profile not in best or sensors.bit_count() < best[profile].bit_count():
                    best[profile] = sensors
        peak = max(peak, len(best))
        return best.values()

    answer = min(table(0, n), key=int.bit_count)
    return [v for v in range(n) if answer >> v & 1], peak


def packing_minimum(width, rows):
    """Exact search for a maximum set of omitted columns, at distance >= 3."""
    near = [1 << i for i in range(width)]
    for a, b in rows:
        near[a] |= 1 << b
        near[b] |= 1 << a
    conflicts = near.copy()
    for a, b in rows:
        conflicts[a] |= near[b]
        conflicts[b] |= near[a]

    @lru_cache(None)
    def search(pool):
        if not pool:
            return 0
        low = pool & -pool
        v = low.bit_length()-1
        return max(search(pool ^ low), low | search(pool & ~conflicts[v]), key=int.bit_count)

    omitted = search((1 << width)-1)
    return [i for i in range(width) if not omitted >> i & 1]


def experiment(n, edges, direct=False):
    width = n+len(edges)+2
    rows = incidence(n, edges)
    choice = packing_minimum(width, rows)
    expected = len(edges)+1+cover.vertex_cover_number(n, edges)
    if len(choice) != expected:
        raise AssertionError((n, edges, choice, expected))
    for build, changes in [(triangles, 2), (selectors, 1)]:
        ports, starts = build(width, rows)
        records = cover.measure(ports, starts)
        nodes = [3*i+1 if build is triangles else i for i in range(width)]
        for state, log, (a, b) in zip(starts[1:], records[1:], rows, strict=True):
            changed = sum(x != y for x, y in zip(state, starts[0], strict=True))
            seen = {i for i, entry in enumerate(log) if entry != records[0][i]}
            if changed != changes or seen != {nodes[a], nodes[b]}:
                raise AssertionError((build, state, seen))
        if not cover.verifies(records, [nodes[i] for i in choice], expected):
            raise AssertionError((build, n, edges))
        if direct and len(cover.minimum(records)) != expected:
            raise AssertionError((build, "direct minimum", n, edges))
    return expected


def cascade():
    # Freeze a witness found with random_case(Random(31), 27, False).
    base = [(7, 6), (10, 9), (3, 5), (12, 13), (19, 20), (7, 8), (23, 25),
            (17, 16), (8, 18), (12, 14), (25, 23), (9, 10), (25, 26), (15, 11),
            (6, 2), (20, 19), (6, 7), (15, 17), (20, 24), (17, 22), (0, 1),
            (19, 21), (3, 4), (13, 12), (1, 3), (11, 15), (2, 0)]
    return cover.network(9), [base, [(8, 6), *base[1:]]]


def examples():
    edges = [(0, 1), (1, 2), (0, 2)]
    rows = incidence(3, edges)
    result = {}
    cases = dict(single=triangles(8, [(i,) for i in range(8)]), cascade=cascade(),
                 double=triangles(8, rows), switch=selectors(8, rows))
    for key, (ports, starts) in cases.items():
        logs = cover.measure(ports, starts)
        nodes = [v for v in range(len(ports)) if any(r[v] != logs[0][v] for r in logs)]
        if key == 'cascade':
            nodes = [v for _, v in starts[0] if v in nodes]
        result[key] = dict(size=len(ports), nodes=nodes, starts=starts, ports=ports,
                           observations=[[r[v][0] for v in nodes] for r in logs],
                           solution=cover.minimum(logs))
    return result


def random_case(rng, n, crowded):
    ports = cover.network(n//3)
    sites = [rng.randrange(n) for _ in range(2*n)] if crowded else list(range(n))
    rng.shuffle(sites)
    base = [(rng.choice(ports[v]), v) for v in sites]
    candidates = []
    for i, (u, v) in enumerate(base):
        for w in ports[v]:
            if u != w:
                alt = base.copy()
                alt[i] = w, v
                candidates.append(alt)
    rng.shuffle(candidates)
    # Keep distinguishable starts to exercise optimization rather than early rejection.
    starts = [base]
    seen = set(cover.measure(ports, starts))
    for alt in candidates:
        log, = cover.measure(ports, [alt])
        if log not in seen:
            starts.append(alt)
            seen.add(log)
            if len(starts) == 9:
                break
    return ports, starts


def single_trials(count=100, seed=52):
    rng = Random(seed)
    trials = []
    for n, crowded in product((27, 81), (False, True)):
        peak = widest = 0
        minima = {}
        for _ in range(count):
            ports, starts = random_case(rng, n, crowded)
            records = cover.measure(ports, starts)
            chosen, size = recursive_minimum(ports, starts)
            optimum = len(cover.minimum(records))
            if len(chosen) != optimum or not cover.verifies(records, chosen, optimum):
                raise AssertionError((starts, chosen, optimum))
            peak = max(peak, size)
            widest = max(widest, max(sum(a != b for a, b in zip(row, records[0]))
                                     for row in records))
            minima[str(optimum)] = minima.get(str(optimum), 0)+1
        trials.append(dict(size=n, pulses=n*(1+crowded), cases=count, peak_profiles=peak,
                           max_changed_nodes=widest, minima=minima))
    return dict(seed=seed, trials=trials)


def graph_trials(limit=5):
    trials = []
    for n in range(1, limit+1):
        possible = list(combinations(range(n), 2))
        minima = {}
        for m in range(len(possible)+1):
            for edges in combinations(possible, m):
                k = str(experiment(n, edges, direct=n <= 4))
                minima[k] = minima.get(k, 0)+1
        trials.append(dict(vertices=n, graphs=sum(minima.values()), direct=n <= 4, minima=minima))
    return trials


if __name__ == "__main__":
    data = dict(graphs=graph_trials(), single=single_trials())
    (TRIALS / 'boundary_trials.json').write_text(
        json.dumps(data, indent=2)+"\n", encoding="utf-8")
