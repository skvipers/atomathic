"""R824–828. Mean reliable leaf budget for thresholds of the physical damage.

Two priors: all positive integer cuts up to the peak, or just distinct
positive damage values. Binary planes count cuts on whole sets of levels.
No random sampling is used.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache, reduce
from math import pi, sqrt
from operator import or_

from .nested_damage import leaves, peak


def _check(depth):
    n = leaves(depth)
    if depth < 3:
        raise ValueError("This result uses the R769 boundary lemma for D >= 3")
    return n


def total(depth):
    """Sum over ALL positive integer thresholds in O(depth) integer steps."""
    _check(depth)
    result = middle = 1
    for h in range(1, depth+1):
        # middle = binom(h-1, floor((h-1)/2)).
        result += 2*h*middle
        middle = middle*h // ((h+1)//2)
    return result


def mean(depth):
    return Fraction(total(depth), peak(depth))


def estimate(depth, corrected=False):
    _check(depth)
    main = 3*sqrt(depth/(2*pi))
    if corrected:
        main *= 1 - (6+(-1)**depth)/(12*depth)
    return main


def _merge(left, right, shift):
    """Union of attained heights, addition of crossing counts with carries."""
    values, a = left
    other, b = right
    carry = 0
    out = []
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else 0
        y = b[i] << shift if i < len(b) else 0
        out.append(x ^ y ^ carry)
        carry = (x & y) | ((x ^ y) & carry)
    if carry:
        out.append(carry)
    return values | (other << shift), tuple(out)


@dataclass(frozen=True)
class Stats:
    count: int
    cost: int
    adaptive: int
    at_most_two: int

    @property
    def average(self):
        return Fraction(self.cost, self.count)

    @property
    def adaptive_average(self):
        return Fraction(self.adaptive, self.count)


@dataclass(frozen=True)
class Levels:
    """Bit t is indexed by the physical integer threshold t, starting at 1."""
    depth: int
    attained: int
    planes: tuple

    def stats(self, attained=False):
        mask = self.attained if attained else (1 << (peak(self.depth)+1))-2
        fixed = adaptive = live = 0
        for i in range(len(self.planes)-1, -1, -1):
            plane = self.planes[i] & mask
            fixed += plane.bit_count() << i
            live |= plane
            adaptive += live.bit_count()
        if live != mask:
            raise AssertionError("A positive threshold has no boundary")
        above_two = reduce(or_, self.planes[2:], 0) | (self.planes[0] & self.planes[1])
        return Stats(mask.bit_count(), fixed, adaptive, (mask & ~above_two).bit_count())

    def cost(self, threshold):
        if not 1 <= threshold <= peak(self.depth):
            raise ValueError("Invalid threshold")
        return sum(((bits >> threshold) & 1) << i for i, bits in enumerate(self.planes))


def levels(depth):
    """All costs and all observed heights. Exponential space, unlike mean()."""
    n = _check(depth)

    @lru_cache(maxsize=None)
    def part(p, b):
        # Heights at the endpoints and midpoints of the tilted graph in R773.
        if p == 0:
            return 1 | (1 << b) | (1 << (2*b)), ((1 << (2*b+1))-2,)
        left = part(p-1, b+1)
        if b == 0:
            return left[0], (0,)+left[1]
        return _merge(left, part(p-1, b-1), (b+1) << p)

    # The initial segment has values 0,2,2. It crosses 1 without attaining it.
    profile = (5, (6,))
    for p in range(depth-1):
        profile = _merge(profile, part(p, 1), 2 << p)
    values, planes = _merge(profile, part(depth-1, 1), 0)
    part.cache_clear()
    # Only the two opposite edges at n-1 need the same leaf.
    flag = 1 << (n-1)
    if planes[0] & flag or not planes[1] & flag or any(x & flag for x in planes[2:]):
        raise AssertionError("Unexpected antipodal exception")
    planes = (planes[0] | flag, planes[1] ^ flag, *planes[2:])
    if values.bit_length()-1 != peak(depth):
        raise AssertionError("Incorrect peak")
    return Levels(depth, values ^ 1, planes)


def summary(depth):
    row = levels(depth)
    a, b = row.stats(), row.stats(True)
    if a.average != mean(depth):
        raise AssertionError("Variation and bit planes disagree")
    return a, b


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=20)
    parser.add_argument("--table", action="store_true")
    args = parser.parse_args()
    if args.table:
        print("D   cuts      fixed    adaptive    <=2       attained     fixed    adaptive")
        for d in range(3, args.depth+1):
            a, b = summary(d)
            print(f"{d:2d} {a.count:8d} {float(a.average):9.6f} {float(a.adaptive_average):9.6f}"
                  f" {a.at_most_two/a.count:9.6f} {b.count:10d} {float(b.average):9.6f}"
                  f" {float(b.adaptive_average):9.6f}")
    else:
        d = args.depth
        print("D / exact mean / leading / corrected", d, float(mean(d)), estimate(d), estimate(d, True))
        if d <= 24:
            print("all thresholds, attained values", *summary(d))
