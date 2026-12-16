"""Information propagation through separated copies of M, R267–272."""
from collections import Counter
from functools import lru_cache
from itertools import product

from experiments.matter import chemistry
from experiments.models import evolution
from experiments.matter import inverter
from experiments.matter import junction
from experiments.observers import relay

START = tuple((w, *junction.PROBES) for w in junction.WIRE)
REPLIES = tuple((r,) for r in junction.REPLY)
PATTERN = (224, 220, 220) * 3
LAYOUTS = {'ring': PATTERN, 'line': PATTERN[:-1], 'grouped': (224,)*3 + (220,)*6,
           'uniform': (224,)*9, 'straight': (224,)*8}
# Fixed correspondence, tape index -> old vertex (zero based). Only used for display.
LABELS = (1, 0, 2, 6, 8, 7, 5, 4, 3)
TYPES = 'XYYXXZ'


@lru_cache(None)
def receive(phase, trains):
    """Three separate runs at one receiver. Zero prefixes retain displacement."""
    rows = (inverter.feed(inverter.CYCLE[phase], pulses, 106) for pulses in trains)
    states, outputs = zip(*rows)
    return states, outputs


def path(gaps):
    distance = 0
    trains = START
    for gap in gaps:
        distance += gap
        phase = (3 + distance//2) % 6
        states, trains = receive(phase, trains)
        yield distance, states, trains


def tape(gaps, sources, ring=True, steps=1200):
    """Independent horizontal simulation. Sources map tape indices to (port, hit)."""
    if steps % 2 or any(d < 216 or d % 2 for d in gaps):
        raise ValueError('Expected even steps and even gaps >= 216')
    anchors = [0]
    for gap in (gaps[:-1] if ring else gaps):
        anchors.append(anchors[-1] - gap)
    # On a line place the seam outside both light cones.
    width = sum(gaps) + (0 if ring else 2*steps + 600)
    seed = bytearray(width)
    for x in anchors:
        seed[x % width] = seed[(x+9) % width] = 1
    for i, (port, hit) in sources.items():
        for j in junction.inputs(port, hit, 0, 'chain'):
            seed[(anchors[i]+29+2*j) % width] = 1
    row = bytes(seed)
    table = evolution.tables(chemistry.MOLECULE)
    for _ in range(steps//2):
        row = evolution.apply(row, table)
        shifted = evolution.apply(row[1:]+row[:1], table)
        row = shifted[-1:]+shifted[:-1]
    return row[steps % width:] + row[:steps % width], anchors


def snapshot(gaps, sources, ring=True, steps=1200):
    row, anchors = tape(gaps, sources, ring, steps)
    return tuple(''.join(str(row[(x+j) % len(row)]) for j in range(-63, 1)).lstrip('0')
                 for x in anchors)


def experiment(layout='ring', distances=None):
    if not isinstance(layout, str) or layout not in LAYOUTS:
        raise ValueError('Неизвестная расстановка M.')
    gaps = LAYOUTS[layout]
    if distances is not None:
        if (not isinstance(distances, list) or len(distances) != len(gaps)
                or any(type(d) != int or d not in range(216, 228, 2) for d in distances)):
            raise ValueError('Нужны чётные расстояния от 216 до 226 по числу промежутков.')
        gaps = tuple(distances)
    ring = len(gaps) == 9
    observations = []
    for i in range(9):
        route = (gaps[i:]+gaps[:i])[:8] if ring else gaps[i:]
        for hop, (d, states, outgoing) in enumerate(path(route), 1):
            isolated = receive((3+d//2) % 6, START)[1]
            observations.append(dict(source=LABELS[i], target=LABELS[(i+hop) % 9],
                                     distance=d, states=states, outgoing=outgoing,
                                     isolated=isolated, memory=len(set(states))==3,
                                     partial=len(set(states))>1, strict=outgoing==REPLIES,
                                     alone=isolated==REPLIES))
    graph = relay.network(9)
    old = [(i,j) for i,row in enumerate(graph) for j in row if i<j]
    equivalent = {}
    for metric in ('memory', 'partial', 'strict', 'alone'):
        measured = [set() for _ in graph]
        for r in observations:
            if r[metric]:
                a, b = r['source'], r['target']
                measured[a].add(b)
                measured[b].add(a)
        equivalent[metric] = isomorphic(measured, graph)
    return dict(order=LABELS, gaps=gaps, old=old, observations=observations,
                ring=ring, equivalent=equivalent)


def propagation():
    """Count all phase sequences including multiplicities after identical outputs."""
    layer = Counter({START: 1})
    for _ in range(5):
        following = Counter()
        counts = Counter()
        for trains, weight in layer.items():
            for phase in range(6):
                states, outgoing = receive(phase, trains)
                following[outgoing] += weight
                for name, flag in dict(strict=outgoing==REPLIES, full=len(set(states))==3,
                                       surviving=len(set(states))==3 and all(states),
                                       partial=len(set(states))>1, emits=any(outgoing),
                                       forwards=len(set(outgoing))==3).items():
                    if flag:
                        counts[name] += weight
        yield counts
        layer = following


def hops(code, i):
    if code[i] == 'X':
        return (1, 2)
    if code[i] == 'Y':
        return (1,)
    return (2, 3) if code[(i+1) % len(code)] == 'Z' else (2,)


def adjacency(code, ring=True):
    """On the line append one dummy letter for the last vertex."""
    g = [set() for _ in code]
    for i in range(len(code)):
        for hop in hops(code, i):
            if not ring and i+hop >= len(code):
                continue
            j = (i+hop) % len(code)
            g[i].add(j)
            g[j].add(i)
    return g


def isomorphic(g, old, mapping=()):
    if len(mapping) == len(g):
        return True
    i = len(mapping)
    for v in range(len(old)):
        if v in mapping or len(g[i]) != len(old[v]):
            continue
        if all((j in g[i]) == (x in old[v]) for j,x in enumerate(mapping)):
            if isomorphic(g, old, mapping+(v,)):
                return True
    return False


def search9(ring):
    old = relay.network(9)
    degrees = sorted(map(len, old))
    candidates, exact = 0, []
    for letters in product('XYZ', repeat=9 if ring else 8):
        code = ''.join(letters)
        g = adjacency(code if ring else code+'Y', ring)
        if sorted(map(len, g)) == degrees:
            candidates += 1
            if isomorphic(g, old):
                exact.append(code)
    return candidates, exact


def admissible(g, i):
    neighbors = g[i]
    return (len(neighbors) in (2, 3) and
            sum(len(g[j] & neighbors) for j in neighbors) == 2)


def candidates27():
    # The complete neighborhood of the central vertex fits in seven letters.
    transitions = {}
    for letters in product('XYZ', repeat=6):
        w = ''.join(letters)
        transitions[w] = tuple(c for c in 'XYZ' if admissible(adjacency(w+c, False), 3))
    # A circular solution can only visit windows that can continue indefinitely.
    while True:
        keep = {w: tuple(c for c in cs if w[1:]+c in transitions)
                for w,cs in transitions.items() if cs}
        if keep == transitions:
            break
        transitions = keep

    def extend(w):
        if len(w) == 27:
            g = adjacency(w)
            if sum(map(len,g)) == 78 and all(admissible(g,i) for i in range(27)):
                yield w
            return
        for c in transitions[w[-6:]]:
            yield from extend(w+c)

    for w in transitions:
        yield from extend(w)


def diameter(g):
    longest = 0
    for source in range(len(g)):
        distances = {source: 0}
        queue = [source]
        for i in queue:
            for j in g[i]:
                if j not in distances:
                    distances[j] = distances[i]+1
                    queue.append(j)
        if len(queue) != len(g):
            return None
        longest = max(longest, max(distances.values()))
    return longest


if __name__ == '__main__':
    for k, counts in enumerate(propagation(), 1):
        print(k, dict(counts))
    for name in LAYOUTS:
        rows = experiment(name)['observations']
        print(name, {k:sum(r[k] for r in rows) for k in ('alone','strict','memory','partial')})
    for ring in (False, True):
        total, matches = search9(ring)
        print('ring' if ring else 'line', total, len(matches), matches)
    print('diameters', diameter(relay.network(27)), Counter(diameter(adjacency(w)) for w in candidates27()))
