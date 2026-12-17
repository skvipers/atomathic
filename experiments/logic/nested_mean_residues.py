"""R846–850. Residues of the attained damage, with and without multiplicity.

Choose a depth first, then a height. The paired law is the half sum of
the two normalized histograms, even when their sample sizes differ.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction
from math import gcd

from . import nested_mean as mean
from . import nested_mean_density as density
from .nested_mean_check import profile


def _positive(m):
    if type(m) is not int or m < 1:
        raise ValueError("A positive modulus is required")


def _power(k):
    if type(k) is not int or k < 0:
        raise ValueError("Expected a nonnegative integer")
    return 1 << k


def two_part(k, sigma):
    """Integer numerators over 2**k given the parity of the final slope."""
    mod = _power(k)
    if type(sigma) is not int or sigma not in (0, 1):
        raise ValueError("Invalid parity")
    values = [0]*mod
    values[0] = 1  # horizontal coordinate is a multiple of 2**k
    for r in range(k):
        bit = (sigma + max(0, r-1)) % 2
        for t in range(bit << r, mod, 2 << r):
            values[t] += 1
    return tuple(values)


def component(modulus, sigma):
    """The odd part is uniform, independent of the two-adic component."""
    _positive(modulus)
    k = (modulus & -modulus).bit_length() - 1
    law = two_part(k, sigma)
    return tuple(Fraction(law[i % len(law)], modulus) for i in range(modulus))


def paired(modulus):
    """Limit with equal prior probabilities of adjacent depths."""
    _positive(modulus)
    m = modulus & -modulus
    k = m.bit_length()-1
    return tuple(Fraction((gcd(t, m).bit_length() if t % m else k+2), 2*modulus)
                 for t in range(modulus))


def calibration(depth, modulus):
    """Asymptotic law for the given parity under a random calibration index."""
    mean._check(depth)
    even, odd = component(modulus, 0), component(modulus, 1)
    w = Fraction(1 + depth % 2, 3)
    return tuple((1-w)*a + w*b for a, b in zip(even, odd))


def odd_indices(depth):
    """Exact count of odd heights, retaining multiplicity of the error index."""
    mean._check(depth)
    return ((1 << (2*((depth+1)//2)))-1)//3


def overlap(depth):
    """Finite certificate for the lower bound on a. Exponential space."""
    mean._check(depth)
    right, others = {(1, 0)}, set()
    for level in range(2, depth+1):
        right = density.descend(right)
        others = density.descend(others)
        if level % 2:
            others.add((1, 1))
    weight = sum(b+1 for b, _ in right)
    shared = sum(x > 0 for x in density.density(depth, right & others))
    return weight, shared, Fraction(2*weight, 6*(2*weight-shared))


def exact(depth, modulus, *, repeated=False):
    """Exponential reference. The bit mask of attained heights omits zero."""
    _positive(modulus)
    mean._check(depth)
    if repeated:
        out = [0]*modulus
        for t in profile(depth)[1:]:
            out[t % modulus] += 1
        return tuple(out)
    seen = mean.levels(depth).attained
    if modulus > seen.bit_length():
        return tuple((seen >> i) & 1 if i < seen.bit_length() else 0 for i in range(modulus))
    length = (seen.bit_length()+modulus-1)//modulus
    column = ((1 << (modulus*length))-1)//((1 << modulus)-1)
    return tuple((seen & (column << r)).bit_count() for r in range(modulus))


def probabilities(counts):
    total = sum(counts)
    return tuple(Fraction(x, total) for x in counts)


def half_sum(a, b):
    if len(a) != len(b):
        raise ValueError("Incompatible histograms")
    return tuple((x+y)/2 for x, y in zip(a, b))


def distance(a, b):
    if len(a) != len(b):
        raise ValueError("Incompatible histograms")
    return sum(abs(x-y) for x, y in zip(a, b))/2


def accuracy(a, b):
    """Best probability of a correct answer under equal depth priors."""
    return (1 + distance(a, b))/2


def mixing_graph(k, q):
    """Two steps of the affine chain before the terminal k binary digits."""
    _positive(q)
    if not q % 2:
        raise ValueError("Expected an odd factor")
    period = max(2, _power(k))*q
    def children(b, z):
        return (((b+1) % period, 2*z % q), ((b-1) % period, (2*z+b+1) % q))
    return {(b, z): tuple(child for parent in children(b, z)
                          for child in children(*parent))
            for b in range(period) for z in range(q)}


@dataclass(frozen=True)
class Comparison:
    depth: int
    count: int
    odd: int
    next_count: int
    next_odd: int
    tv: Fraction
    success: Fraction
    parity_success: Fraction


def compare(d, modulus, *, repeated=False):
    _positive(modulus)
    if modulus % 2:
        raise ValueError("Comparison with parity requires an even modulus")
    rows = [exact(i, modulus, repeated=repeated) for i in (d, d+1)]
    a, b = map(probabilities, rows)
    first, second = rows
    odds = [sum(v[1::2]) for v in rows]
    tv = distance(half_sum(a, b), paired(modulus))
    only = (1 + abs(sum(a[1::2])-sum(b[1::2])))/2
    return Comparison(d, sum(first), odds[0], sum(second), odds[1], tv, accuracy(a, b), only)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=20)
    parser.add_argument("--modulus", type=int, default=8)
    parser.add_argument("--repeated", action="store_true")
    parser.add_argument("--overlap", action="store_true")
    args = parser.parse_args()
    if args.overlap:
        print("Right weight, guaranteed shared length in cells, lower bound", overlap(args.depth))
        raise SystemExit
    print("Paired limit", " ".join(map(str, paired(args.modulus))))
    print("Depth, counts and odd heights / total variation / success / parity alone")
    for d in range(3 if args.depth % 2 else 4, args.depth+1, 2):
        r = compare(d, args.modulus, repeated=args.repeated)
        print(d, r.count, r.odd, r.next_count, r.next_odd,
              f"{float(r.tv):.7f} {float(r.success):.7f} {float(r.parity_success):.7f}")
