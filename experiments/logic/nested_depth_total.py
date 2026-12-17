"""R821. Exact memory for two blocks when all final answers depend on weights.

The controller can distinguish permutations internally. Only its output
on any two blocks, feasible or infeasible, is a function of their weights.
"""
from argparse import ArgumentParser
from collections import Counter
from math import gcd, lcm

from .nested_depth_blocks import order, two_blocks
from .nested_depth_symmetric import price as even_price


def price(h):
    if type(h) is not int or h < 2:
        raise ValueError("Expected H >= 2")
    if not h % 2:
        return even_price(h)
    return (h + 1) // 2 + int(h >= 7)


def row_obstruction(a, c, d):
    """Classify a proposed pair of half-periods by a concrete contradiction.

    Here K=2*a*a and c,d are the half-periods arising from the first
    2*a bits in each block. Return physical weights with distinct depths
    when a single row of the answer table already gives a contradiction.
    """
    if a < 8 or a & (a - 1) or not 1 <= c <= a or not 1 <= d <= a:
        raise ValueError("Invalid half-periods")
    step = lcm(c, d)
    x = a
    if x + step == a*a // 2 and c == a:
        x = 2*a
    if x + step <= a*a - a and x + step != a*a // 2:
        return "period", (2*x, 2*(x+step))
    if d == a and gcd(c, a) <= 2:
        return "full", ()
    if (c, d) == (a, a - 1):
        return "spare", ()
    raise AssertionError("Unclassified periods")


def full_slots(a, c):
    """d=a: a available even slots, at least a+1 necessary.

    The odd first row may use an arbitrary shift. Equal shifts preserve
    distinct residues in that row. Its depth differs from every depth
    in the even first row. A third row requires another depth.
    """
    w = 2*a
    rows = (tuple(w + offset + 2*c*i for i in range(a//2)) for offset in (0, 1))
    first, other = rows
    last = 2*w
    for row in (first, other):
        if len({x % w for x in row}) != a//2 or any(not w <= x < a*a for x in row):
            raise AssertionError("Invalid row or repeated slot")
    if order(last) <= max(map(order, first)) or any(not x % 2 for x in other):
        raise AssertionError("Third label could be shared")
    return len(first) + len(other) + 1


def spare_slots(a):
    """c=a,d=a-1: the long row leaves only two states for four profiles."""
    w, k = 2*a, 2*a*a
    period = w - 2
    known = {(j*w) % period for j in range(1, a) if j != a//2}
    if len(known) != a - 2:
        raise AssertionError("Expected just one unassigned even slot")
    profiles = []
    for r in (1, 2):
        for shift in (0, 1):
            # Two completions require the same low label. Neither can
            # be supplied by a known slot of the long row.
            suffixes = (2*w-shift, 3*w-shift)
            for x in range(period):
                readings = [x+t for t in suffixes]
                if not all(w <= y <= k-w for y in readings):
                    raise AssertionError("Outside the period interval")
                if not any(y % 2 or y % period in known for y in readings):
                    raise AssertionError("Both completions fit a single hole")
            profiles.append((w+r, r+shift))
    # Compare each pair by the same continuation. A wrong parity means H.
    for i, (x, y) in enumerate(profiles):
        tail = 2*w - (y - x + w)
        if y + tail != x + w:
            raise AssertionError("Bad common continuation")
        for u, v in profiles[i+1:]:
            if (v+tail-u) % 2 == 0 and order(x) == order(u):
                raise AssertionError("Equal responses")
    return period + len(profiles)


def check(h):
    if type(h) is not int or not 7 <= h <= 21 or not h % 2:
        raise ValueError("Use odd H from 7 to 21 for this finite check")
    a = 1 << (h // 2)
    counts = Counter()
    for c in range(1, a+1):
        for d in range(1, a+1):
            branch, weights = row_obstruction(a, c, d)
            counts[branch] += 1
            if branch == "period":
                x, y = weights
                if (not 2*a <= x < y <= 2*a*a - 2*a or a*a in weights
                        or (x-2*a) % (2*c) or (y-x) % (2*c) or (y-x) % (2*d)
                        or order(x) == order(y)):
                    raise AssertionError((a, c, d, x, y))
            elif branch == "full":
                if full_slots(a, c) <= a:
                    raise AssertionError("Not enough slots requested")
            elif spare_slots(a) <= 2*a:
                raise AssertionError("Not enough profiles requested")
    if price(h) != two_blocks(h, h-1)[0]:
        raise AssertionError("Upper and lower bounds do not meet")
    return counts


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--maximum", type=int, default=41)
    parser.add_argument("--check", type=int, default=15)
    args = parser.parse_args()
    print("H, exact bits (weight-dependent answers on all inputs)", args.maximum, price(args.maximum))
    print("H, pairs of periods by contradiction", args.check, dict(check(args.check)))
