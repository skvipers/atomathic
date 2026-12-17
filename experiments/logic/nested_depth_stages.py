"""R823. Allocate unequal digit groups within a block budget.

The search explores a specified family of odd moduli. Failure does not
supply a general lower bound. Every accepted plan has a rational witness.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from functools import lru_cache
from math import gcd

from .nested_depth_blocks import Digits, bits, bounds, order


@dataclass(frozen=True)
class Plan:
    h: int
    g: int
    low: int
    groups: tuple

    def __post_init__(self):
        bounds(self.h, self.g)
        j = self.low
        if not 1 <= j < self.g:
            raise ValueError("Invalid first counter")
        for group in self.groups:
            if group.g != self.g or group.j != j or group.error() >= 1:
                raise ValueError("Missing or invalid digit group")
            j += group.b
        if j != self.g - 1 or self.used > self.blocks:
            raise ValueError("Not enough digits or too many blocks")

    @property
    def blocks(self):
        return 1 << (self.h - self.g)

    @property
    def used(self):
        return 1 + sum(len(x.moduli) for x in self.groups)

    @property
    def width(self):
        large = max((max(x.moduli) for x in self.groups), default=0)
        return max(1 << self.low, 2 * (self.h - 1 + large))

    def schedule(self):
        """One entry per block after the first. All indices are clock supplied."""
        for group in self.groups:
            for i in range(len(group.moduli)):
                yield group, i
        for _ in range(self.blocks - self.used):
            yield None, 0

    def recover(self, weights):
        """Read a compressed stream. parity and either label or z are stored."""
        seq = iter(weights)
        def read():
            w = next(seq, None)
            if type(w) is not int or not 0 <= w <= 2 << self.g:
                raise ValueError("Missing or invalid block weight")
            return w

        # The first residue itself contains the parity.
        low = read() % (1 << self.low)
        parity = low & 1
        label = self.g - order(low) if low else int(self.low == self.g - 1)
        z = 0
        for t, (group, i) in enumerate(self.schedule(), 2):
            w = read()
            parity ^= w & 1
            if not t & (t-1) and parity:
                label = self.g + order(t)
                z = 0
            elif not label:
                m = group.moduli[i]
                z = group.transfer(i, (z + w*group.rate(i)) % m)
                if i + 1 == len(group.moduli):
                    if z:
                        label = self.g - group.j - order(z)
                    elif group.j + group.b == self.g - 1:
                        label = 1
                    z = 0
        return label


def _moduli(limit, count):
    """Take a descending coprime sequence, stopping at count or exhaustion."""
    product = 1
    for m in range(limit if limit % 2 else limit - 1, 2, -2):
        if gcd(m, product) == 1:
            yield m
            product *= m
            count -= 1
            if count == 0:
                return


@lru_cache(maxsize=64)
def search(h, g, budget):
    """Smallest block count within this fixed family, or None if not found."""
    bounds(h, g)
    if type(budget) is not int or budget < 1:
        raise ValueError("A positive bit budget is required")
    if g < 2 or (1 << budget) < 2*(h-1):
        return None
    low = min(g-1, budget)
    if low == g-1:
        return Plan(h, g, low, ())
    count = 1 << (h-g)
    if count == 1:
        return None
    limit = (1 << (budget-1)) - (h-1)
    pool = tuple(_moduli(limit, count - 1))
    # reached[j] holds the cheapest path to j verified low digits.
    reached = {low: (1, ())}
    for j in range(low, g-1):
        if j not in reached:
            continue
        used, path = reached[j]
        for n in range(1, min(len(pool), count-used)+1):
            moduli = pool[:n][::-1]
            for k in range(1, g-j):
                try:
                    candidate = Digits(g, j, k, moduli)
                except ValueError:
                    # For a fixed sequence the error is nondecreasing in k.
                    break
                if j+k not in reached or reached[j+k][0] > used+n:
                    reached[j+k] = used+n, path+(candidate,)
    if g-1 not in reached:
        return None
    plan = Plan(h, g, low, reached[g-1][1])
    if bits(plan.width) > budget:
        raise AssertionError("Over budget")
    return plan


def find(h, g):
    low, high = bounds(h, g)
    if g < 2:
        raise ValueError("Use direct parity for g=1")
    for budget in range(low, high+1):
        plan = search(h, g, budget)
        if plan is not None:
            return plan
    raise AssertionError("Direct counting should always fit")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--maximum", type=int, default=40)
    parser.add_argument("--group", type=int)
    args = parser.parse_args()
    h = args.maximum
    for g in ([args.group] if args.group is not None else range(h-2, max(1, h-5), -1)):
        plan = find(h, g)
        print("blocks / used / bits / states", plan.blocks, plan.used, bits(plan.width), plan.width)
        print("first counter", 1 << plan.low)
        for group in plan.groups:
            print("j / digits / moduli / E", group.j, group.b, group.moduli, group.error())
