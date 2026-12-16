"""R409–410, R413, R416, R427–428. Fixed samples of physical 1..5 queries.

The noise model flips recorded bits only. Clocks, the input pulses and
the evolution itself are exact. No measurement of the M positions is used.
"""
from functools import lru_cache
from itertools import combinations

from experiments.matter.formation import BLOCKS
from experiments.signals.length_probe import measure
from experiments.signals.pair_return import QUINT, bits, replay
from experiments.signals.pulse_budget import require

THREE = (17, 66, 70)
SIX = (17, 18, 45, 66, 70, 71)
PERIOD = len(QUINT)

# R413. Same first ten pulses as QUINT. The next one comes six steps
# earlier, before the fifth tape has finished settling. No intermediate
# return of all five trains is required.
PROTECTED = bits((0, 3, 13, 23, 25, 26, 29, 35, 40, 43, 59, 71, 77,
                  89, 94, 97, 106, 108, 113, 119, 125, 131), 143)
EIGHT = (11, 17, 18, 45, 60, 64, 65, 90)

# Fused query. There is no common dense return until the last input.
FUSED = bits((0, 3, 13, 23, 25, 26, 29, 35, 40, 43, 59, 71, 77, 89,
              94, 97, 106, 108, 119, 125, 131, 134, 147, 148, 154, 157,
              164, 188, 197, 209, 214, 217, 227, 230, 242, 248, 253,
              254, 257, 269, 275, 285, 288, 298, 304, 309, 312, 322,
              334, 340, 345, 346, 355, 359, 366, 372), 376)
SHORTEST = (17, 60, 90, 107, 228, 299)


def readout(events, times):
    times_on = set(events)
    return ''.join('1' if t in times_on else '0' for t in times)


def distance(a, b):
    if len(a) != len(b):
        raise ValueError('Different sample counts')
    return sum(x != y for x, y in zip(a, b))


def separation(words):
    return min(distance(x, y) for x, y in combinations(words, 2))


def fewest(replies, d=1):
    """Minimum number of fixed samples of these particular finite records.

    Among tied sets choose the earliest finishing one, then lexicographic
    order. The empty set of solutions is possible for a requested distance.
    """
    if type(d) is not int or d < 1:
        raise ValueError('Expected positive distance')
    sets = [set(row) for row in replies]
    if len(sets) < 2:
        raise ValueError('Expected at least two records')
    informative = sorted(set.union(*sets)-set.intersection(*sets))
    differences = [a ^ b for a, b in combinations(sets, 2)]
    if not differences or min(map(len, differences)) < d:
        return None
    for length in range(max(d, (len(sets)-1).bit_length()), len(informative)+1):
        for j in range(length-1, len(informative)):
            for head in combinations(informative[:j], length-1):
                times = head+(informative[j],)
                keep = set(times)
                if all(len(keep & delta) >= d for delta in differences):
                    return times
    raise ArithmeticError('No subset of the full feasible record')


def plan(d):
    """Reach a minimum distance of d at cost 3d samples in ceil(d/2) runs."""
    if type(d) is not int or d < 1:
        raise ValueError('Expected positive distance')
    return tuple(i*PERIOD+t for i in range((d+1)//2)
                 for t in (SIX if 2*i+1 < d else THREE))


@lru_cache(maxsize=1)
def signatures():
    records, offset = replay(1, 5, QUINT)
    require(offset == 9)
    return tuple(records)


def code(d=1):
    """Generate the five codewords by concatenating single-run projections."""
    times = plan(d)
    return tuple(readout(row, (t % PERIOD for t in times)) for row in signatures())


@lru_cache(maxsize=1)
def protected():
    replies, offset = replay(1, 5, PROTECTED)
    require(offset == 14)
    return tuple(replies)


def one_pass():
    return tuple(readout(row, EIGHT) for row in protected())


@lru_cache(maxsize=1)
def fused():
    replies, offset = replay(1, 5, FUSED)
    require(offset == 39)
    return tuple(replies)


def compact():
    return tuple(readout(row, SHORTEST) for row in fused())


def returns(word):
    """Steps where all five chains are dense and in the same free phase.

    The shifts may differ. Step t is measured *before* applying bit t.
    """
    rows = [measure(m, word, capture=True)['rows'] for m in range(1, 6)]
    for step, cells in enumerate(zip(*rows)):
        if any(all(row.lstrip('0') == (tile*m).rstrip('0')
                   for m, row in enumerate(cells, 1)) for tile in BLOCKS):
            yield step


def partition(values):
    """Encode a bipartition by its smaller side. Empty means uninformative."""
    chosen = tuple(i+1 for i, bit in enumerate(values) if bit == '1')
    if len(chosen) > 2:
        chosen = tuple(i for i in range(1, 6) if i not in chosen)
    return chosen


@lru_cache(maxsize=1)
def layouts():
    """All six-column codes for five lengths at distance >=3, up to bit flips
    of entire columns and reordering the times. See R428 for completeness.
    """
    vertices = set(range(1, 6))
    edges = list(combinations(sorted(vertices), 2))
    extended = []
    for i in sorted(vertices):
        extended.append([(i,)]+[pair for pair in edges if i not in pair])
    for a, b in edges:
        extended.append([pair for pair in edges if a in pair or b in pair])
    return frozenset(frozenset(six) for pattern in extended
                     for six in combinations(pattern, 6))


def six_samples(replies):
    """Earliest completion of an error-correcting six-bit readout, if any."""
    if len(replies) != 5:
        raise ValueError('Expected five output histories')
    times = {}
    for t in sorted(set().union(*replies)):
        cut = partition('1' if t in row else '0' for row in replies)
        times.setdefault(cut, t)
    choices = (tuple(sorted(times[c] for c in pattern)) for pattern in layouts()
               if pattern.issubset(times))
    return min(choices, key=lambda seq: (seq[-1], seq), default=None)


def nearest(record, table, d):
    """The supplied table must have minimum distance at least d."""
    if type(record) is not str or set(record)-set('01') or len(record) != len(table[0]):
        raise ValueError('Unexpected binary record length')
    distances = [distance(record, candidate) for candidate in table]
    least = min(distances)
    if 2*least >= d:
        return None
    return distances.index(least)+1


def decode(record, d=1):
    """Bounded-distance decoding. Reject a record outside all correcting balls."""
    return nearest(record, code(d), d)


def audit():
    replies = signatures()
    require(fewest(protected(), 3) == EIGHT)
    require(len(layouts()) == 105)
    require(six_samples(protected()) is None and six_samples(fused()) == SHORTEST)
    require(separation(compact()) == 3)
    require(tuple(returns(FUSED)) == (0, 373, 374, 375, 376))
    require(tuple(returns(PROTECTED)) == (0, 139, 140, 141, 142, 143))
    require(separation(one_pass()) == 3)
    require(separation([readout(row, range(len(PROTECTED))) for row in protected()]) == 4)
    require(fewest(replies) == THREE and fewest(replies, 2) == SIX)
    require(fewest(replies, 3) is None)
    require(code(1) == ('010', '110', '001', '100', '000'))
    require(separation(code(2)) == 2)
    # Three disjoint supports must separately supply d distinguishing bits.
    supports = [set(replies[n-1]) ^ set(replies[-1]) for n in (1, 3, 4)]
    require(all(a.isdisjoint(b) for a, b in combinations(supports, 2)))
    require(min(map(len, supports)) == 2)
    for n in range(1, 6):
        repeated = measure(n, QUINT*2)
        require(readout(repeated['response'], plan(3)) == code(3)[n-1])
    return True


if __name__ == '__main__':
    audit()
    for d in (1, 2, 3, 4):
        print(d, plan(d), code(d))
    print('one pass', EIGHT, one_pass())
    print('six bits', SHORTEST, compact())
