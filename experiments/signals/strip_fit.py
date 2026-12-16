"""Optional discovery of the strip certificates. Requires NumPy and SciPy.

    python -m experiments.signals.strip_fit dual new-dual.txt
    python -m experiments.signals.strip_fit primal new-weights.txt

The dual search uses the equalities in a feasible table to reduce its size.
It reads no known multipliers. The primal search is independent of both
tables and may take much longer. Only the integer checkers in read_strip
and strip_dual establish the claims. Never replace an existing file.
"""
from collections import Counter
from fractions import Fraction
from math import gcd, lcm
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from experiments.signals import read_bound as base
from experiments.signals import read_strip as strip
from experiments.signals import strip_dual as dual


def potentials(kind):
    """Reconstruct graph potentials, with the exact normalizing factor."""
    reward, space, flux, cap, rate, p, f, q = strip.load()
    gain = reward+4*space-flux
    a, b = {'p': (cap+flux, 0), 'r': (cap+flux, 0),
            'M': (830400, 4800), 't': (0, rate)}[kind]
    w = Counter(reward=reward, space=space, flux=flux, cap=a, rate=b)
    for tag, table in zip('PFQ', (p, f, q)):
        w.update({(tag, k): v for k, v in table.items()})
    states, edges = strip.strip_edges(p, f, space, flux)
    d = base.distances(states, edges, (base.START, 0))
    w.update({('J', k): -v for k, v in d.items()})
    states = list(base.words('01', 6))
    for tag in ('B', 'C'):
        edges = []
        for h in base.words('01', 7):
            fee = f['0000', h]
            cost = (a*int(h[0])+b-flux*int(h.startswith('10'))-fee
                    if tag == 'B' else fee)
            edges.append((h[:6], h[1:], cost))
        d = base.distances(states, edges, base.ZERO)
        w.update({(tag, k): v if tag == 'B' else -v for k, v in d.items()})
    return w, gain


def matrix(rows, fixed):
    keys = {}
    row, col, coeff, rhs, ids = [], [], [], [], []
    for i, terms, bound in rows:
        for key, value in terms:
            if key not in fixed and value:
                row.append(len(rhs))
                col.append(keys.setdefault(key, len(keys)))
                coeff.append(value)
        rhs.append(bound)
        ids.append(i)
    a = coo_matrix((coeff, (row, col)), shape=(len(rhs), len(keys))).tocsr()
    a.eliminate_zeros()
    return keys, a, np.array(rhs), ids


def candidates(kind, width, allowed):
    w, gain = (None, None) if width == 4 else potentials(kind)
    end = 3**width*len(base.histories(7))
    for i, (terms, rhs) in enumerate(dual.inequalities(width)):
        if width == 5:
            if i < end and i not in allowed:
                continue
            value = sum(w[k]*z for k, z in terms)
            base.require(value <= gain*rhs, 'Reference table is infeasible')
            if value != gain*rhs:
                continue
        yield i, terms+[('rhs', rhs)], 0


def multipliers(kind, allowed):
    width = 4 if kind == '4' else 5
    targets = {
        '4': dict(rhs=-1),
        'p': dict(cap=-1, rate=-7, rhs=-18),
        't': dict(cap=-1/4, rate=-1, rhs=-139/32),
        'M': dict(cap=-1, rate=-9/2, rhs=-71/4),
        'r': dict(reward=-1, rhs=-85/4)
    }
    keys, a, _, ids = matrix(candidates(kind, width, allowed), dual.anchors(width))
    rhs = [targets[kind].get(k, 0) for k in keys]
    result = linprog(np.ones(len(ids)), A_eq=a.T, b_eq=rhs, bounds=(0, None),
                     method='highs')
    if not result.success:
        raise ArithmeticError(result.message)
    weights = {i: Fraction(float(x)).limit_denominator(10**5)
               for i, x in zip(ids, result.x) if x > 1e-8}
    scale = lcm(*(x.denominator for x in weights.values()))
    rows = {i: int(x*scale) for i, x in weights.items()}
    info = dual.combine(width, kind, scale, rows, allowed if width == 5 else None)
    print(kind, info, flush=True)
    yield f'{kind} {scale} {len(rows)}'
    pairs = [f'{i} {x}' for i, x in rows.items()]
    for i in range(0, len(pairs), 12):
        yield ' '.join(pairs[i:i+12])


def discover_dual():
    allowed, _ = dual.closed_rows(dual.predecessors(5, 7))
    for kind in ('4', 'p', 'r', 't', 'M'):
        yield from multipliers(kind, allowed)


# Use the common denominator of the four slopes and intercepts. The
# special first line bounds F separately from the price of an input run.
UNIT = 160
SHAPE = dict(reward=3400, space=-800, flux=40)
PRICES = ((2840, 0), (2768, 16), (2300, 120), (0, 695))


def program():
    """Find a single table attaining the four sharp prices simultaneously."""
    fixed = {k: 0 for k in dual.anchors(5)}
    fixed.update(SHAPE)
    fixed.update({('B'+str(i), base.ZERO): 0 for i in range(len(PRICES))})

    def rows():
        for i, (terms, rhs) in enumerate(dual.inequalities(5)):
            if any(k == 'cap' for k, _ in terms):
                event = terms[0][0]
                h = event[1][1]
                for n, (a, b) in enumerate(PRICES):
                    z = a*int(h[0])+b
                    if n:
                        z -= fixed['flux']*int(h.startswith('10'))
                    tag = 'B'+str(n)
                    yield i, [(event, 1), ((tag, h[:-1]), -1), ((tag, h[1:]), 1)], z
            else:
                z = UNIT*rhs-sum(v*fixed.get(k, 0) for k, v in terms)
                yield i, terms, z

    return matrix(rows(), fixed)


def pivots(a, rhs, values, denominator):
    """Integer Gaussian elimination on the nearly tight rows.

    Prefer columns occurring in few equations. Near-integer entries of the
    scaled solution are fixed. The remaining free entries will be rounded.
    """
    tight = rhs/UNIT-a@values < 1e-8
    equations, bounds = a[tight], rhs[tight]
    counts = equations.getnnz(axis=0)
    scaled = values*denominator
    rounded = [round(float(v)) for v in scaled]
    fixed = np.abs(scaled-rounded) < 1e-5
    basis = {}

    def rank(j):
        return counts[j], j

    for i in np.argsort(equations.getnnz(axis=1)):
        z = int(bounds[i])*(denominator//UNIT)
        row = {}
        for k in range(equations.indptr[i], equations.indptr[i+1]):
            j, c = int(equations.indices[k]), int(equations.data[k])
            if fixed[j]:
                z -= c*rounded[j]
            else:
                row[j] = c
        while row:
            j = min(row, key=rank)
            c = row.pop(j)
            if j not in basis:
                divisor = gcd(c, z, *row.values())
                basis[j] = c//divisor, {v: x//divisor for v, x in row.items()}, z//divisor
                break
            factor, other, b = basis[j]
            if factor != 1:
                row = {v: x*factor for v, x in row.items()}
            z = z*factor-c*b
            for v, x in other.items():
                n = row.get(v, 0)-c*x
                if n:
                    row[v] = n
                else:
                    row.pop(v, None)
        else:
            base.require(z == 0, 'Inconsistent rounding of the active rows')
    return [(j, *basis[j]) for j in sorted(basis, key=rank, reverse=True)]


def exact(a, rhs, values):
    """Solve back, then check every inequality with unbounded Python integers."""
    denominator = 48000
    basis = pivots(a, rhs, values, denominator)
    for factor in (1, 10, 100, 1000, 10000, 100000):
        v = [round(float(x)*denominator*factor) for x in values]
        for j, c, row, z in basis:
            b = z*factor-sum(v[i]*x for i, x in row.items())
            v[j] = b//c if b % c == 0 else Fraction(b, c)
        common = lcm(*(x.denominator for x in v))
        x = [int(t*common) for t in v]
        scale = denominator*factor*common//UNIT
        if all(sum(x[a.indices[k]]*int(a.data[k]) for k in range(a.indptr[i], a.indptr[i+1]))
               <= int(b)*scale for i, b in enumerate(rhs)):
            return x, scale
    raise ArithmeticError('No verified rounding of this numerical solution')


def serialize(keys, x, scale):
    weights = Counter(dict(zip(keys, x)))
    params = [SHAPE['reward'], SHAPE['space'], SHAPE['flux'], PRICES[0][0], PRICES[-1][1]]
    params.extend(k for pair in PRICES[1:-1] for k in pair)
    yield 'STRIP-2 5 '+' '.join(str(v*scale) for v in params)
    for tag, width, n in [('P', 5, 6), ('F', 4, 7)]:
        for s in base.words('012', width):
            row = (str(weights[tag, (s, h)]) for h in base.histories(n))
            yield tag+' '+s+' '+' '.join(row)
    q = {k[1]: w for k, w in weights.items() if k[0] == 'Q' and w}
    for (s, h), v in sorted(q.items()):
        yield f'Q {s} {h} {v}'


def discover_primal():
    keys, a, rhs, _ = program()
    # HiGHS supports run_crossover as a native option. SciPy may print a
    # warning that the option will be passed to HiGHS verbatim.
    result = linprog(np.zeros(len(keys)), a, rhs/UNIT, bounds=(None, None),
                     method='highs-ipm', options={'run_crossover': 'off',
                     'disp': True, 'ipm_optimality_tolerance': 1e-10})
    if not result.success:
        raise ArithmeticError(result.message)
    return serialize(keys, *exact(a, rhs, result.x))


def save(dst, lines, verify):
    if dst.exists():
        raise FileExistsError(dst)
    text = '\n'.join(lines)+'\n'
    with TemporaryDirectory() as root:
        path = Path(root)/'candidate.txt'
        path.write_text(text, encoding='ascii')
        result = verify(path)
    with dst.open('x', encoding='ascii', newline='\n') as f:
        f.write(text)
    return result


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('dual', 'primal'):
        sys.exit(__doc__)
    if sys.argv[1] == 'dual':
        print(save(Path(sys.argv[2]), discover_dual(), dual.audit))
    else:
        print(save(Path(sys.argv[2]), discover_primal(), strip.audit))
