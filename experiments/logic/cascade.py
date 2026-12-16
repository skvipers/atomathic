"""R82, R85–89. Clock states, causal cuts and an OR carried by a queue."""
from collections import deque
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.observers import chaos
from experiments.observers import observer_cover
from experiments.observers import packet_clock as packet
from experiments.observers import relay

DATA = TRIALS / 'cascade_trials.json'
PORTS = relay.network(9)
RECEIVERS = (
    ((6, 2), (6, 2), (0, 2)),
    ((7, 6), (2, 6), (8, 6)),
    ((5, 7), (5, 7), (8, 7)),
    ((3, 5), (7, 5), (4, 5)),
    ((5, 3), (5, 3), (5, 3)),
)
SYNC = ((2, 1), (2, 0), (7, 8), (6, 7), (1, 2), (1, 2), (8, 6), (5, 7), (7, 6))


def source(bit):
    return ((2, 0), (3, 1), (1 if bit else 2, 0))


def start(bits, invert=False):
    q = sum((source(x) for x in bits), ()) + sum(RECEIVERS, ())
    # Change only the previous node of E3. Positions and queue order stay fixed.
    return q[:-4]+((7, 5),)+q[-3:] if invert else q


def groups(q):
    return [q[i:i+3] for i in range(0, len(q), 3)]


@lru_cache(maxsize=1)
def phases():
    orbit = {q: i for i, q in enumerate(packet.cycle(PORTS, relay.A))}
    # All six directed corner markers lie on this one isolated cycle.
    if not set(packet.packets(PORTS)) <= orbit.keys():
        raise ValueError("An additional clock orbit must be classified")
    return orbit


def signature(q):
    return [phases().get(g) for g in groups(q)]


def native(ports, q, rounds=1):
    out = []
    chaos.simulate(ports, list(q), rounds, True, state_out=out)
    return tuple(out)


def replay(q, steps, ignore=None):
    """The optional pair (sender, receiver) suppresses just one directed influence.
    Sender -1 suppresses all other groups for that receiver. Only the first sweep
    is modified. Rotate the inputs of each triple into its own next-move order.
    """
    state = list(q)
    for t in range(steps):
        i = t % len(q)
        u, v = state[i]
        other = {j//3 for j, (_, w) in enumerate(state) if w == v and j != i}
        if ignore is not None and t < len(q) and ignore[1] == i//3:
            sender = ignore[0]
            if sender == -1:
                other.intersection_update({i//3})
            else:
                other.discard(sender)
        w = packet.turn(PORTS, u, v, bool(other))
        state[i] = v, w
        ordered = groups(tuple(state))
        k, r = divmod(i, 3)
        ordered[k] = ordered[k][r+1:] + ordered[k][:r+1]
        yield (u, v, w, bool(other)), sum(ordered, ())


def trial(bits, ignore=None, invert=False):
    q = start(bits, invert)
    frames = list(replay(q, 2*len(q), ignore))
    after = frames[len(q)-1][1]
    events = [move for move, _ in frames]
    return dict(bits=bits, ignore=ignore, invert=invert, start=q, after=after, events=events,
                phases=[signature(q)] + [signature(s) for _, s in frames],
                tick=all(move[1:3] == (4, 5) for move in events[-3:]))


def copy_trial():
    rows = []
    q = SYNC
    for r in range(34):
        rows.append(dict(round=r, phase=signature(q), alone=phases()[native(PORTS, SYNC[:3], r)]))
        q = native(PORTS, q)
    return dict(start=SYNC, same=native(PORTS, SYNC, 32), rows=rows)


def route(depth):
    """A shortest path between the top and right corners of the recursive triangle."""
    if depth < 2:
        raise ValueError("Depth must be at least two")
    ports = PORTS if depth == 2 else observer_cover.network(3**(depth-1))
    queue = deque([0])
    parent = {0: None}
    end = len(ports)-1
    while end not in parent:
        v = queue.popleft()
        for w in ports[v]:
            if w not in parent:
                parent[w] = v
                queue.append(w)
    path = [end]
    while path[-1]:
        path.append(parent[path[-1]])
    return ports, path[::-1]


def line(ports, path, bit):
    # At each intermediate vertex the third pulse routes to the next vertex
    # iff a pulse from the previous triple arrived. The first two go back,
    # except at the last relay, where they prepare the corner signal.
    q = []
    for i, v in enumerate(path[:-1]):
        nxt = path[i+1]
        row = ports[v]
        def incoming(target):
            return row[(row.index(target)+1) % len(row)], v
        if not i:
            back = next(w for w in row if w != nxt)
            q.extend([incoming(back)]*2 + [incoming(nxt if bit else back)])
        else:
            target = nxt if i == len(path)-2 else path[i-1]
            q.extend([incoming(target)]*2 + [incoming(nxt)])
    return tuple(q)


def line_check(depth):
    ports, path = route(depth)
    results = []
    for bit in (0, 1):
        q = line(ports, path, bit)
        first = native(ports, q)
        flags = [g[2][1] == nxt for g, nxt in zip(groups(first), path[1:], strict=True)]
        second = native(ports, first)
        results.append(dict(passed=sum(flags), corner=all(v == path[-1] for _, v in first[-3:]),
                            output=all(u == path[-1] for u, _ in second[-3:])))
    return dict(depth=depth, nodes=len(ports), length=len(path)-1, results=results)


def study():
    variants = [trial(bits, invert=inv) for inv in (False, True)
                for n in (1, 2) for bits in product(range(2), repeat=n)]
    cuts = [trial((1,), (i, i+1)) for i in range(5)]
    direct = trial((1,), (0, 2))
    control = [relay.isolated(PORTS, g) for g in (source(0), source(1), *RECEIVERS)]
    return dict(period=len(phases()), cases=variants, cuts=cuts, direct=direct,
                controls=control, sync=copy_trial(), lines=[line_check(d) for d in range(2, 10)])


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), separators=(",", ":"))+"\n", encoding="utf-8")
