"""Exact R613 search. Only the search needs python-sat, replay uses the stdlib."""
import argparse
from itertools import combinations
import json

from experiments.observers.ring_cameras import patterns
from experiments.paths import CERTIFICATES

ROUTES = CERTIFICATES / "ring_cameras.json"


def check_m(m):
    if m < 3 or m % 2 == 0:
        raise ValueError("m must be odd and at least 3")


def lower_bound(m):
    check_m(m)
    # R617 gives ceil((4m - 4) / 5) = floor(4m / 5).
    return max((3 * (m + 1) + 3) // 4, (7 * m + 8) // 9, 4 * m // 5)


def charge_pairs(first, last, centers):
    """R617. Pair marked ticks away from the closed exclusive interval."""
    if any(first <= t <= last for t in centers):
        raise ValueError("center inside the exclusive interval")
    return [(t, t - 1 if t < first else t + 1) for t in centers]


def distinctions(m, ticks):
    """Yield the readings separating each required pair of single-cycle states."""
    for p in (0, 1):
        states = [tuple(bit if i == x else (i - x) % m % 2 for i in range(m))
                  for bit in (0, 1) for x in range(m)]
        hits = [set() for _ in states]
        for t in range(1, ticks + 1):
            for j in range(m):
                # Left source 2j+p, right source 2(j+t)+p.
                i = 2 * j + p + t
                for z, word in enumerate(states):
                    if word[j] < word[(j + t) % m]:
                        hits[z].add((t, i))
        for j, h in enumerate(hits):
            for l in range(j):
                if p and l < m <= j:
                    continue  # the even cycle determines the sign
                yield h ^ hits[l]


def clauses(m, ticks):
    size = 2 * m

    def v(k, t, i):
        return 1 + ((k * ticks + t - 1) * size + i % size)

    for k in range(2):
        for t in range(1, ticks + 1):
            layer = [v(k, t, i) for i in range(size)]
            yield layer
            for a, b in combinations(layer, 2):
                yield [-a, -b]
            for i in range(size):
                for nxt in (t - 1, t + 1):
                    if 1 <= nxt <= ticks:
                        yield [-v(k, t, i)] + [v(k, nxt, i + d) for d in (-1, 0, 1)]

    # Rotate by an even offset. Reflection with bit complementation preserves movies.
    yield [v(0, 1, 0), v(0, 1, 1)]
    for p in (0, 1):
        yield [-v(0, 1, p)] + [v(1, 1, p + d) for d in range(m + 1)]
    for readings in distinctions(m, ticks):
        yield [v(k, t, i) for t, i in readings for k in range(2)]


def replay(m, route):
    """Independent forward simulation with labelled, noninteracting groups."""
    check_m(m)
    size = 2 * m
    if not route or any(len(pair) != 2 for pair in route):
        raise ValueError("expected two positions per tick")
    for a, b in zip(route, route[1:]):
        if any((x - y) % size not in (0, 1, size - 1) for x, y in zip(a, b)):
            raise ValueError("camera jumped")
    movies = set()
    for word in patterns(m):
        sites = list(range(size))
        steps = [2 * b - 1 for b in word]
        history = 0
        for pair in route:
            sites = [(i + step) % size for i, step in zip(sites, steps)]
            for i in pair:
                history = 2 * history + (i % size not in sites)
        if history in movies:
            raise ValueError(f"m={m}: two patterns give the same movie")
        movies.add(history)
    return len(movies)


def solve(m, ticks):
    """Return a verified witness or None if the decision problem is UNSAT."""
    check_m(m)
    if ticks < 1:
        return None
    from pysat.solvers import Solver

    with Solver(name="cadical195", bootstrap_with=clauses(m, ticks)) as solver:
        if not solver.solve():
            return None
        positives = {v - 1 for v in solver.get_model() if v > 0}
    size = 2 * m
    route = [tuple(next(i for i in range(size) if (k * ticks + t) * size + i in positives)
                   for k in (0, 1)) for t in range(ticks)]
    replay(m, route)
    return route


def optimum(m):
    """Try the observed staircase first, but never assume it is a bound."""
    lo = lower_bound(m) - 1
    hi = m + 1 if m < 9 else m - 1
    guess = min(hi, max(lo + 1, m - m // 8))
    witness = None
    while lo + 1 < hi:
        t = guess if lo < guess < hi else (lo + hi) // 2
        route = solve(m, t)
        if route is None:
            lo = t
        else:
            hi, witness = t, route
    if witness is None:
        witness = solve(m, hi)
    if witness is None:
        raise RuntimeError("known upper bound failed")
    return witness


def saved_routes():
    return {int(m): list(zip(*paths, strict=True))
            for m, paths in json.loads(ROUTES.read_text(encoding="utf-8")).items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--solve", type=int, metavar="M", help="find a minimum route")
    mode.add_argument("--prove", type=int, metavar="MAX_M", help="exclude one tick less")
    args = parser.parse_args()
    if args.solve is not None:
        result = optimum(args.solve)
        print(len(result), result)
    else:
        for m, route in saved_routes().items():
            if args.prove is not None and m > args.prove:
                continue
            count = replay(m, route)
            print(f"m={m} T={len(route)} movies={count}", flush=True)
            if args.prove is not None:
                if solve(m, len(route) - 1) is not None:
                    raise RuntimeError(f"shorter route exists for m={m}")
                print(f"T={len(route) - 1} UNSAT", flush=True)
