"""R838–841. Distinct ordinate fragments and their limiting height density."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from math import pi, sqrt

from .nested_mean_work import LEFT, children


def initial():
    return {(LEFT,0), (1,0)}


def descend(states):
    """Keep (shape, baseline) once, irrespective of how many paths led here."""
    return {(c, 2*z+k) for b,z in states for c,k in children(b)}


def heights(states):
    """All positive integer values, including the special leftmost midpoint."""
    values = set()
    for b,z in states:
        values.update((2*z,2*z+(b if b != LEFT else 2),2*(z+abs(b))))
    return values-{0}


def density(d, states):
    """H_m on the dyadic ordinate cells. The length of a cell is 2**(-d)."""
    changes = [0]*((1 << d)+1)
    for b,z in states:
        changes[z] += 1
        changes[z+abs(b)] -= 1
    for i in range(1,len(changes)):
        changes[i] += changes[i-1]
    if changes.pop():
        raise AssertionError("Unclosed interval")
    return changes


def parity_cover(d):
    """Lengths in dyadic cells covered by the right and even-indexed blocks."""
    if type(d) is not int or d < 1:
        raise ValueError("Positive depth required")
    right = (2 << d) // 3
    other = sum((4 << (d-j)) // 3 for j in range(2, d+1, 2))
    return right, other


def internal_child(b, k, bit):
    """Follow one internal cell. The next vertical half is given by bit."""
    if b < 1 or not 0 <= k < b or bit not in (0, 1):
        raise ValueError("Invalid internal cell or digit")
    u = 2*k + bit
    return (b+1, u) if u <= b else (b-1, u-b-1)


@dataclass(frozen=True)
class Layer:
    depth: int
    states: int
    flats: int
    integral: Fraction
    potential: Fraction
    lost: Fraction
    maximum: int


def layers(depth):
    if type(depth) is not int or depth < 1:
        raise ValueError("Positive depth required")
    cur = initial()
    potential = Fraction(2)
    for d in range(1,depth+1):
        widths = Counter(abs(b) for b,_ in cur)
        integral = Fraction(sum(b*v for b,v in widths.items()),1 << d)
        new = integral + Fraction(len(cur),1 << d)
        if new > potential:
            raise AssertionError("Merging created weight")
        yield Layer(d,len(cur),widths[0],integral,new,potential-new,max(density(d,cur)))
        potential = new
        if d < depth:
            cur = descend(cur)


def leaf_grid(tilt, shift, steps):
    """One block, seen at corners and midpoints. Used for R839 checks."""
    if type(steps) is not int or steps < 0 or tilt <= steps:
        raise ValueError("A strictly increasing block is required")
    states = [(tilt,shift)]
    for _ in range(steps):
        states = [(c,2*z+k) for b,z in states for c,k in children(b)]
    return {2*z+bit*b:(b,z) for b,z in states for bit in (0,1)}


def nonmerged(a, b, delta, steps):
    """Count shared heights whose final oriented cells still differ."""
    f = leaf_grid(a,delta,steps)
    g = leaf_grid(b,0,steps)
    return sum(g[y] != state for y,state in f.items() if y in g)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=20)
    args = parser.parse_args()
    print("depth / states / flats / integral / potential / lost / max / scaled potential / parity")
    for row in layers(args.depth):
        print(row.depth, row.states, row.flats, float(row.integral),
              float(row.potential), float(row.lost), row.maximum,
              float(row.potential)*sqrt(2/pi), sum(parity_cover(row.depth)) / (1 << row.depth))
