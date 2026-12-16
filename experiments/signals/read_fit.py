"""Optional discovery of R379 certificates with SciPy.

    python -m experiments.signals.read_fit new-certificate.txt

The search normally gives a weaker first certificate than the polished one
in read_weights.txt. Only read_bound.audit is used to establish a bound.
The output is checked before it is saved. No existing file is replaced.
"""
from collections import Counter
from fractions import Fraction
from math import lcm
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, hstack

from experiments.signals import read_bound as rb


def partition(rectangles):
    """Layers with missing neighbours. No physical assumption is made here."""
    active = [e for e, loss in rectangles if loss == 0]
    layers = []
    while True:
        borders = list(map(set, zip(*active)))
        pending, removed = [], []
        for e in active:
            absent = [i for i in range(4) if e[i] not in borders[i ^ 1]]
            if absent:
                removed.append((e, absent))
            else:
                pending.append(e)
        if not removed:
            return sorted(active), layers
        active = pending
        layers.append(removed)


def labels(e):
    return [('P', e[0]), ('P', e[1]), ('F', e[2]), ('F', e[3])]


def price(e):
    return ('Z', e[2]) if e[0][0][0] == e[0][0][-1] else None


def fit(core):
    """Seek a small L1 solution with normalized positive gain."""
    keys = {}
    row, col, coeff, rhs = [], [], [], []

    def add(terms, bound=0):
        for key, value in terms:
            if key is not None and value:
                row.append(len(rhs))
                col.append(keys.setdefault(key, len(keys)))
                coeff.append(value)
        rhs.append(bound)

    events = rb.motion()
    marks = {a for _, steps in events.values() for a in steps}
    for e in core:
        terms = list(zip(labels(e), (1, -1, -1, 1)))
        if e[2] in marks:
            terms.append((price(e), 1))
        add(terms)
    add([(('P', x), -1) for x in rb.cuts(rb.A)])
    for g in sorted(rb.free_windows()):
        l, r = rb.overlap(*g)
        add([(('P', g), 1), (('Q', l), -1), (('Q', r), 1)])
    for (s, h, _), (t, moves) in sorted(events.items()):
        add([(('J', (s, h)), 1), (('J', t), -1),
             ('space', len(moves)), ('time', -1)] + [(('Z', v), -1) for v in moves])
    add([('space', -4), ('time', 9)], -1)
    mat = coo_matrix((coeff, (row, col)), shape=(len(rhs), len(keys))).tocsr()
    signed = []
    fixed = {('P', rb.VAC), ('F', rb.EMPTY)}
    for k, i in keys.items():
        if isinstance(k, str) or k[0] == 'Z':
            continue
        if k[0] == 'F' and k[1][0] == '0000' and '2' not in k[1][1]:
            if '11' not in k[1][1]:
                fixed.add(k)
        else:
            signed.append(i)
    full = hstack([mat, -mat[:, signed]], format='csr')
    caps = [(0, 0) if k in fixed else (0, None) for k in keys]
    result = linprog(np.ones(full.shape[1]), full, rhs,
                     bounds=caps+[caps[i] for i in signed], method='highs')
    if not result.success:
        raise ArithmeticError(result.message)
    w = result.x[:len(keys)].copy()
    w[signed] -= result.x[len(keys):]
    values = [Fraction(float(t)).limit_denominator(10**6) for t in w]
    scale = lcm(*(v.denominator for v in values))
    return Counter({k: int(v*scale) for k, v in zip(keys, values)})


def deficit(e, weights):
    x, y, a, b = labels(e)
    return weights[price(e)]+weights[x]-weights[y]-weights[a]+weights[b]


def extend(rectangles, layers, weights):
    """Repair in reverse deletion order, moving deficits to earlier layers."""
    for layer in reversed(layers):
        changes = {}
        for e, missing in layer:
            debt = deficit(e, weights)
            if debt > 0:
                share = (debt+len(missing)-1)//len(missing)
                for j in missing:
                    key = (j, e[j])
                    changes[key] = max(share, changes.get(key, 0))
        for (j, value), amount in changes.items():
            weights['P' if j < 2 else 'F', value] += (-1, 1, 1, -1)[j]*amount
    cap = 1
    for e, loss in rectangles:
        debt = deficit(e, weights)
        if loss:
            cap = max(cap, (debt+loss-1)//loss)
        elif debt > 0:
            raise ArithmeticError('No valid extension')
    for h in rb.words('01', 7):
        cap = max(cap, (12*weights['F', ('0000', h)]+4)//5)
    return cap


def serialize(weights, cap):
    lines = [f"{cap} {weights['space']} {weights['time']}"]
    for tag, width, n in [('P', 5, 6), ('F', 4, 7)]:
        for s in rb.words('012', width):
            row = (str(weights[tag, (s, h)]) for h in rb.histories(n))
            lines.append(tag+' '+s+' '+' '.join(row))
    for tag in ('Q', 'Z', 'J'):
        table = {k[1]: v for k, v in weights.items() if k[0] == tag and v}
        lines.extend(f'{tag} {s} {h} {v}' for (s, h), v in sorted(table.items()))
    return '\n'.join(lines)+'\n'


def discover(dst):
    data = list(rb.rectangles())
    edges, layers = partition(data)
    weights = fit(edges)
    cap = extend(data, layers, weights)
    text = serialize(weights, cap)
    with TemporaryDirectory() as root:
        path = Path(root)/'candidate.txt'
        path.write_text(text, encoding='ascii')
        result = rb.audit(path)
    with dst.open('x', encoding='ascii', newline='\n') as f:
        f.write(text)
    return result


if __name__ == '__main__':
    print(discover(Path(sys.argv[1])))
