"""R664–665. A mixed search and the cost of changing a single output bias."""
from fractions import Fraction
from itertools import product

import numpy as np

from .probes import EVEN, ODD, explore, groups, labels, listener, lookup
from .repertoire import vertices_for, witness

JITTER = np.array(list(product([-.0005, .0005], repeat=2)))


def mixed(ask):
    points, answers = explore(ask, 12)
    inner = np.array(list(product([-.25, .25], repeat=2)))
    return np.vstack((points, inner)), np.r_[answers, ask(inner)]


def interval(dst, b, points, robust=False):
    """Approximate first activation and last preserved bias by binary search."""
    original = np.array(dst["b"])[EVEN]
    known = np.array(dst["msg"])[EVEN]
    def search(predicate, want_upper):
        lo, hi = 0., 64.
        for _ in range(24):
            mid = (lo + hi) / 2
            if predicate(listener(dst, (b, mid))):
                hi = mid
            else:
                lo = mid
        return hi if want_upper else lo
    def active(ask):
        if robust:
            return (ask(points[:, None] + JITTER) == b).all(axis=1).any()
        return b in ask(points)
    small = search(active, True)
    large = search(lambda ask: not np.array_equal(ask(known), original), False)
    if small > large or not active(listener(dst, (b, small))):
        return None
    return small, large


def certified(dst, b, shift, point):
    """Audit the stored float parameters as rationals, with exact radius 1/2000."""
    bias = dst["bias"].copy()
    bias[b] += shift
    for sign in product((-1, 1), repeat=2):
        x, y = [Fraction(v) + Fraction(s, 2000) for v, s in zip(point, sign)]
        if max(abs(x), abs(y)) >= 1:
            return False
        scores = [Fraction(c) + x*Fraction(u) + y*Fraction(v)
                  for c, u, v in zip(bias, *dst["receiver"])]
        if scores.index(max(scores)) != b:
            return False
    return True


def audit(dst, b, shift, points, robust=False):
    ask = listener(dst, (b, shift))
    own = np.array(dst["msg"])
    before = np.array(dst["b"])
    assert np.array_equal(ask(own[EVEN]), before[EVEN])
    good = (ask(points[:, None] + JITTER) == b).all(axis=1) if robust else ask(points) == b
    p = points[np.flatnonzero(good)[0]]
    changed = np.count_nonzero(ask(own[ODD]) != before[ODD])
    return np.array([changed > 0, changed, ask(np.round(p, 3)) == b,
                     certified(dst, b, shift, p)]).astype(int)


def study(row, mode):
    dst = row["final"][mode]
    guess = labels(row["founder"])
    expected = np.array(row["founder"]["b"])[ODD]
    points, answers = mixed(listener(dst))
    core = np.array(dst["b"])[EVEN]
    available = np.r_[core, answers]
    cover = np.isin(expected, available).sum()
    delivered = (available[lookup(guess[ODD], available)] == expected).sum()
    counts = np.zeros((4, 4), dtype=int)
    missing = sorted(set(guess) - set(available))
    success = opened = 0
    for b in missing:
        bounds = interval(dst, b, points)
        if bounds is None:
            continue
        success += 1
        opened += witness(dst["receiver"], dst["bias"], b) is None
        lo, hi = bounds
        for i, shift in enumerate((lo, (lo+hi)/2, hi)):
            counts[i] += audit(dst, b, shift, points)
        safe = interval(dst, b, points, robust=True)
        if safe is not None:
            counts[3] += audit(dst, b, safe[0], points, robust=True)
    return np.array([cover, delivered, len(missing), success, opened]), counts


def extent(dst, b):
    _, vertices = vertices_for(dst["receiver"], dst["bias"], b)
    if not vertices or witness(dst["receiver"], dst["bias"], b) is None:
        raise ValueError("unreachable")
    return [(float(min(axis)), float(max(axis))) for axis in zip(*vertices)]


def examples():
    cases = {}
    for group, mode, rows in groups():
        if mode != "slow" or group == "original":
            continue
        row = rows[6 if group == "sampled" else 11]
        dst = row["final"][mode]
        points, _ = mixed(listener(dst))
        target = 6 if group == "sampled" else 5
        shifts = [0.]
        if group == "holdout":
            low, high = interval(dst, target, points)
            safe, _ = interval(dst, target, points, robust=True)
            shifts.extend([low, safe, high])
        cases[str(row["seed"])] = dict(points=points.tolist(), target=target,
                                      shifts=shifts, receiver=dst["receiver"], bias=dst["bias"],
                                      messages=dst["msg"], original=dst["b"])
    return cases


if __name__ == "__main__":
    for key, mode, rows in groups():
        if key == "sampled" and mode == "slow":
            print("306, b=6", extent(rows[6]["final"][mode], 6))
        results = [study(row, mode) for row in rows]
        print(key, mode, sum(r[0] for r in results))
        print(sum(r[1] for r in results))
