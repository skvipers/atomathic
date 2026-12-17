"""R622. Exact non-anticipating routing with fixed authors and free handoffs."""
from itertools import product

from .routing import run


def continuations(authors, late=None, *, delay=16):
    """For each no-return plan, minimize each revealed branch independently."""
    best = {}
    clean = []
    options = [tuple(x for x in range(3) if x != a) for a in authors]
    for reviewers in product(*options):
        plan = tuple(zip(authors, reviewers))
        trace = []
        end = run(plan, "fixed", 0, late=late, trace=trace, delay=delay)[0]
        reviews = [e for e in trace if e.stage == 1]
        order = tuple(e.person for e in reviews)
        keys = []
        for e in reviews:
            # At the moment of feedback we can still route all drafts
            # finished at exactly this minute. Earlier decisions are binding.
            prefix = order[:sum(t.ready < e.end for t in reviews)]
            key = e.job, prefix
            keys.append(key)
            for rule in ("fixed", "swap_recheck"):
                value = run(plan, rule, 0, e.job, late, delay=delay)[0]
                best[key] = min(best.get(key, value), value)
        clean.append((end, keys, reviewers))
    for end, keys, reviewers in clean:
        times = [0] * len(authors)
        for key in keys:
            times[key[0]] = best[key]
        yield end, tuple(times), reviewers


def benchmark():
    clean_returns = {}
    robust = {}
    for rest in product(range(3), repeat=5):
        authors = (0,) + rest
        # The absence is observable at t=0. Authors stay fixed in every branch.
        limits = []
        for late in (None, 0, 1, 2):
            rows = list(continuations(authors, late))
            limits.append(min(max(end, *times) for end, times, _ in rows))
            if late is None:
                for end, times, reviewers in rows:
                    k = end, sum(times)
                    clean_returns.setdefault(k, (authors, reviewers, times))
        robust[authors] = tuple(limits)
    frontier = {}
    for key in sorted(clean_returns):
        if all(key[1] < old[1] for old in frontier):
            frontier[key] = clean_returns[key]
    return frontier, robust


if __name__ == "__main__":
    frontier, robust = benchmark()
    print("clean / sum of six return times", frontier)
    for count in (1, 4):
        print("worst", min((max(vec[:count]), authors, vec) for authors, vec in robust.items()))
