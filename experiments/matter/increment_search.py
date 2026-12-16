"""Reproduce the two finite searches for the R309 clock and R311 receiver."""
from itertools import permutations

from experiments.matter.adder_cost import PHASE, STATES, window
from experiments.matter.inverter import CYCLE, sweep
from experiments.matter.increment import RECEIVER, transmit


def sparse_clocks(early=False):
    """R314. Preserve both receiver phases while emitting one timed pulse.

    The stricter early settling search supplies the rotatable residue 0 word.
    """
    start = (*RECEIVER, None)
    frontier, seen, found = {start: ''}, {start}, {}
    for _ in range(24):
        following = {}
        for (a, b, emitted), word in frontier.items():
            for k in range(6):
                x, _, u, _ = window(a, k)
                y, _, v, _ = window(b, k)
                if (not x or not y or x == y or max(len(x), len(y)) > 10 or
                        u != v or len(u) > 1 or (u and emitted is not None)):
                    continue
                if early:
                    signal = '0'*k+'1'+'0'*(7-k)
                    if any(transmit(s, signal+'000000')[:3] != transmit(s, signal)[:3]
                           for s in (a, b)):
                        continue
                elif any(window(s, -1)[:3] != (s, 0, ()) for s in (x, y)):
                    continue
                key = (x, y, u[0] % 6 if u else emitted)
                if key in seen:
                    continue
                seen.add(key)
                following[key] = word+str(k)
                if (x, y) == RECEIVER and key[2] is not None:
                    found[key[2]] = following[key]
                    if len(found) == 6:
                        return found
        frontier = following
    return found


def clock():
    """Breadth first search in two copies driven by the same binary signal."""
    start = (*PHASE, 0, None)
    frontier = {start: ''}
    seen = {start}
    found = {}
    while frontier:
        following = {}
        for (a, b, t, emitted), word in frontier.items():
            for bit in (0, 1):
                x, u = sweep(a, bit)
                y, v = sweep(b, bit)
                if u != v or (u and emitted is not None):
                    continue
                x, y = x.lstrip('0'), y.lstrip('0')
                if not x or not y or x == y or max(len(x), len(y)) > 8:
                    continue
                key = (x, y, (t+1) % 6, t if u else emitted)
                if key in seen:
                    continue
                seen.add(key)
                following[key] = word+str(bit)
                if (x, y) == PHASE and key[2] == 0 and key[3] is not None:
                    found[key[3]] = following[key]
                    if len(found) == 6:
                        return found
        frontier = following
    return found


def receiver(offset=1):
    """Shortest word in the R306 slot model. Order of cases is (x,c)=00,01,10,11."""
    frontier = {(a, b, (a, b, a, b), False, False): '' for a, b in permutations(CYCLE, 2)}
    seen = set(frontier)
    sizes = []
    while frontier:
        sizes.append(len(frontier))
        following = {}
        for (a, b, shapes, read, sent), word in frontier.items():
            for symbol in ('012345' if read else '?012345'):
                if symbol == '?':
                    offsets = (-1, -1, offset, offset)
                else:
                    offsets = (int(symbol),)*4
                steps = [window(s, k) for s, k in zip(shapes, offsets)]
                new = tuple(step[0] for step in steps)
                if not all(s in STATES for s in new):
                    continue
                outs = tuple(step[2] for step in steps)
                if any(outs) and (sent or not outs[1] or len(outs[1]) != 1
                                  or outs != ((), outs[1], outs[1], ())):
                    continue
                key = (a, b, new, read or symbol == '?', sent or any(outs))
                if key == (a, b, (a, a, a, b), True, True):
                    return a, b, word+symbol, sizes
                if key not in seen:
                    following[key] = word+symbol
                    seen.add(key)
        frontier = following
    return None


if __name__ == '__main__':
    print(clock())
    for k in range(6):
        print(k, receiver(k))
