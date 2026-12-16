"""Two reversible additions on one tape of identical five-track columns (R165, R167–169)."""
from functools import lru_cache

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic.tape_rules import sweep_network

TRACKS = 'ABSTH'  # operands, intermediate, output, saved carry
HEADS = 16
LANES = HEADS + 2*len(TRACKS)
DATA = TRIALS / 'ripple_trials.json'


def rail(track, bit):
    return HEADS+2*TRACKS.index(track)+bit


def gates():
    # A head lane encodes 4*pass + 2*carry + temporary XOR.
    # Multiple disjoint target pairs can share the same control crossing.
    def read(track, passes, pairs):
        targets = [(4*p+a, 4*p+b) for p in passes for a, b in pairs]
        return rail(track, 1), targets

    def write(track, q):
        return q, [(rail(track, 0), rail(track, 1))]

    xor = [(0, 1), (2, 3)]
    inputs = [('A', (0, 1)), ('S', (2, 3))]
    parity = [read(track, passes, xor) for track, passes in inputs]
    parity.append(read('B', range(4), xor))
    equal = [(0, 2)]  # toggle carry only on the temporary-zero lane
    change = [read(track, passes, equal) for track, passes in inputs]
    change.append(read('H', range(4), equal))
    output = [write(track, 4*p+j) for track, p in [('S', 1), ('T', 3)] for j in (1, 2)]
    return [write('H', 2), write('H', 10), *parity, *change, *output,
            *reversed(parity), write('H', 6), write('H', 14)]


GATES = gates()
STRIDE = 8*len(GATES)+2


def network(width):
    return sweep_network(width, HEADS, LANES, GATES, mute_read=rail('S', 1))


def encode(edges, values, pos=0, head=0):
    return [edges[pos][head]] + [row[rail(track, value >> i & 1)]
                                 for i, row in enumerate(edges)
                                 for track, value in zip(TRACKS, values, strict=True)]


class Circuit:
    """One graph for all inputs of a given width. Decode only at column boundaries."""
    def __init__(self, width):
        graph, self.edges, muted = network(width)
        self.width = width
        self.nodes = len(graph)
        self.heads = {row[q]: (i, q) for i, row in enumerate(self.edges) for q in range(HEADS)}
        self.forward = branch.turn_table(graph)
        self.cut = self.forward.copy()
        for v in muted:
            for u in graph[v]:
                solo, _ = self.cut[u, v]
                self.cut[u, v] = (solo, solo)

    def decode(self, queue):
        i, q = self.heads[queue[0]]
        values = [0]*len(TRACKS)
        for j, edge in enumerate(queue[1:]):
            col, k = divmod(j, len(TRACKS))
            lo = HEADS+2*k
            if edge == self.edges[col][lo+1]:
                values[k] |= 1 << col
            elif edge != self.edges[col][lo]:
                raise ValueError('Storage pulse outside its two rails')
        if q % 2:
            raise ValueError('Temporary head bit was not cleared')
        return dict(pos=i, phase=q//4, carry=q//2 % 2, **dict(zip(TRACKS, values)))

    def trace(self, a, b, cut=False, cycles=4):
        table = self.cut if cut else self.forward
        start = encode(self.edges, (a, b, 0, 0, 0))
        q, rows = start, [self.decode(start)]
        for _ in range(cycles*4*self.width):
            q = branch.run(table, q, STRIDE)[0]
            rows.append(self.decode(q))
            if q == start:
                break
        return rows, q == start


@lru_cache(maxsize=2)
def circuit(width):
    return Circuit(width)


def experiment(bits, a, b, cut=False):
    if type(bits) is not int or not 1 <= bits <= 8 or type(cut) is not bool:
        raise ValueError('Выберите от одного до восьми разрядов.')
    if any(type(x) is not int or not 0 <= x < 1 << bits for x in (a, b)):
        raise ValueError('Число не помещается в выбранную разрядность.')
    model = circuit(bits+2)
    rows, returned = model.trace(a, b, cut)
    if not returned:
        raise ValueError('Очередь не вернулась к началу.')
    return dict(bits=bits, a=a, b=b, cut=cut, rows=rows, width=model.width,
                nodes=model.nodes, pulses=5*model.width+1, stride=STRIDE, period=len(rows)-1)
