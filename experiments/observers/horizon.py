"""R55, R58, R59. Several sweeps of the same queue, without a reset."""
from collections import Counter
from functools import lru_cache
import json
from random import Random

from experiments.paths import TRIALS
from experiments.observers import boundary
from experiments.observers import chaos
from experiments.observers import observer_cover as cover


def variants(ports, base):
    yield base
    for i, (u, v) in enumerate(base):
        for other in ports[v]:
            if other != u:
                yield [*base[:i], (other, v), *base[i+1:]]


def corner():
    ports = cover.network(9)
    return ports, list(variants(ports, [(1, 0), (0, 2), (2, 1)]))


def solo():
    return cover.network(9), [[(0, 2)], [(6, 2)]]


def words(row):
    return ["".join(map(str, log)) for log in row]


def timeline(ports, starts, limit):
    history = []
    previous = [(b"",)*len(ports)] * len(starts)
    for r in range(1, limit+1):
        records = cover.measure(ports, starts, r)
        # One checkpoint just before the last sweep. Marker 2 cannot be a hit bit.
        marked = [tuple(a+b"\x02"+b[len(a):] for a, b in zip(old, new))
                  for old, new in zip(previous, records)]
        history.append(dict(rounds=r, records=list(map(words, records)),
                            solution=cover.minimum(records), marked=cover.minimum(marked),
                            distinct=len(set(records)), exterior=len({row[3:] for row in records})))
        previous = records
    return dict(starts=starts, history=history)


@lru_cache(maxsize=1)
def example():
    ports, starts = solo()
    routes = [[v for u, v, w, hit in chaos.simulate(ports, s, 4, True, 4)[2]] for s in starts]
    return dict(ports=ports, solo=dict(**timeline(ports, starts, 4), routes=routes),
                corner=timeline(*corner(), 8))


def traces(ports, state, rounds):
    """One local word per sweep and directed traffic counts, for proof checks only."""
    width = len(state)
    path = chaos.simulate(ports, state, rounds, True, trace=width*rounds)[2]
    for r in range(rounds):
        logs = [bytearray() for _ in ports]
        flows = Counter()
        for u, v, w, hit in path[r*width:(r+1)*width]:
            logs[v].append(hit)
            flows[v, w] += 1
        yield tuple(map(bytes, logs)), flows


def distances(ports, receiving):
    """Distance from the other side. The first layer has distance one."""
    dist = [0 if v not in receiving else None for v in range(len(ports))]
    queue = [v for v, d in enumerate(dist) if d == 0]
    for v in queue:
        for w in ports[v]:
            if dist[w] is None:
                dist[w] = dist[v]+1
                queue.append(w)
    return dist


def summary(dist, logs, r):
    # No exact arrival slots cross the cut. For a known count, 0 also encodes no exits.
    return {v: (len(word) if d < r else None, word[-1] if word else 0)
            for v, (d, word) in enumerate(zip(dist, logs)) if 0 < d <= r}


def decode(ports, base, dist, messages):
    """Recover local words on the receiving side using only control and summaries."""
    known = [(u, v) for u, v in base if dist[v] >= 1]
    for r, message in enumerate(messages, 1):
        pending = Counter(v for u, v in known)
        arrived = set()
        logs = [bytearray() for _ in ports]
        for v, (count, last) in message.items():
            if count:
                logs[v].extend([1]*(count-1)+[last])
        following = []
        for u, v in known:
            pending[v] -= 1
            if pending[v]:
                hit = True
            elif dist[v] == r:
                hit = message[v][1]
            else:
                hit = v in arrived
            logs[v].append(hit)
            row = ports[v]
            w = row[(row.index(u)+(-1 if hit else 1)) % len(row)]
            arrived.add(w)
            if dist[w] > r:
                following.append((v, w))
        known = following
        yield tuple(map(bytes, logs))


def check_trace(ports, base, state, control, dist):
    actual = list(traces(ports, state, len(control)))
    messages = [summary(dist, logs, r) for r, (logs, _) in enumerate(actual, 1)]
    for r, (decoded, (logs, flows), (ref, ref_flows)) in enumerate(
            zip(decode(ports, base, dist, messages), actual, control, strict=True), 1):
        if any(decoded[v] != logs[v] for v, d in enumerate(dist) if d):
            raise AssertionError(("decoder", r, base, state, dist))
        if any(abs(flows[e]-ref_flows[e]) > 1+2*r for e in flows.keys() | ref_flows.keys()):
            raise AssertionError(("traffic", r, base, state))
        if any(abs(len(a)-len(b)) > 3*(2*r-1) for a, b in zip(ref, logs)):
            raise AssertionError(("word length", r, base, state))


def trials(count=50, seed=55):
    rng = Random(seed)
    horizons = (1, 2, 3, 5, 6, 8)
    stats = {r: Counter() for r in horizons}
    checked = 0
    for n in (27, 81):
        ports = cover.network(n//3)
        for crowded in (False, True):
            for _ in range(count):
                sites = [rng.randrange(n) for _ in range(2*n)] if crowded else list(range(n))
                rng.shuffle(sites)
                base = [(rng.choice(ports[v]), v) for v in sites]
                options = list(variants(ports, base))[1:]
                starts = [base, *rng.sample(options, 5)]
                control = list(traces(ports, base, max(horizons)))
                for state, origin in zip(starts[1:], boundary.origins(starts)[1:]):
                    size = rng.choice([1, 3, 9] if n == 27 else [1, 3, 9, 27])
                    lo = rng.randrange(n//size)*size
                    block = set(range(lo, lo+size))
                    side = set(range(n))-block if origin in block else block
                    check_trace(ports, base, state, control, distances(ports, side))
                    checked += 1
                for r in horizons:
                    records = cover.measure(ports, starts, r)
                    sensors, peak = boundary.recursive_minimum(ports, starts, r)
                    direct = cover.minimum(records)
                    if direct is None:
                        if sensors is not None:
                            raise AssertionError(("collision", r, starts))
                        stats[r]["impossible"] += 1
                    else:
                        if (sensors is None or len(sensors) != len(direct)
                                or not cover.verifies(records, sensors, len(direct))):
                            raise AssertionError(("minimum", r, starts))
                        stats[r]["solved"] += 1
                    stats[r]["peak_profiles"] = max(stats[r]["peak_profiles"], peak)
    return dict(seed=seed, queues=4*count, decoded=checked,
                horizons=[dict(rounds=r, **row) for r, row in stats.items()])


if __name__ == "__main__":
    data = dict(trials=trials(), example=example())
    (TRIALS / 'horizon_trials.json').write_text(
        json.dumps(data, indent=2)+"\n", encoding="utf-8")
