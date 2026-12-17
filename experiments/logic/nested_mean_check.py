"""Independent, linear-size reference sweep for R824–825.

No use of the packed superposition or of the predicted price in generating
the observed vector. For small depths use the inverse on single-bit errors.
"""
from argparse import ArgumentParser
from math import comb
from time import perf_counter

from . import nested_threshold as thresholds, nested_mean as theory


def profile(depth):
    """Expand all graph segments via the binary popcount of the cell number."""
    theory._check(depth)
    out = [0, 2, 2]
    for p in range(depth-1):
        for x in range(1 << p):
            slope = 1+p-2*x.bit_count()
            last = out[-1]
            out.extend((last+slope, last+2*slope))
    for x in reversed(range(1 << (depth-1))):
        slope = 2*x.bit_count()-depth
        last = out[-1]
        out.extend((last+slope, last+2*slope))
    if out.pop() != 0:
        raise AssertionError("The closing edge was lost")
    return out


def _bytes(mask, size):
    return mask.to_bytes((size+7)//8, "little")


def dyck_prices(depth):
    """R826. Add the vertical bands of canonical walks with multiplicity."""
    n = theory._check(depth)
    maximum = theory.peak(depth)
    changes = [0]*(maximum+2)
    changes[1], changes[n+1] = 2, -2
    for j in range(1, depth):
        length = 2*n >> j
        todo = [(1, 0 if j == 1 else length, length, 1)]
        while todo:
            b, y, width, copies = todo.pop()
            if width <= 2:
                continue
            half = width//2
            if not b:
                changes[y+1] += 2*copies
                changes[y+half+1] -= 2*copies
                todo.append((1, y, half, 2*copies))
            else:
                todo.append((b+1, y, half, copies))
                todo.append((b-1, y+(b+1)*half, half, copies))
    for t in range(1, len(changes)):
        changes[t] += changes[t-1]
    if changes.pop():
        raise AssertionError("A band was left open")
    changes[n-1] -= 1
    return changes


def check(depth):
    w = profile(depth)
    if depth <= 9 and [v for v, _ in thresholds.decoded(depth)] != w:
        raise AssertionError("Direct R757 replay disagrees")
    if depth <= 13 and thresholds.weights(depth) != w:
        raise AssertionError("Direct R760 count disagrees")
    prices = thresholds.fixed_costs(w)
    if prices != dyck_prices(depth):
        raise AssertionError("Folded-walk bands disagree")
    values = bytearray(len(prices))
    for x in w:
        values[x] = 1
    values[0] = 0
    packed = theory.levels(depth)
    planes = [_bytes(bits, len(prices)) for bits in packed.planes]
    support = _bytes(packed.attained, len(prices))
    observed = 0
    for i, price in enumerate(prices):
        pos, shift = i >> 3, i & 7
        if values[i] != (support[pos] >> shift) & 1:
            raise AssertionError(("attainment", depth, i))
        if sum(((chunk[pos] >> shift) & 1) << j for j, chunk in enumerate(planes)) != price:
            raise AssertionError(("price", depth, i))
        if values[i]:
            observed += price
    promised = 1 + sum(2*h*comb(h-1, (h-1)//2) for h in range(1, depth+1))
    closed = sum(abs(v-w[j-1]) for j,v in enumerate(w))
    if not sum(prices) == closed-1 == promised == theory.total(depth):
        raise AssertionError("Variation does not agree")
    if observed != packed.stats(True).cost or sum(values) != packed.attained.bit_count():
        raise AssertionError("Observed price does not agree")
    return len(prices)-1, promised, sum(values), observed


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=20)
    args = parser.parse_args()
    start = perf_counter()
    total = attained = 0
    print("depth / all thresholds / sum / attained / sum")
    for d in range(3, args.through+1):
        row = check(d)
        print(d, *row)
        total += row[0]
        attained += row[2]
    print("checked incl. unattained", total, "attained", attained)
    print("seconds", round(perf_counter()-start, 3))
