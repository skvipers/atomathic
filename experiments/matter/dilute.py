"""R355. Exact fixed-weight limits for dilute binary seeds in world 31128803."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache

from experiments.matter.formation import BLOCKS, settle, split
from experiments.matter.inverter import sweep


def canonical(state, time):
    """Free word extrapolated to u=0. Remove translation, keep internal gaps."""
    m, units = split(state)
    out = list('0'*(len(state)+3))
    for i, p in m:
        out[i:i+4] = BLOCKS[(p-time) % 6]
    for i in units:
        out[i] = '1'
    return ''.join(out).strip('0')


@lru_cache(maxsize=16384)
def interact(word, pulses):
    """Entire response of a single isolated cluster, including its relaxation."""
    if not pulses:
        return word, ()
    s, outputs = word, []
    end = pulses[-1]+1
    for u in range(end):
        s, y = sweep(s, int(u in pulses))
        if y:
            outputs.append(u)
    t, free, _, late = settle(s)
    return canonical(free, end+t), tuple(outputs+[end+i for i in late])


def propagate(stack, residue):
    """Rightmost group first. Any escape to the left disqualifies a clean seed."""
    if residue % 2 == 0:
        return ('1',)+stack
    pulses = (residue//2,)
    tail = []
    for i, word in enumerate(stack):
        word, pulses = interact(word, pulses)
        if word:
            tail.append(word)
        if not pulses:
            return tuple(tail)+stack[i+1:]
    return None


def labels(stack):
    if stack is None or not stack:
        return (0, 0, 0)
    count = 0
    for word in stack:
        m, units = split(word)
        if units:
            return (0, 0, 0)
        count += len(m)
    return (int(count == 1), int(count == 2), int(stack == ('21212121',)))


def _stacks(k_max):
    counts = Counter({(): 1})
    for k in range(k_max+1):
        yield counts
        if k == k_max:
            return
        after = Counter()
        for stack, weight in counts.items():
            after[('1',)+stack] += 6*weight
            for residue in range(1, 12, 2):
                new = propagate(stack, residue)
                if new is not None:
                    after[new] += weight
        counts = after


def probabilities(k_max):
    """Exact limits, denominator 12**k. Order is one M, two M, counter."""
    for k, counts in enumerate(_stacks(k_max)):
        totals = [0, 0, 0]
        for stack, weight in counts.items():
            for i, value in enumerate(labels(stack)):
                totals[i] += weight*value
        yield tuple(Fraction(t, 12**k) for t in totals)


def edge_probabilities(k_max):
    """R366. Condition both end pairs to be occupied. Six read delays."""
    for _ in range(min(2, k_max+1)):
        yield None  # no such long words with fewer than two units
    for k, counts in enumerate(_stacks(k_max-1), 1):
        if k == 1:
            continue
        # A leading L is already disqualified in _stacks. A trailing R
        # cannot yield a clean result. A trailing L has fixed time u=n-1.
        totals = [0]*8
        for stack, weight in counts.items():
            for delay in range(6):
                a, b, c = labels(propagate(stack, 11-2*delay))
                if delay == 0:
                    totals[0] += a*weight
                    totals[1] += b*weight
                totals[2+delay] += c*weight
        yield tuple(Fraction(t, 2*12**(k-1)) for t in totals)


if __name__ == '__main__':
    for k, probs in enumerate(probabilities(10)):
        print(k, *(str(p) for p in probs))
