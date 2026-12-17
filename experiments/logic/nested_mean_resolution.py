"""R854–855. Discriminate a uniform threshold from a random planned check.

Count the mass of one residue by reading its least significant bits first.
There is no enumeration over other residues, heights or error positions.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import asin, pi, sqrt

from . import nested_mean as mean
from .nested_mean_work import LEFT, children, points
from .nested_mean_residues import probabilities, distance


@lru_cache(maxsize=32)
def _prefix(depth):
    rows = Counter({LEFT: 1, 1: 1})
    for _ in range(1, depth):
        nxt = Counter()
        for b, weight in rows.items():
            for child, _ in children(b):
                nxt[child] += weight
        rows = nxt
    return rows


@lru_cache(maxsize=16)
def _back(depth):
    parents = defaultdict(list)
    for a in range(LEFT, depth):
        for b, v in children(a):
            parents[b].append((a, v))
    return parents


def _pull(depth, k, number, terminal):
    """At level m, z must agree with the unread bits plus the signed carry."""
    steps = min(k-1, depth-1)
    parents = _back(depth)
    states = terminal
    for i in range(steps):
        digit = (number >> i) & 1
        nxt = defaultdict(int)
        for (b, carry), weight in states.items():
            for a, shift in parents[b]:
                diff = digit + carry - shift
                if a <= depth-i-1 and not diff % 2:
                    nxt[a, diff//2] += weight
        states = nxt
    prefix = _prefix(depth-steps)
    mask = (1 << (k-1-steps))-1
    return sum(prefix[b]*weight for (b, carry), weight in states.items()
               if not ((number >> steps)+carry) & mask)


@dataclass(frozen=True)
class Mass:
    depth: int
    bits: int
    residue: int
    integers: int
    work: int
    calibration: int

    @property
    def likelihoods(self):
        return (Fraction(self.integers, mean.peak(self.depth)),
                Fraction(self.work, mean.total(self.depth)),
                Fraction(self.calibration, (2 << self.depth)-1))

    @property
    def work_posterior(self):
        """Under equal prior probabilities, using only the first two laws."""
        a, b, _ = self.likelihoods
        return b/(a+b) if a+b else None


def mass(depth, k, residue):
    n = mean._check(depth)
    if type(k) is not int or not 0 <= k <= depth+1:
        raise ValueError("Invalid bit count")
    mod = 1 << k
    if type(residue) is not int or not 0 <= residue < mod:
        raise ValueError("Invalid residue")
    if k == 0:
        return Mass(depth, 0, 0, mean.peak(depth), mean.total(depth), 2*n-1)
    x = (residue-1) % mod
    hits = Counter()
    spans = {}
    for b in _prefix(depth):
        for j in points(b, 0):
            if (j-residue) % 2 == 0:
                hits[b, -(j//2)] += 1
        for j in range(abs(b)):
            spans[b, -j] = 1
    work = _pull(depth, k, x//2, spans) - int(residue == (n-1) % mod)
    doubled = _pull(depth, k, residue//2, hits)
    if doubled % 2:
        raise AssertionError("Missing shared endpoint")
    calibration = doubled//2 - int(residue == 0)
    integers = (mean.peak(depth)+mod-1-x)//mod
    return Mass(depth, k, residue, integers, work, calibration)


def prefix_weight(depth, k):
    """Mass of the exactly uniform older bands in the law before the -1 fix."""
    mean._check(depth)
    if type(k) is not int or not 0 <= k <= depth:
        raise ValueError("Use 0..D revealed bits")
    if k <= 1:
        return Fraction(1)
    d = depth+1-k
    # The crossing total is also defined at levels one and two.
    early = mean.total(d)+1 if d >= 3 else 2 << d
    return Fraction(early << (depth-d), mean.total(depth)+1)


def reverse_witness(bits, residue):
    """Maximum number of complete returns in a compatible terminal slope walk.

    This is a sufficient detector of a highly compressed residue. It may
    accept residues which are not attainable at a given finite depth.
    """
    if type(bits) is not int or bits < 1 or type(residue) is not int or not 0 <= residue < 1 << bits:
        raise ValueError("Invalid suffix")
    x = (residue-1) % (1 << bits)
    states = {}
    for j in range(1, bits):
        digit = (x >> j) & 1
        nxt = {}
        for (b, c), returns in states.items():
            # In signed coordinates the two possible predecessor slopes
            # are b-1 and b+1, with offsets 0 and b+2, respectively.
            for a, shift in ((b-1, 0), (b+1, b+2)):
                z = digit + c - shift
                if z % 2:
                    continue
                key = a, z//2
                nxt[key] = max(nxt.get(key, 0), returns+int(a == 0))
        if not digit:
            nxt.setdefault((0, 0), 0)
        states = nxt
    return max(states.values(), default=0)


def limit(alpha):
    """TV from uniform under work, optimal success, calibration lower bound."""
    if not 0 <= alpha <= 1:
        raise ValueError("Fraction of visible bits must be in [0,1]")
    tv = 1-sqrt(1-alpha)
    return tv, (1+tv)/2, 2*asin(sqrt(alpha))/pi


def small(depth, k):
    """Exponential check in k only. Return TV and Bayes accuracy."""
    rows = [mass(depth, k, r) for r in range(1 << k)]
    a, b, c = [probabilities(hist) for hist in (
        [r.integers for r in rows], [r.work for r in rows], [r.calibration for r in rows])]
    flat = (Fraction(1, 1 << k),)*(1 << k)
    return distance(b, flat), (1+distance(a, b))/2, distance(c, flat)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=40)
    parser.add_argument("--bits", type=int, default=30)
    parser.add_argument("--residue", type=int, default=0)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    row = mass(args.depth, args.bits, args.residue)
    print(row)
    print("Work posterior", row.work_posterior)
    if 0 < args.bits <= args.depth:
        print("Uniform prefix mass", float(prefix_weight(args.depth, args.bits)))
        print("Excursions", reverse_witness(args.bits, args.residue))
        print("Asymptotic TV, success, calibration bound", limit(args.bits/args.depth))
    if args.all:
        if args.bits > 12:
            parser.error("--all is a small validation limited to k <= 12")
        print("Finite TV, success, calibration TV", *map(float, small(args.depth, args.bits)))
