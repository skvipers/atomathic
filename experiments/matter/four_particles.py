"""R367. Exact finite edge-conditioned counts for four initial units."""
from math import comb

from experiments.matter.formation import settle
from experiments.matter.inverter import CYCLE, sweep


def counts(n, sparse=False):
    """Count counters read at u=25n+d, d=0,...,5. Constant number of operations."""
    if type(n) is not int or n < 1:
        raise ValueError('Expected positive number of pairs')
    r = int(sparse)
    a = [0]*6

    # RRRL. Both distances are measured from the rightmost R.
    a[0] += n >= 3+r
    a[3] += n >= 4+r

    # RRLL. d is the distance between the R, g the gap between the L.
    for d, g, delay in [(2, 6, 5), (2, 9, 3), (3, 3, 5), (3, 6, 3)]:
        a[delay] += g <= n-1-r-d
    for d, g, delay in [(4, 3, 2), (4, 4, 0), (4, 6, 0), (5, 4, 3)]:
        a[delay] += max(0, 1+(n-1-r-d-g)//6)

    # RLRL. j is the first L, d the second R in pair coordinates.
    for d, p, delay in [(1, 1, 5), (2, 0, 1), (4, 5, 4)]:
        if d <= n-1-r:
            a[delay] += sum((n-2-j) % 6 == p for j in range(r, d-r))

    # RLLL. The two gaps are 5+6s and 6+6t, the first L is at j>=r.
    a[5] += comb(max(0, 2+(n-12-r)//6), 2)
    return tuple(a)


def _delay(word):
    s, y = sweep(word, 1)
    t, _, (m, units), late = settle(s)
    if y or units or late or len(m) != 2:
        return None
    (v, p), (w, q) = m
    if w-v == 4 and p == q:
        return (4+t-p) % 6
    return None


def audit():
    """Verify every finite case and the recurrences used by counts()."""
    def check(ok):
        if not ok:
            raise ArithmeticError('Four-particle certificate failed')

    # A single M absorbs one impulse immediately. A separate unit at v>=6
    # is untouched even allowing for all four columns per resulting M.
    for phase in CYCLE:
        s, y = sweep(phase, 1)
        t, _, (m, units), late = settle(s)
        check(not y and not t and not late and len(m) <= 1 and len(s) <= 6)
        check(all(v+4 <= 6 for v, _ in m) and all(j < 6 for j in units))

    # For 2 followed by an isolated unit at d=1,2,3 the whole response
    # fits in the first 8 columns, including each M's free block.
    rrll = {}
    for d in range(1, 6):
        s = '2'+'0'*(d-1)+'1'
        t, _, (m, _), _ = settle(s)
        check(t <= 9 and all(v+4 <= 8 for v, _ in m))
        values = []
        for g in range(1, 22):
            check(len(s) <= 8)
            values.append(_delay(s))
            s, y = sweep(s, 0)
            check(not y)
        check(values[9:15] == values[15:21])
        for g, delay in enumerate(values, 1):
            if delay is not None:
                rrll[d, g] = delay
    expected = {(2, 6): 5, (2, 9): 3, (3, 3): 5, (3, 6): 3}
    for d, g, delay in [(4, 3, 2), (4, 4, 0), (4, 6, 0), (5, 4, 3)]:
        for i in range(g, 22, 6):
            expected[d, i] = delay
    check(rrll == expected)
    rrrl, rlrl, rlll = {}, {}, {}
    for d in range(1, 4):
        for f in range(d+1, 8):
            w = '1'+'0'*(d-1)+'1'+'0'*(f-d-1)+'1'
            t = _delay(w)
            if t is not None:
                rrrl[d, f] = t
    check(rrrl == {(1, 2): 0, (1, 3): 3})
    for p, phase in enumerate(CYCLE):
        for d in range(1, 5):
            t = _delay('1'+'0'*(d-1)+phase)
            if t is not None:
                rlrl[d, p] = t
        s, _ = sweep(phase, 1)
        for g in range(1, 7):
            t = _delay(s)
            if t is not None:
                rlll[p, g] = t
            s, _ = sweep(s, 0)
    check(rlrl == {(1, 1): 5, (2, 0): 1, (4, 5): 4})
    check(rlll == {(4, 6): 5})
    return True


def crossover(sparse=False):
    """Last failure of strict dominance over delay 0 and over all others."""
    zero, all_others = [], []
    for n in range(1, 37):
        a = counts(n, sparse)
        if a[5] <= a[0]:
            zero.append(n)
        if a[5] <= max(a[:5]):
            all_others.append(n)
    # From n=25 onward, each six-pair increment adds at most 2 successes
    # to each other category, and at least 4 to delay 5, by the formula.
    for n in range(25, 31):
        a, b = counts(n, sparse), counts(n+6, sparse)
        if max(b[i]-a[i] for i in range(5)) > 2 or b[5]-a[5] < 4:
            raise ArithmeticError('Bad crossover bounds')
    if max(all_others) > 30:
        raise ArithmeticError('No base for the six residue classes')
    return max(zero)+1, max(all_others)+1


if __name__ == '__main__':
    print(audit())
    for sparse in (False, True):
        print('sparse' if sparse else 'all', crossover(sparse))
        for n in (16, 22, 24, 25, 30, 60, 120, 600):
            print(2*n, counts(n, sparse))
