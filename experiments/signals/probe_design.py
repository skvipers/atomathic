"""R375. Reconstruct every lightest candidate in the shortest readout window.

The terminal condition below is a design constraint at the final strobe.
Compare the number of schedules passing it AND the asymptotic test with the
unrestricted census in probe_scan.cpp before concluding completeness.
"""
from collections import Counter, defaultdict
from functools import lru_cache

from experiments.matter.inverter import sweep
from experiments.signals.length_probe import A, bulk
from experiments.signals.length_search import ROOT, advance, eventual, separates, terminal_times


@lru_cache(maxsize=32)
def fixed_signals(tile):
    """All possible signals that can cross the homogeneous interior."""
    return tuple((w, int(y)) for c in '012' for p, w, y in (bulk()[tile, c],) if not p)


def targets(width, first=False):
    """An overestimate of reachable right boundaries, traced backwards."""
    if width % 6 != 5:
        raise ValueError('The target must be on the alternating phase')
    edges = []
    level = {(A, '')}
    for _ in range(width):
        nxt = {}
        for s, r in level:
            nxt[s, r] = {(w, sweep(r, y)[0]) for w, y in fixed_signals(s)}
        edges.append(nxt)
        level = set().union(*nxt.values())
    goals = set()
    for s, r in level:
        for i in range(4):
            if s[0] == '20'[i % 2] and terminal_times('2020'[:i]+r)[int(first)]:
                goals.add((s, r))
    path = [goals]
    for layer in reversed(edges):
        goals = {x for x in layer if layer[x] & goals}
        path.append(goals)
    return path[::-1]


def design(width=53, limit=18, first=False, *, judge=separates):
    """Weighted predecessor graph. Every counted input is unique.

    `limit` affects only explicit reconstruction, not the total number of
    candidates. The scores of a merged state form a polynomial in the pulse
    count. Its coefficients are sufficient to trace light words back.
    """
    goal = targets(width, first)
    steps = [{ROOT: (Counter({0: 1}), [])}]
    for layer in goal[1:]:
        nxt = defaultdict(lambda: (Counter(), []))
        for state, (hist, _) in steps[-1].items():
            for bit in '01':
                target = advance(state, bit)[0]
                if target[1:] not in layer:
                    continue
                new, reverse = nxt[target]
                reverse.append((state, bit))
                for w, count in hist.items():
                    new[w+int(bit)] += count
        steps.append(nxt)

    def backtrack(i, state, weight):
        if not i:
            yield ''
            return
        for prev, b in steps[i][state][1]:
            w = weight-int(b)
            if steps[i-1][prev][0][w]:
                for word in backtrack(i-1, prev, w):
                    yield word+b

    hist, hits = Counter(), []
    n_states = 0
    for state, (by_weight, _) in steps[-1].items():
        if not eventual(state, width % 6)[1+int(first)]:
            continue
        n_states += 1
        hist.update(by_weight)
        for w in by_weight:
            if w > limit:
                continue
            for word in backtrack(width, state, w):
                if judge(word, first):
                    hits.append(word)
    return dict(boundaries=sorted(goal[-1]), final_shapes=len(steps[-1]),
                passing_shapes=n_states, schedules=sum(hist.values()),
                weights=dict(sorted(hist.items())), hits=sorted(hits))


def record_design():
    """R450. Reconstruct the 91 candidates of weights 17 and 18.

    In width 53 the unrestricted possible_full and possible_last counts
    agree. The latter set is a subset of the former, so these light
    schedules exhaust both necessary tests. See probe_scan.cpp.
    """
    from experiments.signals.read_family import derive
    result = design(53, 18, judge=lambda w, first: True)
    groups = defaultdict(list)
    for word in result['hits']:
        law = derive(word)
        status, cases = law.verdict()
        groups[word.count('1'), status].append((word, cases))
    return dict(groups)


if __name__ == '__main__':
    for w, cost in ((53, 18), (59, 16), (65, 15)):
        d = design(w, cost)
        print(w, d['schedules'], list(d['weights'].items())[:2], d['hits'])
    print({k: len(v) for k, v in record_design().items()})
