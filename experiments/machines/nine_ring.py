"""R606, R608. All cuts for rings of nine bits and the locality test for cyclic XOR rules."""
from collections import Counter
from functools import lru_cache
from itertools import combinations

from experiments.machines.ring_width import classes, orbit, polynomial
from experiments.signals.read_bound import require

# One orbit representative per true input. Index zero is 000000000.
EXAMPLE = (1, 7, 17, 19, 21, 23, 27, 39, 43, 47, 55, 63, 73,
           75, 79, 87, 111, 175, 183, 191, 219)
LOCAL = (1, 3, 5, 11, 15, 27, 35, 37, 47, 51, 55, 63, 75, 87, 93,
         103, 111, 119, 127)


def truth(representatives):
    """Expand a list to a 512-character dihedral truth table."""
    labels = set(representatives)
    known = {int(group[0], 2) for group in classes(9, True)}
    if len(labels) != len(representatives) or not labels <= known:
        raise ValueError('Expected distinct orbit representatives')
    return ''.join('1' if int(orbit(f'{x:09b}', True)[0], 2) in labels else '0'
                   for x in range(512))


@lru_cache(maxsize=1)
def cuts():
    parts = []
    for triple in combinations(range(9), 3):
        mask = sum(1 << x for x in triple)
        suffixes = [x for x in range(512) if x & mask == x]
        rows = [tuple(x | y for y in suffixes) for x in range(512) if x & mask == 0]
        parts.append(rows)
    return parts


def distribution(t):
    if len(t) != 512 or set(t) - set('01'):
        raise ValueError('Expected a nine-input truth table')
    return Counter(len({''.join(t[x] for x in row) for row in rows}) for rows in cuts())


def monomials(t):
    """Unique multilinear polynomial over the two-element field."""
    n = len(t).bit_length() - 1
    if n < 1 or len(t) != 1 << n or set(t) - set('01'):
        raise ValueError('Expected a binary table of length 2**n')
    bits = list(map(int, t))
    for k in range(n):
        for x in range(len(t)):
            if x & (1 << k):
                bits[x] ^= bits[x ^ (1 << k)]
    return [x for x, bit in enumerate(bits) if bit]


def window(t):
    """Minimum width for an XOR of n translates of one local rule, or None."""
    n = len(t).bit_length() - 1
    terms = set(monomials(t))
    size = 0
    while terms:
        rotations = {int(w, 2) for w in orbit(f'{min(terms):0{n}b}')}
        if not rotations <= terms or n // len(rotations) % 2 == 0:
            return None
        size = max(size, min(x.bit_length() for x in rotations))
        terms -= rotations
    return size


def six_local(mirror=False):
    """Minimum window and optimal width for all XOR-sums of six translates."""
    from experiments.machines.five_bits import optimum
    from experiments.machines.ring_width import possible

    totals = Counter()
    best = [0]*7
    for v in possible(6, mirror):
        # The complement cannot be a sum of six translates: f(000000)=0.
        t = f'{v:064b}'[::-1]
        k = window(t)
        if k is None:
            continue
        width = optimum('ABCDEF', t)[0]
        totals[k, width] += 1
        for limit in range(k, 7):
            best[limit] = max(best[limit], width)
    return sum(totals.values()), tuple(best), sum(v for (k,w),v in totals.items() if w==best[6])


def audit(lines):
    """Read the Rule lines from native/nine_ring.cpp 60 --all."""
    rules = set()
    for line in lines:
        if not line.startswith('Rule '):
            continue
        t = truth(list(map(int, line.split()[1:])))
        require(t[0] == '0' and t not in rules)
        require(min(distribution(t)) == 60)
        rules.add(t)
    degrees, windows = Counter(), Counter()
    balanced = 0
    for t in rules:
        degrees[max(x.bit_count() for x in monomials(t))] += 2
        windows[window(t)] += 2
        balanced += 2 * (t.count('1') == 256)
    require(len(rules) == 198 and truth(EXAMPLE) in rules)
    require(degrees == {7: 84, 8: 108, 9: 204} and balanced == 12)
    require(min(windows) == 7 and windows[7] == 4)
    require(polynomial(9, LOCAL) in rules)
    return 2*len(rules), balanced, degrees, windows


if __name__ == '__main__':
    import sys
    for table in (truth(EXAMPLE), polynomial(9, LOCAL)):
        print(distribution(table), 'window', window(table))
    if '--local' in sys.argv:
        print('Six, cyclic', six_local())
        print('Six, dihedral', six_local(True))
    if '--audit' in sys.argv:
        print(audit(sys.stdin))
