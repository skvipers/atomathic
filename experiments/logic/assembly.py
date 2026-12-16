"""R96–R98. Exhaustive census of naturally reachable two-input devices."""
from array import array
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from math import lcm

from experiments.paths import TRIALS
from experiments.observers import relay
from experiments.observers import packet_clock

DATA = TRIALS / 'assembly_trials.json'
PORTS = relay.network(9)
EDGES = tuple((u, v) for v, row in enumerate(PORTS) for u in row)
INDEX = {e: i for i, e in enumerate(EDGES)}
BASE = len(EDGES)
BITS = ((0, 0), (0, 1), (1, 0), (1, 1))
# Two-bit values in input order. Low bit = sum, high bit = carry.
HALF = (0, 1, 1, 2)


def decode(s, n):
    return tuple(EDGES[s//BASE**i % BASE] for i in reversed(range(n)))


def encode(q):
    s = 0
    for e in q:
        s = s*BASE + INDEX[e]
    return s


def write(q, x, y):
    return tuple((PORTS[v][bit], v) for (_, v), bit in zip(q, (x, y))) + q[2:]


def read(q):
    return int(any(v == 1 for _, v in q)) + 2*int(any(v == 2 for _, v in q))


class Space:
    def __init__(self, n, scatter=True):
        self.n = n
        self.tail = BASE**(n-2)
        self.total = BASE**n
        self.contexts = len(PORTS)**2*self.tail
        self.step, self.ctx, self.out = array('I'), array('I'), bytearray()
        dest = [v for u, v in EDGES]
        turns = []
        for u, v in EDGES:
            row = PORTS[v]
            turns.append(tuple(INDEX[v, row[(row.index(u)+delta) % len(row)]]
                               for delta in (1, -1)))
        for s in range(self.total):
            ids = [s//p % BASE for p in self.powers(n)]
            vs = [dest[i] for i in ids]
            self.ctx.append((vs[0]*9+vs[1])*self.tail + s % self.tail)
            self.out.append((1 in vs)+2*(2 in vs))
            result = 0
            for i, e in enumerate(ids):
                nxt = turns[e][scatter and vs.count(vs[i]) > 1]
                vs[i] = dest[nxt]
                result = result*BASE+nxt
            self.step.append(result)
        self.inputs = []
        for a in range(9):
            for b in range(9):
                prefix = [encode(((PORTS[a][x], a), (PORTS[b][y], b)))*self.tail for x, y in BITS]
                self.inputs.extend(tuple(p+t for p in prefix) for t in range(self.tail))

    @staticmethod
    @lru_cache(maxsize=3)
    def powers(n):
        return tuple(BASE**i for i in reversed(range(n)))

    def orbit(self):
        start = encode(((1, 0),)*self.n)
        path = [start]
        s = self.step[start]
        while s != start:
            path.append(s)
            s = self.step[s]
        return path

    def components(self):
        labels = array("i", [-1])*self.total
        sizes = {}
        for root in range(self.total):
            s = root
            while labels[s] < 0:
                labels[s] = root
                sizes[root] = sizes.get(root, 0)+1
                s = self.step[s]
        return labels, sizes

    def free_devices(self, limit):
        """Find four injected states on ONE fixed-slot orbit, without writing."""
        labels, sizes = self.components()
        seed = labels[encode(((1, 0),)*self.n)]
        candidates = []
        found = []
        for i, words in enumerate(self.inputs):
            root = labels[words[0]]
            if any(labels[w] != root for w in words):
                continue
            candidates.append(i)
            current = words
            for k in range(1, min(limit or sizes[root], sizes[root])+1):
                current = tuple(self.step[w] for w in current)
                if tuple(self.out[w] for w in current) == HALF:
                    found.append(dict(k=k, context=i, root=root, on_seed=root == seed))
        return dict(candidates=len(candidates), found=sorted(found, key=lambda x:x["k"]))

    def census(self, limit=12):
        if len(set(self.step)) != self.total:
            raise ValueError("Sweep is not a permutation")
        path = self.orbit()
        advance = self.step
        rows = []
        first = None
        for k in range(1, limit+1):
            good = set()
            xor = bytearray(self.contexts)
            nor = bytearray(self.contexts)
            for i, (a, b, c, d) in enumerate(self.inputs):
                values = (self.out[advance[a]], self.out[advance[b]],
                          self.out[advance[c]], self.out[advance[d]])
                if values == HALF:
                    good.add(i)
                low = (values[0]&1, values[1]&1, values[2]&1, values[3]&1)
                xor[i] = low == (0, 1, 1, 0)
                nor[i] = low == (1, 0, 0, 0)
            works = bytearray(c in good for c in self.ctx)
            stays = sum(works[self.step[s]] for s, ok in enumerate(works) if ok)
            hits = [t for t, s in enumerate(path) if works[s]]
            if hits and hits[0] and (first is None or (hits[0], k) < (first['t'], first['k'])):
                first = dict(t=hits[0], k=k, q=decode(path[hits[0]], self.n))
            repeat = []
            remaining = good
            while remaining:
                repeat.append(len(remaining))
                nxt = {i for i in remaining if all(self.ctx[advance[s]] in remaining
                                                   for s in self.inputs[i])}
                if nxt == remaining:
                    break
                remaining = nxt
            rows.append(dict(k=k, nor=sum(nor[c] for c in self.ctx), xor=sum(xor[c] for c in self.ctx),
                             half=sum(works), contexts=len(good), retained=stays,
                             orbit_hits=len(hits), first=hits[0] if hits else None,
                             repeats=repeat, infinite=len(remaining)))
            if k < limit:
                advance = array('I', (self.step[i] for i in advance))
        return dict(n=self.n, total=self.total, contexts=self.contexts, period=len(path),
                    rows=rows, first=first, free_devices=self.free_devices(None if self.n == 2 else limit))


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


READY = ((7, 8),)*2
SEED = ((1, 0),)*2


def move(q, scatter=True):
    (u, v), other = q
    w = packet_clock.turn(PORTS, u, v, scatter and other[1] == v)
    return other, (v, w)


def trace(q, steps, scatter=True, skip=0):
    frames = [q]
    for t in range(1, steps+1):
        q = move(q, scatter and t != skip)
        frames.append(q)
    return frames


def probe(bits):
    q = write(READY, *bits)
    path = [q]
    while move(path[-1]) != q:
        path.append(move(path[-1]))
    meetings = [i for i, state in enumerate(path) if all(v == 8 for _, v in state)]
    # A local meeting may straddle a boundary between two fixed-slot sweeps.
    returns = (meetings[1:] + [len(path)] + [len(path)+i for i in meetings[1:]]
               + [2*len(path)])
    frames = trace(q, 24)
    skip = {str(t): read(trace(q, 24, skip=t)[-1]) for t, ((_, v), (_, w))
            in enumerate(frames[:-1], 1) if v == w and len(PORTS[v]) == 3}
    return dict(bits=bits, period=len(path), returns=returns[:2], frames=frames,
                solo=trace(q, 24, False), skip=skip)


def full_scan(space, ready_period):
    # Cycle lengths in whole sweeps, including cycles disjoint from node 9.
    ready = space.ctx[encode(READY)]
    labels, lengths = space.components()
    sizes = Counter(lengths.values())
    reachable = sum(lengths[r] for r in {labels[w] for w in space.inputs[ready]})
    joint = lcm(*sizes)
    advance = space.step
    counts = Counter()
    delays = []
    any_delay = repeatable = 0
    for k in range(1, joint+1):
        good = {i for i, (a, b, c, d) in enumerate(space.inputs)
                if space.out[advance[a]] == 0 and space.out[advance[b]] == 1
                and space.out[advance[c]] == 1 and space.out[advance[d]] == 2}
        counts.update(good)
        any_delay += bool(good)
        if k <= ready_period and ready in good:
            delays.append(k)
        repeatable += sum(all(space.ctx[advance[q]] in good for q in space.inputs[i])
                          for i in good)
        advance = [space.step[q] for q in advance]
    return dict(sizes=dict(sizes), joint=joint, reachable=reachable, contexts=len(counts),
                any_delay=any_delay, twice=repeatable, delays=delays)


def natural():
    """Observe every move. No external writing, no reordering or splitting."""
    path = list(packet_clock.cycle(PORTS, relay.A))
    events = []
    for t, q in enumerate(path):
        if q[0][1] == q[1][1] == 4:
            bits = [PORTS[4].index(u) for u, _ in q[:2]]
            value = read(path[(t+21) % len(path)])
            events.append(dict(t=t, bits=bits, third=q[2], match=q[2] == (4, 5),
                               value=value, correct=value == sum(bits)))
    positions = {q: i for i, q in enumerate(path)}
    words = []
    for bits in product(range(2), repeat=3):
        state = tuple((PORTS[4][b], 4) for b in bits)
        q = state
        for _ in range(22):
            q = packet_clock.forward(PORTS, q)
        words.append(dict(bits=bits, t=positions.get(state), value=read(q), answer=q,
                          period=len(path) if state in positions
                          else packet_clock.period_of(PORTS, state)))
    return dict(seed=relay.A, period=len(path), events=events, words=words)


def study():
    cases = [probe(bits) for bits in BITS]
    period = lcm(*(c["period"] for c in cases))
    states = [write(READY, *b) for b in BITS]
    for wait in range(1, period+1):
        states = [move(move(q)) for q in states]
        if all(all(v == 8 for _, v in q) for q in states):
            break
    return dict(census=[dict(native=Space(n).census(), control=Space(n, False).census())
                        for n in (2, 3, 4)], cases=cases, free=trace(SEED, 44),
                ports=PORTS, wait=wait, full=full_scan(Space(2), period), natural=natural())


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
