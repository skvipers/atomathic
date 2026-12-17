"""R629. Exact four-step Markov inputs and a serial queue of six-job batches."""
from collections import defaultdict
from fractions import Fraction
from itertools import product

from .routing import SEPARATE, run

PERIOD = 52
LENGTH = 96


def durations(rule):
    return tuple(run(SEPARATE, rule, 0, late=p, delay=24)[0] for p in (None, 1))


def step(wait, duration):
    return max(0, wait + duration - PERIOD)


def displacement(copy):
    """The squared-displacement expectation from the four independent chains."""
    r = 2 * copy - 1
    return 96 + 8 * sum((24 - k) * r**k for k in range(1, 24))


def distribution(copy, rule="fixed", length=LENGTH):
    """Integer path weights over (last four signs, current waiting time).

    Begin with an unobserved, uniformly distributed history at time zero.
    The queue is empty, although the driving process is stationary.
    """
    if not 0 <= copy <= 1:
        raise ValueError("invalid probability")
    a, b = copy.numerator, copy.denominator
    work = durations(rule)
    states = {(word, 0): 1 for word in range(16)}
    for _ in range(length):
        following = defaultdict(int)
        for (word, wait), weight in states.items():
            for bit in (0, 1):
                factor = a if bit == word >> 3 else b - a
                if factor:
                    key = (word * 2 % 16 + bit, step(wait, work[bit]))
                    following[key] += weight * factor
        states = following
    totals = defaultdict(int)
    for (_, wait), weight in states.items():
        totals[wait] += weight
    return {w: Fraction(weight, 16 * b**length) for w, weight in totals.items()}


def cycles():
    """Each cyclic four-bit word must occur once. Fix the rotation at 0000."""
    for tail in product("01", repeat=12):
        word = "0000" + "".join(tail)
        wrap = word + word[:3]
        if len({wrap[i:i + 4] for i in range(16)}) == 16:
            yield word


def cycle_wait(word):
    work = durations("fixed")
    total = 0
    for phase in range(16):
        wait = 0
        for t in range(LENGTH):
            wait = step(wait, work[int(word[(phase + t) % 16])])
        total += wait
    return Fraction(total, 16)


if __name__ == "__main__":
    print("durations", durations("fixed"), durations("paired"))
    print("copy / displacement^2 mean / wait mean / P(wait >= 120) / paired mean")
    for p in map(Fraction, ("0", "1/4", "1/2", "3/4", "9/10", "1")):
        law = distribution(p)
        print(p, float(displacement(p)), float(sum(w * f for w, f in law.items())),
              float(sum(f for w, f in law.items() if w >= 120)),
              sum(w * f for w, f in distribution(p, "paired").items()))
    values = [(cycle_wait(word), word) for word in cycles()]
    print("cycles / min / max", len(values), min(values), max(values))
    print("largest reversal gap / word / forward / backward",
          max((v - cycle_wait(w[::-1]), w, v, cycle_wait(w[::-1])) for v, w in values))
