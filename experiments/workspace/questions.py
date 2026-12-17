"""R654–655. Translate across generations with limited access to both listeners."""
import json
from itertools import product

import numpy as np

from .feedback import RESULT, MODES, environment

EVEN = np.arange(0, 42, 2)
ODD = EVEN + 1
BITS = np.array([b.bit_count() for b in range(8)])


def select(points, count, rng=None):
    if not 1 <= count <= len(points):
        raise ValueError(count)
    if rng is not None:
        return np.sort(rng.choice(len(points), count, replace=False))
    # Start near the centre, then cover the most distant remaining point.
    first = np.square(points - points.mean(axis=0)).sum(axis=1).argmin()
    indices = [first]
    distance = np.full(len(points), np.inf)
    while len(indices) < count:
        d = np.square(points - points[indices[-1]]).sum(axis=1)
        distance = np.minimum(distance, d)
        distance[indices] = -1
        indices.append(distance.argmax())
    return np.sort(indices)


def predict(points, labels, test):
    d = np.square(test[:, None, :] - points).sum(axis=-1)
    return labels[d.argmin(axis=1)]


def lookup(wanted, library, by_count=True):
    # Return the index of a real message that provoked this response.
    hamming = BITS[wanted[:, None] ^ library]
    if by_count:
        hamming = hamming + 4 * abs(BITS[wanted, None] - BITS[library])
    return hamming.argmin(axis=1)


def calibrate(row, mode, old=5, new=5, rng=None, by_count=True):
    source, target = row["founder"], row["final"][mode]
    x, y = np.array(source["msg"]), np.array(target["msg"])
    i = EVEN[select(x[EVEN], old, rng)]
    j = EVEN[select(y[EVEN], new)]
    inferred = predict(x[i], np.array(source["b"])[i], x[ODD])
    library = np.array(target["b"])[j]
    return inferred, library[lookup(inferred, library, by_count)]


def evaluate(row, mode, table):
    source, target = row["founder"], row["final"][mode]
    expected = np.array(source["b"])[ODD]
    costs = table[ODD, np.array(source["a"])[ODD]]
    idx = np.arange(len(ODD))
    base = costs[idx, expected]
    full, translated = calibrate(row, mode, 21, 21)

    def metrics(guess, reaction):
        delta = costs[idx, reaction] - base
        return np.array([(guess == full).sum(), (guess == expected).sum(),
                         (reaction == translated).sum(), (reaction == expected).sum(),
                         (delta == 0).sum(), (delta > 0).sum(), delta.sum()])

    direct = np.array(target["direct"])[ODD]
    result = {"direct": metrics(direct, direct)}
    for a, b in product((21, 5), repeat=2):
        result[f"{a}+{b}"] = metrics(*calibrate(row, mode, a, b))
    result["hamming"] = metrics(*calibrate(row, mode, by_count=False))
    rng = np.random.default_rng(row["seed"])
    result["random+21"] = np.mean([metrics(*calibrate(row, mode, 5, 21, rng))
                                    for _ in range(64)], axis=0)
    return result


def snapshot(data):
    table = environment().sum(axis=-1)
    out = {}
    for key, rows in data.items():
        out[key] = {}
        for mode in MODES:
            results = [evaluate(row, mode, table) for row in rows]
            out[key][mode] = {}
            for name in results[0]:
                totals = np.sum([r[name] for r in results], axis=0).astype(float)
                totals[-1] *= 60 / (len(rows) * 21 * 7)
                out[key][mode][name] = totals.round(3).tolist()
    return out


if __name__ == "__main__":
    data = json.loads(RESULT.read_text(encoding="utf-8"))
    print("predict like 21 / predict true / deliver like 21+21 / deliver true / "
          "same mean / slower / mean extra seconds")
    for group, modes in snapshot(data).items():
        for mode, scores in modes.items():
            print(group, mode)
            for name, result in scores.items():
                print(name, *result)
