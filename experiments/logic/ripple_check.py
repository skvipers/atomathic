"""Exhaustive end-to-end trials of the fixed graph, with an independent arithmetic oracle."""
import json
from itertools import product

from experiments.logic import branch
from experiments.logic import ripple as r


def verify(bits, cases=None):
    n = bits+2
    model = r.Circuit(n)
    graph, _, _ = r.network(n)
    back = branch.turn_table(graph, reverse=True)
    total = changed = longest = 0
    if cases is None:
        cases = product(range(1 << bits), repeat=2)
    for a, b in cases:
        k, t = a+b, a+2*b
        for cut in (False, True):
            rows, returned = model.trace(a, b, cut)
            cycles = 1 if k == 0 else 2 if cut else 4
            if not returned or len(rows) != cycles*4*n+1:
                raise ValueError(('period', a, b, cut))
            s = output = 0
            for j, row in enumerate(rows):
                phase, pos = divmod(j, n)
                phase %= 4
                if phase % 2:
                    pos = n-1-pos
                if j and j % (2*n) == 0:
                    if phase == 2:
                        s ^= k
                    else:
                        output ^= b if cut else s+b
                    if (row['S'], row['T'], row['H'], row['carry']) != (s, output, 0, 0):
                        raise ValueError(('boundary', a, b, j, row))
                if (row['A'], row['B'], row['phase'], row['pos']) != (a, b, phase, pos):
                    raise ValueError(('motion', a, b, j, row))
            if rows[4*n]['T'] != (b if cut else t):
                raise ValueError(('chain', a, b))
        # Reconstruct only the predicted final edges. No forward history supplied.
        end = r.encode(model.edges, (a, b, k, t, 0))
        start = r.encode(model.edges, (a, b, 0, 0, 0))
        if branch.run(back, end, 4*n*r.STRIDE, reverse=True)[0] != start:
            raise ValueError(('reverse', a, b))
        total += 1
        changed += (t != b)
        longest = max(longest, t)
    return dict(bits=bits, cases=total, changed=changed, max_output=longest,
                nodes=model.nodes, pulses=5*n+1, stride=r.STRIDE)


def verify_prefilled(width):
    """Include overflow and nonzero starting values on both result tracks."""
    model = r.Circuit(width)
    count = copies = 0
    mask = (1 << width)-1
    for a, b, s, t in product(range(mask+1), repeat=4):
        start = r.encode(model.edges, (a, b, s, t, 0))
        q = branch.run(model.forward, start, 12*width*r.STRIDE)[0]
        after = s ^ ((a+b) & mask)
        third = t ^ ((s+b) & mask)
        if q != r.encode(model.edges, (a, b, after, third, 0)):
            raise ValueError(('third', a, b, s, t))
        if branch.run(model.forward, q, 4*width*r.STRIDE)[0] != start:
            raise ValueError(('fourth', a, b, s, t))
        count += 1
        copies += third == b
    return dict(width=width, cases=count, copies=copies)


def study():
    return dict(prefilled=verify_prefilled(2),
                exhaustive=[verify(bits) for bits in range(1, 5)],
                examples=verify(8, [(0, 0), (255, 255), (1, 255), (255, 1),
                                    (170, 85), (85, 170), (127, 1), (255, 0)]))


if __name__ == '__main__':
    data = study()
    r.DATA.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    print(data)
