"""R826. Rational lower certificate for the mass needing at most four leaves.

Track ordinate intervals. All positions, costs and probabilities are exact.
The larger upper certificate for the two-leaf mass is in native/.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from functools import lru_cache

LEFT = -1
TOP = Fraction(2, 3)


def split(b, k, digit):
    """Children meeting the requested ordinate band, including external ones.

    LEFT is the left staircase, b>=0 represents b*x+Takagi(x).
    Multiplicity matters: the children of a flat piece are mirror images.
    """
    u = 2*k+digit
    if b == LEFT:
        if u <= 1:
            yield LEFT, u
        if 1 <= u <= 2:
            yield 1, u-1
    elif b == 0:
        yield 1, digit
        yield 1, digit
    else:
        if u <= b+1:
            yield b+1, u
        if b+1 <= u <= 2*b:
            yield b-1, u-b-1


def internal(b, k):
    return k < (1 if b == LEFT else b)


def excess(b):
    """Maximum rise above the final value, in local units."""
    return TOP / (1 << (2 if b == LEFT else b))


def initial_bound(b):
    """Union bound over disjoint first flat subintervals of a tilted graph."""
    if b == LEFT:
        return Fraction(1)
    if b <= 0:
        raise ValueError("A flat graph has no interior band")
    return TOP * min(1, (1+TOP+excess(b))/b)


@lru_cache(maxsize=None)
def risk(b, k, horizon):
    """Upper bound for a future extra crossing pair, over the whole tail."""
    if not internal(b, k):
        return excess(b)
    bound = initial_bound(b)
    if horizon == 0:
        return bound
    branches = (risk(r, q, horizon-1) for digit in (0, 1)
                for r, q in split(b, k, digit))
    return min(bound, sum(branches, Fraction())/2)


def cells(depth, limit=4):
    """Dyadic vertical cells grouped by identical multisets of graph pieces."""
    if type(depth) is not int or depth < 1:
        raise ValueError("Positive depth required")
    cur = Counter({((LEFT, 0), (1, 0)): 1, ((LEFT, 1), (1, 1)): 1})
    for _ in range(1, depth):
        nxt = Counter()
        for state, count in cur.items():
            for digit in (0, 1):
                child = tuple(sorted(item for b, k in state for item in split(b, k, digit)))
                if child and sum(internal(*p) for p in child) <= limit:
                    nxt[child] += count
        cur = nxt
    return cur


def counts(depth, limit=4):
    """Number of integer thresholds by uncorrected cost, up to limit."""
    result = Counter()
    for state, count in cells(depth, limit).items():
        price = sum(internal(*p) for p in state)
        if price:
            result[price] += count*2
    return result


def lower(depth=16, horizon=30):
    """Guaranteed absolute y-length with limiting uncorrected cost 2 or 4."""
    if type(horizon) is not int or horizon < 0:
        raise ValueError("Nonnegative integer horizon required")
    result = Fraction()
    for state, count in cells(depth).items():
        active = {p for p in state if internal(*p)}
        if not active:
            continue
        # Identical pieces have identical future events. All pending
        # external events are intervals with the same lower endpoint.
        pending = max((excess(b) for b, k in state if not internal(b, k)),
                      default=Fraction())
        failure = pending + sum(risk(b, k, horizon) for b, k in active)
        result += count*max(0, 1-failure)
    return result/(1 << depth)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=16)
    parser.add_argument("--horizon", type=int, default=30)
    args = parser.parse_args()
    value = lower(args.depth, args.horizon)
    print("absolute lower bound", value)
    print("conditional lower bound", float(value/TOP))
    print("strict majority", 3*value > 1)
