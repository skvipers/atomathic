"""Exact finite searches for the two phase codes in R285, R286 and R288."""
from collections import deque
from itertools import product

from experiments.matter.collective import pair
from experiments.matter.inverter import sweep

# (stored zero, stored one) at each possible common phase, distance four.
ROOTS = tuple((pair(i, 4, i), pair(i, 4, (i+1) % 6)) for i in range(6))
ZEROS, ONES = map(set, zip(*ROOTS))


def advance(state, bit):
    a, b, different = state
    u, x = sweep(a, bit)
    v, y = sweep(b, bit)
    # Vacuum cannot regrow. Identical states will never diverge again.
    if not u or not v or u == v:
        return None
    # Only a common translation can be forgotten here.
    shift = min(len(s)-len(s.lstrip('0')) for s in (u, v))
    return u[shift:], v[shift:], different or x != y


def closure(pulses=None, cycle=False):
    """Shortest joint recovery or a closed graph with no solution.

    No bound on time, width, or shift. With cycle=False even different
    final common-phase offsets for the two histories are allowed.
    """
    queue = deque((root, (*root, False), '', 0) for root in ROOTS)
    seen = set()
    while queue:
        initial, state, path, used = queue.popleft()
        a, b, different = state
        goal = (a, b) == initial if cycle else (a in ZEROS and b in ONES)
        if different and goal:
            return path, len(seen)
        key = (initial if cycle else None, state, used if pulses is not None else None)
        if key in seen:
            continue
        seen.add(key)
        for bit in (0, 1):
            if pulses is not None and used+bit > pulses:
                continue
            target = advance(state, bit)
            if target:
                queue.append((initial, target, path+str(bit), used+bit))
    return None, len(seen)


def result(word, query):
    out = ''
    for digit in query:
        word, bit = sweep(word, int(digit))
        out += str(bit)
    return word, out


def blind_query():
    """First horizon separating all twelve starts by the entire output prefix."""
    for length in range(1, 14):
        # Leading silence merely permutes the six possible phases.
        for suffix in product('01', repeat=length-1):
            query = '1'+''.join(suffix)
            zero = {result(s, query)[1] for s in ZEROS}
            if all(result(s, query)[1] not in zero for s in ONES):
                return query
    raise ArithmeticError('No separating word through step 12')


if __name__ == '__main__':
    print('At most two pulses:', closure(pulses=2))
    print('First recovery:', closure())
    print('First exact cycle:', closure(cycle=True))
    print('Shortest phase-independent observation:', blind_query())
