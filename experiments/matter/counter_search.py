"""R349. Shortest M-counter commands by a product of three finite searches."""
from collections import defaultdict, deque
from functools import lru_cache

from experiments.matter.inverter import sweep
from experiments.matter.m_counter import A, EVEN, SHORT


def distances(start, goal, limit, step):
    """Minimum remaining steps in a graph large enough for any path of length <= limit."""
    incoming = defaultdict(list)
    todo = deque([(start, 0)])
    seen = {start}
    while todo:
        key, t = todo.popleft()
        if t == limit:
            continue
        shape, need = key
        for bit in (0, 1):
            after, y, _ = step(shape, bit)
            if y > need or not after:
                continue
            target = after, need-y
            incoming[target].append(key)
            if target not in seen:
                todo.append((target, t+1))
                seen.add(target)
    root = goal, 0
    todo = deque([root])
    distance = {root: 0}
    while todo:
        key = todo.popleft()
        for parent in incoming.get(key, ()):
            if parent not in distance:
                distance[parent] = distance[key]+1
                todo.append(parent)
    return distance


def shortest(op, limit, balanced=False):
    """The two positive samples must emit one simultaneous pulse for - or ?."""
    @lru_cache(maxsize=None)
    def step(s, b):
        word, y = sweep(s, b)
        trimmed = word.lstrip('0')
        return trimmed, y, len(word)-len(trimmed)

    delta = {'+': 1, '-': -1, '?': 0}[op]
    start = tuple(A*m for m in (1, 2, 3))
    goal = tuple(A*max(1, m+delta) for m in (1, 2, 3))
    need = int(op != '+')
    cost = [distances((s, k), g, limit, step) for s, k, g in zip(start, (0, need, need), goal)]
    step.cache_clear()
    root = start, need, (0, 0)
    todo = {root: ''}
    seen = {root}
    for t in range(1, limit+1):
        fresh = {}
        for (src, k, offsets), path in todo.items():
            for bit in (0, 1):
                a, ay, ad = step(src[0], bit)
                if ay or cost[0].get((a, 0), limit) > limit-t:
                    continue
                b, by, bd = step(src[1], bit)
                if by > k or cost[1].get((b, k-by), limit) > limit-t:
                    continue
                c, cy, cd = step(src[2], bit)
                if by != cy or cost[2].get((c, k-cy), limit) > limit-t:
                    continue
                shifts = (offsets[0]+bd-ad, offsets[1]+cd-ad) if balanced else (0, 0)
                v = (a, b, c), k-by, shifts
                if v in seen:
                    continue
                seen.add(v)
                if v == (goal, 0, (0, 0)):
                    return path+str(bit), len(seen)
                fresh[v] = path+str(bit)
        todo = fresh
        if not todo:
            break
    return None, len(seen)


def audit():
    counts = {}
    for balanced, commands in ((False, SHORT), (True, EVEN)):
        for op, word in commands.items():
            path, size = shortest(op, len(word), balanced)
            if path != word:
                raise ArithmeticError((op, balanced, path, word))
            counts[op, balanced] = size
    return counts


if __name__ == '__main__':
    print(audit())
