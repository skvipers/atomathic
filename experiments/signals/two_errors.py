"""R429. Five lengths, unknown phase, up to two corrupted samples.

The same 101-step physical word is repeated. The receiver can use the clock
and previously recorded bits, never the length, phase, or fault locations.
Run --verify for the complete check of both sampling bounds.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import sys

from experiments.signals.phase_sync import PERIOD, rotations, signatures, window
from experiments.signals.pulse_budget import require

COST, HORIZON = 107, 302
FULL = (1 << PERIOD)-1
LOOK = (1 << 13) | (1 << 38)
# Multiplicities of the translates of the two rescaled triples. Check
# by addition only: the origin appears twelve times, every other point three.
MULTIPLICITIES = (
    '20300001201011111110112010111111101112010102101010212000111201010202010120100002010000200010000010300',
    '10000000001000010000000100000100000000100000120000000100000010001010000001101010220100013001000213000',
)


def lower_bound():
    count = Counter()
    pairs = []
    for row, pattern in zip(signatures()[2:4], MULTIPLICITIES):
        scaled = {4*i % PERIOD for i in row}
        triple = {i-min(scaled) for i in scaled}
        require(len(pattern) == PERIOD and len(triple) == 3)
        for offset, n in enumerate(pattern):
            for i in triple:
                count[(i+offset) % PERIOD] += int(n)
        pairs.extend({(x-y) % PERIOD for x in triple if x != y} for y in triple)
    require(count[0] == 12 and all(count[i] == 3 for i in range(1, PERIOD)))
    points = set.union(*pairs)
    require(not any(all(set(s) & pair for pair in pairs)
                    for s in combinations(points, 3)))
    require(any(all(set(s) & pair for pair in pairs)
                for s in combinations(points, 4)))
    require(window('basic', 5, phase=False)[0] == HORIZON)
    return True


def holes(record):
    """Step 8 is skipped. At 39 only bits from strictly earlier steps are used."""
    return (8,) if record & LOOK else (8, 39)


def prefix_mask(skipped):
    return FULL ^ sum(1 << t for t in skipped)


def candidates(record, skipped):
    """Triples (length, true period, substitutions still possible)."""
    mask = prefix_mask(skipped)
    return tuple((m, x, 2-d) for m, _, x in rotations()
                 if (d := ((record ^ x) & mask).bit_count()) <= 2)


def simplify(cases):
    """Look only at positions where a remaining non-5 length can emit.

    The other singleton signals of 5 M all give zeros there. Retain the
    largest error allowance of that group. Only the search uses this
    simplification. Verification uses all original candidates.
    """
    used = 0
    for m, x, _ in cases:
        if m != 5:
            used |= x
    extra = [e for m, x, e in cases if m == 5 and not x & used]
    keep = tuple(row for row in cases if row[0] != 5 or row[1] & used)
    return keep+((5, 0, max(extra)),) if extra else keep


def split(cases, t, bit):
    flag = 1 << (t % PERIOD)
    return tuple((m, x, e-err) for m, x, e in cases
                 if (err := int(bool(x & flag) != bit)) <= e)


@lru_cache(maxsize=24000)
def decide(cases, budget, start):
    """Build a short chronological continuation from the first period."""
    if all(m == cases[0][0] for m, _, _ in cases):
        return cases[0][0]
    stop = HORIZON
    repeat = 1+(1 << PERIOD)+(1 << (2*PERIOD))
    for (m, x, e), (n, y, f) in combinations(cases, 2):
        if m == n:
            continue
        if budget <= e+f:
            return None
        # Need e+f+1 distinct future differences, even with unlimited reads.
        diff = (x ^ y)*repeat & ((1 << HORIZON)-1)
        for _ in range(e+f):
            if not diff:
                return None
            diff ^= 1 << (diff.bit_length()-1)
        stop = min(stop, diff.bit_length())
        if stop <= start:
            return None

    hits = misses = 0
    for _, x, _ in cases:
        hits |= x
        misses |= ~x
    useful = (hits & misses)*repeat
    useful &= (1 << min(start+PERIOD, stop))-(1 << start)
    choices = []
    while useful:
        bit = useful & -useful
        useful ^= bit
        t = bit.bit_length()-1
        left, right = split(cases, t, 0), split(cases, t, 1)
        sizes = [sum(1 << e for _, _, e in row) for row in (left, right)]
        choices.append((max(sizes), min(sizes), t, left, right))
    for _, _, t, left, right in sorted(choices):
        a = decide(left, budget-1, t+1)
        if a is not None:
            b = decide(right, budget-1, t+1)
            if b is not None:
                return t, a, b
    return None


def continuation(cases, skipped):
    require(cases, 'More than two errors or incompatible signal')
    node = decide(simplify(tuple(sorted(cases))), COST-PERIOD+len(skipped), PERIOD)
    require(node is not None, 'No continuation')
    return node


def read(sample):
    """Call sample(t) at most 107 times, chronologically, 0 <= t < 302."""
    times = []
    record = 0
    for t in range(PERIOD):
        if t == 8 or (t == 39 and not record & LOOK):
            continue
        times.append(t)
        if sample(t):
            record |= 1 << t
    skipped = holes(record)
    node = continuation(candidates(record, skipped), skipped)
    while isinstance(node, tuple):
        t, left, right = node
        times.append(t)
        node = right if sample(t) else left
    return node, times


def common(x, y, mask):
    """All records on the chosen first-period mask within two flips of both."""
    diff = (x ^ y) & mask
    d = diff.bit_count()
    if d > 4:
        return
    different = [1 << i for i in range(PERIOD) if diff >> i & 1]
    same = [1 << i for i in range(PERIOD) if (mask ^ diff) >> i & 1]
    for k in range(max(0, d-2), min(2, d)+1):
        for chosen in combinations(different, k):
            mixed = (x & mask) ^ sum(chosen)
            for extra in range(3-max(k, d-k)):
                for noise in combinations(same, extra):
                    yield mixed ^ sum(noise)


def ambiguous(skipped):
    """Every candidate of an ambiguous prefix occurs with at least one rival."""
    table = defaultdict(set)
    mask = prefix_mask(skipped)
    for (m, _, x), (n, _, y) in combinations(rotations(), 2):
        if m == n:
            continue
        for record in common(x, y, mask):
            if holes(record) == skipped:
                table[record].add((m, x, 2-((record ^ x) & mask).bit_count()))
                table[record].add((n, y, 2-((record ^ y) & mask).bit_count()))
    return table


def verify_tree(node, cases, count, last):
    """Check all branches against the original records, without simplification."""
    if isinstance(node, int):
        require(all(m == node for m, _, _ in cases))
        return count, last+1
    t, left, right = node
    require(last < t < HORIZON and count < COST)
    peaks = []
    for bit, child in enumerate((left, right)):
        possible = []
        for m, mask, errors in cases:
            cost = (mask >> (t % PERIOD) & 1) ^ bit
            if cost <= errors:
                possible.append((m, mask, errors-cost))
        if possible:
            peaks.append(verify_tree(child, possible, count+1, t))
    return max(a for a, _ in peaks), max(b for _, b in peaks)


def verify():
    lower_bound()
    totals = []
    cost = stop = 0
    for skipped in ((8,), (8, 39)):
        groups = ambiguous(skipped)
        totals.append(len(groups))
        for cases in groups.values():
            node = continuation(cases, skipped)
            c, t = verify_tree(node, cases, PERIOD-len(skipped), PERIOD-1)
            cost, stop = max(c, cost), max(t, stop)
        del groups
    require(totals == [3867, 55591] and (cost, stop) == (COST, HORIZON))
    return dict(ambiguous=totals, samples=cost, duration=stop)


if __name__ == '__main__':
    if '--verify' in sys.argv:
        print(verify())
    else:
        print(lower_bound())
        for m in range(1, 6):
            row = signatures()[m-1]
            answer, times = read(lambda t: t % PERIOD in row)
            print(answer, len(times), times[-1]+1)
