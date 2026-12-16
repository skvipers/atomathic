"""R414, R415 and R417. Join a periodically repeated experiment midstream.

The receiver knows the step rate and the repeated command. It does not
know the length m or the step within a period. No clock slips are allowed.
"""
from functools import lru_cache
from itertools import combinations

from experiments.signals.pair_return import QUINT, replay, universal
from experiments.signals.pulse_budget import require
from experiments.signals.sample_code import PERIOD, PROTECTED, signatures

MARK = '011000100000'
QUERIES = dict(basic=QUINT, single=PROTECTED, marked=PROTECTED+MARK, double=PROTECTED+2*MARK)


@lru_cache(maxsize=None)
def sources(name='basic'):
    """Generate the replies and check common translation of all five trains."""
    if name not in QUERIES:
        raise ValueError('Unknown cyclic query')
    rows, _ = replay(1, 5, QUERIES[name])
    return tuple(rows), len(QUERIES[name])


def rotate(row, phase, period):
    return frozenset((i-phase) % period for i in row)


def window(name, d=1, phase=True):
    """Shortest contiguous length giving distance >= d from every rival.

    Return a pair attaining the lower bound. None denotes indistinguishable
    periodic streams even with unlimited observation time.
    """
    if type(d) is not int or d < 1:
        raise ValueError('Expected positive distance')
    rows, period = sources(name)
    best = None
    for i, row in enumerate(rows):
        for j in range(i if phase else i+1, len(rows)):
            for lag in range(int(i == j), period):
                events = sorted(set(row) ^ rotate(rows[j], lag, period))
                length = len(events)
                if length == 0:
                    return None
                for index, event in enumerate(events):
                    q, r = divmod(index+d, length)
                    size = events[r]+period*q-event
                    if best is None or size > best[0]:
                        start = (event+1) % period
                        best = size, (i+1, start), (j+1, (start+lag) % period)
    return best


@lru_cache(maxsize=None)
def rotations(name='basic'):
    """All (length, phase, one-period bitmask) triples, bit 0 is recorded first."""
    rows, period = sources(name)
    return tuple((m, s, sum(1 << r for r in rotate(row, s, period)))
                 for m, row in enumerate(rows, 1) for s in range(period))


def capture(name, m, start, count):
    rows, period = sources(name)
    if (type(m) is not int or not 1 <= m <= len(rows) or
            type(start) is not int or type(count) is not int or count < 0):
        raise ValueError('Expected a valid length, start and sample count')
    residues = rotate(rows[m-1], start, period)
    return ''.join('1' if t % period in residues else '0' for t in range(count))


def matches(name, bits, errors=0):
    """All explanations within an absolute error budget, including ties."""
    if (type(bits) is not str or set(bits)-set('01') or
            type(errors) is not int or errors < 0):
        raise ValueError('Expected binary measurements and a nonnegative error budget')
    _, period = sources(name)
    chunks = [bits[i:i+period] for i in range(0, len(bits), period)]
    data = [(int(chunk[::-1], 2), (1 << len(chunk))-1) for chunk in chunks]
    result = []
    for m, phase, mask in rotations(name):
        cost = sum(((v ^ mask) & used).bit_count() for v, used in data)
        if cost <= errors:
            result.append((m, phase, cost))
    return result


def forced_pairs():
    """Circular separations of two-bit differences between distinct lengths."""
    return {min(b-a, PERIOD-(b-a))
            for x, y in combinations(signatures(), 2) for lag in range(PERIOD)
            if len(pair := sorted(set(x) ^ rotate(y, lag, PERIOD))) == 2
            for a, b in [pair]}


def max_holes():
    """Maximum unmeasured subset under just the two-bit constraints.

    Multiplication by four modulo 101 reduces the longest exclusion to 13.
    Count all optimizing sets containing zero, retaining the best cardinality
    and its multiplicity for each possible suffix.
    """
    gaps = {min(4*t % PERIOD, -4*t % PERIOD) for t in forced_pairs()}
    width = max(gaps)
    require(width == 13)
    # By rotation we can insist on a hole at 0. First decide 0..width.
    starts = [(0,)]
    for h in starts:
        for i in range(h[-1]+1, width+1):
            if all(i-j not in gaps for j in h):
                starts.append(h+(i,))
    best, total = 0, 0
    for head in starts:
        cases = {head: (len(head), 1)}
        for i in range(width+1, PERIOD):
            advanced = {}
            closing = all(PERIOD+j-i not in gaps for j in head)
            for s, (size, count) in cases.items():
                suffix = tuple(j for j in s if j > i-width)
                options = [suffix]
                if closing and all(i-j not in gaps for j in s):
                    options.append(suffix+(i,))
                for gain, tail in enumerate(options):
                    n, c = advanced.get(tail, (-1, 0))
                    if size+gain >= n:
                        advanced[tail] = (size+gain, count+(c if size+gain == n else 0))
            cases = advanced
        for size, count in cases.values():
            if size > best:
                best, total = size, count
            elif size == best:
                total += count
    return best, total


HOLES = frozenset((0, 2, 4, 7, 9, 11, 14, 16, 18, 21, 49, 51, 54, 56, 58, 61,
                   63, 65, 68, 70, 98))


def fixed_plan(d=1, phase=True):
    """Minimum fixed samples for distance d, including noncontiguous samples.

    phase=True also recovers the offset. Otherwise only m must be identified.
    """
    if type(d) is not int or d < 1:
        raise ValueError('Expected positive distance')
    q, r = divmod(d, 2)
    result = tuple(range(q*PERIOD))
    if r:
        omit = {PERIOD-1} if phase else HOLES-({0} if not q else set())
        result += tuple(q*PERIOD+t for t in range(PERIOD) if t not in omit)
    return result


def audit():
    # The marker moves *any* positive-length train two cells. It transmits
    # a single bit in the same position for all m.
    universal(MARK, [(2, 4, (7,))])
    for name in QUERIES:
        check = rotations(name)
        require(len({mask for _, _, mask in check}) == len(check))
        for d in (1, 2, 3, 4):
            length, a, b = window(name, d)
            left = capture(name, *a, length)
            right = capture(name, *b, length)
            require(sum(x != y for x, y in zip(left, right)) == d and left[-1] != right[-1])
    require(all(len(s) % 2 for s in signatures()))
    require(forced_pairs() == {1, 22, 23, 25, 26, 48})
    require(max_holes() == (21, 21))
    require(len(HOLES) == 21 and 0 in HOLES)
    require(all(min(b-a, PERIOD-(b-a)) not in forced_pairs()
                for a, b in combinations(sorted(HOLES), 2)))
    # All 21 optimizers containing 0 are translations of HOLES.
    require(len({rotate(HOLES, i, PERIOD) for i in HOLES}) == 21)
    # Even this extremum fails on a four-bit difference.
    a = rotate(signatures()[0], 45, PERIOD)
    b = rotate(signatures()[4], 95, PERIOD)
    require(a ^ b == {0, 2, 21, 51} and (a ^ b) <= HOLES)
    seen = {}
    keep = sum(1 << t for t in fixed_plan(1, False))
    for m, _, mask in rotations():
        require(seen.setdefault(mask & keep, m) == m)
    return True


if __name__ == '__main__':
    audit()
    for name, word in QUERIES.items():
        print(name, word.count('1'), len(word), *[window(name, d)[0] for d in range(1, 5)])
