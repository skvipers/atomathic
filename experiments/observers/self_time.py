"""R62, R64–R66. What can node 2 infer using only its local exit bits?"""
from collections import Counter
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.observers import chaos
from experiments.observers import horizon


NODE = 1  # Zero-based, as in horizon.py.


def local(path, node, limit):
    events = [(i, str(int(hit))) for i, (_, v, _, hit) in enumerate(path[:limit], 1)
              if v == node]
    return "".join(bit for _, bit in events), [i for i, _ in events]


def prefix_code(words, groups):
    """Shortest certificate in each group. No end marker, time or silence."""
    result = []
    for i, word in enumerate(words):
        rivals = [w for j, w in enumerate(words) if j != i and groups[j] == groups[i]]
        prefix = next((word[:k] for k in range(len(word)+1)
                       if not any(w.startswith(word[:k]) for w in rivals)), None)
        if prefix is None:
            return None
        result.append(prefix)
    return result


def decide(code, groups, heard, bit):
    """Can be called after either a local exit or an asynchronous delivery."""
    if bit is None:
        return None
    return next((i for i, prefix in enumerate(code)
                 if groups[i] == bit and heard.startswith(prefix)), None)


def certificates(words, times, groups):
    code = prefix_code(words, groups)
    if code is None:
        return None
    ready = [t[len(w)-1] if w else 0 for t, w in zip(times, code)]
    return dict(code=code, local_ready=ready)


def protocol():
    ports, starts = horizon.corner()
    paths = [chaos.simulate(ports, s, 60, True, 180)[2] for s in starts]
    data = [local(path, NODE, 180) for path in paths]
    words, times = zip(*data)
    alone = certificates(words, times, [0]*len(words))
    # Even an oracle cannot improve this bound by choosing a better single bit.
    partitions = []
    for bits in product((0, 1), repeat=len(words)):
        if bits[0]:
            continue  # Complements are equivalent.
        candidate = certificates(words, times, bits)
        partitions.append((max(candidate["local_ready"]), bits))
    lower = min(t for t, _ in partitions)
    snapshot = [local(path, NODE, 18)[0] for path in paths]
    neighbors = {}
    for v in ports[NODE]:
        logs = [local(path, v, 17)[0] for path in paths]
        # Distinguishing starts 1 and 3 requires incompatible sender prefixes.
        neighbors[str(v+1)] = logs
    carrier = [next((i for i, (_, v, w, _) in enumerate(path, 1)
                     if v == 2 and w == NODE), None) for path in paths]
    source, sent = zip(*(local(path, 2, 17) for path in paths))
    first = [int(w[0]) for w in source]
    parity = [int(w[0]) ^ int(w[1]) for w in source]
    delivery = [t[1]+1 for t in sent]
    assisted = certificates(words, times, parity)
    finished = [max(a, b) for a, b in zip(assisted["local_ready"], delivery)]
    return dict(snapshot=snapshot, neighbors=neighbors, first=first,
                first_arrival=[t[0]+1 for t in sent], carrier=carrier, alone=alone,
                partitions=len(partitions), oracle_bound=lower,
                optimal_partitions=[bits for t, bits in partitions if t == lower],
                assisted=dict(**assisted, source=[w[:2] for w in source], parity=parity,
                              arrival=delivery, finished=finished))


def orbit(ports, start, seen, targets=()):
    """Rotate the front of the queue after each move. Pulse names are invisible."""
    q = tuple(start)
    initial = q
    ticks, bits, offsets = [], [], []
    step = 0
    while q not in seen:
        if q in targets:
            offsets.append([targets.index(q), step])
        seen.add(q)
        (u, v), a, b = q
        hit = v in (a[1], b[1])
        row = ports[v]
        w = row[(row.index(u)+(-1 if hit else 1)) % len(row)]
        if v == NODE:
            ticks.append(step+1)
            bits.append(str(int(hit)))
        q = a, b, (v, w)
        step += 1
    if not step or q != initial:
        raise AssertionError("Expected a disjoint cycle of queue states")
    gaps = [b-a for a, b in zip(ticks, ticks[1:]+[ticks[0]+step])] if ticks else []
    return dict(period=step, ticks=ticks, bits="".join(bits), gaps=gaps, offsets=offsets)


def contexts(cycles, depth):
    """Past ending at each exit, including that exit. Wrap across cycle seams."""
    for index, cycle in enumerate(cycles):
        bits = cycle["bits"]
        past = (bits*((depth+len(bits)-1)//len(bits)))[-depth:]+bits
        for i, gap in enumerate(cycle["gaps"]):
            yield past[i+1:i+1+depth], index, i, gap


def ambiguity(cycles, depth):
    table = {}
    for word, c, i, gap in contexts(cycles, depth):
        old = table.setdefault(word, (c, i, gap))
        if old[-1] != gap:
            return dict(word=word, cases=[old, (c, i, gap)])
    return None


def minimum_depth(cycles):
    # Two periodic words agreeing for the product of their periods agree forever.
    limit = max(len(c["bits"]) for c in cycles)**2
    hi = 1
    while ambiguity(cycles, hi):
        if hi == limit:
            raise ValueError("No unique prediction on these cycles")
        hi = min(hi*2, limit)
    lo = 0
    while hi-lo > 1:
        mid = (lo+hi)//2
        if ambiguity(cycles, mid):
            lo = mid
        else:
            hi = mid
    return hi


def collision_pair(ports):
    pair = [((1, 0), (2, 0), (5, 4)), ((1, 0), (3, 5), (2, 0))]
    return [dict(start=s, **orbit(ports, s, set())) for s in pair]


def learn(bits):
    """Online shortest period of the prefix. Only the next bit enters the observer."""
    past, border = [], []
    for bit in bits:
        j = border[-1] if border else 0
        while j and past[j] != bit:
            j = border[j-1]
        if past and past[j] == bit:
            j += 1
        border.append(j)
        past.append(bit)
        n = len(past)
        period = n-j
        yield period, n >= 2*period and n % period == 0


def rhythm(cycle):
    """Audit the blind learner from every local phase. Only the auditor sees gaps."""
    bits = cycle["bits"]
    m = len(bits)
    if (bits+bits).find(bits, 1) != m:
        raise ValueError("This audit expects a primitive local word")
    worst, early, peak = 0, 0, 0
    for offset in range(m):
        rotation = bits[offset:]+bits[:offset]
        locked, false = None, 0
        for n, (period, tick) in enumerate(learn(rotation*2), 1):
            if period == m and locked is None:
                locked = n
            if tick and n < 2*m:
                false += 1
        if not tick or period != m or not locked:
            raise AssertionError((offset, n, period))
        worst = max(worst, locked)
        early += bool(false)
        peak = max(peak, false)
    return dict(local_period=m, phases=m, latest_lock=worst, phases_with_early_ticks=early,
                max_early_ticks=peak, first_stable_tick=2*m, interval=sum(cycle["gaps"]))


@lru_cache(maxsize=1)
def example():
    ports, starts = horizon.corner()
    targets = list(map(tuple, starts))
    seen = set()
    cycles = [orbit(ports, s, seen, targets) for s in targets if s not in seen]
    depth = minimum_depth(cycles)
    distinct = len({word for word, *_ in contexts(cycles, depth)})
    return dict(protocol=protocol(), cycles=cycles, depth=depth, distinct=distinct,
                witness=ambiguity(cycles, depth-1), pair=collision_pair(ports))


def census():
    ports, _ = horizon.corner()
    edges = [(u, v) for v, row in enumerate(ports) for u in row]
    seen = set()
    cycles, states = Counter(), Counter()
    for start in product(edges, repeat=3):
        if start in seen:
            continue
        row = orbit(ports, start, seen)
        kind = "hit" if "1" in row["bits"] else "zeros" if row["bits"] else "silent"
        cycles[kind] += 1
        states[kind] += row["period"]
    if sum(states.values()) != len(edges)**3 or len(seen) != sum(states.values()):
        raise AssertionError("Incomplete enumeration")
    return dict(edges=len(edges), cycles=cycles, states=states)


def trials():
    data = example()
    compact = [dict(period=c["period"], events=len(c["bits"]), hits=c["bits"].count("1"),
                    offsets=c["offsets"], max_gap=max(c["gaps"])) for c in data["cycles"]]
    return {**data, "cycles": compact, "census": census(),
            "rhythms": [rhythm(c) for c in data["cycles"]]}


if __name__ == "__main__":
    (TRIALS / 'self_time_trials.json').write_text(
        json.dumps(trials(), indent=2)+"\n", encoding="utf-8")
