"""R113–118. Reading a queue sweep and selecting one of three waiting probes."""
from functools import lru_cache
from itertools import permutations, product
import json
from random import Random

from experiments.paths import TRIALS
from experiments.observers import chaos
from experiments.observers import packet_clock
from experiments.logic import readout

DATA = TRIALS / 'wake_trials.json'
SLOTS = (0, 2, 3)
WINDOW = 15
PHASES = tuple(product(range(3), repeat=3))


def departures(frames):
    """The observer sees exits only, without labels or the order of arrivals."""
    return [frames[t][(t-1) % 5] for t in range(37, 42)]


def decode(edges):
    low, high = (sum(u == i for u, _ in edges) == 2 for i in (1, 2))
    return int(low) + 2 * high


def branch():
    ports = list(readout.EXT)
    ports[1] = (0, 3, 2, 9, 23, 17)
    return tuple(ports) + ((1, 24), (23,))


def read_trials():
    rows = []
    for bits in readout.WORDS:
        r, x, y = bits
        value = (x ^ r) + (y ^ r)
        for slots in permutations(SLOTS):
            f = readout.run(bits, order=slots)
            g = readout.run(bits, order=slots, ports=branch())
            edges = departures(f)
            flagged = any(e in ((1, 17), (1, 3), (1, 0)) for e in departures(g))
            if decode(edges) != value or flagged != value % 2:
                raise ValueError((bits, slots))
            if any(f[t][i] != g[t][i] for t in range(37) for i in SLOTS):
                raise ValueError("Added branch affected data before readout")
            rows.append(dict(word=''.join(map(str, bits)),
                             order=''.join(readout.NAMES[i] for i in slots),
                             value=value, edges=edges, late=readout.result(f)[1],
                             branch=departures(g)))
    return rows


def controls():
    rows = []
    for mask in ((), (0,), (1,), (0, 1)):
        f = readout.run((1, 1, 0), hide40=mask)
        rows.append(dict(hidden=''.join(readout.NAMES[i] for i in mask),
                         destination=f[40][4][1]+1, late=readout.result(f)[1]))
    return rows


def ring(k, i):
    return f"R{k}.{i % 3}"


def network(length=9):
    # Order matters. On contact choose previous, otherwise next, cyclically.
    if length < 1:
        raise ValueError("A reflecting branch needs at least one edge")
    graph = dict(G="H0 I0 C0 H1 I1 C1".split(), I0=["G"], I1=["G"], J=[])

    def path(src, middle, dst):
        chain = [src, *middle, dst]
        for a, b, c in zip(chain, chain[1:], chain[2:]):
            graph[b] = [a, c]

    def drain(src, label):
        line = ["Z"+label]+[f"Z{label}.{j}" for j in range(1, length)]
        path(src, line[:-1], line[-1])
        graph[line[-1]] = [line[-2] if length > 1 else src]
        return line[0]

    for k in range(3):
        a, b, c = [ring(k, i) for i in range(3)]
        out = "O"+str(k)
        graph[a], graph[b], graph[c] = [out, c, b], [out, a, c], [b, a]
        graph[out] = [a, drain(out, out+"a"), b, drain(out, out+"b")]

    for r in "01":
        h, y = "H"+r, "Y"+r
        graph[h] = ["L"+r+"0", "G", "L"+r+"1"]
        path("G", [s+r for s in "CUBV"], y)
        graph[y] = ["V"+r, drain(y, y)]
        for d in "01":
            # H tests r=x. J passes a pulse only if two reached it.
            key = r+d
            l, p = "L"+key, "P"+key
            graph[l], graph[p] = [h, "J"], ["J", y]
            graph["J"].extend([p, l, drain("J", key)])
            graph[y].extend(["Q"+key+"0", p, "Q"+key+"1"])
            # Y tests r=y. Wire each possible pair of turns to its own ring.
            for e in "01":
                tag = key+e
                k = int(d)+int(e)
                a, b = ring(k, 0), ring(k, 1)
                path(y, ["Q"+tag, "T"+tag], a)
                path(a, ["D"+tag], b)
                path(a, ["E"+tag, "F"+tag], b)
                graph[a].extend(["D"+tag, "T"+tag, "E"+tag])
                graph[b].extend(["D"+tag, drain(b, "D"+tag),
                                 "F"+tag, drain(b, "F"+tag)])
    return graph


GRAPH = network()
NAMES = tuple(GRAPH)
INDEX = {name: i for i, name in enumerate(NAMES)}
PORTS = tuple(tuple(INDEX[n] for n in row) for row in GRAPH.values())


def initial(word, phases):
    return ([(INDEX['I'+b], INDEX['G']) for b in word] +
            [(INDEX[ring(k, i-1)], INDEX[ring(k, i)]) for k, i in enumerate(phases)])


def trace(word, phases, rounds=WINDOW, *, scatter=True):
    pulses = initial(word, phases)
    return chaos.simulate(PORTS, pulses, rounds, scatter, trace=len(pulses)*rounds)[2]


def trial(word, phases, bare):
    events = trace(word, phases)
    m, n = len(word), len(word)+3
    arrivals, exits, data = [], [], []
    for j, event in enumerate(events):
        name = NAMES[event[2]]
        slot = j % n
        if slot < m:
            data.append(event)
            if name.startswith('R') and NAMES[event[1]].startswith('T'):
                arrivals.append((j+1, slot, name))
        if name.startswith('O'):
            exits.append((j+1, slot-m, name))
    changed = next((k for k, (a, b) in enumerate(zip(data, bare), 1)
                    if a[:3] != b[:3]), None)
    if m == 3:
        r, x, y = map(int, word)
        value = (x ^ r) + (y ^ r)
        release = (11, 10, 8)[phases[value]] * n - 2 + value
        if (arrivals != [(43, 0, ring(value, 0))] or
                exits != [(release, value, 'O'+str(value))] or (changed and changed <= 22)):
            raise ValueError((word, phases, arrivals, exits, changed))
    elif arrivals or exits or changed:
        raise ValueError("False activation")
    return changed


def echoes(word, phases):
    """Keep direction and queue identity, including on the return trip."""
    m = len(word)
    n = m + 3
    hits = [dict(word=word, phases=phases, step=j+1, sweep=j//n+1,
                 src=NAMES[v], dst=NAMES[w], slot=j % n)
            for j, (_, v, w, _) in enumerate(trace(word, phases, 30))
            if NAMES[w].startswith("O")]
    return hits[int(m == 3):]


def first_extra(length):
    """Earliest extra output over all nonempty words, grouped by input size."""
    graph = network(length)
    first = []
    for m in (1, 2, 3):
        earliest = None
        for word in product("01", repeat=m):
            for phases in PHASES:
                q = [('I'+b, 'G') for b in word] + [
                    (ring(k, p-1), ring(k, p)) for k, p in enumerate(phases)]
                seen = 0
                for j in range((earliest or (2*length+12)) * len(q)):
                    u, v = q.pop(0)
                    w = packet_clock.turn(graph, u, v, any(x == v for _, x in q))
                    q.append((v, w))
                    if w.startswith('O'):
                        seen += 1
                        if seen > int(m == 3):
                            earliest = j//len(q)+1
                            break
        first.append(earliest)
    return first


def study():
    triples, short, feedback = 0, 0, 0
    earliest = {}
    for m in range(4):
        for bits in product("01", repeat=m):
            word = ''.join(bits)
            bare = trace(word, ())
            for phases in PHASES:
                feedback += trial(word, phases, bare) is not None
                triples += m == 3
                short += m < 3
                for event in echoes(word, phases):
                    key = str(m)+event["src"][0]
                    if key not in earliest or event["step"] < earliest[key]["step"]:
                        earliest[key] = event
    rng = Random(118)
    for _ in range(100):
        delay = rng.randrange(1, 10001)
        start = rng.choice(PHASES)
        idle = trace("", start, delay)
        phases = tuple((p+delay) % 3 for p in start)
        if any(not NAMES[w].startswith('R') for _, _, w, _ in idle):
            raise ValueError("Idle escape")
        if [event[1:3] for event in idle[-3:]] != initial("", phases):
            raise ValueError("Unexpected idle phase")
        word = f"{rng.randrange(8):03b}"
        trial(word, phases, trace(word, ()))
    return dict(readings=read_trials(), controls=controls(), triples=triples,
                short=short, feedback=feedback, graph=GRAPH, rounds=WINDOW, delays=100,
                earliest=earliest, lengths={str(d): first_extra(d) for d in (3, 5, 9, 15, 30)})


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
