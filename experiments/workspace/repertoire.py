"""R657–658. Which actions can be reached by any real signal?"""
import json
from fractions import Fraction
from itertools import combinations

import numpy as np

from .feedback import RESULT, MODES, environment
from .questions import EVEN, ODD, calibrate


def vertices_for(receiver, bias, b):
    """Feasible points of ax + by + c >= 0, with strict facets marked."""
    planes = [(1, 0, 1, True), (-1, 0, 1, True), (0, 1, 1, True), (0, -1, 1, True)]
    for j in range(len(bias)):
        if j != b:
            planes.append((*[Fraction(row[b]) - Fraction(row[j])
                             for row in (*receiver, bias)], j < b))
    vertices = set()
    for (a, c, e, _), (f, g, h, _) in combinations(planes, 2):
        det = a*g - c*f
        if not det:
            continue
        x, y = Fraction(c*h - e*g, det), Fraction(e*f - a*h, det)
        if all(a*x + c*y + e >= 0 for a, c, e, _ in planes):
            vertices.add((x, y))
    return planes, vertices


def witness(receiver, bias, b):
    planes, vertices = vertices_for(receiver, bias, b)
    if not vertices:
        return None
    x, y = (sum(axis) / len(vertices) for axis in zip(*vertices))
    if all(a*x + c*y + e > 0 for a, c, e, strict in planes if strict):
        return x, y
    return None


def bounds(row, mode, table):
    src, dst = row["founder"], row["final"][mode]
    expected = np.array(src["b"])[ODD]
    costs = table[ODD, np.array(src["a"])[ODD]]
    original = costs[np.arange(len(ODD)), expected]
    channel = {b for b in range(8) if witness(dst["receiver"], dst["bias"], b) is not None}
    observed = set(np.array(dst["b"])[EVEN])
    if not set(dst["b"] + dst["direct"]) <= channel:
        raise ValueError("Check rounding at a decision boundary")

    def ceiling(actions):
        best = costs[:, sorted(actions)].min(axis=1)
        return [np.isin(expected, list(actions)).sum(), (best <= original).sum(),
                (best - original).sum()]

    return np.array([ceiling(s) for s in (observed, channel, range(8))])


def budget(rows):
    counts = np.zeros(21, dtype=int)
    failures = []
    for row in rows:
        full = calibrate(row, "slow", 21)[0]
        for k in range(1, 22):
            guess = calibrate(row, "slow", k)[0]
            counts[k-1] += (guess == full).sum()
            if k == 5:
                for i in np.flatnonzero(guess != full):
                    failures.append((row["seed"], int(ODD[i]+10), int(guess[i]),
                                     int(full[i]), row["founder"]["b"][ODD[i]]))
    return counts.tolist(), failures


if __name__ == "__main__":
    table = environment().sum(axis=-1)
    for group, rows in json.loads(RESULT.read_text(encoding="utf-8")).items():
        print(group, budget(rows))
        for mode in MODES:
            total = sum(bounds(row, mode, table) for row in rows)
            print(mode, "even / channel / all actions")
            for same, no_worse, delta in total:
                print(same, no_worse, round(delta*60/(7*21*len(rows)), 3))
