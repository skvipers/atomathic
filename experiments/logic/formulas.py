"""R91–R92. Route NOR formulas on the unchanged recursive graph.

A formula is an input index or a pair (left, right) denoting NOR.
Each occurrence has its own pulse, and each output has an unused receiving node.
"""
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.observers import chaos
from experiments.observers import observer_cover
from experiments.observers import packet_clock as packet

DATA = TRIALS / 'formula_trials.json'


def depth(tree):
    return 1 if isinstance(tree, int) else 1 + max(map(depth, tree))


def both(x, y):
    return ((x, x), (y, y))


def either(x, y):
    return ((x, y), (x, y))


def xor(x, y):
    return ((x, y), both(x, y))


def adder(width):
    """Inputs alternate x0, y0, x1, y1, ... . Low output bit first."""
    if width < 1:
        raise ValueError("Positive width required")
    outputs = [xor(0, 1)]
    carry = both(0, 1)
    for i in range(1, width):
        x, y = 2*i, 2*i+1
        pair = xor(x, y)
        outputs.append(xor(pair, carry))
        carry = either(both(x, y), both(pair, carry))
    return outputs + [carry]


def arm(base, level, side):
    # The outer edge consists of addresses using only digits 0 and side.
    offsets = [0]
    for i in range(level):
        offsets += [v + side * 3**i for v in offsets]
    return [base + v for v in offsets[:0:-1]]


class Circuit:
    def __init__(self, formulas):
        if not formulas:
            raise ValueError("Missing output")
        level = max(map(depth, formulas))
        block = 3**level
        containers = 1
        while containers < len(formulas):
            containers *= 3
        self.ports = observer_cover.network(containers * block)
        self.slots = []
        self.outputs = []
        self.taps = []
        for i, tree in enumerate(formulas):
            # Child 1 has a top port into the unused child 0.
            root = (3*i+1)*block
            self._place(tree, root, level)
            self.outputs.append((root, self.ports[root][0]))

    def _place(self, tree, v, level):
        row = self.ports[v]
        if isinstance(tree, int):
            # The input is alone. Its previous neighbour selects one of two exits.
            self.slots.append((v, row[0], row[2], tree))
        else:
            # At v+1 a false signal can be sent to v+2. The right branch
            # must already have been processed when that happens.
            for side in (2, 1):
                self._place(tree[side-1], v + side*3**(level-1), level-1)
                path = arm(v, level-1, side)
                for u, dest in zip(path, path[1:] + [v], strict=True):
                    ports = self.ports[u]
                    incoming = ports[(ports.index(dest)+1) % 3]
                    self.slots.append((u, incoming, incoming, None))
            self.slots.append((v, row[2], row[2], None))
        self.taps.append((len(self.slots)-1, tree, row[0]))

    def initial(self, bits):
        return [(one if index is not None and bits[index] else zero, v)
                for v, zero, one, index in self.slots]

    def run(self, bits):
        state = []
        chaos.simulate(self.ports, self.initial(bits), 1, True, state_out=state)
        return state

    def read(self, state):
        occupied = {w for _, w in state}
        return [int(dest in occupied) for _, dest in self.outputs]

    def wiring(self):
        """Only local turn choices for the browser. No truth table or sums."""
        rows = []
        for v, zero, one, index in self.slots:
            row = [v, index, packet.turn(self.ports, zero, v, False),
                   packet.turn(self.ports, zero, v, True)]
            if index is not None:
                row.extend(packet.turn(self.ports, one, v, hit) for hit in (False, True))
            rows.append(row)
        return dict(rows=rows, roots=[v for v, _ in self.outputs],
                    receivers=[w for _, w in self.outputs], nodes=len(self.ports))


def evaluate(tree, bits):
    if isinstance(tree, int):
        return bits[tree]
    return int(not any(evaluate(child, bits) for child in tree))


def experiment(width):
    circuit = Circuit(adder(width))
    rows = []
    for bits in product(range(2), repeat=2*width):
        state = circuit.run(bits)
        for i, tree, dest in circuit.taps:
            if (state[i][1] == dest) != evaluate(tree, bits):
                raise ValueError(f"Incorrect intermediate output at slot {i}")
        x, y = [sum(b << i for i, b in enumerate(bits[j::2])) for j in (0, 1)]
        out = circuit.read(state)
        if sum(b << i for i, b in enumerate(out)) != x+y:
            raise ValueError("Incorrect sum")
        rows.append(dict(x=x, y=y, bits=bits, result=out))
    return dict(width=width, nodes=len(circuit.ports), pulses=len(circuit.slots),
                leaves=sum(s[3] is not None for s in circuit.slots),
                taps=len(circuit.taps), outputs=circuit.outputs, cases=rows)


@lru_cache(maxsize=1)
def wiring():
    return [Circuit(adder(i)).wiring() for i in (1, 2)]


if __name__ == "__main__":
    DATA.write_text(json.dumps([experiment(i) for i in (1, 2)], indent=2)+"\n", encoding="utf-8")
