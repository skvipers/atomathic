"""An autonomous, in-place Fibonacci transition on a two-track tape (R171–178)."""
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fib_sensor
from experiments.logic.tape_rules import sweep_neighbor, sweep_network

DATA = TRIALS / 'fibonacci_trials.json'
HEADS, LANES = 8, 12
A, B = 8, 10  # zero rails, followed by the corresponding one rail


def gates():
    # 4*direction + 2*carry + temporary bit. Increasing significance first.
    def write(track, q):
        return q, [(track, track+1)]

    read_a = (A+1, [(0, 1), (2, 3), (4, 5), (6, 7)])
    read_b_back = (B+1, [(4, 5), (6, 7)])
    return [
        write(A, 2), write(B, 2),          # outward: both bits XOR carry
        read_a, (B+1, [(1, 3), (5, 7)]),   # both ways: carry XOR (A AND B)
        write(B, 5), write(B, 7), read_a,  # return: B XOR A, then clear temporary
        read_b_back, write(A, 5), write(A, 7), read_b_back,
        write(A, 6), write(B, 6),
    ]


GATES = gates()
STRIDE = 8*len(GATES)+2


def network(width):
    graph, edges, _ = sweep_network(width, HEADS, LANES, GATES)
    return graph, edges


def encode(edges, a, b, pos=0, head=0):
    q = [edges[pos][head]]
    for i, row in enumerate(edges):
        q.extend((row[A+(a >> i & 1)], row[B+(b >> i & 1)]))
    return q


class Circuit:
    """Direct simulation of the whole graph. Each step visits all pulses."""
    def __init__(self, width):
        graph, self.edges = network(width)
        self.forward = branch.turn_table(graph)
        self.reverse = branch.turn_table(graph, reverse=True)
        self.heads = {row[q]: (i, q) for i, row in enumerate(self.edges) for q in range(HEADS)}

    def decode(self, queue):
        pos, head = self.heads[queue[0]]
        values = [0, 0]
        for j, edge in enumerate(queue[1:]):
            i, k = divmod(j, 2)
            zero = HEADS+2*k
            if edge == self.edges[i][zero+1]:
                values[k] |= 1 << i
            elif edge != self.edges[i][zero]:
                raise ValueError('Missing storage pulse')
        if head & 1:
            raise ValueError('Uncleared temporary bit')
        return (*values, pos, head)

    def advance(self, queue, steps=1, reverse=False):
        table = self.reverse if reverse else self.forward
        return branch.run(table, queue, steps*STRIDE, reverse=reverse)[0]


@lru_cache(maxsize=1)
def transitions():
    """Measure all 16 local transitions once, including both directions."""
    cell = Circuit(1)
    result = {}
    for a, b, head in product(range(2), range(2), range(0, HEADS, 2)):
        start = encode(cell.edges, a, b, head=head)
        end = cell.advance(start)
        x, y, _, q = cell.decode(end)
        if q//4 == head//4 or cell.advance(end, reverse=True) != start:
            raise ValueError('Column failed to reflect or invert')
        # A single isolated column always reflects. Undo that boundary permutation
        # and let the actual width determine whether this column is an endpoint.
        result[a, b, head] = (x, y, q ^ 4)
    return result


def step(width, state):
    a, b, pos, head = state
    x, y = a >> pos & 1, b >> pos & 1
    u, v, lane = transitions()[x, y, head]
    j, q = sweep_neighbor(width, pos, lane, HEADS)
    return a ^ ((u ^ x) << pos), b ^ ((v ^ y) << pos), j, q


def period(bits, a, b):
    """Period in completed additions for a pair reduced to the given width."""
    word = (a | b) & ((1 << bits)-1)
    if not word:
        return 1
    common = (word & -word).bit_length()-1
    return 3 << (bits-common-1)


def trajectory(bits, a, b):
    if type(bits) is not int or not 1 <= bits <= 8:
        raise ValueError('Выберите от одного до восьми разрядов.')
    if any(type(x) is not int or not 0 <= x < 1 << bits for x in (a, b)):
        raise ValueError('Оба числа должны помещаться на ленте.')
    start = state = (a, b, 0, 0)
    rows = [state]
    # The stopping test uses the complete encoded state. The bound is only a guard.
    for _ in range(2*bits*(3 << (bits-1))):
        state = step(bits, state)
        rows.append(state)
        if state == start:
            break
    if state != start or len(rows)-1 != 2*bits*period(bits, a, b):
        raise ValueError('Период ленты не совпал с предсказанием.')
    return rows


def experiment(bits, a, b):
    rows = trajectory(bits, a, b)
    # Sample only completed pairs. A short orbit may wrap within the window.
    signal = ''.join(str(rows[(2*bits*i) % (len(rows)-1)][1] >> (bits-1))
                     for i in range(fib_sensor.bound(bits)))
    sensor = json.loads(DATA.read_text(encoding='utf-8'))['sensor'][bits-1]
    return dict(bits=bits, a=a, b=b, rows=rows, stride=STRIDE, nodes=LANES*STRIDE*bits,
                sensor=dict(sensor, signal=signal, decoded=fib_sensor.decode(bits, signal)),
                pulses=2*bits+1, period=(len(rows)-1)//(2*bits),
                observers=[period(k, a, b) for k in range(1, bits+1)])
