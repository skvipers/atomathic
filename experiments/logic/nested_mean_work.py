"""R831–835. Count leaf queries under a threshold drawn from a separate error.

The new record remains arbitrary. The calibration input draws one of its
2n-1 nonzero error indices uniformly. Equal heights have multiplicity.
"""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache

from .nested_mean import _check

LEFT = -1


@lru_cache(maxsize=None)
def children(b):
    """(shape, vertical shift in child units). Reverse decreasing pieces."""
    if b == LEFT:
        return ((LEFT, 0), (1, 1))
    if b == 0:
        return ((1, 0), (1, 0))
    return ((b+1, 0), (b-1, b+1))


def refine(states):
    """Synchronous descent on a pair of graphs. Keep repeated child pairs."""
    nxt = Counter()
    for (a, b, delta), multiplicity in states.items():
        for x, u in children(a):
            for y, v in children(b):
                offset = 2*delta + u - v
                if -abs(x) <= offset <= abs(y):
                    nxt[x, y, offset] += multiplicity
    return nxt


def points(b, base):
    """Doubled multiplicities on one edge. Adjacent edges share endpoints."""
    mid = 2 if b == LEFT else b
    return base, base+mid, base+mid, base+2*abs(b)


@dataclass(frozen=True)
class Moments:
    depth: int
    queries: int
    squares: int
    coincidences: int
    states: int

    @property
    def average(self):
        return Fraction(self.queries, (2 << self.depth)-1)


def evaluate(depth, states):
    queries = squares = coincidences = 0
    for (a, b, delta), multiplicity in states.items():
        x, y = points(a, 2*delta), points(b, 0)
        queries += multiplicity * sum(0 < t <= y[-1] for t in x)
        squares += multiplicity * max(0, min(x[-1], y[-1])-max(0, x[0]))
        coincidences += multiplicity * sum(y.count(t) for t in x)
    if queries % 2 or coincidences % 4:
        raise AssertionError("A shared endpoint was lost")
    # At t=n-1 exactly one input attains the level and 2 edges share 1 leaf.
    # The clean input at zero has one coincidence with itself.
    return Moments(depth, queries//2-1, squares-3, coincidences//4-1, len(states))


def moments(depth, *, table=False):
    """Return one or all depths. Polynomial work, independent of tape length."""
    _check(depth)
    states = {(a, b, 0): 1 for a in (LEFT, 1) for b in (LEFT, 1)}
    rows = []
    for d in range(2, depth+1):
        states = refine(states)
        if d == depth or table and d >= 3:
            rows.append(evaluate(d, states))
    return rows if table else rows[0]


def histograms(depth):
    """Independent, linear-size oracle for all three threshold distributions."""
    from .nested_mean_check import profile
    from .nested_threshold import fixed_costs

    w = profile(depth)
    prices = fixed_costs(w)
    if prices[0] or w[0] or len(w) != 2 << depth:
        raise AssertionError("Unexpected clean record")
    all_cuts = Counter(prices)
    del all_cuts[0]
    seen = bytearray(len(prices))
    distinct = Counter()
    errors = Counter()
    for height in w:
        if height:
            price = prices[height]
            errors[price] += 1
            if not seen[height]:
                distinct[price] += 1
                seen[height] = 1
    return all_cuts, distinct, errors


def budget(cost, mode):
    if mode == "fixed":
        return cost
    if mode == "adaptive":
        return cost.bit_length()
    if mode == "two":
        from math import isqrt
        # ceil(2 sqrt(cost+1))-2, exactly.
        return isqrt(4*cost+3)-1
    raise ValueError("Unknown budget")


def price_histogram(counts, mode):
    result = Counter()
    for cost, count in counts.items():
        result[budget(cost, mode)] += count
    return result


def height_sums(depth):
    """Linear-size check for the ordinate sampled per threshold and per query."""
    from .nested_mean_check import profile
    from .nested_threshold import fixed_costs

    w = profile(depth)
    costs = fixed_costs(w)
    return (Fraction(len(costs), 2*len(w)),
            Fraction(sum(i*c for i, c in enumerate(costs)), len(w)*sum(costs)),
            Fraction(sum(w), len(w)**2))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=20)
    parser.add_argument("--table", action="store_true")
    parser.add_argument("--histograms", action="store_true",
                        help="Also enumerate the full profile, uses exponential memory")
    args = parser.parse_args()
    rows = moments(args.depth, table=args.table)
    print("depth / states / queries / squares / equal ordered pairs / mean")
    for row in rows if args.table else [rows]:
        print(row.depth, row.states, row.queries, row.squares, row.coincidences,
              float(row.average))
    if args.histograms:
        for name, hist in zip(("integer", "attained", "calibration"), histograms(args.depth)):
            print(name, "thresholds", hist.total())
            for mode in ("fixed", "two", "adaptive"):
                freq = price_histogram(hist, mode)
                total = sum(k*v for k, v in freq.items())
                print(mode, "total", total, "mean", total/freq.total())
        print("normalized heights (cut / query / index)", *map(float, height_sums(args.depth)))
