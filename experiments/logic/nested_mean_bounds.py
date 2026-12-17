"""R842–844. Distinct states at crossings and a last-common-state bound."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

from . import nested_mean as mean
from . import nested_mean_density as density
from .nested_mean_check import dyck_prices
from .nested_mean_work import LEFT, children


@dataclass(frozen=True)
class AtCrossing:
    depth: int
    count: int
    first: Fraction
    third: Fraction
    peak: int


def at_crossing(depth):
    """Sample each crossing equally, then count distinct internal fragments."""
    n = mean._check(depth)
    states = density.initial()
    for _ in range(1, depth):
        states = density.descend(states)
    h = density.density(depth, states)
    cuts = dyck_prices(depth)
    cuts[n-1] += 1
    hist = Counter()
    for t in range(1, len(cuts), 2):
        if cuts[t] != cuts[t+1]:
            raise AssertionError("Inconsistent half-cell counts")
        hist[h[t//2]] += 2*cuts[t]
    count = hist.total()
    if count != mean.total(depth)+1:
        raise AssertionError("Lost a crossing")
    def moment(p):
        return Fraction(sum(k**p*v for k, v in hist.items()), count)
    return AtCrossing(depth, count, moment(1), moment(3), max(hist))


def candidates(a, b, delta):
    """Distinct heights reachable on B, inside A, and absent on A itself."""
    lo, hi = 2*delta, 2*(delta+abs(a))
    own = {lo, hi, lo+(2 if a == LEFT else a)}
    other = {0, 2*abs(b), 2 if b == LEFT else b}
    return sum(lo < t <= hi for t in other - own)


def step(same, pairs, *, prune):
    shared = Counter()
    apart = Counter()
    for a, copies in same.items():
        edges = children(a)
        for x, u in edges:
            shared[x] += copies
            if a:
                for y, v in edges:
                    if (x,u) != (y,v):
                        apart[x, y, u-v] += copies
    for (a, b, delta), copies in pairs.items():
        edges = children(a)
        for y, v in set(children(b)):
            # An equal child of the crossing side would have supplied
            # this height without leaving the shared prefix so early.
            if prune and (y, v-2*delta) in edges:
                continue
            for x, u in edges:
                offset = 2*delta + u - v
                if -abs(x) <= offset <= abs(y):
                    apart[x, y, offset] += copies
    return shared, apart


@dataclass(frozen=True)
class Bounds:
    depth: int
    own: int
    upper: int
    states: int


def bounds(depth, *, prune=True, table=False):
    """Bounds on sum_{t in U} C(t), using O(D^4) integer operations."""
    mean._check(depth)
    same = {LEFT: 1, 1: 1}
    pairs = {(LEFT, 1, 0): 1, (1, LEFT, 0): 1}
    result = []
    for d in range(2, depth+1):
        same, pairs = step(same, pairs, prune=prune)
        if d == depth or table and d >= 3:
            # One height on L, two on every positive edge, subtract one for t=n-1.
            own = 2*((1 << d)-1-same[0])
            extra = sum(candidates(*key)*copies for key, copies in pairs.items())
            result.append(Bounds(d, own, min(mean.total(d), own+extra), len(pairs)))
    return result if table else result[0]


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=20)
    parser.add_argument("--crossing", action="store_true")
    parser.add_argument("--unpruned", action="store_true")
    args = parser.parse_args()
    if args.crossing:
        print("depth / mean / cube root of third moment / maximum")
        for d in range(3, args.depth+1):
            row = at_crossing(d)
            print(d, f"{float(row.first):.6f} {float(row.third)**(1/3):.6f}", row.peak)
    else:
        print("depth / own / upper / all levels / states / (upper+1)/n")
        for b in bounds(args.depth, prune=not args.unpruned, table=True):
            print(b.depth, b.own, b.upper, mean.total(b.depth), b.states,
                  f"{(b.upper+1)/(1 << b.depth):.6f}")
