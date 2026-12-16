"""R412, R419, R420, R437 and R438. Exact obstructions for the strip inequalities.

A certificate is a list of nonnegative integer multipliers of inequalities
in the fixed order below. All optimization variables must cancel except the
claimed objective. No numeric optimizer is involved in this check.
"""
from collections import Counter, defaultdict
from functools import lru_cache

from experiments.paths import CERTIFICATES
from experiments.signals.read_bound import (ZERO, START, column, free_windows, histories, overlap,
                        rectangles, require, weights, words)
from experiments.signals.read_strip import A, borders

DUAL = CERTIFICATES / 'strip_dual.txt'


def predecessors(width, past):
    """Necessary condition for a rectangle, even on a length-unbounded tape.

    The history is closed under columns for its *whole* extended length.
    Enumerate all choices of the preceding contents of this window.
    """
    prefixes = defaultdict(set)
    for h in histories(7+past):
        prefixes[h[:past]].add(h[past:])

    @lru_cache(maxsize=None)
    def starters(y, count):
        if not count:
            return {''}
        out = set()
        for c in range(3):
            z, u = column(c, y)
            out.update(str(z)+s for s in starters(u, count-1))
        return out

    positions = defaultdict(set)
    for prefix, suffixes in prefixes.items():
        for s in starters(prefix, width):
            positions[s].update(suffixes)
    return positions


def anchors(width):
    """Zero on vacuum, and one zero per arbitrary additive graph potential."""
    return {('P', ('0'*width, ZERO)), ('F', ('0'*(width-1), ZERO+'0')),
            ('J', (START, 0)), ('B', ZERO), ('C', ZERO)}


def inequalities(width=5):
    """Each row means sum(weight * variable for variable, weight in terms) <= rhs.

    Order: interior, final free windows, frontier, gain, then input/output
    pairs. J is the negative of a distance. Gain is normalized to >= 1.
    """
    for (x, y, a, b), _ in rectangles(width):
        yield [(('P', x), 1), (('P', y), -1), (('F', a), -1), (('F', b), 1)], 0
    for g in sorted(free_windows(width)):
        left, right = overlap(*g)
        start = int(g[1] == ZERO and g[0][0] == '2')
        yield [(('P', g), 1), (('Q', left), -1), (('Q', right), 1),
               ('reward', start)], 0
    e = weights()
    for x, y, a, b, cells in borders(width):
        terms = [(('J', x), 1), (('J', y), -1), ('space', len(cells)),
                 (('F', a), -1), (('F', b), 1), ('flux', -e[int(b[1], 3)])]
        terms.extend((('P', g), -1) for g in cells)
        yield terms, 0
    yield [('space', -4), ('flux', 1), ('reward', -1)], -1
    for h in words('01', 7):
        event = 'F', ('0'*(width-1), h)
        terms = [(event, 1), (('B', h[:-1]), -1), (('B', h[1:]), 1)]
        terms.extend([('cap', -int(h[0])), ('rate', -1), ('flux', int(h.startswith('10')))])
        yield terms, 0
        yield [(event, -1), (('C', h[:-1]), 1), (('C', h[1:]), -1)], 0


def load(path=DUAL):
    fields = iter(path.read_text('ascii').split())
    result = {}
    for kind in ('4', 'p', 'r', 't', 'M'):
        require(next(fields) == kind)
        scale, count = int(next(fields)), int(next(fields))
        pairs = [(int(next(fields)), int(next(fields))) for _ in range(count)]
        require(scale > 0 and count > 0 and all(i >= 0 and c > 0 for i, c in pairs))
        require(len(dict(pairs)) == count, 'Repeated row')
        result[kind] = scale, dict(pairs)
    require(next(fields, None) is None)
    return result


def initial_windows(width):
    """The two vacuum ends and the four phases of a cut in A^m."""
    result = set()
    for m in range(1, 5):
        word = '0'*width+A*m+'0'*width
        h = ZERO
        current = set()
        for i in range(len(word)-width+1):
            current.add((word[i:i+width], h))
            h = column(int(word[i]), h)[1]
        # At m >= 3 all starts and ends are present and a further
        # complete A contributes the same four cuts with the same histories.
        require(m <= 3 or current <= result)
        result.update(current)
    return result


def reachable(rects, i, j, starts):
    adj = defaultdict(list)
    for r in rects.values():
        adj[r[i]].append(r[j])
    queue = list(starts)
    seen = set(starts)
    for x in queue:
        for y in adj[x]:
            if y not in seen:
                seen.add(y)
                queue.append(y)
    return seen


def closed_rows(allowed, width=5):
    """Retain paths both in time (P edges) and in space (F edges).

    This is a necessary test. It does not assert joint embeddability in
    a single physical tape of all the paths witnessing membership.
    """
    rects = {i: r for i, (r, _) in enumerate(rectangles(width))
             if r[2][1] in allowed[r[0][0]]}
    counts = [len(rects)]
    vacuum = [('0'*(width-1), h) for h in words('01', 7)]
    axes = [(0, 1, initial_windows(width)), (1, 0, free_windows(width)),
            (2, 3, vacuum), (3, 2, vacuum)]
    while True:
        before = len(rects)
        for i, j, base in axes:
            keep = reachable(rects, i, j, base)
            rects = {k: r for k, r in rects.items() if r[i] in keep}
        if len(rects) == before:
            return set(rects), counts
        counts.append(len(rects))


def combine(width, kind, scale, rows, allowed=None):
    balance = Counter()
    rhs = seen = interiors = 0
    end = 3**width*len(histories(7))
    for i, (terms, cost) in enumerate(inequalities(width)):
        if i not in rows:
            continue
        if i < end:
            interiors += 1
            if allowed is not None:
                require(i in allowed, 'An interior row lacks a compatible continuation')
        factor = rows[i]
        require(factor > 0)
        seen += 1
        rhs += factor*cost
        for key, amount in terms:
            balance[key] += factor*amount
    require(seen == len(rows), 'Unknown inequality')
    for key in anchors(width):
        balance.pop(key, None)
    # Relative to scale: (denominator, cap, rate, reward, right side).
    targets = {'4': (1, 0, 0, 0, 1), 'p': (1, 1, 7, 0, 18),
               'r': (4, 0, 0, 4, 85), 't': (32, 8, 32, 0, 139),
               'M': (4, 4, 18, 0, 71)}
    den, cap, rate, reward, num = targets[kind]
    expected = Counter(cap=-cap*scale, rate=-rate*scale, reward=-reward*scale)
    require(Counter({k: den*v for k, v in balance.items() if v}) ==
            Counter({k: v for k, v in expected.items() if v}), 'Uncancelled variable')
    require(rhs*den == -num*scale)
    return dict(rows=seen, interiors=interiors, scale=scale, rhs=rhs)


def audit(path=DUAL, past=7):
    allowed, steps = closed_rows(predecessors(5, past))
    result = {'eligible': steps}
    for kind, (scale, rows) in load(path).items():
        width = 4 if kind == '4' else 5
        result[kind] = combine(width, kind, scale, rows, allowed if width == 5 else None)
    return result


if __name__ == '__main__':
    print(audit())
